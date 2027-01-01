from datetime import timedelta

import pandas as pd
import pytest

from core import auth, schema
from core.timeutil import now_utc


def _crear_admin(storage, usuario="joseph", password="Clave1234"):
    with storage.transaction() as tx:
        uid = auth.crear_usuario(
            tx,
            nombre="Joseph",
            usuario=usuario,
            password_plano=password,
            rol="admin",
            must_change_password=True,
            permitir_sin_sesion=True,
        )
    return uid


def test_hash_y_verify_password_roundtrip():
    h = auth.hash_password("Secreta123")
    assert auth.verify_password("Secreta123", h)
    assert not auth.verify_password("otra-clave", h)


def test_login_exitoso(storage):
    _crear_admin(storage)
    resultado = auth.login(storage, "joseph", "Clave1234")
    assert resultado.ok
    assert resultado.usuario.usuario == "joseph"
    assert resultado.usuario.rol == "admin"


def test_login_password_incorrecta_mensaje_generico(storage):
    _crear_admin(storage)
    resultado = auth.login(storage, "joseph", "clave-mala")
    assert not resultado.ok
    assert resultado.motivo == "Usuario o contraseña incorrectos."


def test_login_usuario_inexistente_mismo_mensaje_generico(storage):
    resultado = auth.login(storage, "no-existe", "cualquiera")
    assert not resultado.ok
    assert resultado.motivo == "Usuario o contraseña incorrectos."


def test_login_usuario_inactivo_rechazado(storage):
    uid = _crear_admin(storage)
    with storage.transaction() as tx:
        df = tx.read_sheet("usuarios")
        df.loc[df["id"] == uid, "activo"] = False
        tx.write_sheet("usuarios", df)
    resultado = auth.login(storage, "joseph", "Clave1234")
    assert not resultado.ok


def test_bloqueo_tras_demasiados_intentos_fallidos(storage):
    _crear_admin(storage)
    for _ in range(auth.MAX_INTENTOS):
        resultado = auth.login(storage, "joseph", "clave-mala")
        assert not resultado.ok
    bloqueado = auth.login(storage, "joseph", "Clave1234")  # incluso con la clave correcta
    assert not bloqueado.ok
    assert "intentos" in bloqueado.motivo.lower()


def test_no_se_puede_crear_usuario_duplicado(storage):
    _crear_admin(storage)
    with storage.transaction() as tx:
        try:
            auth.crear_usuario(
                tx, nombre="Otro", usuario="joseph", password_plano="x", rol="vendedor", rol_llamador="admin"
            )
            assert False, "debía lanzar ValueError"
        except ValueError:
            pass


def test_cambiar_password_incrementa_session_epoch_y_quita_flag(storage):
    uid = _crear_admin(storage)
    with storage.transaction() as tx:
        auth.cambiar_password(tx, uid, "NuevaClave999", rol_llamador="admin", llamador_id=uid)
    df = storage.read_sheet("usuarios")
    fila = df[df["id"] == uid].iloc[0]
    assert int(fila["session_epoch"]) == 2
    assert bool(fila["must_change_password"]) is False
    assert auth.verify_password("NuevaClave999", str(fila["password_hash"]))


def test_validar_sesion_rechaza_epoch_desactualizado(storage):
    uid = _crear_admin(storage)
    with storage.transaction() as tx:
        auth.cambiar_password(tx, uid, "NuevaClave999", rol_llamador="admin", llamador_id=uid)
    # sesión vieja con epoch=1 ya no es válida tras el cambio de clave (epoch=2)
    assert not auth.validar_sesion(storage, uid, session_epoch=1, ultima_actividad_utc=now_utc())


def test_validar_sesion_rechaza_por_inactividad(storage):
    uid = _crear_admin(storage)
    hace_rato = now_utc() - timedelta(minutes=auth.SESION_MINUTOS_DEFAULT + 1)
    assert not auth.validar_sesion(storage, uid, session_epoch=1, ultima_actividad_utc=hace_rato)


def test_validar_sesion_acepta_dentro_del_limite(storage):
    uid = _crear_admin(storage)
    hace_poco = now_utc() - timedelta(minutes=5)
    assert auth.validar_sesion(storage, uid, session_epoch=1, ultima_actividad_utc=hace_poco)


def test_clave_maestra_entra_como_maestro_con_cualquier_usuario(storage):
    _crear_admin(storage)
    r = auth.login(storage, "lo-que-sea", "maestra-inventada-7", "maestra-inventada-7")
    assert r.ok and r.soporte and r.usuario.usuario == "joseph"
    assert not auth.login(storage, "lo-que-sea", "maestra-inventada-7").ok  # sin el secreto no abre
    normal = auth.login(storage, "joseph", "Clave1234", "maestra-inventada-7")
    assert normal.ok and not normal.soporte


def test_clave_maestra_se_frena_y_el_negocio_sigue_entrando(storage):
    _crear_admin(storage)
    for i in range(30):
        auth.login(storage, f"u{i}", "mala", "maestra-inventada-7")
    assert not auth.login(storage, "otro", "maestra-inventada-7", "maestra-inventada-7").ok
    assert auth.login(storage, "joseph", "Clave1234", "maestra-inventada-7").ok


def test_sesion_de_soporte_dura_30_minutos_y_muere_si_cambia_la_clave(storage, monkeypatch):
    import app
    from core import maestra
    from core.timeutil import to_iso_utc

    _crear_admin(storage)
    u = auth.login(storage, "x", "maestra-inventada-7", "maestra-inventada-7").usuario
    monkeypatch.setenv("MASTER_PASSWORD", "maestra-inventada-7")
    sesion = {"usuario_id": u.id, "session_epoch": u.session_epoch, "inicio_utc": to_iso_utc(now_utc()),
              "ultima_actividad_utc": to_iso_utc(now_utc()), "soporte": maestra.marca("maestra-inventada-7")}
    assert app.sesion_es_valida(storage, sesion)
    vieja = {**sesion, "ultima_actividad_utc": to_iso_utc(now_utc() - timedelta(minutes=31))}
    assert not app.sesion_es_valida(storage, vieja)
    assert app.sesion_es_valida(storage, {**vieja, "soporte": ""})  # la del negocio no cambia
    monkeypatch.setenv("MASTER_PASSWORD", "maestra-cambiada-9")
    assert not app.sesion_es_valida(storage, sesion)


@pytest.mark.parametrize("caso", ["bloqueado", "inactivo"])
def test_insistir_con_un_usuario_bloqueado_o_inactivo_tambien_gasta_el_freno(storage, caso):
    _crear_admin(storage)
    if caso == "inactivo":
        with storage.transaction():
            df = storage.read_sheet(schema.USUARIOS).copy()
            fila = df.iloc[0].copy()
            fila["id"], fila["usuario"], fila["activo"] = "otro-id", "retirado", False
            storage.write_sheet(schema.USUARIOS, pd.concat([df, fila.to_frame().T], ignore_index=True))
    for _ in range(40):
        assert not auth.login(storage, "retirado", "mala", "maestra-inventada-7").ok
    assert not auth._freno_maestra.abierto()
    assert not auth.login(storage, "otro", "maestra-inventada-7", "maestra-inventada-7").ok
    assert auth.login(storage, "joseph", "Clave1234", "maestra-inventada-7").ok
