import hashlib

from core import maestra

CLAVE = "clave-inventada-77"  # solo para pruebas


def test_solo_abre_la_clave_configurada():
    assert maestra.coincide(CLAVE, CLAVE)
    assert not maestra.coincide(CLAVE + "x", CLAVE)
    assert not maestra.coincide("", CLAVE)


def test_sin_secreto_corta_o_de_ejemplo_no_abre():
    for valor in (None, "", "corta", "cambia-esta-clave-maestra"):
        assert not maestra.coincide(str(valor or ""), valor)


def test_freno_por_servidor_se_libera_con_el_tiempo():
    hora = [0.0]
    freno = maestra.Freno(3, 60, lambda: hora[0])
    for _ in range(3):
        assert freno.abierto()
        freno.fallo()
    assert not freno.abierto()
    hora[0] = 61
    assert freno.abierto()


def _huella(clave: str, vueltas: int = 1000) -> str:
    return f"pbkdf2${vueltas}${'ab' * 16}${hashlib.pbkdf2_hmac('sha256', clave.encode(), bytes.fromhex('ab' * 16), vueltas).hex()}"


def test_acepta_la_huella_y_no_la_huella_como_clave():
    huella = _huella(CLAVE)
    assert maestra.coincide(CLAVE, huella)
    assert not maestra.coincide(CLAVE + "x", huella)
    assert not maestra.coincide(huella, huella)  # quien vea los Secrets no entra con lo que vio
    for danada in ("pbkdf2$1000$zz$zz", "pbkdf2$$$", "pbkdf2$1000$abcd", "pbkdf2$0$ab$ab"):
        assert not maestra.coincide(CLAVE, danada)


def test_la_sesion_dura_30_minutos_sin_uso_y_muere_si_cambia():
    marca = maestra.marca(CLAVE)
    assert maestra.sesion_sirve(marca, CLAVE, 0, maestra.SIN_USO - 1)
    assert not maestra.sesion_sirve(marca, CLAVE, 0, maestra.SIN_USO)
    assert not maestra.sesion_sirve(marca, "otra-clave-inventada", 0, 1)
    assert not maestra.sesion_sirve("", "", 0, 1)
