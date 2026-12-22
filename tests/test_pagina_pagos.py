"""Páginas públicas de pago con Bre-B, una por sede.

- `static/pagar.html`: Tuluá.
- `static/pagar-buga.html`: Buga.

Las sirve Streamlit sin login desde `static/` (requiere
`server.enableStaticServing = true`). Estas pruebas cuidan que la llave,
el titular y el WhatsApp de comprobantes de cada sede no cambien por
accidente ni se crucen entre sedes, que las páginas no carguen código de
terceros y que todo lo que enlazan exista en `static/`.
"""
from __future__ import annotations

import re
import tomllib
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
STATIC = RAIZ / "static"

SEDES = {
    "Tuluá": {
        "archivo": "pagar.html",
        "llave": "@3122100872",
        "entidad": "Nequi",
        "titular": "Carlos Cervera",
        "whatsapp": "573127674996",
    },
    "Buga": {
        "archivo": "pagar-buga.html",
        "llave": "3178201872",
        "entidad": "Nequi",
        "titular": "Tatiana Amelines",
        "whatsapp": "573173003526",
    },
}


def _html(sede: str) -> str:
    return (STATIC / SEDES[sede]["archivo"]).read_text(encoding="utf-8")


def test_static_serving_activo() -> None:
    config = tomllib.loads((RAIZ / ".streamlit" / "config.toml").read_text(encoding="utf-8"))
    assert config["server"]["enableStaticServing"] is True


@pytest.mark.parametrize("sede", SEDES)
def test_sede_llave_entidad_y_titular(sede: str) -> None:
    datos = SEDES[sede]
    html = _html(sede)
    assert f"<title>Paga con Bre-B · Ola Tata {sede}</title>" in html
    assert f"Bolsos &amp; Accesorios · {sede}</div>" in html
    assert f'id="k">{datos["llave"]}<' in html
    assert f'id="ent">{datos["entidad"]}<' in html
    # titular: encabezado, paso 3 y aviso de seguridad
    assert html.count(datos["titular"]) == 3


@pytest.mark.parametrize("sede", SEDES)
def test_sin_datos_de_la_otra_sede(sede: str) -> None:
    html = _html(sede)
    for otra, datos in SEDES.items():
        if otra == sede:
            continue
        assert datos["llave"] not in html
        assert datos["titular"] not in html


@pytest.mark.parametrize("sede", SEDES)
def test_comprobante_por_whatsapp(sede: str) -> None:
    html = _html(sede)
    assert f'id="wa" href="https://wa.me/{SEDES[sede]["whatsapp"]}?text=' in html


@pytest.mark.parametrize("sede", SEDES)
def test_sin_scripts_ni_estilos_externos(sede: str) -> None:
    html = _html(sede)
    assert not re.search(r"<script[^>]+src=", html)
    assert not re.search(r"<link[^>]+stylesheet", html)
    assert "@import" not in html


@pytest.mark.parametrize("sede", SEDES)
def test_recursos_locales_existen(sede: str) -> None:
    html = _html(sede)
    rutas = set(re.findall(r'(?:src|href)="([^"#:]+)"', html))
    rutas |= set(re.findall(r"url\(([^)]+)\)", html))
    assert rutas, "la página debería enlazar el logo y las fuentes"
    for ruta in rutas:
        assert (STATIC / ruta).is_file(), f"falta static/{ruta}"


@pytest.mark.parametrize("sede", SEDES)
def test_bancos_con_android_e_ios(sede: str) -> None:
    html = _html(sede)
    bancos = re.findall(
        r'<a class="bk" href="#" data-pkg="([^"]+)" data-ios="(https://apps\.apple\.com/[^"]+)">', html
    )
    assert len(bancos) == 6
    assert 'data-none="1"' in html


@pytest.mark.parametrize("sede", SEDES)
def test_csp_al_dia_y_protecciones(sede: str) -> None:
    import sys

    sys.path.insert(0, str(RAIZ / "tools"))
    from actualizar_csp import csp_para

    html = _html(sede)
    m = re.search(r'http-equiv="Content-Security-Policy" content="([^"]+)"', html)
    assert m, "falta la CSP"
    assert m.group(1) == csp_para(html), "corre: python tools/actualizar_csp.py static/<pagina>.html"
    sin_comentarios = re.sub(r"<!--.*?-->", "", html, flags=re.DOTALL)
    assert len(re.findall(r"<script\b", sin_comentarios)) == len(re.findall(r"'sha256-", html)) == 2
    assert "window.top!==window.self" in html
    assert "html:not(.ok-top) body{display:none}" in html
    assert '<meta name="referrer" content="no-referrer">' in html
    for regla in ("default-src 'none'", "require-trusted-types-for 'script'", "form-action 'none'"):
        assert regla in m.group(1)
    for tag in re.findall(r'<a [^>]*target="_blank"[^>]*>', html):
        assert "noopener" in tag, tag


@pytest.mark.parametrize("sede", list(SEDES))
def test_tarjeta_de_sava(sede: str) -> None:
    """Abajo, la tarjeta de SAVA (tools/tarjeta_sava.py): logo, nombre, lema, WhatsApp e Instagram."""
    import sys

    sys.path.insert(0, str(RAIZ / "tools"))
    import tarjeta_sava

    html = _html(sede)
    datos = {n: d for n, d in tarjeta_sava.PAGINAS.items() if (RAIZ / "static" / n).read_text("utf-8") == html}
    assert len(datos) == 1
    assert tarjeta_sava.con_tarjeta(html, *next(iter(datos.values()))) == html, "corre: python tools/tarjeta_sava.py"
    assert html.count('class="sava"') == html.count('class="sava-ig"') == 1
    assert '<a class="sava" href="https://wa.me/573222074527" target="_blank" rel="noopener noreferrer"' in html
    assert "322 207 4527" in html and "@savasoftware" in html
    assert "SAVA lleva la tecnología a tu negocio para hacerlo crecer" in html
    assert (RAIZ / "static" / "sava-colibri.png").exists()
    assert html.index('class="sava"') > html.index("<footer>")
