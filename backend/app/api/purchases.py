"""Historial de compras de caja (docs/api-historial-compras.md).

Odoo comparte el servidor, así que: páginas chicas, detalle solo al abrir una
compra, la lista en caché un minuto y el detalle guardado en Postgres.
"""

import threading
import time
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import odoo_call
from app.api.wallet import _partner
from app.core.db import get_db, utcnow
from app.core.security import current_customer
from app.models import Customer, PurchaseDetailCache

router = APIRouter(tags=["compras"])

LIST_TTL = 60  # segundos
DETAIL_TTL = timedelta(days=30)
_MAX_ENTRIES = 5000

_list_cache: dict[tuple, tuple[float, dict]] = {}
_lock = threading.Lock()


def _cached_page(key: tuple, fetch) -> dict:
    now = time.monotonic()
    with _lock:
        hit = _list_cache.get(key)
        if hit and hit[0] > now:
            return hit[1]
    data = fetch()
    with _lock:
        if len(_list_cache) >= _MAX_ENTRIES:
            for k in [k for k, v in _list_cache.items() if v[0] <= now] or list(_list_cache)[: _MAX_ENTRIES // 10]:
                _list_cache.pop(k, None)
        _list_cache[key] = (now + LIST_TTL, data)
    return data


def clear_list_cache() -> None:
    with _lock:
        _list_cache.clear()


@router.get("/purchases")
def purchases(
    response: Response,
    cursor: str | None = None,
    limit: int = Query(20, ge=1, le=30),
    customer: Customer = Depends(current_customer),
):
    partner_id = _partner(customer)
    try:
        before_id = int(cursor) if cursor else 0
    except ValueError:
        raise HTTPException(400, "Cursor inválido")
    raw = _cached_page(
        (customer.id, before_id, limit), lambda: odoo_call("purchases", partner_id, before_id, limit)
    )
    response.headers["Cache-Control"] = f"private, max-age={LIST_TTL}"
    nxt = raw.get("next_before_id")
    return {"items": raw["items"], "next_cursor": str(nxt) if nxt else None, "months": raw["months"]}


@router.get("/purchases/{order_id}")
def purchase_detail(
    order_id: int,
    response: Response,
    customer: Customer = Depends(current_customer),
    db: Session = Depends(get_db),
):
    partner_id = _partner(customer)
    row = db.scalar(
        select(PurchaseDetailCache).where(
            PurchaseDetailCache.customer_id == customer.id, PurchaseDetailCache.order_id == order_id
        )
    )
    created = row.created_at if row else None
    if created and created.tzinfo is None:  # SQLite en los tests
        created = created.replace(tzinfo=utcnow().tzinfo)
    if row and created > utcnow() - DETAIL_TTL:
        data = row.data
    else:
        try:
            data = odoo_call("purchase_detail", partner_id, order_id)
        except HTTPException as exc:
            if exc.status_code == 400:  # "Compra no encontrada" (no existe, no es suya o es muy antigua)
                raise HTTPException(404, exc.detail)
            raise
        if row:
            row.data, row.created_at = data, utcnow()
        else:
            db.add(PurchaseDetailCache(customer_id=customer.id, order_id=order_id, data=data))
        db.commit()
    response.headers["Cache-Control"] = "private, max-age=86400"
    return data
