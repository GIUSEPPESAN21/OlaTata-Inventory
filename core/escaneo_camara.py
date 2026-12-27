"""Lo que llega del escáner con la cámara del celular (sin Streamlit, con pruebas: `tests/test_fluidez_nube.py`).

El componente `views/escaner_web/` lee el código en el celular y solo le manda a Python un texto corto:
`{"codigo": "7702004003508", "lectura": "<número de esta lectura>"}`. Aquí se limpia y se revisa,
porque lo que llega del navegador nunca se da por bueno.
"""
from __future__ import annotations

import re

MAX_CODIGO = 40
MAX_LECTURA = 80
_PERMITIDO = re.compile(r"^[0-9A-Za-z\-._/]{1,40}$")
_CLAVE_COLOR = re.compile(r"^[a-z]+(_[a-z]+)*$")
_COLOR = re.compile(r"^#[0-9A-Fa-f]{6}$")


def leer_valor(valor: object) -> tuple[str, str] | None:
    """(código, número de lectura) si el componente mandó una lectura válida; si no, None."""
    if not isinstance(valor, dict):
        return None
    codigo = "".join(str(valor.get("codigo") or "").split())[:MAX_CODIGO]
    lectura = str(valor.get("lectura") or "")[:MAX_LECTURA]
    if not codigo or not lectura or not _PERMITIDO.match(codigo):
        return None
    return codigo, lectura


def es_nueva(lectura: str, ultima_vista: str | None) -> bool:
    """El componente repite su último valor en cada recarga: solo cuenta la primera vez."""
    return bool(lectura) and lectura != ultima_vista


def paleta_css(colores: dict[str, str]) -> str:
    """Variables de color para el componente (`--sb-primario:#1D4ED8;`...). Solo acepta #rrggbb."""
    partes = []
    for clave, color in colores.items():
        if not _CLAVE_COLOR.match(clave) or not _COLOR.match(color):
            raise ValueError(f"Color inválido para el escáner: {clave}={color}")
        partes.append(f"--sb-{clave.replace('_', '-')}:{color};")
    return ":root{" + "".join(partes) + "}"
