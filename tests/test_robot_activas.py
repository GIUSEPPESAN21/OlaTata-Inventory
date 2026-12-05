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
