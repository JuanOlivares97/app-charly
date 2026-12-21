"""Misiones de la app (docs/api-misiones.md), administradas en Odoo.

Odoo comparte el servidor, así que: las reglas de las misiones se piden como mucho una
vez cada `missions_cache_seconds` (5 min) para todos, y el avance de cada cliente queda
un minuto en memoria (se borra antes si la misión le entrega puntos). Sin misiones
activas no se consulta nada por cliente.
"""

import logging
import threading
import time

from fastapi import APIRouter, Depends, HTTPException, Response

from app.api.catalog import media_url
from app.api.deps import odoo_call
from app.api.wallet import _partner
from app.core.config import get_settings
from app.core.security import current_customer
from app.models import Customer
from app.services import mission_texts
from app.services.sync import _save_image

router = APIRouter(tags=["misiones"])
log = logging.getLogger("missions")

PROGRESS_TTL = 60  # segundos
_MAX_ENTRIES = 5000

_lock = threading.Lock()
_defs: dict = {"until": 0.0, "items": []}
_images: dict[tuple[int, str], str | None] = {}  # (id, versión) -> ruta en media
_progress: dict[int, tuple[float, list[dict]]] = {}  # partner -> (hasta, avance)


def clear_cache() -> None:
    with _lock:
        _defs.update(until=0.0, items=[])
        _images.clear()
        _progress.clear()


def forget_partner(partner_id: int | None) -> None:
    """El próximo pedido de este cliente vuelve a leer su avance."""
    with _lock:
        _progress.pop(partner_id, None)


def _definitions() -> list[dict]:
    now = time.monotonic()
    with _lock:
        if _defs["until"] > now:
            return _defs["items"]
        try:
            rows = odoo_call("missions")
            need = [r for r in rows if r["image_stamp"] and (r["id"], r["image_stamp"]) not in _images]
            if need:
                data = odoo_call("mission_images", [r["id"] for r in need])
                for r in need:
                    _images[(r["id"], r["image_stamp"])] = _save_image(
                        f"{r['id']}-{r['image_stamp']}", data.get(str(r["id"])), "missions")
        except Exception:
            if not _defs["items"]:
                raise
            log.warning("No se pudieron actualizar las misiones; se usan las anteriores")
            _defs["until"] = now + 60
            return _defs["items"]
        items = [{**r, "image_path": _images.get((r["id"], r["image_stamp"]))} for r in rows]
        _defs.update(until=now + get_settings().missions_cache_seconds, items=items)
        return items


def _progress_of(partner_id: int) -> list[dict]:
    now = time.monotonic()
    with _lock:
        hit = _progress.get(partner_id)
        if hit and hit[0] > now:
            return hit[1]
    rows = odoo_call("mission_progress", partner_id)
    with _lock:
        if len(_progress) >= _MAX_ENTRIES:
            for k in [k for k, v in _progress.items() if v[0] <= now] or list(_progress)[: _MAX_ENTRIES // 10]:
                _progress.pop(k, None)
        _progress[partner_id] = (now + PROGRESS_TTL, rows)
    return rows


def _mine(partner_id: int) -> list[tuple[dict, dict]]:
    """[(misión, avance)] de lo que ve el cliente, en el orden de Odoo y con las completadas al final."""
    definitions = {d["id"]: d for d in _definitions()}
    if not definitions:
        return []
    pairs = [(definitions[p["id"]], p) for p in _progress_of(partner_id) if p["id"] in definitions]
    return sorted(pairs, key=lambda pair: pair[1]["completed"])


@router.get("/missions")
def missions(response: Response, customer: Customer = Depends(current_customer)):
    items = [mission_texts.card(m, p) for m, p in _mine(_partner(customer))]
    response.headers["Cache-Control"] = f"private, max-age={PROGRESS_TTL}"
    return items


@router.get("/missions/{mission_id}")
def mission_detail(mission_id: int, customer: Customer = Depends(current_customer)):
    partner_id = _partner(customer)
    found = next(((m, p) for m, p in _mine(partner_id) if m["id"] == mission_id), None)
    if not found:
        raise HTTPException(404, "Esta misión ya no está disponible.")
    mission, progress = found
    return {
        **mission_texts.card(mission, progress),
        "description": mission["description"],
        "image_url": media_url(mission["image_path"]),
        "rules": mission_texts.rules(mission),
        "dates": mission_texts.dates(mission),
        "stores": mission["stores"],
        "products": mission["products"],
        "entries": odoo_call("mission_entries", partner_id, mission_id) if progress["value"] else [],
    }
