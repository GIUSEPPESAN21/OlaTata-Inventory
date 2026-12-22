"""Tarjeta de SAVA de las páginas estáticas: un solo diseño, con el color de cada negocio.

Copia de sava-web/tools/tarjeta_sava.py: si cambia allá, se cambia aquí.

Uso:  python tools/tarjeta_sava.py            escribe la tarjeta en todas las páginas de PAGINAS
      python tools/tarjeta_sava.py --revisar  solo avisa si alguna quedó distinta

El fondo grafito, el colibrí y el azul son de SAVA; la franja, el rótulo y el resplandor toman el color del negocio.
Para cambiar el diseño se edita aquí y se vuelve a correr: nunca a mano en cada página.
Página nueva: poner en ella `/*tarjeta-sava*//*fin-tarjeta-sava*/` dentro del <style>, `<!--tarjeta-sava--><!--fin-tarjeta-sava-->`
donde va la tarjeta, y agregar su color a PAGINAS.
"""
import re
import sys
from pathlib import Path

STATIC = Path(__file__).resolve().parents[1] / "static"
LEMA = "SAVA lleva la tecnología a tu negocio para hacerlo crecer"
WHATSAPP = "https://wa.me/573222074527"
INSTAGRAM = "https://www.instagram.com/savasoftware"

# página: (color del negocio, texto que se agrega al enlace de WhatsApp[, rótulo sobre el nombre])
PAGINAS = {
    "pagar.html": ("#FC7DA9", ""),
    "pagar-buga.html": ("#FC7DA9", ""),
}

_CSS = """
.sava-box{--sc:%(color)s;position:relative;isolation:isolate;overflow:hidden;display:block;box-sizing:border-box;width:100%%;max-width:400px;margin:18px auto 0;padding:24px 16px 16px;border-radius:22px;border:1px solid rgba(%(rgb)s,.42);background:radial-gradient(260px 170px at 100%% 0,rgba(29,78,216,.62),transparent 72%%),radial-gradient(240px 150px at 0 100%%,rgba(%(rgb)s,.17),transparent 72%%),linear-gradient(160deg,#0D1117,#1E232B);box-shadow:0 16px 36px rgba(13,17,23,.34);color:#fff;font-family:Inter,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;font-style:normal;font-weight:500;letter-spacing:normal;text-transform:none;text-align:left;line-height:1.35}
.sava-box:before{content:"";position:absolute;left:0;right:0;top:0;height:5px;background:linear-gradient(90deg,var(--sc) 0 45%%,#1D4ED8 100%%)}
.sava-box:after{content:"";position:absolute;z-index:-1;right:-34px;top:-6px;width:190px;height:156px;background:url(sava-colibri.png) center/contain no-repeat;opacity:.1}
.sava-box .sava-id{display:flex;align-items:center;gap:14px}
.sava-box .sava-id img{display:block;box-sizing:border-box;width:64px;height:64px;margin:0;padding:10px;border-radius:18px;flex:none;object-fit:contain;background:#1D4ED8;box-shadow:0 0 0 2px #0D1117,0 0 0 4px var(--sc)}
.sava-box .sava-txt{display:flex;flex-direction:column;gap:2px;min-width:0}
.sava-box .sava-por{font-size:11px;font-weight:800;letter-spacing:.16em;text-transform:uppercase;color:var(--sc)}
.sava-box .sava-nom{font-size:24px;font-weight:900;letter-spacing:-.01em;line-height:1.1;color:#fff}
.sava-box .sava-lema{display:block;margin:16px 0 0;font-size:15px;font-weight:600;line-height:1.4;color:#E2E8F0}
.sava-box .sava-btns{display:grid;grid-template-columns:repeat(auto-fit,minmax(136px,1fr));gap:9px;margin-top:16px}
.sava-box .sava,.sava-box .sava-ig{display:flex;align-items:center;justify-content:center;gap:7px;box-sizing:border-box;min-width:0;min-height:54px;margin:0;padding:8px 5px;border:0;border-radius:14px;font-size:13.5px;font-weight:800;line-height:1.2;letter-spacing:normal;text-align:left;text-decoration:none;white-space:nowrap;opacity:1;transition:transform .15s}
.sava-box .sava{background:#25D366;color:#06301A}
.sava-box .sava-ig{background:linear-gradient(120deg,#6D28D9,#BE185D 60%%,#C2410C);color:#fff}
.sava-box .sava-btns svg{width:20px;height:20px;flex:none}
.sava-box .sava-btns span span{display:block;font-size:11px;font-weight:700}
.sava-box .sava:hover,.sava-box .sava-ig:hover{transform:translateY(-2px)}
.sava-box .sava:focus-visible,.sava-box .sava-ig:focus-visible{outline:3px solid #fff;outline-offset:2px}
@media (prefers-reduced-motion:reduce){.sava-box .sava,.sava-box .sava-ig{transition:none}}
"""

