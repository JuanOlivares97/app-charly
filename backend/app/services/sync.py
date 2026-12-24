"""Copias periódicas desde Odoo y alertas push de la v1.

- sync_stores / sync_catalog / sync_offers: copia locales, productos (con fotos) y ofertas.
- notify_pending_offers: avisa cada oferta una vez, cuando parte y tiene stock.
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
    chile_now,
    clp,
    is_alcohol_path,
    is_tobacco_path,
    offer_is_current,
    offer_labels,
    plain,
)
from app.services.image_bg import remove_flat_background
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


# Sube al cambiar cómo se procesan las fotos de productos: cambia el nombre del
# archivo (y su URL), así la app no sigue mostrando la versión vieja de su caché.
IMAGE_VERSION = 2
_CLEAN_FOLDERS = ("products", "offers")


def _store_image(key, raw: bytes, folder: str, remove_bg: bool) -> str:
    if remove_bg:
        raw = remove_flat_background(raw) or raw
    ext = "png" if raw[:4] == b"\x89PNG" else "webp" if raw[8:12] == b"WEBP" else "svg" if raw.lstrip()[:1] == b"<" else "jpg"
    directory = get_settings().media_dir / folder
    directory.mkdir(parents=True, exist_ok=True)
    name = f"{key}-v{IMAGE_VERSION}.{ext}" if remove_bg else f"{key}.{ext}"
    (directory / name).write_bytes(raw)
    return f"{folder}/{name}"


def _save_image(key, b64: str | None, folder: str = "products", remove_bg: bool | None = None) -> str | None:
    """Guarda la foto que entrega Odoo. Las de productos y ofertas quedan sin fondo (services/image_bg)."""
    if not b64:
        return None
    if remove_bg is None:
        remove_bg = folder in _CLEAN_FOLDERS
    return _store_image(key, base64.b64decode(b64), folder, remove_bg)


def upgrade_images(db: Session) -> int:
    """Vuelve a procesar las fotos ya guardadas cuando cambia IMAGE_VERSION (una sola vez).

    Trabaja con los archivos que ya están en el backend, sin pedirle nada a Odoo. Si falta
    un archivo, deja la foto vacía y la próxima sincronización la vuelve a bajar.
    """
    if get_state(db, "images_version") == str(IMAGE_VERSION):
        return 0
    media = get_settings().media_dir
    rows = [
        *db.scalars(select(Product).where(Product.image_path.is_not(None))),
        *db.scalars(select(Offer).where(Offer.image_path.is_not(None))),
    ]
    moved: dict[str, str | None] = {}  # una oferta puede usar la misma foto que su producto
    for row in rows:
        old = row.image_path
        if old not in moved:
            folder, _, name = old.partition("/")
            path = media / old
            if folder not in _CLEAN_FOLDERS or f"-v{IMAGE_VERSION}." in name:
                moved[old] = old
            elif not path.is_file():
                moved[old] = None
            else:
                try:
                    moved[old] = _store_image(name.rsplit(".", 1)[0].split("-v")[0], path.read_bytes(), folder, True)
                except Exception:
                    log.exception("No se pudo procesar la foto %s", old)
                    moved[old] = old
        row.image_path = moved[old]
    set_state(db, "images_version", str(IMAGE_VERSION))
    db.commit()
    for old, new in moved.items():
        if new != old:
            (media / old).unlink(missing_ok=True)
    changed = sum(1 for old, new in moved.items() if new != old)
    log.info("Fotos: %s procesadas sin fondo (versión %s)", changed, IMAGE_VERSION)
    return changed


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
            prod.in_stock = r.get("in_stock", True)  # el módulo de Odoo anterior a 1.7.0 no lo envía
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
    need_art: dict[int, str] = {}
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
        in_stock = p.get("in_stock", True)
        offer.active = in_stock and (offer_is_current(p) or (p.get("date_type") == "range" and bool(p.get("date_from"))))
        img_pid = p.get("image_product_id")
        if img_pid and (is_new or not offer.image_path):
            prod = db.get(Product, img_pid)
            if prod and prod.image_path:
                offer.image_path = prod.image_path
            else:
                images = odoo.api("product_images", [img_pid], 512)
                offer.image_path = _save_image(p["id"], images.get(str(img_pid)) or images.get(img_pid), "offers")
        stamp = p.get("app_image_stamp")
        if not stamp:
            offer.art_path = None
        elif not (offer.art_path or "").startswith(f"offer-art/{p['id']}-{stamp}."):
            need_art[p["id"]] = stamp
        db.add(offer)
        seen.add(p["id"])
    if need_art:
        db.flush()
        images = odoo.api("promotion_images", list(need_art))
        for oid, stamp in need_art.items():  # diseño del encargado: se muestra tal cual, sin quitarle el fondo
            db.get(Offer, oid).art_path = _save_image(f"{oid}-{stamp}", images.get(str(oid)), "offer-art")
    gone = set(existing) - seen
    if gone:
        db.execute(delete(Offer).where(Offer.id.in_(gone)))
    db.commit()
    set_state(db, "offers_synced_at", utcnow().isoformat())
    db.commit()
    if notify:
        notify_pending_offers(db)
    return len(seen)


def can_notify_now() -> bool:
    """Las ofertas, misiones y cupones se avisan de 9:00 a 21:00; lo que aparece de noche sale a las 9."""
    s = get_settings()
    return s.push_from_hour <= chile_now().hour < s.push_to_hour


GROUP_OFFERS_FROM = 3  # desde esta cantidad va un solo aviso con todas


def notify_pending_offers(db: Session) -> None:
    """Avisa las ofertas vigentes y con stock que aún no se avisan. Sirve igual para una
    recién creada, una programada que parte hoy o una a la que le llegó mercadería."""
    pending = db.scalars(select(Offer).where(Offer.notified_at.is_(None))).all()
    if get_state(db, "offers_notify_ready") is None:
        # Primera vez: no avisar lo que ya estaba publicado, solo lo que parte después
        today = chile_now().date().isoformat()
        for offer in pending:
            if not (offer.date_from and offer.date_from > today):
                offer.notified_at = utcnow()
        set_state(db, "offers_notify_ready", "1")
        db.commit()
        return
    offers = [o for o in pending if o.active and offer_is_current(o.raw)]
    if offers and can_notify_now():
        notify_new_offers(db, offers)


def notify_new_offers(db: Session, offers: list[Offer]) -> None:
    push = PushService(db)
    customers = db.scalars(select(Customer).where(Customer.is_active.is_(True), Customer.push_offers_opt_in.is_(True))).all()
    if len(offers) >= GROUP_OFFERS_FROM:
        ids = sorted(o.id for o in offers)
        for adult in (True, False):
            visible = [o for o in offers if adult or not o.is_alcohol]
            if not visible:
                continue
            names = ", ".join(o.name for o in visible[:3]) + ("…" if len(visible) > 3 else "")
            if any(o.is_alcohol for o in visible):
                names += " · Beber con moderación"
            title = f"{len(visible)} ofertas nuevas" if len(visible) > 1 else "Hay una oferta nueva"
            push.notify_many([c for c in customers if c.is_adult == adult], kind="new_offer", title=title,
                             body=names[:500], deep_link="supercharly://ofertas", data={"offer_ids": ids[:50]},
                             dedupe_key=f"offers:{ids[0]}-{ids[-1]}-{len(ids)}:{chile_now().date()}")
    else:
        for offer in offers:
            targets = [c for c in customers if c.is_adult or not offer.is_alcohol]
            title = f"Nueva oferta en {offer.store_name}"
            body = f"{offer.name}: {offer.price_label}" + (f" {offer.detail_label}" if offer.detail_label else "")
            if offer.is_alcohol:
                body += " · Beber con moderación"
            push.notify_many(targets, kind="new_offer", title=title[:120], body=body[:500],
                             deep_link=f"supercharly://ofertas/{offer.id}", data={"offer_id": offer.id},
                             dedupe_key=f"offer:{offer.id}")
    for offer in offers:
        offer.notified_at = utcnow()
    db.commit()


def _move_text(m: dict) -> tuple[str, str] | None:
    """Título y texto del aviso de un movimiento. None: no se avisa (ej. un cupón que canjeó él mismo)."""
    amount, store = clp(abs(int(m["points"]))), m["store"]
    match m["type"]:
        case "earn":
            return f"Sumaste {amount} de saldo", f"{m['name']} en {store or 'Súper Charly'}. ¡Gracias por identificarte!"
        case "redeem":
            return f"Usaste {amount} de saldo", f"En {store or 'caja'}."
        case "expire":
            return "Tu saldo venció", f"Se vencieron {amount} por no usarlos en 6 meses."
        case "welcome":
            return f"Te regalamos {amount} de saldo", "Es tu bono de bienvenida. Úsalo en tu próxima compra."
        case "bonus":
            return f"Te regalamos {amount} de saldo", f"{m['name'] or 'Puntos extra'}. Ya están en tu billetera."
        case "refund":
            return f"Descontamos {amount} de tu saldo", f"Por la devolución de una compra en {store or 'Súper Charly'}."
        case "adjust":
            verb = "Sumamos" if m["points"] > 0 else "Descontamos"
            return "Ajustamos tu saldo", f"{verb} {amount}. {m['name'] or ''}".strip()
    return None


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
    buyers: dict[int, Customer] = {}
    for m in moves:
        customer = by_partner.get(m["partner_id"])
        if customer and m.get("mission"):
            from app.api import missions

            missions.forget_partner(m["partner_id"])
            _notify_mission(push, customer, m)
            continue
        text = _move_text(m) if customer and int(m["points"]) else None
        if text:
            title, body = text
            push.notify(customer, kind=f"points_{m['type']}", title=title, body=body,
                        deep_link="supercharly://billetera", data={"move_id": m["id"]}, dedupe_key=f"move:{m['id']}")
            if m["type"] == "earn":
                from app.models import Event
                db.add(Event(customer_id=customer.id, type="purchase", data={"amount": m["amount"], "store_id": m["company_id"], "points": m["points"]}))
                db.commit()
                buyers[customer.id] = customer
    set_state(db, "last_point_move_id", str(moves[-1]["id"]))
    db.commit()
    from app.services.news import notify_mission_progress

    for customer in buyers.values():
        notify_mission_progress(db, customer)
    return len(moves)


def _notify_mission(push: PushService, customer: Customer, move: dict) -> None:
    mission, amount = move["mission"], clp(abs(int(move["points"])))
    title = "¡Misión completada!" if mission["completed"] else "¡Ganaste un premio de tu misión!"
    push.notify(customer, kind="mission", title=title, body=f"{mission['title']}: sumaste {amount} a tu saldo.",
                deep_link=f"supercharly://misiones/{mission['id']}",
                data={"move_id": move["id"], "mission_id": mission["id"]}, dedupe_key=f"move:{move['id']}")


def remind_expiring_coupons(db: Session, odoo: OdooClient, days: int = 3) -> int:
    if not can_notify_now():
        return 0
    push = PushService(db)
    limit = chile_now().date() + timedelta(days=days)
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
