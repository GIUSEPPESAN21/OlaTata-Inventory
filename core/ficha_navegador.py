"""Lee en el navegador la ficha de la sesión (la cookie que guarda `core/sesion.py`) y la devuelve al servidor.

Hace falta porque Streamlit Community Cloud filtra las cookies propias antes de que lleguen a la app:
`st.context.cookies` la ve en local, pero en la nube llega vacía y cada recarga pedía la clave de nuevo.

Solo se pide la cookie del programa, por su nombre. Lo que llega no se da por bueno: quien llama la valida con la firma
del servidor, igual que la que viene por `st.context.cookies`.
"""
from __future__ import annotations

import streamlit as st

_VISTA = "_ficha_vista"  # (cookie, ficha) ya entregada: no se vuelve a intentar con la misma
_LEIDA = "_ficha_leida"  # (cookie, ficha) recién leída, pendiente de validar

_JS = """
export default function ({ data, setStateValue }) {
  const inicio = data.nombre + '=';
  const cookie = document.cookie.split('; ').find((c) => c.startsWith(inicio));
  const ficha = cookie ? cookie.slice(inicio.length) : '';
  if (ficha && ficha !== data.vista) setStateValue('ficha', ficha);
}
"""


def leer(nombre: str) -> str | None:
    """La ficha de esta cookie: la que trae la conexión (local) o la que acaba de leer el navegador (nube)."""
    try:
        token = st.context.cookies.get(nombre)
    except Exception:  # noqa: BLE001 - sin navegador (pruebas) no hay cookie
        token = None
    cookie, ficha = st.session_state.pop(_LEIDA, ("", ""))
    if isinstance(token, str) and token:
        return token
    return ficha if ficha and cookie == nombre else None


def pedir(nombre: str) -> None:
    """Va en la pantalla de la clave. Si el navegador tiene una ficha sin revisar, recarga para retomar la sesión."""
    cookie, vista = st.session_state.get(_VISTA, ("", ""))
    vista = vista if cookie == nombre else ""
    lector = st.components.v2.component("sava_lee_ficha", js=_JS)
    with st.container(key="sava_lee_ficha"):
        st.html("<style>.st-key-sava_lee_ficha{display:none!important}</style>")
        ficha = lector(key="lee-" + nombre.replace("_", "-"), data={"nombre": nombre, "vista": vista}, on_ficha_change=lambda: None).ficha
    if isinstance(ficha, str) and ficha and ficha != vista:
        st.session_state[_VISTA] = st.session_state[_LEIDA] = (nombre, ficha)
        st.rerun()
