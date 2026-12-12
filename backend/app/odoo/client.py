"""Cliente mínimo de la API externa de Odoo 16 (JSON-RPC, execute_kw).

Solo el backend conoce la llave de API. La app móvil nunca llama a Odoo.
"""

from typing import Any

import httpx

from app.core.config import Settings


class OdooError(RuntimeError):
    pass


class OdooClient:
    def __init__(self, settings: Settings, http: httpx.Client | None = None) -> None:
        self._s = settings
        self._http = http or httpx.Client(base_url=settings.odoo_url, timeout=20)
        self._uid: int | None = None

    def _call(self, service: str, method: str, *args: Any) -> Any:
        payload = {
            "jsonrpc": "2.0",
            "method": "call",
            "params": {"service": service, "method": method, "args": list(args)},
        }
        resp = self._http.post("/jsonrpc", json=payload)
        resp.raise_for_status()
        body = resp.json()
        if body.get("error"):
            raise OdooError(body["error"].get("data", {}).get("message", "Error de Odoo"))
        return body["result"]

    @property
    def uid(self) -> int:
        if self._uid is None:
            uid = self._call(
                "common", "authenticate", self._s.odoo_db, self._s.odoo_user, self._s.odoo_api_key, {}
            )
            if not uid:
                raise OdooError("No se pudo autenticar el usuario técnico en Odoo")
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
