"""Tarjeta «Hecho por SAVA Software» del programa: logo oficial, lema y botones «Da clic aquí».

Es el mismo diseño de las páginas de pago (`tools/tarjeta_sava.py`) y de los demás programas de SAVA: si cambia
aquí, se cambia en los demás. Solo arma HTML y CSS, sin Streamlit, para poder probarlo; lo pinta `core.ui.pie_pagina`.
Fondo, borde, letra y botones llevan la paleta de Ola Tata (`assets/theme.css`); de SAVA queda el logo, en negro.
"""
from __future__ import annotations

import base64
from html import escape
from pathlib import Path

EMPRESA = "SAVA Software"
LEMA = "SAVA Lleva La Tecnología A Tu Negocio Para Hacerlo Crecer"
WHATSAPP = "https://wa.me/573222074527"
INSTAGRAM = "https://www.instagram.com/savasoftware"

_LOGO = Path(__file__).resolve().parent.parent / "assets" / "brand" / "sava-logo-tarjeta.png"

# Íconos como imagen: Streamlit no deja pasar <svg> suelto dentro de st.markdown.
_TRAZO = "fill='none' stroke='{}' stroke-width='2.2' stroke-linecap='round' stroke-linejoin='round'"
_SVG_WA = (
    f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' {_TRAZO.format('#FFFFFF')}>"
    "<path d='M3 21l1.7-5A8.5 8.5 0 1 1 8 19.3L3 21z'/><path d='M9 10c0 3 2 5 5 5l1.3-1.3-2-1-1 .8c-1-.4-1.8-1.2-2.2-2.2"
    "l.8-1-1-2L9 10z'/></svg>"
)
_SVG_IG = (
    f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' {_TRAZO.format('#C2185B')}>"
    "<rect x='3' y='3' width='18' height='18' rx='5'/><circle cx='12' cy='12' r='4'/>"
    "<circle cx='17.5' cy='6.5' r='1' fill='#C2185B'/></svg>"
)


def _imagen(datos: bytes, tipo: str) -> str:
    return f"data:image/{tipo};base64,{base64.b64encode(datos).decode('ascii')}"


def _logo_html() -> str:
    """Logo completo (colibrí y palabra SAVA). Sin el archivo, la tarjeta sale sin logo y no se cae."""
    if not _LOGO.is_file():
        return ""
    return f'<img class="ot-sava__logo" src="{_imagen(_LOGO.read_bytes(), "png")}" alt="Logo de SAVA">'


def _boton(clase: str, enlace: str, svg: str, red: str, descripcion: str) -> str:
    return (
        f'<a class="ot-sava__btn {clase}" href="{escape(enlace)}" target="_blank" rel="noopener noreferrer" '
        f'aria-label="{descripcion}"><img src="{_imagen(svg.encode(), "svg+xml")}" alt="" width="20" height="20">'
        f"<span><small>{red}</small>Da clic aquí</span></a>"
    )


def tarjeta_html() -> str:
    return (
        f'<div class="ot-sava"><div class="ot-sava__id">{_logo_html()}<span class="ot-sava__texto">'
        f'<span class="ot-sava__por">Hecho por</span><span class="ot-sava__nombre">{EMPRESA}</span></span></div>'
        f'<div class="ot-sava__lema">{LEMA}</div><div class="ot-sava__botones">'
        + _boton("ot-sava__btn--wa", WHATSAPP, _SVG_WA, "WhatsApp", "Escribir a SAVA Software por WhatsApp")
        + _boton("ot-sava__btn--ig", INSTAGRAM, _SVG_IG, "Instagram", "Ver el Instagram de SAVA Software")
        + "</div></div>"
    )
