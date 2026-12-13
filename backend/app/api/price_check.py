"""Consultor de precios de la app (docs/api-consultor-precios.md).

El cliente escanea un código y ve el precio con IVA y las promociones de hoy en
cada local. Para no cargar Odoo, cada código se le pregunta una sola vez cada
10 minutos (para todos los clientes) y la foto una sola vez por producto. Las
reglas de edad se aplican aquí, después de la caché, según el cliente.
"""

import logging
import threading
import time
from collections import deque
from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.catalog import ALCOHOL_WARNING, media_url
from app.api.deps import odoo_call
from app.core.config import get_settings
from app.core.db import get_db
from app.core.security import current_customer
from app.models import Customer, Event, Offer, Product, Store
from app.services.barcodes import InvalidCode, candidates
from app.services.catalog_rules import is_alcohol_path, is_tobacco_path
from app.services.sync import _save_image

router = APIRouter(tags=["consultor de precios"])
log = logging.getLogger("price_check")

CHILE = ZoneInfo("America/Santiago")
_MAX_ENTRIES = 5000

_lock = threading.Lock()
_cache: dict[tuple, tuple[float, list]] = {}
_images: dict[tuple[int, str], str | None] = {}
_hits: dict[int, deque] = {}


def clear_cache() -> None:
    with _lock:
        _cache.clear()
        _images.clear()
        _hits.clear()


def _error(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status, {"code": code, "message": message})


def _rate_limit(customer_id: int) -> None:
    limit = get_settings().price_check_per_minute
    now = time.monotonic()
    with _lock:
        q = _hits.setdefault(customer_id, deque())
        while q and q[0] <= now - 60:
            q.popleft()
        if len(q) >= limit:
            raise _error(429, "too_many", "Espera un momento antes de seguir escaneando.")
        q.append(now)
        if len(_hits) > _MAX_ENTRIES:
            for k in [k for k, v in _hits.items() if not v or v[-1] <= now - 60]:
                _hits.pop(k, None)


def _lookup(codes: list[str]) -> list[dict]:
    """Resultado de Odoo para esas formas del código, en caché para todos los clientes."""
    s = get_settings()
    key = (datetime.now(CHILE).date().isoformat(), tuple(codes))  # las promociones cambian con el día
    now = time.monotonic()
    with _lock:
        hit = _cache.get(key)
        if hit and hit[0] > now:
            return hit[1]
    rows = odoo_call("price_lookup", codes)
    ttl = s.price_check_cache_seconds if rows else s.price_check_miss_seconds
    with _lock:
        if len(_cache) >= _MAX_ENTRIES:
            for k in [k for k, v in _cache.items() if v[0] <= now] or list(_cache)[: _MAX_ENTRIES // 10]:
                _cache.pop(k, None)
        _cache[key] = (now + ttl, rows)
    return rows


def _image_path(db: Session, row: dict) -> str | None:
    if not row.get("has_image"):
        return None
    pid, stamp = row["product_id"], row.get("write_date") or ""
    with _lock:
        if (pid, stamp) in _images:
            return _images[(pid, stamp)]
    local = db.get(Product, pid)  # el catálogo ya la descargó
    path = local.image_path if local and local.image_path else None
    if not path:
        try:
            data = odoo_call("product_images", [pid], 512)
            path = _save_image(pid, data.get(str(pid)) or data.get(pid))
        except HTTPException:
            log.warning("No se pudo bajar la foto del producto %s", pid)
            return None
    with _lock:
        _images[(pid, stamp)] = path
    return path


@router.get("/price-check")
def price_check(
    response: Response,
    code: str = Query(..., max_length=80),
    type: str | None = Query(default=None, max_length=20),
    customer: Customer = Depends(current_customer),
    db: Session = Depends(get_db),
):
    try:
        codes = candidates(code, type)
    except InvalidCode:
        raise _error(422, "invalid_code", "Ese código no es válido.")
    _rate_limit(customer.id)
    rows = _lookup(codes)

    def log_event(found: bool, product_id: int | None = None):
        db.add(Event(customer_id=customer.id, type="price_check",
                     data={"code": code.strip()[:64], "type": type, "found": found, "product_id": product_id}))
        db.commit()

    if not rows:
        log_event(False)
        raise _error(404, "not_found", "No encontramos ese producto. Revisa el código o pregunta en caja.")
    if any(r["is_tobacco"] or is_tobacco_path(r["category"]) for r in rows):
        log_event(False)  # Ley 19.419: el tabaco no se muestra en la app
        raise _error(404, "not_available", "Este producto no se puede consultar en la app.")
    is_alcohol = any(r["age_restricted"] or is_alcohol_path(r["category"]) for r in rows)
    if is_alcohol and not customer.is_adult:
        log_event(False, rows[0]["product_id"])
        raise _error(403, "adults_only", "Este producto es solo para mayores de 18 años.")

    kinds = dict(db.execute(select(Store.id, Store.kind)).all())
    rows = sorted(rows, key=lambda r: (kinds.get(r["company_id"]) != "super", -r["company_id"]))
    promo_ids = {p["id"] for r in rows for p in r["promotions"]}
    offers = {o.id for o in db.scalars(select(Offer).where(Offer.id.in_(promo_ids), Offer.active.is_(True)))} if promo_ids else set()
    image = next((p for p in (_image_path(db, r) for r in rows) if p), None)
    stores = []
    for r in rows:
        price, regular = round(r["price"]), round(r["regular_price"])
        has_offer = price < regular
        stores.append({
            "store_id": r["company_id"],
            "store_name": r["store"],
            "kind": kinds.get(r["company_id"], "super"),
            "product_id": r["product_id"],
            "price": price,
            "regular_price": regular,
            "has_offer": has_offer,
            "offer_name": r["offer_name"] if has_offer else None,
            "discount_pct": round((regular - price) * 100 / regular) if has_offer and regular else 0,
            "unit_price_label": r["unit_price_label"],
            "promotions": [{**p, "offer_id": p["id"] if p["id"] in offers else None} for p in r["promotions"]],
        })
    log_event(True, rows[0]["product_id"])
    response.headers["Cache-Control"] = "private, max-age=60"
    return {
        "code": code.strip(),
        "matched_barcode": rows[0]["matched_barcode"],
        "product": {
            "name": rows[0]["name"],
            "image_url": media_url(image),
            "is_alcohol": is_alcohol,
            "warning": ALCOHOL_WARNING if is_alcohol else None,
        },
        "stores": stores,
        "checked_at": datetime.now(CHILE).isoformat(timespec="seconds"),
    }
