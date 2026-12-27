"""Escáner de códigos de barras con la cámara del celular (solo interfaz).

Componente propio (`views/escaner_web/`, el mismo de SAVA Stock) que lee el
código EN el celular con @zxing/library (Apache-2.0) o con el lector que ya
trae el navegador. La imagen nunca sale del teléfono: solo llega el texto del
código. Si la cámara no abre, siguen sirviendo el lector USB y escribir el código.
"""
from __future__ import annotations

from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from core import escaneo_camara

_CARPETA = Path(__file__).resolve().parent / "escaner_web"
_componente = components.declare_component("escaner_olatata", path=str(_CARPETA))

# Paleta de Ola Tata (ver CLAUDE.md, regla 8).
_PALETA = escaneo_camara.paleta_css({
    "primario": "#C2185B",
    "oscuro": "#2B1B22",
    "suave": "#FC7DA9",
    "fondo": "#FFFFFF",
    "tinta": "#2B1B22",
    "linea": "#FC7DA9",
})


def escaner(clave: str, texto_boton: str = "📷 Escanear con la cámara") -> str:
    """Muestra el escáner y devuelve un código NUEVO una sola vez ("" si no hay lectura nueva)."""
    valor = _componente(paleta=_PALETA, texto_boton=texto_boton, key=f"cam_{clave}", default=None)
    leido = escaneo_camara.leer_valor(valor)
    if leido is None:
        return ""
    codigo, lectura = leido
    marca = f"_escaner_visto_{clave}"
    if not escaneo_camara.es_nueva(lectura, st.session_state.get(marca)):
        return ""
    st.session_state[marca] = lectura
    return codigo


def camara(clave: str, texto_boton: str = "📷 Escanear con la cámara",
           etiqueta: str = "Usar la cámara del celular") -> str:
    """Interruptor + escáner. Va FUERA de los formularios y ANTES del campo que se quiere llenar."""
    if not st.toggle(etiqueta, key=f"usar_cam_{clave}", help="Lee el código con la cámara de atrás del celular. "
                     "En el computador siguen sirviendo el lector USB y escribir el código."):
        return ""
    return escaner(clave, texto_boton)
