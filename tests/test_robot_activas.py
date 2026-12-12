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
