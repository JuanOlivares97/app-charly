"""Cliente mínimo de la API externa de Odoo 16 (JSON-RPC, execute_kw).

Solo el backend conoce la llave de API. La app móvil nunca llama a Odoo.
"""

import threading
from functools import lru_cache
from typing import Any

import httpx

from app.core.config import Settings, get_settings


class OdooError(RuntimeError):
    """Error que devuelve Odoo (ej. 'No tienes saldo suficiente'): se puede mostrar al cliente."""


class OdooUnavailable(RuntimeError):
    """Odoo no responde: la app muestra 'intenta más tarde'."""


class OdooClient:
    def __init__(self, settings: Settings, http: httpx.Client | None = None) -> None:
        self._s = settings
        self._http = http or httpx.Client(base_url=settings.odoo_url, timeout=30)
        self._uid: int | None = None
        self._lock = threading.Lock()

    def _call(self, service: str, method: str, *args: Any) -> Any:
        payload = {
            "jsonrpc": "2.0",
            "method": "call",
            "params": {"service": service, "method": method, "args": list(args)},
        }
        try:
            resp = self._http.post("/jsonrpc", json=payload)
            resp.raise_for_status()
        except httpx.HTTPError as exc:
            raise OdooUnavailable(str(exc)) from exc
        body = resp.json()
        if body.get("error"):
            data = body["error"].get("data", {})
            raise OdooError(data.get("message") or body["error"].get("message") or "Error de Odoo")
        return body["result"]

    @property
    def uid(self) -> int:
        with self._lock:
            if self._uid is None:
                uid = self._call(
                    "common", "authenticate", self._s.odoo_db, self._s.odoo_user, self._s.odoo_api_key, {}
                )
                if not uid:
                    raise OdooUnavailable("No se pudo autenticar el usuario técnico en Odoo")
                self._uid = uid
            return self._uid

    def execute_kw(
        self, model: str, method: str, args: list[Any], kwargs: dict[str, Any] | None = None
    ) -> Any:
        return self._call(
            "object",
            "execute_kw",
            self._s.odoo_db,
            self.uid,
            self._s.odoo_api_key,
            model,
            method,
            args,
            kwargs or {},
        )

    def api(self, method: str, *args: Any) -> Any:
        """Llama a un método de `sc.app.api` (módulo supercharly_app)."""
        return self.execute_kw("sc.app.api", method, list(args))


@lru_cache
def get_odoo() -> OdooClient:
    return OdooClient(get_settings())
