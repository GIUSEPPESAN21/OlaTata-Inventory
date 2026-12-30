"""El robot de respaldo debe vigilar todas las páginas de pago de Ola Tata."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
ROBOT = (RAIZ / "tools" / "despertar_apps.py").read_text(encoding="utf-8")


def test_cada_pagina_de_pago_de_olatata_esta_en_el_robot():
    for pagina in sorted((RAIZ / "static").glob("pagar*.html")):
        url = f"https://olatata.streamlit.app/~/+/app/static/{pagina.name}"
        assert url in ROBOT, f"agrega {url} a PAGINAS_DE_PAGO en tools/despertar_apps.py"


def test_vigila_las_dos_apps():
    assert '"https://olatata.streamlit.app/"' in ROBOT
    assert '"https://savasoftware.streamlit.app/"' in ROBOT


def test_robot_cubre_las_demos_de_los_planes():
    for app in ("sava-basic", "sava-stock", "sava-stock-licencia"):
        assert f'"https://{app}.streamlit.app/"' in ROBOT, app


def test_robot_reintenta_y_se_mantiene_activo():
    """Reintento de apps lentas y paso que evita que GitHub desactive el robot a los 60 días."""
    flujo = (RAIZ / ".github" / "workflows" / "mantener-activas.yml").read_text(encoding="utf-8")
    assert "def despertar_todas(" in ROBOT
    assert "actions: write" in flujo
    assert "actions/workflows/mantener-activas.yml/enable" in flujo


def test_relevo_encadena_el_robot_sin_depender_del_cron():
    """El cron de GitHub dejó huecos de hasta 17 h (dic 2026); el relevo relanza el robot cada ~3 h."""
    texto = (RAIZ / ".github" / "workflows" / "mantener-activas.yml").read_text(encoding="utf-8")
    despertar, relevo = texto.split("\n  relevo:\n", 1)
    assert "needs: despertar" in relevo and "if: always()" in relevo
    assert "sleep 10800" in relevo and "timeout-minutes: 200" in relevo
    assert "mantener-activas.yml/dispatches" in relevo
    assert "select(.id > $MIA" in relevo, "sin esto se multiplicarían las cadenas"
    # El relevo no puede estar en el grupo de concurrencia, o dejaría en cola las corridas programadas
    assert "concurrency" not in relevo and "\nconcurrency" not in despertar
    assert "    concurrency:\n      group: mantener-activas" in despertar

def test_flujos_con_permisos_minimos():
    for ruta in (RAIZ / ".github" / "workflows").glob("*.yml"):
        assert "\npermissions:" in ruta.read_text(encoding="utf-8"), ruta.name


def test_robot_de_respaldo_no_manda_correos_de_falla():
    """Pedido de Joseph (27 dic 2026): las fallas quedan como avisos en GitHub, no como "Run failed"."""
    flujo = (RAIZ / ".github" / "workflows" / "mantener-activas.yml").read_text(encoding="utf-8")
    for paso in ("Instalar navegador", "Despertar apps y verificar páginas de pago",
                 "Lanzar la siguiente corrida (si nadie más lo hizo)"):
        bloque = flujo.split(f"- name: {paso}\n", 1)[1].split("\n      - name:", 1)[0]
        assert "continue-on-error: true" in bloque, paso
    assert 'entorno.get("GITHUB_ACTIONS") == "true"' in ROBOT


def test_robot_no_vigila_demos_borradas():
    """Café Cero, The Cheese House y ZonaTech se borraron de sava-web el 27 dic 2026; Red Wings y Mebelt, el 29."""
    for slug in ("demo-cafe-cero", "demo-cheese-house", "demo-zonatech", "demo-redwings", "demo-mebelt"):
        assert slug not in ROBOT
