"""Las llaves de pago publicadas y los enlaces de los clientes no pueden cambiar sin que una prueba o el robot lo note."""
import importlib.util
import json
import re
import sys
import types
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
DATOS = json.loads((RAIZ / "tools" / "datos_oficiales.json").read_text(encoding="utf-8"))
BASE = "https://olatata.streamlit.app/~/+/app/static/"
MIAS = [p for p in DATOS["paginas"] if p["url"].startswith(BASE)]


@pytest.mark.parametrize("oficial", MIAS, ids=lambda p: p["url"].rsplit("/", 1)[1])
def test_la_pagina_tiene_los_datos_oficiales(oficial):
    html = (RAIZ / "static" / oficial["url"].rsplit("/", 1)[1]).read_text(encoding="utf-8")
    assert oficial["llave"] in html and oficial["titular"] in html
    assert set(re.findall(r'data-llave="([^"]*)"', html)) <= {oficial["llave"]}
    numeros = set(re.findall(r"wa\.me/(\d+)", html)) | set(re.findall(r'data-whatsapp2?="(\d+)"', html))
    assert numeros == set(oficial["whatsapp"])
    assert re.findall(r'data-nequi="([^"]*)"', html) == ([oficial["nequi"]] if "nequi" in oficial else [])


def test_toda_pagina_con_llave_esta_en_la_lista_oficial():
    con_llave = {BASE + p.name for p in (RAIZ / "static").glob("*.html")
                 if 'class="key"' in p.read_text(encoding="utf-8")
                 and not p.name.startswith(("demo-", "chip-"))}  # las demos usan una llave de mentira
    assert con_llave == {p["url"] for p in MIAS}


def test_los_enlaces_publicados_no_se_mueven_ni_se_borran():
    """Están grabados en chips NFC y en QR. Para mover una página, deja en la vieja una redirección."""
    faltan = [u for u in DATOS["enlaces_fijos"]
              if u.startswith(BASE) and not (RAIZ / "static" / u.rsplit("/", 1)[1]).is_file()]
    assert not faltan


@pytest.fixture
def robot(monkeypatch):
    api = types.ModuleType("playwright.sync_api")
    api.TimeoutError, api.sync_playwright = TimeoutError, lambda: None
    monkeypatch.setitem(sys.modules, "playwright", types.ModuleType("playwright"))
    monkeypatch.setitem(sys.modules, "playwright.sync_api", api)
    spec = importlib.util.spec_from_file_location("robot_cobro", RAIZ / "tools" / "despertar_apps.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


OFICIAL = {"url": "u", "llave": "@BUENA1", "titular": "Ana Ruiz", "whatsapp": ["573001112233"]}
HTML = 'Bre-B <p data-llave="@BUENA1" data-titular="Ana Ruiz" data-whatsapp="573001112233"></p> wa.me/573001112233'


class Pagina:
    def __init__(self, html, visible="@BUENA1"):
        self.html, self.visible = html, visible

    def goto(self, *_a, **_k):
        return types.SimpleNamespace(status=200)

    def content(self):
        return self.html

    def evaluate(self, _js):
        return self.visible


def test_robot_acepta_la_pagina_oficial(robot):
    assert robot.cobro_ok(Pagina(HTML), "u", OFICIAL)[0]
    assert robot.cobro_ok(Pagina(HTML, visible="@BUE NA1"), "u", OFICIAL)[0]  # misma llave, mostrada con espacios


@pytest.mark.parametrize("pagina", [
    Pagina(HTML, visible="@OTRA99"),
    Pagina(HTML.replace("@BUENA1", "@OTRA99")),
    Pagina(HTML.replace("Ana Ruiz", "Otra Persona")),
    Pagina(HTML + " wa.me/573999999999"),
    Pagina(HTML + ' data-nequi="3999999999"'),
], ids=["llave visible", "llave copiada", "titular", "whatsapp", "nequi"])
def test_robot_avisa_si_cambian_los_datos_de_cobro(robot, pagina):
    ok, motivo = robot.cobro_ok(pagina, "u", OFICIAL)
    assert not ok and robot.ALERTA_COBRO in motivo


def test_robot_conoce_los_datos_oficiales_de_cada_pagina_de_pago(robot):
    assert set(robot.PAGINAS_DE_PAGO) == set(robot.OFICIALES)
