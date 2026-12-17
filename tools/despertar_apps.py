"""Despierta las apps de Streamlit Community Cloud y verifica las páginas de pago.

Streamlit duerme las apps sin tráfico durante 12 horas. Este script las abre en
un navegador real (cuenta como visita), toca "Yes, get this app back up!" si
están dormidas y comprueba que cada página de pago cargue. Termina con error
si algo falla, para que GitHub avise por correo.

Si una app no arranca, se reintenta una vez al final antes de marcarla como falla.

Uso:  python tools/despertar_apps.py
"""
import sys
import time

from playwright.sync_api import TimeoutError as PWTimeout
from playwright.sync_api import sync_playwright

APPS = [
    "https://olatata.streamlit.app/",
    "https://savasoftware.streamlit.app/",
    "https://laquinta-estanco.streamlit.app/",
    "https://savasoftwrecompany.streamlit.app/",
    # Demos públicas de los planes SAVA (las ven los prospectos: no pueden estar dormidas)
    "https://sava-basic.streamlit.app/",
    "https://sava-stock.streamlit.app/",
    "https://sava-stock-licencia.streamlit.app/",
]

PAGINAS_DE_PAGO = [
    "https://olatata.streamlit.app/~/+/app/static/pagar.html",
    "https://olatata.streamlit.app/~/+/app/static/pagar-buga.html",
    "https://savasoftware.streamlit.app/~/+/app/static/pagar.html",
    "https://savasoftware.streamlit.app/~/+/app/static/pagar-applecellpro.html",
    "https://savasoftware.streamlit.app/~/+/app/static/pagar-bugaaccesorios.html",
    "https://savasoftware.streamlit.app/~/+/app/static/pagar-nuwandaplay.html",
    "https://savasoftware.streamlit.app/~/+/app/static/pagar-forromotos.html",
    "https://savasoftware.streamlit.app/~/+/app/static/pagar-almacenadictos.html",
    "https://savasoftware.streamlit.app/~/+/app/static/humogrill.html",
]

PAGINAS_DEMO = [
    ("https://savasoftware.streamlit.app/~/+/app/static/demo-redwings.html", "Red Wings"),
    ("https://savasoftware.streamlit.app/~/+/app/static/demo-cafe-cero.html", "Café Cero"),
    ("https://savasoftware.streamlit.app/~/+/app/static/demo-cheese-house.html", "The Cheese House"),
    ("https://savasoftware.streamlit.app/~/+/app/static/demo-zonatech.html", "ZonaTech"),
]

# Herramientas que un cliente usa a diario (no son públicas, pero si fallan el local se detiene)
PAGINAS_INTERNAS = [
    ("https://savasoftware.streamlit.app/~/+/app/static/humogrill-comandas.html", "Comandas"),
]

TEXTO_BOTON = "get this app back up"
ESPERA_MAX = 240  # segundos para que una app termine de arrancar


def boton_despertar(page):
    for frame in page.frames:
        b = frame.get_by_role("button", name=TEXTO_BOTON)
        try:
            if b.count() and b.first.is_visible():
                return b.first
        except Exception:
            pass
    return None


def app_lista(page):
    for frame in page.frames:
        try:
            if frame.locator('[data-testid="stApp"], .stApp').count():
                return True
        except Exception:
            pass
    return False


def despertar(page, url):
    page.goto(url, wait_until="domcontentloaded", timeout=90_000)
    page.wait_for_timeout(8_000)
    b = boton_despertar(page)
    if b:
        print("  dormida -> toco el botón de despertar")
        b.click()
    fin = time.time() + ESPERA_MAX
    while time.time() < fin:
        if app_lista(page) and not boton_despertar(page):
            return True
        page.wait_for_timeout(5_000)
    return False


def despertar_todas(page, urls, despertar_fn=None):
    """Despierta cada app; las que no arrancan se reintentan una vez al final.

    Una app puede tardar más de ESPERA_MAX en arrancar una vez (pasó con LaQuinta
    el 10 dic 2026). Solo se devuelve como falla si tampoco arranca en el reintento.
    """
    despertar_fn = despertar_fn or despertar
    pendientes = []
    for url in urls:
        print("App:", url)
        ok = despertar_fn(page, url)
        print("  activa" if ok else "  NO arrancó (la reintento al final)")
        if not ok:
            pendientes.append(url)
    fallas = []
    for url in pendientes:
        print("Reintento:", url)
        ok = despertar_fn(page, url)
        print("  activa" if ok else "  NO arrancó")
        if not ok:
            fallas.append(url)
    return fallas


def pagina_ok(page, url, texto_esperado="Bre-B"):
    try:
        r = page.goto(url, wait_until="domcontentloaded", timeout=60_000)
    except PWTimeout:
        return False, "no respondió"
    if not r or r.status != 200:
        return False, f"HTTP {r.status if r else '?'}"
    html = page.content()
    if texto_esperado not in html:
        return False, f"no aparece {texto_esperado!r} (¿ruta incorrecta o app dormida?)"
    return True, "ok"


def main():
    fallas = []
    with sync_playwright() as p:
        nav = p.chromium.launch()
        page = nav.new_page()
        fallas += despertar_todas(page, APPS)
        for url in PAGINAS_DE_PAGO:
            ok, motivo = pagina_ok(page, url)
            print(("OK   " if ok else "FALLA"), url, "-", motivo)
            if not ok:
                fallas.append(url)
        for url, nombre in PAGINAS_DEMO + PAGINAS_INTERNAS:
            ok, motivo = pagina_ok(page, url, nombre)
            print(("OK   " if ok else "FALLA"), url, "-", motivo)
            if not ok:
                fallas.append(url)
        nav.close()
    if fallas:
        print("\nFallaron:", *fallas, sep="\n  ")
        sys.exit(1)
    print("\nTodo activo.")


if __name__ == "__main__":
    main()
