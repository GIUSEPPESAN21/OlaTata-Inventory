"""Avisos «Cambio guardado» (solo interfaz).

`Storage` llama a `avisar_guardado()` tras cada transacción confirmada (ver
`Storage.al_guardar`); el aviso queda en la sesión y se muestra al terminar
la corrida, o al empezar la siguiente si la pantalla se recargó justo al
guardar (un `st.toast` seguido de `st.rerun` se perdería).
"""
from __future__ import annotations

import streamlit as st

_CLAVE = "_ot_avisos"
TEXTO_GUARDADO = "Cambio guardado"


def avisar(texto: str, icono: str = ":material/check_circle:") -> None:
    pendientes = st.session_state.setdefault(_CLAVE, [])
    if (texto, icono) not in pendientes:  # varias escrituras de una misma acción = un solo aviso
        pendientes.append((texto, icono))


def avisar_guardado() -> None:
    """Se registra en `Storage.al_guardar`. Fuera de una sesión de Streamlit no hace nada."""
    try:
        avisar(TEXTO_GUARDADO)
    except Exception:  # noqa: BLE001 - sin sesión (pruebas, hilos): no hay a quién avisar
        pass


def mostrar_avisos() -> None:
    for texto, icono in st.session_state.pop(_CLAVE, None) or []:
        st.toast(texto, icon=icono)
