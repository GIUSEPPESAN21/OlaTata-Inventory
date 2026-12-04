"""Página pública de pago con Bre-B (`static/pagar.html`).

La sirve Streamlit sin login desde `static/` (requiere
`server.enableStaticServing = true`). Estas pruebas cuidan que la llave
y el titular no cambien por accidente, que la página no cargue código
de terceros y que todo lo que enlaza exista en `static/`.
"""
from __future__ import annotations

import re
import tomllib
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
STATIC = RAIZ / "static"
PAGINA = STATIC / "pagar.html"

LLAVE = "@3122100872"
ENTIDAD = "Nequi"
TITULAR = "Carlos Cervera"
WHATSAPP_COMPROBANTES = "573127674996"


def _html() -> str:
    return PAGINA.read_text(encoding="utf-8")


def test_static_serving_activo() -> None:
    config = tomllib.loads((RAIZ / ".streamlit" / "config.toml").read_text(encoding="utf-8"))
    assert config["server"]["enableStaticServing"] is True


def test_llave_entidad_y_titular() -> None:
    html = _html()
    assert f'id="k">{LLAVE}<' in html
    assert f'id="ent">{ENTIDAD}<' in html
    assert TITULAR in html


def test_sin_scripts_ni_estilos_externos() -> None:
    html = _html()
    assert not re.search(r"<script[^>]+src=", html)
    assert not re.search(r"<link[^>]+stylesheet", html)
    assert "@import" not in html


def test_recursos_locales_existen() -> None:
    html = _html()
    rutas = set(re.findall(r'(?:src|href)="([^"#:]+)"', html))
    rutas |= set(re.findall(r"url\(([^)]+)\)", html))
    assert rutas, "la página debería enlazar el logo y las fuentes"
    for ruta in rutas:
        assert (STATIC / ruta).is_file(), f"falta static/{ruta}"


def test_bancos_con_android_e_ios() -> None:
    html = _html()
    bancos = re.findall(r'<a class="bk" href="#" data-pkg="([^"]+)" data-ios="(https://apps\.apple\.com/[^"]+)">', html)
    assert len(bancos) == 6
    assert 'data-none="1"' in html


def test_comprobante_por_whatsapp() -> None:
    html = _html()
    assert f'id="wa" href="https://wa.me/{WHATSAPP_COMPROBANTES}?text=' in html
