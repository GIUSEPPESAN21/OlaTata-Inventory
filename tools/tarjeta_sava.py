"""Tarjeta de SAVA de las páginas estáticas: un solo diseño, con el color de cada negocio.

Copia de sava-web/tools/tarjeta_sava.py: si cambia allá, se cambia aquí.

Uso:  python tools/tarjeta_sava.py            escribe la tarjeta en todas las páginas de PAGINAS
      python tools/tarjeta_sava.py --revisar  solo avisa si alguna quedó distinta

Fondo, borde, letra y botones son los de cada página, para que la tarjeta se vea como una parte más de ella (pedido de
Joseph, 1-ene-2027). De SAVA queda el logo completo: negro sobre fondo claro, blanco sobre fondo oscuro.
Para cambiar el diseño se edita aquí y se vuelve a correr: nunca a mano en cada página.
Página nueva: poner en ella `/*tarjeta-sava*//*fin-tarjeta-sava*/` dentro del <style>, `<!--tarjeta-sava--><!--fin-tarjeta-sava-->`
donde va la tarjeta, y agregar sus colores a PAGINAS.
"""
import re
import sys
from pathlib import Path
from typing import NamedTuple

STATIC = Path(__file__).resolve().parents[1] / "static"
LEMA = "SAVA Lleva La Tecnología A Tu Negocio Para Hacerlo Crecer"
WHATSAPP = "https://wa.me/573222074527"
INSTAGRAM = "https://www.instagram.com/savasoftware"


class Tono(NamedTuple):
    """Colores de la tarjeta: los mismos que ya usa la página (tarjetas, letra y botón principal)."""

    fondo: str
    linea: str
    tinta: str
    gris: str
    acento: str
    boton: str
    letra_boton: str


# página: (colores de la página, texto que se agrega al enlace de WhatsApp[, rótulo sobre el nombre])
_OLA_TATA = Tono("#FFFFFF", "#F5C6D6", "#2B1B22", "#6B4A57", "#C2185B", "#C2185B", "#FFFFFF")
PAGINAS = {
    "pagar.html": (_OLA_TATA, ""),
    "pagar-buga.html": (_OLA_TATA, ""),
}

_CSS = """
.sava-box{display:block;box-sizing:border-box;width:100%%;max-width:400px;margin:18px auto 0;padding:16px;border-radius:18px;border:1px solid %(linea)s;background:%(fondo)s;color:%(tinta)s;font-family:inherit;font-style:normal;font-weight:500;letter-spacing:normal;text-transform:none;text-align:left;line-height:1.35}
.sava-box .sava-id{display:flex;align-items:center;gap:13px}
.sava-box .sava-id img{display:block;box-sizing:border-box;width:104px;height:auto;margin:0;padding:0;border:0;border-radius:0;flex:none;background:none;box-shadow:none;filter:%(logo)s}
.sava-box .sava-txt{display:flex;flex-direction:column;gap:2px;min-width:0;padding-left:13px;border-left:1px solid %(linea)s}
.sava-box .sava-por{font-size:11px;font-weight:700;letter-spacing:.1em;text-transform:uppercase;color:%(acento)s}
.sava-box .sava-nom{font-size:17px;font-weight:800;line-height:1.15;color:%(tinta)s}
.sava-box .sava-lema{display:block;margin:12px 0 0;font-size:14px;font-weight:500;line-height:1.4;color:%(gris)s}
.sava-box .sava-btns{display:grid;grid-template-columns:repeat(auto-fit,minmax(136px,1fr));gap:9px;margin-top:13px}
.sava-box .sava,.sava-box .sava-ig{display:flex;align-items:center;justify-content:center;gap:7px;box-sizing:border-box;min-width:0;min-height:48px;margin:0;padding:6px 5px;border:1.5px solid %(boton)s;border-radius:12px;font-size:13.5px;font-weight:700;line-height:1.2;letter-spacing:normal;text-align:left;text-decoration:none;white-space:nowrap;opacity:1;box-shadow:none}
.sava-box .sava{background:%(boton)s;color:%(letra_boton)s}
.sava-box .sava-ig{background:transparent;color:%(tinta)s}
.sava-box .sava-btns svg{width:20px;height:20px;flex:none}
.sava-box .sava-btns span span{display:block;font-size:11px;font-weight:600}
.sava-box .sava:hover,.sava-box .sava-ig:hover{filter:brightness(.94)}
.sava-box .sava:focus-visible,.sava-box .sava-ig:focus-visible{outline:3px solid %(acento)s;outline-offset:2px}
"""

_HTML = (
    '<div class="sava-box"><div class="sava-id"><img src="sava-logo-tarjeta.png" alt="Logo de SAVA" width="480" height="157" loading="lazy">'
    '<span class="sava-txt"><span class="sava-por">%(rotulo)s</span><span class="sava-nom">SAVA Software</span></span></div>'
    f'<span class="sava-lema">{LEMA}</span><div class="sava-btns">'
    f'<a class="sava" href="{WHATSAPP}%(texto)s" target="_blank" rel="noopener noreferrer" '
    'aria-label="Escribir a SAVA Software por WhatsApp">'
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" '
    'stroke-linejoin="round" aria-hidden="true"><path d="M3 21l1.7-5A8.5 8.5 0 1 1 8 19.3L3 21z"/><path d="M9 10c0 3 2 5 5 '
    '5l1.3-1.3-2-1-1 .8c-1-.4-1.8-1.2-2.2-2.2l.8-1-1-2L9 10z"/></svg>'
    '<span><span>WhatsApp</span>Da clic aquí</span></a>'
    f'<a class="sava-ig" href="{INSTAGRAM}" target="_blank" rel="noopener noreferrer" '
    'aria-label="Ver el Instagram de SAVA Software">'
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" '
    'stroke-linejoin="round" aria-hidden="true"><rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" '
    'r="4"/><circle cx="17.5" cy="6.5" r="1" fill="currentColor"/></svg>'
    '<span><span>Instagram</span>Da clic aquí</span></a></div></div>'
)

MARCA_CSS = re.compile(r"/\*tarjeta-sava\*/.*?/\*fin-tarjeta-sava\*/", re.DOTALL)
MARCA_HTML = re.compile(r"<!--tarjeta-sava-->.*?<!--fin-tarjeta-sava-->", re.DOTALL)


def es_oscuro(color: str) -> bool:
    r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    return 299 * r + 587 * g + 114 * b < 128_000


def css(tono: Tono) -> str:
    logo = "none" if es_oscuro(tono.fondo) else "brightness(0)"
    return "/*tarjeta-sava*/" + _CSS % {**tono._asdict(), "logo": logo} + "/*fin-tarjeta-sava*/"


def html(texto_wa: str = "", rotulo: str = "Hecho por") -> str:
    return "<!--tarjeta-sava-->" + _HTML % {"texto": texto_wa, "rotulo": rotulo} + "<!--fin-tarjeta-sava-->"


def con_tarjeta(pagina: str, tono: Tono, texto_wa: str = "", rotulo: str = "Hecho por") -> str:
    """La página con la tarjeta al día. Falla si no tiene exactamente un lugar para el estilo y uno para la tarjeta."""
    for marca in (MARCA_CSS, MARCA_HTML):
        if len(marca.findall(pagina)) != 1:
            raise ValueError("falta (o sobra) la marca de la tarjeta de SAVA")
    pagina = MARCA_CSS.sub(lambda _: css(tono), pagina)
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
