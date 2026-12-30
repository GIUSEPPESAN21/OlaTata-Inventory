"""Despierta las apps de Streamlit Community Cloud y verifica las páginas de pago.

Streamlit duerme las apps sin tráfico durante 12 horas. Este script las abre en
un navegador real (cuenta como visita), toca "Yes, get this app back up!" si
están dormidas y comprueba que cada página de pago cargue.

Si una app o una página falla, se reintenta una vez al final antes de marcarla como falla.

Dentro de GitHub Actions una falla NO pone la corrida en rojo (Joseph pidió el
27 dic 2026 no recibir correos de "Run failed"): queda como aviso amarillo en la
corrida y en su resumen, en la pestaña Actions del repo. Los otros robots de
respaldo siguen despertando las apps. Fuera de GitHub termina con error (código 1).

Uso:  python tools/despertar_apps.py
"""
import json
import os
import re
import sys
import time
from pathlib import Path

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
    # Programa de fidelización de clientes (puntos y premios)
    "https://sava-fidelizacion.streamlit.app/",
    # SAVA Master (panel de SAVA para administrar negocios y enlaces)
    "https://sava-master.streamlit.app/",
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
    "https://savasoftware.streamlit.app/~/+/app/static/pagar-aromaimperial.html",
    "https://savasoftware.streamlit.app/~/+/app/static/pagar-lafabricadetufragancia.html",
    "https://savasoftware.streamlit.app/~/+/app/static/humogrill.html",
]

PAGINAS_DEMO = [
    ("https://savasoftware.streamlit.app/~/+/app/static/demo-redwings.html", "Red Wings"),
    ("https://savasoftware.streamlit.app/~/+/app/static/demo-mebelt.html", "Mebelt"),
]

# Herramientas que un cliente usa a diario (no son públicas, pero si fallan el local se detiene)
PAGINAS_INTERNAS = [
    ("https://savasoftware.streamlit.app/~/+/app/static/humogrill-comandas.html", "Comandas"),
]

# Llave, titular y WhatsApp oficiales de cada página de pago
OFICIALES = {p["url"]: p for p in json.loads(
    (Path(__file__).with_name("datos_oficiales.json")).read_text(encoding="utf-8"))["paginas"]}
ALERTA_COBRO = "DATOS DE COBRO CAMBIADOS"

TEXTO_BOTON = "get this app back up"
ESPERA_MAX = 240  # segundos para que una app termine de arrancar
PAUSA_REINTENTO_MS = 30_000  # antes de reintentar páginas que fallaron (un tropiezo pasajero de Streamlit)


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


def cobro_ok(page, url, oficial):
    """Compara la página publicada, ya abierta en el navegador, con los datos oficiales de cobro."""
    ok, motivo = pagina_ok(page, url)
    if not ok:
        return ok, motivo
    html = page.content()
    visible = page.evaluate("() => (document.querySelector('#key, #k') || {}).textContent || ''")
    visible = re.sub(r"\s", "", visible)  # algunas páginas la muestran con espacios
    if visible != oficial["llave"]:
        return False, f"{ALERTA_COBRO}: la llave visible no es la oficial"
    if any(x != oficial["llave"] for x in re.findall(r'data-llave="([^"]*)"', html)):
        return False, f"{ALERTA_COBRO}: la llave que se copia no es la oficial"
    if oficial["titular"] not in html or any(x != oficial["titular"] for x in re.findall(r'data-titular="([^"]*)"', html)):
        return False, f"{ALERTA_COBRO}: el titular no es el oficial"
    for dato in ("nequi", "nequi-titular"):  # segunda cuenta, solo en algunas páginas
        if set(re.findall(rf'data-{dato}="([^"]*)"', html)) != {oficial.get(dato.replace("-", "_"))} - {None}:
            return False, f"{ALERTA_COBRO}: la cuenta Nequi no es la oficial"
    numeros = set(re.findall(r"wa\.me/(\d+)", html)) | set(re.findall(r'data-whatsapp2?="(\d+)"', html))
    if not numeros <= set(oficial["whatsapp"]):
        return False, f"{ALERTA_COBRO}: hay un WhatsApp que no es oficial"
    return True, "llave, titular y WhatsApp oficiales"


def revisar_paginas(page, paginas, revisar_fn=None, pausa_ms=PAUSA_REINTENTO_MS):
    """Revisa cada (url, texto); las que fallan se reintentan una vez tras una pausa.

    Devuelve la lista de (url, motivo) que fallaron también en el reintento.
    """
    revisar_fn = revisar_fn or pagina_ok
    pendientes = []
    for url, texto in paginas:
        ok, motivo = revisar_fn(page, url, texto)
        print(("OK   " if ok else "FALLA"), url, "-", motivo)
        if not ok:
            pendientes.append((url, texto))
    if pendientes and page is not None:
        page.wait_for_timeout(pausa_ms)
    fallas = []
    for url, texto in pendientes:
        ok, motivo = revisar_fn(page, url, texto)
        print("Reintento", ("OK   " if ok else "FALLA"), url, "-", motivo)
        if not ok:
            fallas.append((url, motivo))
    return fallas


def reportar(fallas, entorno=None):
    """Avisa las fallas y devuelve el código de salida.

    En GitHub Actions devuelve 0 (sin correo de "Run failed") y deja cada falla como
    aviso (::warning::) y en el resumen de la corrida. Fuera de GitHub devuelve 1.
    """
    entorno = os.environ if entorno is None else entorno
    en_github = entorno.get("GITHUB_ACTIONS") == "true"
    resumen = entorno.get("GITHUB_STEP_SUMMARY")
    if not fallas:
        print("\nTodo activo.")
        if resumen:
            with open(resumen, "a", encoding="utf-8") as f:
                f.write("### Robot de apps: todo activo\n")
        return 0
    print("\nFallaron:", *(f"{u} ({m})" for u, m in fallas), sep="\n  ")
    if not en_github:
        return 1
    for url, motivo in fallas:
        print(f"::warning title=Robot de apps: falla::{url} - {motivo}")
    if resumen:
        with open(resumen, "a", encoding="utf-8") as f:
            f.write("### Robot de apps: fallaron estas direcciones\n\n")
            f.write("Los demás robots siguen despertando las apps. Revisa si la página se movió o se borró.\n\n")
            for url, motivo in fallas:
                f.write(f"- {url} ({motivo})\n")
    return 0


def main():
    fallas = []
    with sync_playwright() as p:
        nav = p.chromium.launch()
        page = nav.new_page()
        fallas += [(u, "la app no arrancó") for u in despertar_todas(page, APPS)]
        fallas += revisar_paginas(page, [(u, OFICIALES[u]) for u in PAGINAS_DE_PAGO], cobro_ok)
        fallas += revisar_paginas(page, PAGINAS_DEMO + PAGINAS_INTERNAS)
        nav.close()
    sys.exit(reportar(fallas))


if __name__ == "__main__":
    main()
