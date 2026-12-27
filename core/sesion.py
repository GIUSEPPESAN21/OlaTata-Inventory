"""Sesión de 12 horas que sobrevive a recargar la página o cerrar la pestaña del celular.

Antes la sesión vivía solo en la memoria de la pestaña (`st.session_state`): al recargar, cerrar la pestaña o
perder la conexión con el servidor, había que volver a entrar. Ahora, al entrar, el navegador guarda una *ficha*
firmada (cookie). La ficha **no lleva la clave**: lleva el id del usuario, su perfil, su `session_epoch`, una huella
corta de la clave guardada (ya en hash), la hora de entrada y un número al azar, firmados con un secreto del servidor
(HMAC-SHA256). Al recargar, la app retoma la sesión solo si:

- la firma es correcta (nadie editó la ficha),
- no han pasado 12 horas desde que entró (máximo absoluto, aunque la use todo el tiempo),
- no pasó más tiempo sin uso del que permite Ajustes (por defecto, también 12 horas),
- no se cerró con «Cerrar sesión» (la ficha queda anulada en el servidor),
- el usuario sigue activo, con el mismo perfil, el mismo `session_epoch` y la misma clave: un cambio o
  restablecimiento de clave, desactivar la cuenta o cambiarle el perfil invalida las fichas viejas.

Lógica pura (sin Streamlit, sin red): `app.py` la usa para leer y escribir la cookie.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import secrets
import threading
from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass

__all__ = [
    "NOMBRE_COOKIE",
    "DURACION_HORAS",
    "DURACION_SEGUNDOS",
    "MINUTOS_DEFAULT",
    "MINUTOS_DEFAULT_ANTERIOR",
    "MINUTOS_MINIMO",
    "Ficha",
    "Registro",
    "huella_clave",
    "secreto_desde",
    "nueva",
    "firmar",
    "leer",
    "vigente",
    "segundos_restantes",
    "minutos_inactividad",
    "validar",
    "script_guardar",
    "script_borrar",
]

NOMBRE_COOKIE = "olatata_sesion"
DURACION_HORAS = 12  # igual a `core.seguridad.SESION_MAX_HORAS` (una prueba lo exige)
DURACION_SEGUNDOS = DURACION_HORAS * 3600
MINUTOS_DEFAULT = DURACION_HORAS * 60  # 720: sin uso, la sesión también aguanta 12 horas
MINUTOS_DEFAULT_ANTERIOR = 480  # el defecto viejo (8 h) que quedó guardado en las bases: se toma como «sin cambiar»
MINUTOS_MINIMO = 5
LARGO_MAXIMO_FICHA = 1024
_FORMA_FICHA = re.compile(r"[A-Za-z0-9_-]{1,900}\.[A-Za-z0-9_-]{43}")
_RELOJ_TOLERANCIA = 300  # segundos: una ficha «del futuro» más allá de esto no vale


@dataclass(frozen=True)
class Ficha:
    usuario_id: str
    rol: str
    epoch: int  # `session_epoch` del usuario al entrar
    huella: str  # huella corta de la clave guardada: si cambia la clave, la ficha no sirve
    inicio: int  # hora de entrada (segundos desde 1970, UTC)
    nonce: str  # identifica esta sesión para anularla con «Cerrar sesión»


def huella_clave(password_hash: str) -> str:
    """Huella corta del hash de la clave guardada; sirve para notar un cambio de clave (no revela la clave)."""
    return hashlib.sha256(f"olatata-ficha:{password_hash}".encode()).hexdigest()[:16]


def secreto_desde(*partes: str | None) -> bytes:
    """Llave de firma derivada de los secrets del servidor (nunca del navegador). Sin secrets: ``b""``."""
    utiles = [p for p in partes if p]
    if not utiles:
        return b""
    return hashlib.sha256(("olatata-sesion\x00" + "\x00".join(utiles)).encode()).digest()


def nueva(usuario_id: str, rol: str, epoch: int, password_hash: str, ahora: int) -> Ficha:
    return Ficha(usuario_id=str(usuario_id), rol=str(rol), epoch=int(epoch), huella=huella_clave(password_hash),
                 inicio=int(ahora), nonce=secrets.token_urlsafe(12))


def _b64(datos: bytes) -> str:
    return base64.urlsafe_b64encode(datos).rstrip(b"=").decode("ascii")


def _desde_b64(texto: str) -> bytes:
    return base64.urlsafe_b64decode(texto + "=" * (-len(texto) % 4))


def _firma(cuerpo: str, secreto: bytes) -> str:
    return _b64(hmac.new(secreto, cuerpo.encode("ascii"), hashlib.sha256).digest())


def firmar(ficha: Ficha, secreto: bytes) -> str:
    if not secreto:
        raise ValueError("Falta la llave de firma de la sesión.")
    cuerpo = _b64(json.dumps(asdict(ficha), separators=(",", ":"), sort_keys=True).encode())
    return f"{cuerpo}.{_firma(cuerpo, secreto)}"


def leer(token: str | None, secreto: bytes) -> Ficha | None:
    """La ficha si la firma es válida; ``None`` si falta, es muy larga, está dañada o la editaron."""
    if not secreto or not token or len(token) > LARGO_MAXIMO_FICHA or not _FORMA_FICHA.fullmatch(token):
        return None
    cuerpo, firma = token.split(".")
    if not hmac.compare_digest(firma, _firma(cuerpo, secreto)):
        return None
    try:
        datos = json.loads(_desde_b64(cuerpo))
        return Ficha(usuario_id=str(datos["usuario_id"]), rol=str(datos["rol"]), epoch=int(datos["epoch"]),
                     huella=str(datos["huella"]), inicio=int(datos["inicio"]), nonce=str(datos["nonce"]))
    except (ValueError, KeyError, TypeError):
        return None


def vigente(ficha: Ficha, ahora: int) -> bool:
    """Dentro de las 12 horas desde que entró (y no es una ficha «del futuro»)."""
    return ficha.inicio - _RELOJ_TOLERANCIA <= int(ahora) < ficha.inicio + DURACION_SEGUNDOS


def segundos_restantes(ficha: Ficha, ahora: int) -> int:
    """Vida que le queda a la cookie en el navegador (``max-age``), hasta cumplir las 12 horas."""
    return max(0, ficha.inicio + DURACION_SEGUNDOS - int(ahora))


def minutos_inactividad(valor: object) -> int:
    """Minutos sin uso antes de cerrar la sesión, según `config.sesion_minutos`.

    Vacío, inválido o el defecto viejo (480 = 8 h, que quedó guardado en las bases) -> 720 (12 h). Cualquier otro
    valor que eligió un administrador se respeta, entre 5 minutos y 12 horas (más no sirve: a las 12 horas la sesión
    se cierra igual)."""
    try:
        minutos = int(str(valor).strip())
    except (TypeError, ValueError):
        return MINUTOS_DEFAULT
    if minutos <= 0 or minutos == MINUTOS_DEFAULT_ANTERIOR:
        return MINUTOS_DEFAULT
    return max(MINUTOS_MINIMO, min(minutos, MINUTOS_DEFAULT))


class Registro:
    """Lo que el servidor recuerda de las fichas: cuáles se anularon con «Cerrar sesión» y cuándo se usó cada una.

    Vive en memoria del servidor (compartido por todas las pestañas). Si el servidor se reinicia, se pierde: las
    fichas siguen limitadas por las 12 horas, la firma y la revisión del usuario en la base."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._anuladas: dict[str, int] = {}  # nonce -> hasta cuándo recordarla
        self._uso: dict[str, tuple[int, int]] = {}  # nonce -> (último uso, hasta cuándo recordarlo)

    def _limpiar(self, ahora: int) -> None:
        self._anuladas = {n: h for n, h in self._anuladas.items() if h > ahora}
        self._uso = {n: v for n, v in self._uso.items() if v[1] > ahora}

    def anular(self, ficha: Ficha) -> None:
        with self._lock:
            self._anuladas[ficha.nonce] = ficha.inicio + DURACION_SEGUNDOS + _RELOJ_TOLERANCIA
            self._uso.pop(ficha.nonce, None)

    def anulada(self, ficha: Ficha, ahora: int) -> bool:
        with self._lock:
            self._limpiar(int(ahora))
            return ficha.nonce in self._anuladas

    def tocar(self, ficha: Ficha, ahora: int) -> None:
        with self._lock:
            if ficha.nonce not in self._anuladas:
                self._uso[ficha.nonce] = (int(ahora), ficha.inicio + DURACION_SEGUNDOS + _RELOJ_TOLERANCIA)

    def ultimo_uso(self, ficha: Ficha) -> int | None:
        with self._lock:
            valor = self._uso.get(ficha.nonce)
            return valor[0] if valor else None