_HTML = (
    '<div class="sava-box"><div class="sava-id"><img src="sava-colibri.png" alt="" width="64" height="64" loading="lazy">'
    '<span class="sava-txt"><span class="sava-por">%(rotulo)s</span><span class="sava-nom">SAVA Software</span></span></div>'
    f'<span class="sava-lema">{LEMA}</span><div class="sava-btns">'
    f'<a class="sava" href="{WHATSAPP}%(texto)s" target="_blank" rel="noopener noreferrer" '
    'aria-label="Escribir a SAVA Software por WhatsApp al 322 207 4527">'
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" '
    'stroke-linejoin="round" aria-hidden="true"><path d="M3 21l1.7-5A8.5 8.5 0 1 1 8 19.3L3 21z"/><path d="M9 10c0 3 2 5 5 '
    '5l1.3-1.3-2-1-1 .8c-1-.4-1.8-1.2-2.2-2.2l.8-1-1-2L9 10z"/></svg>'
    '<span><span>WhatsApp</span>322 207 4527</span></a>'
    f'<a class="sava-ig" href="{INSTAGRAM}" target="_blank" rel="noopener noreferrer" '
    'aria-label="Instagram de SAVA Software, @savasoftware">'
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" '
    'stroke-linejoin="round" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" '
    'r="4"/><circle cx="17.5" cy="6.5" r="1" fill="currentColor"/></svg>'
    '<span><span>Instagram</span>@savasoftware</span></a></div></div>'
)

MARCA_CSS = re.compile(r"/\*tarjeta-sava\*/.*?/\*fin-tarjeta-sava\*/", re.DOTALL)
MARCA_HTML = re.compile(r"<!--tarjeta-sava-->.*?<!--fin-tarjeta-sava-->", re.DOTALL)


def css(color: str) -> str:
    rgb = ",".join(str(int(color[i:i + 2], 16)) for i in (1, 3, 5))
    return "/*tarjeta-sava*/" + _CSS % {"color": color, "rgb": rgb} + "/*fin-tarjeta-sava*/"


def html(texto_wa: str = "", rotulo: str = "Hecho por") -> str:
    return "<!--tarjeta-sava-->" + _HTML % {"texto": texto_wa, "rotulo": rotulo} + "<!--fin-tarjeta-sava-->"


def con_tarjeta(pagina: str, color: str, texto_wa: str = "", rotulo: str = "Hecho por") -> str:
    """La página con la tarjeta al día. Falla si no tiene exactamente un lugar para el estilo y uno para la tarjeta."""
    for marca in (MARCA_CSS, MARCA_HTML):
        if len(marca.findall(pagina)) != 1:
            raise ValueError("falta (o sobra) la marca de la tarjeta de SAVA")
    pagina = MARCA_CSS.sub(lambda _: css(color), pagina)
    return MARCA_HTML.sub(lambda _: html(texto_wa, rotulo), pagina)


def main() -> int:
    distintas = 0
    for nombre, datos in PAGINAS.items():
        ruta = STATIC / nombre
        actual = ruta.read_text(encoding="utf-8")
        nueva = con_tarjeta(actual, *datos)
        if nueva != actual:
            distintas += 1
            print(nombre, "distinta" if "--revisar" in sys.argv else "actualizada")
            if "--revisar" not in sys.argv:
                ruta.write_text(nueva, encoding="utf-8")
    return 1 if distintas and "--revisar" in sys.argv else 0


if __name__ == "__main__":
    sys.exit(main())
