"""Descuento Super Cliente, leído de la promoción en Odoo (no fijo en la app).

Se le pregunta a Odoo como mucho una vez cada `super_cliente_cache_seconds`
(5 min) para todos los clientes. Si Odoo no responde se usa el último valor
conocido; si nunca respondió, el perfil sale sin descuento (la app lo oculta).
"""

import logging
import threading
import time

from app.core.config import get_settings
from app.odoo.client import OdooError, OdooUnavailable

log = logging.getLogger("super_cliente")
_lock = threading.Lock()
_cache: dict = {"until": 0.0, "data": None}


def clear_cache() -> None:
    with _lock:
        _cache.update(until=0.0, data=None)


def _pct(value: float) -> float | int:
    return int(value) if float(value).is_integer() else round(float(value), 1)


def super_cliente() -> dict | None:
    """{"discount": 10, "stores": [{"store_id": 9, "store_name": "Súper Charly", "discount": 10}]} o None."""
    from app.api import deps  # tarde: los tests reemplazan deps.get_odoo

    now = time.monotonic()
    with _lock:
        if _cache["until"] > now:
            return _cache["data"]
    try:
        raw = deps.get_odoo().api("super_cliente")
        data = {
            "discount": _pct(raw.get("discount") or 0),
            "stores": [{"store_id": s["company_id"], "store_name": s["store"], "discount": _pct(s["discount"])}
                       for s in raw.get("stores", [])],
        }
        ttl = get_settings().super_cliente_cache_seconds
    except (OdooError, OdooUnavailable) as exc:
        log.warning("No se pudo leer el descuento Super Cliente: %s", exc)
        data, ttl = _cache["data"], 60
    with _lock:
        _cache.update(until=now + ttl, data=data)
    return data
