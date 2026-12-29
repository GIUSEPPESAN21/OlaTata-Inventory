"""Guardado sin trabar la pantalla, reintentos con la nube y avisos «Cambio guardado».

GitHub simulado con huellas de git reales (sin red). No usa fixtures de conftest.
"""
from __future__ import annotations

import base64
import threading
import time

import pandas as pd
import pytest
import requests

from core import schema, storage as storage_mod
from core.escaneo_camara import es_nueva, leer_valor, paleta_css
from core.storage import Storage, sha_de_git

REPO = "dueno/OlaTata-Database"


class _Resp:
    def __init__(self, status_code=200, data=None, content=b""):
        self.status_code = status_code
        self._data = data or {}
        self.content = content

    def json(self):
        return self._data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")


class GitHubReal:
    """API de contenidos con huellas de git (como GitHub) y fallas programables."""

    def __init__(self):
        self.archivos: dict[str, bytes] = {}
        self.fallas_get: list = []
        self.fallas_put: list = []
        self.guardar_aunque_falle = False
        self.demora_put = 0.0
        self.puts = 0

    @staticmethod
    def _ruta(url):
        return url.split("/contents/", 1)[1]

    def get(self, url, headers=None, timeout=None):
        if "/contents/" not in url:  # consulta del repositorio
            return _Resp(200)
        if self.fallas_get:
            falla = self.fallas_get.pop(0)
            if isinstance(falla, Exception):
                raise falla
            return _Resp(falla)
        ruta = self._ruta(url)
        if ruta not in self.archivos:
            return _Resp(404)
        contenido = self.archivos[ruta]
        if (headers or {}).get("Accept") == "application/vnd.github.raw":
            return _Resp(200, content=contenido)
        return _Resp(200, {"sha": sha_de_git(contenido), "encoding": "base64",
                           "content": base64.b64encode(contenido).decode()})

    def put(self, url, headers=None, json=None, timeout=None):
        time.sleep(self.demora_put)
        ruta = self._ruta(url)
        actual = sha_de_git(self.archivos[ruta]) if ruta in self.archivos else None
        if json.get("sha") != actual:
            return _Resp(409)
        contenido = base64.b64decode(json["content"])
        if self.fallas_put:
            falla = self.fallas_put.pop(0)
            if self.guardar_aunque_falle:
                self.archivos[ruta] = contenido
            raise falla
        self.puts += 1
        self.archivos[ruta] = contenido
        return _Resp(200, {"content": {"sha": sha_de_git(contenido)}})


@pytest.fixture
def gh(monkeypatch):
    falso = GitHubReal()
    monkeypatch.setattr(storage_mod.requests, "get", falso.get)
    monkeypatch.setattr(storage_mod.requests, "put", falso.put)
    monkeypatch.setattr(storage_mod, "_dormir", lambda _s: None)
    monkeypatch.setattr(storage_mod, "_ESPERA_FONDO_MIN", 0.02)
    return falso


def _storage(tmp_path, segundo_plano=True, nombre="OLATATA_DB.xlsx") -> Storage:
    return Storage(tmp_path / nombre, github_repo=REPO, github_token="tok",
                   publicar_en_segundo_plano=segundo_plano)


def _config(tx, clave, valor="1"):
    tx.set_config(clave, valor)


def test_sha_de_git_es_el_de_github():
    assert sha_de_git(b"hola\n") == "5c1b14949828006ed75a3e8858957f86a2f7e2eb"


def test_en_segundo_plano_la_venta_no_espera_a_github(tmp_path, gh):
    gh.demora_put = 0.4
    st = _storage(tmp_path)
    inicio = time.monotonic()
    with st.transaction() as tx:
        _config(tx, "a")
    assert time.monotonic() - inicio < 0.35  # la pantalla no queda esperando la subida
    assert st.esperar_publicacion(timeout=5)
    otra = _storage(tmp_path / "otro_servidor", segundo_plano=False)
    assert otra.get_config("a") == "1"


def test_varias_ventas_seguidas_se_agrupan(tmp_path, gh):
    gh.demora_put = 0.2
    st = _storage(tmp_path)
    for k in range(5):
        with st.transaction() as tx:
            _config(tx, f"k{k}", str(k))
    assert st.esperar_publicacion(timeout=10)
    assert gh.puts < 5
    otra = _storage(tmp_path / "otro", segundo_plano=False)
    assert [otra.get_config(f"k{k}") for k in range(5)] == ["0", "1", "2", "3", "4"]


def test_sin_red_reintenta_solo_y_no_pierde_nada(tmp_path, gh):
    st = _storage(tmp_path)
    st.read_sheet(schema.CONFIG)
    gh.fallas_put = [requests.ConnectionError("sin red"), requests.ConnectionError("sin red")]
    with st.transaction() as tx:
        _config(tx, "a")
    assert st.esperar_publicacion(timeout=5)
    estado = st.sync_status()
    assert estado.pendientes == 0 and estado.ultimo_error is None and not estado.en_conflicto


