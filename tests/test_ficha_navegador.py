"""La sesión se retoma al recargar aunque la nube no le pase la cookie a la app."""
from pathlib import Path

from streamlit.testing.v1 import AppTest

RAIZ = Path(__file__).resolve().parent.parent


def test_la_ficha_leida_en_el_navegador_se_entrega_una_vez_y_solo_a_su_cookie():
    def pantalla():
        import streamlit as st

        from core import ficha_navegador
        for caso, nombre in (("propia", "galleta"), ("otra", "ajena")):
            st.session_state["_ficha_leida"] = ("galleta", "ficha-firmada")
            st.session_state[caso] = [ficha_navegador.leer(nombre), ficha_navegador.leer(nombre)]

    app = AppTest.from_function(pantalla).run()
    assert not app.exception
    assert app.session_state["propia"] == ["ficha-firmada", None]
    assert app.session_state["otra"] == [None, None]


def test_pedir_la_ficha_no_recarga_si_el_navegador_no_tiene():
    def pantalla():
        import streamlit as st

        from core import ficha_navegador
        ficha_navegador.pedir("sava_sesion__")
        st.write("pantalla de la clave")

    app = AppTest.from_function(pantalla).run()
    assert not app.exception
    assert app.markdown[-1].value == "pantalla de la clave"
    assert "_ficha_leida" not in app.session_state


def test_la_cookie_solo_se_lee_en_ficha_navegador():
    """`st.context.cookies` llega vacía en Streamlit Community Cloud: leerla directo vuelve a pedir la clave."""
    directo = [str(p.relative_to(RAIZ)) for carpeta in ("core", "views") for p in (RAIZ / carpeta).rglob("*.py")
               if "context.cookies" in p.read_text(encoding="utf-8") and p.name != "ficha_navegador.py"]
    assert directo == []
    assert "context.cookies" not in (RAIZ / "app.py").read_text(encoding="utf-8")
