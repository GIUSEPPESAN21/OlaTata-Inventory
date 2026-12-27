"""Sesión de 12 horas con ficha firmada en cookie (`core.sesion`). Lógica pura: sin Streamlit."""
from __future__ import annotations

import pytest

from core import sesion

SECRETO = sesion.secreto_desde("secreto-de-prueba")
AHORA = 1_800_000_000
HASH = "$2b$12$hash-ficticio-de-prueba"


def _cuenta(**cambios):
    fila = {"rol": "admin", "activo": True, "session_epoch": 3, "password_hash": HASH}
    fila.update(cambios)
    return lambda usuario_id: fila if usuario_id == "U-000001" else None


def _ficha(ahora=AHORA):
    return sesion.nueva("U-000001", "admin", 3, HASH, ahora)


def _token(ficha=None):
    return sesion.firmar(ficha or _ficha(), SECRETO)


# ------------------------------------------------------------ firma
def test_firmar_y_leer_devuelve_la_misma_ficha():
    ficha = _ficha()
    assert sesion.leer(sesion.firmar(ficha, SECRETO), SECRETO) == ficha


def test_la_ficha_no_lleva_la_clave_ni_el_hash():
    token = _token()
    assert HASH not in token
    cuerpo = sesion._desde_b64(token.split(".")[0]).decode()
    assert "hash-ficticio" not in cuerpo and "password" not in cuerpo


def test_ficha_editada_se_rechaza():
    token = _token()
    cuerpo, firma = token.split(".")
    datos = sesion._desde_b64(cuerpo).replace(b'"admin"', b'"maestro"')
    alterada = f"{sesion._b64(datos)}.{firma}"
    assert sesion.leer(alterada, SECRETO) is None
    # una sola letra de la firma cambiada también
    otra = token[:-1] + ("A" if token[-1] != "A" else "B")
    assert sesion.leer(otra, SECRETO) is None


def test_ficha_firmada_con_otro_secreto_se_rechaza():
    ajena = sesion.firmar(_ficha(), sesion.secreto_desde("otro-secreto"))
    assert sesion.leer(ajena, SECRETO) is None


@pytest.mark.parametrize("token", [None, "", "sin-punto", "a.b.c", "x" * 2000 + ".y", "<script>.alert",
                                   "abc." + "A" * 43 + "'; document.cookie='x"])
def test_fichas_vacias_largas_o_con_forma_rara_se_rechazan(token):
    assert sesion.leer(token, SECRETO) is None


def test_sin_secreto_no_se_firma_ni_se_lee():
    assert sesion.secreto_desde(None, "") == b""
    with pytest.raises(ValueError):
        sesion.firmar(_ficha(), b"")
    assert sesion.leer(_token(), b"") is None


def test_el_secreto_cambia_con_los_secrets_y_no_los_contiene():
    a = sesion.secreto_desde("uno")
    assert a != sesion.secreto_desde("dos") and b"uno" not in a and len(a) == 32


# ------------------------------------------------------------ 12 horas
def test_vence_a_las_12_horas_exactas():
    ficha = _ficha()
    assert sesion.vigente(ficha, AHORA + 12 * 3600 - 1)
    assert not sesion.vigente(ficha, AHORA + 12 * 3600)
    assert not sesion.vigente(ficha, AHORA - 3600)  # del futuro
    assert sesion.segundos_restantes(ficha, AHORA) == 12 * 3600
    assert sesion.segundos_restantes(ficha, AHORA + 13 * 3600) == 0


def test_validar_acepta_ficha_vigente_y_rechaza_vencida():
    registro = sesion.Registro()
    token = _token()
    assert sesion.validar(token, SECRETO, registro, _cuenta(), AHORA + 11 * 3600) is not None
    assert sesion.validar(token, SECRETO, registro, _cuenta(), AHORA + 12 * 3600 + 1) is None


def test_validar_respeta_la_inactividad_registrada_en_el_servidor():
    registro = sesion.Registro()
    ficha = _ficha()
    registro.tocar(ficha, AHORA)
    token = _token(ficha)
    assert sesion.validar(token, SECRETO, registro, _cuenta(), AHORA + 9 * 60, minutos_sin_uso=10)
    assert sesion.validar(token, SECRETO, registro, _cuenta(), AHORA + 11 * 60, minutos_sin_uso=10) is None