def test_guardado_que_si_llego_no_es_conflicto(tmp_path, gh):
    """La respuesta de GitHub se pierde pero el archivo sí se guardó: no se bloquea nada."""
    st = _storage(tmp_path)
    st.read_sheet(schema.CONFIG)
    gh.fallas_put = [requests.Timeout("se cortó")]
    gh.guardar_aunque_falle = True
    with st.transaction() as tx:
        _config(tx, "a")
    assert st.esperar_publicacion(timeout=5)
    with st.transaction() as tx:  # se puede seguir vendiendo
        _config(tx, "b")
    assert st.esperar_publicacion(timeout=5)
    assert not st.sync_status().en_conflicto
    otra = _storage(tmp_path / "otro", segundo_plano=False)
    assert (otra.get_config("a"), otra.get_config("b")) == ("1", "1")


def test_guardado_cortado_en_modo_sincrono_tampoco_es_conflicto(tmp_path, gh):
    st = _storage(tmp_path, segundo_plano=False)
    st.read_sheet(schema.CONFIG)
    gh.fallas_put = [requests.Timeout("se cortó")]
    gh.guardar_aunque_falle = True
    with st.transaction() as tx:
        _config(tx, "a")
    assert st.sync_status().pendientes >= 1
    with st.transaction() as tx:
        _config(tx, "b")
    assert not st.sync_status().en_conflicto and st.sync_status().pendientes == 0


def test_cambio_real_de_otra_persona_sigue_siendo_conflicto(tmp_path, gh):
    st = _storage(tmp_path)
    st.read_sheet(schema.CONFIG)
    gh.archivos["OLATATA_DB.xlsx"] = b"lo subio otra persona"
    with st.transaction() as tx:
        _config(tx, "a")
    st.esperar_publicacion(timeout=3)
    assert st.sync_status().en_conflicto
    assert gh.archivos["OLATATA_DB.xlsx"] == b"lo subio otra persona"  # no se sobrescribió


def test_conservar_lo_local_en_segundo_plano(tmp_path, gh):
    st = _storage(tmp_path)
    st.read_sheet(schema.CONFIG)
    gh.archivos["OLATATA_DB.xlsx"] = b"otra"
    with st.transaction() as tx:
        _config(tx, "a")
    st.esperar_publicacion(timeout=3)
    assert st.sync_status().en_conflicto
    estado = st.resolver_conflicto_conservar_local()
    assert not estado.en_conflicto and estado.pendientes == 0
    assert _storage(tmp_path / "otro", segundo_plano=False).get_config("a") == "1"


def test_sincronizar_ahora_en_segundo_plano(tmp_path, gh):
    st = _storage(tmp_path)
    st.read_sheet(schema.CONFIG)
    gh.fallas_put = [requests.ConnectionError("x")] * 3
    with st.transaction() as tx:
        _config(tx, "a")
    estado = st.sincronizar_ahora()
    assert estado.pendientes == 0


def test_lectura_reintenta_fallas_pasajeras(tmp_path, gh):
    gh.fallas_get = [requests.ConnectionError("sin red"), 503]
    st = _storage(tmp_path)
    assert st.read_sheet(schema.CONFIG).empty  # al tercer intento contestó (404 = base nueva)


def test_aviso_cambio_guardado(tmp_path, gh):
    st = _storage(tmp_path, segundo_plano=False)
    avisos: list[str] = []

    def avisar():
        avisos.append("guardado")

    st.al_guardar(avisar)
    st.al_guardar(avisar)  # la misma función no se registra dos veces
    with st.transaction() as tx:
        _config(tx, "a")
    with st.transaction(silencioso=True) as tx:
        _config(tx, "b")
    with pytest.raises(ValueError):
        with st.transaction() as tx:
            raise ValueError("falló")
    assert avisos == ["guardado"]


def test_un_aviso_roto_no_tumba_la_venta(tmp_path, gh):
    st = _storage(tmp_path, segundo_plano=False)

    def roto():
        raise RuntimeError("sin pantalla")

    st.al_guardar(roto)
    with st.transaction() as tx:
        _config(tx, "a")
    assert st.get_config("a") == "1"


def test_concurrencia_con_subida_en_segundo_plano(tmp_path, gh):
    gh.demora_put = 0.05
    st = _storage(tmp_path)
    st.read_sheet(schema.CONFIG)

    def vender(k):
        with st.transaction() as tx:
            _config(tx, f"h{k}")

    hilos = [threading.Thread(target=vender, args=(k,)) for k in range(10)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()
    assert st.esperar_publicacion(timeout=10)
    otra = _storage(tmp_path / "otro", segundo_plano=False)
    df = otra.read_sheet(schema.CONFIG)
    assert set(f"h{k}" for k in range(10)) <= set(pd.Series(df["clave"]).astype(str))


@pytest.mark.parametrize(("valor", "esperado"), [
    ({"codigo": "20000123", "lectura": "a-1"}, ("20000123", "a-1")),
    ({"codigo": "7702004003508", "lectura": "x"}, ("7702004003508", "x")),
    ({"codigo": "OT-000123", "lectura": "x"}, ("OT-000123", "x")),
    ({"codigo": "<img>", "lectura": "x"}, None),
    ({"codigo": "=HYPERLINK()", "lectura": "x"}, None),
    ({"codigo": "", "lectura": "x"}, None),
    ("20000123", None),
])
def test_lectura_del_escaner(valor, esperado):
    assert leer_valor(valor) == esperado


def test_escaner_lectura_nueva_y_paleta():
    assert es_nueva("a", None) and not es_nueva("a", "a")
    assert paleta_css({"primario": "#C2185B"}) == ":root{--sb-primario:#C2185B;}"
    with pytest.raises(ValueError):
        paleta_css({"primario": "url(x)"})
