from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.security import current_customer
from app.models import AppCategory, Customer, Event, Offer, Product, Store
from app.services.catalog_rules import offer_is_current, plain

router = APIRouter(tags=["catálogo y ofertas"])

ALCOHOL_WARNING = "Advertencia: el consumo excesivo de alcohol es dañino para la salud (Ley 21.363)."


def media_url(path: str | None) -> str | None:
    return f"{get_settings().public_base_url.rstrip('/')}/media/{path}" if path else None


def product_payload(p: Product) -> dict:
    return {
        "id": p.id, "name": p.name, "price": round(p.price), "category": p.category_slug,
        "store_id": p.store_id, "image_url": media_url(p.image_path), "is_alcohol": p.is_alcohol,
    }


def offer_payload(o: Offer) -> dict:
    return {
        "id": o.id, "name": o.name, "store_id": o.store_id, "store_name": o.store_name,
        "price_label": o.price_label, "detail_label": o.detail_label, "date_to": o.date_to,
        "image_url": media_url(o.image_path), "art_url": media_url(o.art_path), "is_alcohol": o.is_alcohol,
        "warning": ALCOHOL_WARNING if o.is_alcohol else None,
        "deep_link": f"supercharly://ofertas/{o.id}",
    }


def visible_offers(db: Session, customer: Customer, store_id: int | None = None) -> list[Offer]:
    q = select(Offer).where(Offer.active.is_(True)).order_by(Offer.store_id.desc(), Offer.id)
    if store_id:
        q = q.where(Offer.store_id == store_id)
    if not customer.is_adult:
        q = q.where(Offer.is_alcohol.is_(False))
    return [o for o in db.scalars(q).all() if offer_is_current(o.raw)]


@router.get("/catalog/categories")
def categories(customer: Customer = Depends(current_customer), db: Session = Depends(get_db)):
    q = select(AppCategory).where(AppCategory.active.is_(True)).order_by(AppCategory.sequence)
    if not customer.is_adult:
        q = q.where(AppCategory.adults_only.is_(False))
    counts = dict(db.execute(select(Product.category_slug, func.count()).where(Product.in_stock.is_(True)).group_by(Product.category_slug)).all())
    return [{"slug": c.slug, "name": c.name, "subtitle": c.subtitle, "adults_only": c.adults_only,
             "product_count": counts.get(c.slug, 0)} for c in db.scalars(q).all()]


@router.get("/catalog/products")
def products(
    category: str | None = None,
    q: str | None = Query(default=None, max_length=80),
    store_id: int | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=30, ge=1, le=100),
    customer: Customer = Depends(current_customer),
    db: Session = Depends(get_db),
):
    stmt = select(Product).where(Product.category_slug.is_not(None), Product.in_stock.is_(True))
    if category:
        stmt = stmt.where(Product.category_slug == category)
    if store_id:
        stmt = stmt.where(Product.store_id == store_id)
    if q:
        terms = [t for t in plain(q).split() if t]
        for t in terms:
            stmt = stmt.where(or_(Product.search_name.contains(t), Product.barcode == t))
    if not customer.is_adult:
        stmt = stmt.where(Product.is_alcohol.is_(False))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(Product.image_path.is_(None), Product.name).offset((page - 1) * page_size).limit(page_size)).all()
    if q:
        db.add(Event(customer_id=customer.id, type="search", data={"q": q[:80], "results": total}))
        db.commit()
    return {"total": total, "page": page, "items": [product_payload(p) for p in rows]}


@router.get("/offers")
def offers(store_id: int | None = None, customer: Customer = Depends(current_customer), db: Session = Depends(get_db)):
    return [offer_payload(o) for o in visible_offers(db, customer, store_id)]


@router.get("/offers/{offer_id}")
def offer_detail(offer_id: int, customer: Customer = Depends(current_customer), db: Session = Depends(get_db)):
    o = db.get(Offer, offer_id)
    if not o or not o.active or (o.is_alcohol and not customer.is_adult):
        raise HTTPException(404, "Oferta no disponible")
    ids = o.raw.get("product_ids", [])
    prods = db.scalars(select(Product).where(Product.id.in_(ids), Product.in_stock.is_(True)).limit(60)).all() if ids else []
    if not customer.is_adult:
        prods = [p for p in prods if not p.is_alcohol]
    db.add(Event(customer_id=customer.id, type="view_offer", data={"offer_id": o.id}))
    db.commit()
    data = offer_payload(o)
    data["products"] = [product_payload(p) for p in prods] or [
        {"id": s["id"], "name": s["name"], "price": round(s["price"]), "image_url": None, "is_alcohol": o.is_alcohol}
        for s in o.raw.get("sample_products", [])
    ]
    return data


@router.get("/stores")
def stores(db: Session = Depends(get_db)):
    return [{"id": s.id, "name": s.name, "street": s.street, "phone": s.phone, "email": s.email,
             "hours": s.hours, "kind": s.kind} for s in db.scalars(select(Store).order_by(Store.id.desc())).all()]
