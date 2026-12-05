"""Despierta las apps de Streamlit Community Cloud y verifica las páginas de pago.

Streamlit duerme las apps sin tráfico durante 12 horas. Este script las abre en
un navegador real (cuenta como visita), toca "Yes, get this app back up!" si
están dormidas y comprueba que cada página de pago cargue. Termina con error
si algo falla, para que GitHub avise por correo.

Uso:  python tools/despertar_apps.py
"""
import sys
import time

from playwright.sync_api import TimeoutError as PWTimeout
from playwright.sync_api import sync_playwright

APPS = [
    "https://olatata.streamlit.app/",
    "https://savasoftware.streamlit.app/",
]

PAGINAS_DE_PAGO = [
    "https://olatata.streamlit.app/~/+/app/static/pagar.html",
    "https://olatata.streamlit.app/~/+/app/static/pagar-buga.html",
    "https://savasoftware.streamlit.app/~/+/app/static/pagar.html",
    "https://savasoftware.streamlit.app/~/+/app/static/pagar-applecellpro.html",
    "https://savasoftware.streamlit.app/~/+/app/static/pagar-bugaaccesorios.html",
    "https://savasoftware.streamlit.app/~/+/app/static/pagar-nuwandaplay.html",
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


def pagina_ok(page, url):
    try:
        r = page.goto(url, wait_until="domcontentloaded", timeout=60_000)
    except PWTimeout:
        return False, "no respondió"
    if not r or r.status != 200:
        return False, f"HTTP {r.status if r else '?'}"
    html = page.content()
    if "Bre-B" not in html:
        return False, "no es la página de pago (¿app dormida?)"
    return True, "ok"


def main():
    fallas = []
    with sync_playwright() as p:
        nav = p.chromium.launch()
        page = nav.new_page()
        for url in APPS:
            print("App:", url)
            ok = despertar(page, url)
            print("  activa" if ok else "  NO arrancó")
            if not ok:
                fallas.append(url)
        for url in PAGINAS_DE_PAGO:
            ok, motivo = pagina_ok(page, url)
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
