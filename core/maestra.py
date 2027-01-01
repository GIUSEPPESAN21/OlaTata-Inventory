"""Clave maestra de SAVA (secreto `MASTER_PASSWORD`): abre el programa en la misma casilla de siempre.

La pantalla de ingreso no la menciona. El valor vive solo en los Secrets de Streamlit: nunca en el código, las
pruebas ni los documentos. Lo recomendado es guardar su huella
`pbkdf2$…` (SAVA Master, «PIN y claves», la genera), no el texto. Sin el secreto, o si está dañado, no abre nada y
el negocio entra con su clave de siempre. Sin Streamlit.

La sesión que abre no se recuerda en el navegador y se cierra con 30 minutos sin uso o si cambia el secreto.
"""
from __future__ import annotations

import hashlib
import hmac
import threading
import time
from collections.abc import Callable

MINIMO = 10  # igual que SAVA Master
SIN_USO = 30 * 60  # segundos
LARGO_MAXIMO = 128
PREFIJO = "pbkdf2$"
_EJEMPLO = "cambia-esta"


def vigente(valor: object) -> str:
    """La clave maestra si sirve; vacío si falta, es muy corta o es el texto de ejemplo."""
    clave = str(valor or "").strip()
    return clave if len(clave) >= MINIMO and not clave.startswith(_EJEMPLO) else ""


def coincide(ingresada: str, valor: object) -> bool:
    """Compara en tiempo constante contra la huella (o el texto) del secreto."""
    clave = vigente(valor)
    if not clave or not ingresada or len(ingresada) > LARGO_MAXIMO:
        return False
    if not clave.startswith(PREFIJO):
        return hmac.compare_digest(ingresada.encode("utf-8"), clave.encode("utf-8"))
    try:
        _, vueltas, sal, esperado = clave.split("$")
        h = hashlib.pbkdf2_hmac("sha256", ingresada.encode("utf-8"), bytes.fromhex(sal), int(vueltas))
        return hmac.compare_digest(h, bytes.fromhex(esperado))
    except (ValueError, OverflowError):
        return False


def marca(valor: object) -> str:
    """Identifica el secreto vigente. Solo se guarda en la memoria del servidor, para cerrar la sesión si cambia."""
    clave = vigente(valor)
    return hashlib.sha256(f"sava-soporte:{clave}".encode()).hexdigest() if clave else ""


def sesion_sirve(guardada: str, valor: object, ultimo_uso: float, ahora: float) -> bool:
    """La sesión de soporte sigue si el secreto no cambió y se usó hace menos de 30 minutos."""
    actual = marca(valor)
    return bool(actual) and guardada == actual and 0 <= ahora - ultimo_uso < SIN_USO


class Freno:
    """Tope de ingresos fallidos en todo el servidor. Al llegar, la clave maestra deja de abrir un rato; los
    usuarios del negocio siguen entrando con la suya. Sin esto, cambiar de usuario daría intentos sin fin."""

    def __init__(self, maximo: int = 30, ventana_s: int = 3600, reloj: Callable[[], float] = time.monotonic) -> None:
        self._maximo, self._ventana, self._reloj = maximo, ventana_s, reloj
        self._fallos: list[float] = []
        self._candado = threading.Lock()

    def abierto(self) -> bool:
        with self._candado:
            ahora = self._reloj()
            self._fallos = [t for t in self._fallos if ahora - t < self._ventana]
            return len(self._fallos) < self._maximo

    def fallo(self) -> None:
        with self._candado:
            self._fallos = [*self._fallos[-self._maximo:], self._reloj()]

    def reiniciar(self) -> None:
        with self._candado:
            self._fallos.clear()
