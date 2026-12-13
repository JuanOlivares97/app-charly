"""Banners del carrusel del inicio (docs/api-banners.md), administrados en Odoo.

Se piden a Odoo como mucho una vez cada `banners_cache_seconds` (5 min) para
todos los clientes, y cada imagen solo cuando el banner cambia: se guarda en
media/banners con la fecha de cambio en el nombre, así el teléfono no muestra
una imagen vieja.
"""

import logging
import re
import threading
import time

from fastapi import APIRouter, Depends, Response

from app.api.catalog import media_url
from app.api.deps import odoo_call
from app.core.config import get_settings
from app.core.security import current_customer
from app.models import Customer
from app.services.sync import _save_image

router = APIRouter(tags=["banners"])
log = logging.getLogger("banners")

_lock = threading.Lock()
_cache: dict = {"until": 0.0, "items": []}
_images: dict[tuple[int, str], str | None] = {}  # (id, write_date) -> ruta en media


def clear_cache() -> None:
    with _lock:
        _cache.update(until=0.0, items=[])
        _images.clear()


def _image_paths(rows: list[dict]) -> dict[int, str | None]:
    need = [r for r in rows if r["has_image"] and (r["id"], r["write_date"]) not in _images]
    if need:
        data = odoo_call("banner_images", [r["id"] for r in need])
        for r in need:
            stamp = re.sub(r"\D", "", r["write_date"] or "")
            b64 = data.get(str(r["id"])) or data.get(r["id"])
            _images[(r["id"], r["write_date"])] = _save_image(f"{r['id']}-{stamp}", b64, "banners")
    return {r["id"]: _images.get((r["id"], r["write_date"])) if r["has_image"] else None for r in rows}


def _load() -> list[dict]:
    now = time.monotonic()
    with _lock:
        if _cache["until"] > now:
            return _cache["items"]
        try:
            rows = odoo_call("banners")
            paths = _image_paths(rows)
        except Exception:
            if _cache["items"]:  # Odoo no responde: seguir mostrando los últimos un rato más
                log.warning("No se pudieron actualizar los banners; se usan los anteriores")
                _cache["until"] = now + 60
                return _cache["items"]
            raise
        items = [{**r, "image_path": paths[r["id"]]} for r in rows]
        _cache.update(until=now + get_settings().banners_cache_seconds, items=items)
        return items


@router.get("/banners")
def banners(response: Response, customer: Customer = Depends(current_customer)):
    adult = customer.is_adult
    response.headers["Cache-Control"] = "private, max-age=300"
    return [
        {
            "id": b["id"],
            "title": b["title"],
            "subtitle": b["subtitle"],
            "badge": b["badge"],
            "image_url": media_url(b["image_path"]),
            "background_color": b["background_color"],
            "text_style": b["text_style"],
            "deep_link": b["deep_link"],
        }
        for b in _load()
        if adult or not b["adults_only"]
    ]