# ------------------------------------------------------------ «Cerrar sesión»
def test_ficha_anulada_con_cerrar_sesion_se_rechaza():
    registro = sesion.Registro()
    ficha = _ficha()
    token = _token(ficha)
    registro.tocar(ficha, AHORA)
    registro.anular(ficha)
    assert registro.anulada(ficha, AHORA + 60)
    assert sesion.validar(token, SECRETO, registro, _cuenta(), AHORA + 60) is None
    registro.tocar(ficha, AHORA + 120)  # tocar una anulada no la revive
    assert sesion.validar(token, SECRETO, registro, _cuenta(), AHORA + 180) is None
    # otra sesión del mismo usuario sigue sirviendo
    assert sesion.validar(_token(), SECRETO, registro, _cuenta(), AHORA + 60) is not None


def test_el_registro_olvida_lo_vencido():
    registro = sesion.Registro()
    ficha = _ficha()
    registro.anular(ficha)
    registro.tocar(_ficha(), AHORA)
    assert not registro.anulada(ficha, AHORA + 13 * 3600)
    assert registro._anuladas == {} and registro._uso == {}


# ------------------------------------------------------------ cambios en la cuenta
@pytest.mark.parametrize("cambio", [
    {"session_epoch": 4},  # cambio o restablecimiento de clave (sube el epoch)
    {"password_hash": "$2b$12$otro-hash"},  # clave distinta
    {"activo": False},  # desactivado
    {"rol": "vendedor"},  # le cambiaron el perfil
    {"session_epoch": "no-es-numero"},
])
def test_cambios_en_la_cuenta_invalidan_la_ficha(cambio):
    assert sesion.validar(_token(), SECRETO, sesion.Registro(), _cuenta(**cambio), AHORA + 60) is None


def test_usuario_borrado_invalida_la_ficha():
    assert sesion.validar(_token(), SECRETO, sesion.Registro(), lambda _uid: None, AHORA + 60) is None


# ------------------------------------------------------------ 480 -> 720
@pytest.mark.parametrize("valor, esperado", [
    (None, 720), ("", 720), ("abc", 720), ("0", 720), ("-5", 720),
    ("480", 720), (480, 720),  # el defecto viejo que quedó en las bases
    ("720", 720), ("60", 60), (" 90 ", 90), ("479", 479), ("481", 481),
    ("2", 5), ("1440", 720),  # entre 5 minutos y 12 horas
])
def test_minutos_de_inactividad(valor, esperado):
    assert sesion.minutos_inactividad(valor) == esperado


def test_constantes_de_12_horas():
    assert sesion.DURACION_HORAS == 12
    assert sesion.MINUTOS_DEFAULT == 720


def test_las_constantes_coinciden_con_auth_y_seguridad():
    pytest.importorskip("bcrypt")
    from core import auth, config_inicial, seguridad

    assert seguridad.SESION_MAX_HORAS == sesion.DURACION_HORAS
    assert auth.SESION_MINUTOS_DEFAULT == sesion.MINUTOS_DEFAULT
    assert config_inicial.VALORES_CONFIG_INICIALES["sesion_minutos"] == "720"


# ------------------------------------------------------------ cookie
def test_script_guardar_pone_los_atributos_seguros():
    token = _token()
    script = sesion.script_guardar(token, 3600)
    assert f"{sesion.NOMBRE_COOKIE}={token}" in script
    assert "path=/" in script and "max-age=3600" in script and "SameSite=Lax" in script
    assert "Secure" in script and "https:" in script


def test_script_guardar_rechaza_fichas_con_forma_rara():
    with pytest.raises(ValueError):
        sesion.script_guardar("abc'; alert(1);//." + "A" * 43, 60)


def test_script_borrar_vence_la_cookie():
    script = sesion.script_borrar()
    assert f"{sesion.NOMBRE_COOKIE}=;" in script and "max-age=0" in script
