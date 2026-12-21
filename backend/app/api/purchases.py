"""Historial de compras de caja (docs/api-historial-compras.md).

Odoo comparte el servidor, así que: páginas chicas, detalle solo al abrir una
compra, la lista en caché un minuto y el detalle guardado en Postgres.
"""

import base64
import io
import re
import threading
import time
from datetime import timedelta
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import odoo_call
from app.api.wallet import _partner
from app.core.db import get_db, utcnow
from app.core.security import current_customer
from app.models import Customer, PurchaseDetailCache, PurchaseDocumentCache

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


def forget_customer(customer_id: int) -> None:
    """Saca de la memoria las páginas de un cliente que eliminó su cuenta."""
    with _lock:
        for key in [k for k in _list_cache if k[0] == customer_id]:
            _list_cache.pop(key, None)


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


# ---------------------------------------------------------------- boleta en PDF
# Odoo arma el PDF con el formato de la boleta (el mismo de la oficina y de la
# consulta pública). Se pide una sola vez por compra y se guarda: una boleta
# emitida no cambia. La imagen PNG es para verla dentro de la app sin visor de PDF.

PNG_WIDTH = 900  # px; la boleta es de rollo de 80 mm


def _render_png(pdf: bytes) -> bytes:
    """Todas las páginas del PDF, una bajo la otra, en un solo PNG."""
    import pypdfium2 as pdfium
    from PIL import Image

    doc = pdfium.PdfDocument(pdf)
    try:
        pages = []
        for page in doc:
            scale = PNG_WIDTH / page.get_width()
            pages.append(page.render(scale=scale).to_pil().convert("RGB"))
            page.close()
    finally:
        doc.close()
    if not pages:
        raise ValueError("PDF sin páginas")
    out = Image.new("RGB", (max(p.width for p in pages), sum(p.height for p in pages)), "white")
    y = 0
    for p in pages:
        out.paste(p, (0, y))
        y += p.height
    buf = io.BytesIO()
    # Una boleta tiene pocos colores (negro, gris y el rojo del SII): con 16 pesa ~4 veces menos
    out.quantize(colors=16, dither=Image.Dither.NONE).save(buf, "PNG", optimize=True)
    return buf.getvalue()


def _document(order_id: int, customer: Customer, db: Session) -> PurchaseDocumentCache:
    partner_id = _partner(customer)
    row = db.scalar(
        select(PurchaseDocumentCache).where(
            PurchaseDocumentCache.customer_id == customer.id, PurchaseDocumentCache.order_id == order_id
        )
    )
    if row:
        return row
    try:
        data = odoo_call("purchase_pdf", partner_id, order_id)
    except HTTPException as exc:
        if exc.status_code == 400:  # no existe, no es suya, es antigua o no tiene boleta
            raise HTTPException(404, exc.detail)
        raise
    pdf = base64.b64decode(data["pdf"])
    row = PurchaseDocumentCache(
        customer_id=customer.id, order_id=order_id, filename=data["filename"][:120], pdf=pdf
    )
    db.add(row)
    db.commit()
    return row


def _disposition(kind: str, filename: str) -> str:
    ascii_name = re.sub(r"[^A-Za-z0-9._-]+", "_", filename) or "boleta.pdf"
    return f"{kind}; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(filename)}"


@router.get("/purchases/{order_id}/boleta.pdf")
def purchase_pdf(
    order_id: int,
    download: bool = False,
    customer: Customer = Depends(current_customer),
    db: Session = Depends(get_db),
):
    row = _document(order_id, customer, db)
    return Response(
        row.pdf,
        media_type="application/pdf",
        headers={
            "Content-Disposition": _disposition("attachment" if download else "inline", row.filename),
            "Cache-Control": "private, max-age=86400",
        },
    )


@router.get("/purchases/{order_id}/boleta.png")
def purchase_png(
    order_id: int,
    customer: Customer = Depends(current_customer),
    db: Session = Depends(get_db),
):
    row = _document(order_id, customer, db)
    if row.png is None:
        try:
            row.png = _render_png(row.pdf)
        except Exception:
            raise HTTPException(502, "No pudimos mostrar la boleta. Descárgala en PDF.")
        db.commit()
    return Response(row.png, media_type="image/png", headers={"Cache-Control": "private, max-age=86400"})
