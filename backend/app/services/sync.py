"""Copias periódicas desde Odoo y alertas push de la v1.

- sync_stores / sync_catalog / sync_offers: copia locales, productos (con fotos) y ofertas.
- poll_point_moves: lee los movimientos nuevos de Charly Points y avisa "Sumaste $23".
- remind_expiring_coupons: avisa los cupones que vencen en 3 días.
"""

import base64
import logging
from datetime import date, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import utcnow
from app.models import AppCategory, Customer, Offer, Product, Store, SyncState
from app.odoo.client import OdooClient
from app.services.catalog_rules import (
    DEFAULT_CATEGORIES,
    clp,
    is_alcohol_path,
    is_tobacco_path,
    offer_is_current,
    offer_labels,
    plain,
)
from app.services.push import PushService

log = logging.getLogger("sync")


def get_state(db: Session, key: str, default: str | None = None) -> str | None:
    row = db.get(SyncState, key)
    return row.value if row else default


def set_state(db: Session, key: str, value: str) -> None:
    row = db.get(SyncState, key) or SyncState(key=key)
    row.value = value
    db.merge(row)


def seed_categories(db: Session) -> None:
    if db.scalar(select(AppCategory.id).limit(1)):
        return
    for cat in DEFAULT_CATEGORIES:
        db.add(AppCategory(**cat))
    db.commit()


def _save_image(product_id: int, b64: str | None, folder: str = "products") -> str | None:
    if not b64:
        return None
    raw = base64.b64decode(b64)
    ext = "png" if raw[:4] == b"\x89PNG" else "webp" if raw[8:12] == b"WEBP" else "svg" if raw.lstrip()[:1] == b"<" else "jpg"
    directory = get_settings().media_dir / folder
    directory.mkdir(parents=True, exist_ok=True)
    name = f"{product_id}.{ext}"
    (directory / name).write_bytes(raw)
    return f"{folder}/{name}"


def sync_stores(db: Session, odoo: OdooClient) -> int:
    stores = odoo.api("stores")
    seen = set()
    for s in stores:
        kind = "bomba" if "bomba" in plain(s["name"]) or "industries" in plain(s["legal_name"]) else "super"
        db.merge(Store(id=s["company_id"], name=s["name"], street=s["street"], phone=s["phone"],
                       email=s["email"], hours=s["hours"], kind=kind))
        seen.add(s["company_id"])
    db.execute(delete(Store).where(Store.id.not_in(seen)))
    db.commit()
    return len(stores)


def _category_for(path: str, categories: list[AppCategory]) -> AppCategory | None:
    for cat in categories:
        if any(path == p or path.startswith(p + " /") for p in cat.odoo_prefixes):
            return cat
    return None


def sync_catalog(db: Session, odoo: OdooClient, with_images: bool = True) -> int:
    seed_categories(db)
    categories = db.scalars(select(AppCategory).where(AppCategory.active.is_(True)).order_by(AppCategory.sequence)).all()
    prefixes = sorted({p for c in categories for p in c.odoo_prefixes})
    existing = {p.id: p for p in db.scalars(select(Product)).all()}
    seen: set[int] = set()
    need_images: list[int] = []
    offset, page = 0, 1000
    while True:
        rows = odoo.api("catalog", offset, page, prefixes)
        for r in rows:
            if r["is_tobacco"] or is_tobacco_path(r["category"]):
                continue  # Ley 19.419: tabaco fuera de la app
            cat = _category_for(r["category"], categories)
            prod = existing.get(r["id"]) or Product(id=r["id"])
            changed = prod.odoo_write_date != r["write_date"]
            prod.name = r["name"]
            prod.search_name = plain(r["name"])
            prod.barcode = r["barcode"] or None
            prod.price = r["price"]
            prod.odoo_category = r["category"]
            prod.category_slug = cat.slug if cat else None
            prod.store_id = r["company_id"]
            prod.is_alcohol = bool((cat and cat.adults_only) or is_alcohol_path(r["category"]) or r["age_restricted"])
            prod.odoo_write_date = r["write_date"]
            if r["has_image"] and (changed or not prod.image_path):
                need_images.append(r["id"])
            if not r["has_image"]:
                prod.image_path = None
            db.add(prod)
            seen.add(r["id"])
        if len(rows) < page:
            break
        offset += page
    gone = set(existing) - seen
    if gone:
        db.execute(delete(Product).where(Product.id.in_(gone)))
    db.commit()
    if with_images:
        for i in range(0, len(need_images), 50):
            chunk = need_images[i : i + 50]
            images = odoo.api("product_images", chunk, 512)
            for pid in chunk:
                prod = db.get(Product, pid)
                if prod:
                    prod.image_path = _save_image(pid, images.get(str(pid)) or images.get(pid))
            db.commit()
    set_state(db, "catalog_synced_at", utcnow().isoformat())
    db.commit()
    log.info("Catálogo: %s productos (%s fotos nuevas, %s eliminados)", len(seen), len(need_images), len(gone))
    return len(seen)