def validar(
    token: str | None,
    secreto: bytes,
    registro: Registro,
    cuenta: Callable[[str], Mapping[str, object] | None],
    ahora: int,
    minutos_sin_uso: int = MINUTOS_DEFAULT,
) -> Ficha | None:
    """La ficha, si todavía sirve para retomar la sesión al recargar; si no, ``None``.

    ``cuenta(usuario_id)`` devuelve la fila actual del usuario en la base (``rol``, ``activo``, ``session_epoch``,
    ``password_hash``) o ``None`` si ya no existe."""
    ficha = leer(token, secreto)
    if ficha is None or registro.anulada(ficha, ahora) or not vigente(ficha, ahora):
        return None
    ultimo = registro.ultimo_uso(ficha)
    if ultimo is not None and int(ahora) - ultimo > int(minutos_sin_uso) * 60:
        return None
    fila = cuenta(ficha.usuario_id)
    if not fila or not bool(fila.get("activo")):
        return None
    if str(fila.get("rol")) != ficha.rol:
        return None
    try:
        if int(fila.get("session_epoch")) != ficha.epoch:  # type: ignore[arg-type]
            return None
    except (TypeError, ValueError):
        return None
    if not hmac.compare_digest(huella_clave(str(fila.get("password_hash") or "")), ficha.huella):
        return None
    return ficha


def script_guardar(token: str, max_age: int) -> str:
    """Script que guarda la ficha en una cookie (solo la ficha firmada, nunca la clave).

    ``SameSite=Lax``, ``path=/``, ``Secure`` en https y ``max-age`` = lo que le queda a la sesión."""
    if not _FORMA_FICHA.fullmatch(token or "") or len(token) > LARGO_MAXIMO_FICHA:
        raise ValueError("Ficha de sesión con forma inválida.")
    atributos = f"; path=/; max-age={max(0, int(max_age))}; SameSite=Lax"
    return (f"<script>(() => {{ const s = location.protocol === 'https:' ? '; Secure' : ''; "
            f"document.cookie = '{NOMBRE_COOKIE}={token}{atributos}' + s; }})();</script>")


def script_borrar() -> str:
    """Script que borra la cookie de la sesión."""
    return (f"<script>(() => {{ const s = location.protocol === 'https:' ? '; Secure' : ''; "
            f"document.cookie = '{NOMBRE_COOKIE}=; path=/; max-age=0; SameSite=Lax' + s; }})();</script>")