def sync_offers(db: Session, odoo: OdooClient, notify: bool = True) -> int:
    promos = odoo.api("promotions")
    existing = {o.id: o for o in db.scalars(select(Offer)).all()}
    seen = set()
    new_offers: list[Offer] = []
    for p in promos:
        if p.get("has_tobacco"):
            continue
        price, detail = offer_labels(p)
        offer = existing.get(p["id"])
        is_new = offer is None
        offer = offer or Offer(id=p["id"])
        offer.name = p["name"]
        offer.store_id = p["company_id"]
        offer.store_name = p["store"]
        offer.promo_type = p["promo_type"]
        offer.price_label, offer.detail_label = price, detail
        offer.date_from = p.get("date_from") or None
        offer.date_to = p.get("date_to") or p.get("date_specific") or None
        offer.weekdays = p.get("weekdays") or []
        offer.is_alcohol = any(is_alcohol_path(c) for c in p.get("category_paths", []))
        offer.raw = p
        offer.active = offer_is_current(p) or (p.get("date_type") == "range" and bool(p.get("date_from")))
        img_pid = p.get("image_product_id")
        if img_pid and (is_new or not offer.image_path):
            prod = db.get(Product, img_pid)
            if prod and prod.image_path:
                offer.image_path = prod.image_path
            else:
                images = odoo.api("product_images", [img_pid], 512)
                offer.image_path = _save_image(p["id"], images.get(str(img_pid)) or images.get(img_pid), "offers")
        db.add(offer)
        seen.add(p["id"])
        if is_new and offer_is_current(p):
            new_offers.append(offer)
    gone = set(existing) - seen
    if gone:
        db.execute(delete(Offer).where(Offer.id.in_(gone)))
    db.commit()
    first_run = get_state(db, "offers_synced_at") is None
    set_state(db, "offers_synced_at", utcnow().isoformat())
    db.commit()
    if notify and not first_run and new_offers:
        notify_new_offers(db, new_offers)
    return len(seen)


def notify_new_offers(db: Session, offers: list[Offer]) -> None:
    push = PushService(db)
    customers = db.scalars(select(Customer).where(Customer.is_active.is_(True), Customer.push_offers_opt_in.is_(True))).all()
    for offer in offers:
        targets = [c for c in customers if c.is_adult or not offer.is_alcohol]
        title = f"Nueva oferta en {offer.store_name}"
        body = f"{offer.name}: {offer.price_label}" + (f" {offer.detail_label}" if offer.detail_label else "")
        if offer.is_alcohol:
            body += " · Beber con moderación"
        push.notify_many(targets, kind="new_offer", title=title, body=body[:500],
                         deep_link=f"supercharly://ofertas/{offer.id}", data={"offer_id": offer.id},
                         dedupe_key=f"offer:{offer.id}")
        offer.notified_at = utcnow()
    db.commit()


def poll_point_moves(db: Session, odoo: OdooClient) -> int:
    last_id = int(get_state(db, "last_point_move_id", "0") or 0)
    if last_id == 0:
        # Primera vez: no avisar el historial, solo partir desde el último
        moves = odoo.api("moves_since", 0, 100000)
        set_state(db, "last_point_move_id", str(max((m["id"] for m in moves), default=0)))
        db.commit()
        return 0
    moves = odoo.api("moves_since", last_id, 500)
    if not moves:
        return 0
    by_partner = {c.odoo_partner_id: c for c in db.scalars(
        select(Customer).where(Customer.odoo_partner_id.in_({m["partner_id"] for m in moves}))
    ).all()}
    push = PushService(db)
    for m in moves:
        customer = by_partner.get(m["partner_id"])
        if customer and m["type"] in ("earn", "redeem", "expire"):
            pts = abs(int(m["points"]))
            if m["type"] == "earn":
                title, body = f"Sumaste {clp(pts)} de saldo", f"{m['name']} en {m['store'] or 'Súper Charly'}. ¡Gracias por identificarte!"
            elif m["type"] == "redeem":
                title, body = f"Usaste {clp(pts)} de saldo", f"En {m['store'] or 'caja'}."
            else:
                title, body = "Tu saldo venció", f"Se vencieron {clp(pts)} por no usarlos en 6 meses."
            push.notify(customer, kind=f"points_{m['type']}", title=title, body=body,
                        deep_link="supercharly://billetera", data={"move_id": m["id"]}, dedupe_key=f"move:{m['id']}")
            if m["type"] == "earn":
                from app.models import Event
                db.add(Event(customer_id=customer.id, type="purchase", data={"amount": m["amount"], "store_id": m["company_id"], "points": m["points"]}))
                db.commit()
    set_state(db, "last_point_move_id", str(moves[-1]["id"]))
    db.commit()
    return len(moves)


def remind_expiring_coupons(db: Session, odoo: OdooClient, days: int = 3) -> int:
    push = PushService(db)
    limit = date.today() + timedelta(days=days)
    count = 0
    for customer in db.scalars(select(Customer).where(Customer.is_active.is_(True), Customer.odoo_partner_id.is_not(None))).all():
        try:
            data = odoo.api("coupons", customer.odoo_partner_id)
        except Exception:
            continue
        for c in data["mine"]:
            if c["expires_on"] and date.fromisoformat(c["expires_on"]) <= limit:
                n = push.notify(customer, kind="coupon_expiring", title="Tu cupón vence pronto",
                                body=f"{c['name']} vence el {c['expires_on'][8:10]}/{c['expires_on'][5:7]}. Úsalo identificándote en caja.",
                                deep_link="supercharly://cupones", data={"coupon_id": c["id"]}, dedupe_key=f"coupon_exp:{c['id']}")
                count += bool(n)
    return count
