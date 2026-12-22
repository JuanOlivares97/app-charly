"""Productos sin stock: no salen en el catálogo, las búsquedas ni las ofertas; el consultor sí responde."""

import pytest
from sqlalchemy import select

from app.core.db import get_db
from app.main import app
from app.models import Customer, Notification, Offer, Product
from app.services.sync import sync_catalog, sync_offers
from tests.test_missions import login


def db():
    return next(app.dependency_overrides[get_db]())


def row(pid, name, **kw):
    return {"id": pid, "name": name, "barcode": f"780{pid}", "price": 1000, "category": "Súper Charly / Bebidas",
            "company_id": 9, "is_tobacco": False, "age_restricted": False, "has_image": True,
            "write_date": "2026-12-01 10:00:00", **kw}


def promo(pid, product_ids, **kw):
    return {"id": pid, "name": f"Oferta {pid}", "company_id": 9, "store": "Súper Charly", "promo_type": "cantidad",
            "operation": "porcentaje", "min_qty": 1, "reward_qty": 10, "category_paths": [], "date_type": "always",
            "product_ids": product_ids, "sample_products": [], **kw}


@pytest.fixture()
def catalog(fake_odoo, monkeypatch, tmp_path):
    """Catálogo que entrega Odoo; se puede cambiar entre sincronizaciones."""
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "media_dir", tmp_path)
    rows = []
    original = fake_odoo.api
    monkeypatch.setattr(fake_odoo, "api", lambda method, *a: (
        fake_odoo.calls.append(method) or [dict(r) for r in rows]) if method == "catalog" else original(method, *a))
    return rows


def names(client, headers, **params):
    data = client.get("/catalog/products", headers=headers, params=params).json()
    assert data["total"] == len(data["items"])
    return [p["name"] for p in data["items"]]


def test_products_without_stock_are_hidden(client, fake_odoo, catalog):
    headers, _ = login(client)
    catalog += [row(1, "Bebida con stock", in_stock=True), row(2, "Bebida agotada", in_stock=False)]
    sync_catalog(db(), fake_odoo)
    assert names(client, headers) == ["Bebida con stock"]
    assert names(client, headers, category="bebidas", store_id=9) == ["Bebida con stock"]
    assert names(client, headers, q="bebida") == ["Bebida con stock"]
    assert names(client, headers, q="7802") == []  # por código de barras
    counts = {c["slug"]: c["product_count"] for c in client.get("/catalog/categories", headers=headers).json()}
    assert counts["bebidas"] == 1


def test_stock_comes_and_goes(client, fake_odoo, catalog):
    headers, _ = login(client)
    catalog.append(row(1, "Bebida", in_stock=True))
    sync_catalog(db(), fake_odoo)
    image = db().get(Product, 1).image_path
    assert image
    catalog[0]["in_stock"] = False  # el stock no cambia el write_date del producto
    sync_catalog(db(), fake_odoo)
    assert names(client, headers) == []
    catalog[0]["in_stock"] = True
    sync_catalog(db(), fake_odoo)
    assert names(client, headers) == ["Bebida"]
    assert db().get(Product, 1).image_path == image
    assert fake_odoo.calls.count("product_images") == 1  # la foto no se vuelve a bajar


def test_old_odoo_module_hides_nothing(client, fake_odoo, catalog):
    headers, _ = login(client)
    catalog.append(row(1, "Bebida"))
    fake_odoo.promotions = [promo(5, [1])]
    sync_catalog(db(), fake_odoo)
    sync_offers(db(), fake_odoo, notify=False)
    assert names(client, headers) == ["Bebida"]
    assert [o["id"] for o in client.get("/offers", headers=headers).json()] == [5]


def test_offers_without_stock(client, fake_odoo, catalog):
    headers, _ = login(client)
    catalog += [row(i, f"Agotada {i}", in_stock=False) for i in range(1, 71)] + [row(99, "Con stock", in_stock=True)]
    sync_catalog(db(), fake_odoo, with_images=False)
    fake_odoo.promotions = [promo(5, [*range(1, 71), 99], in_stock=True), promo(6, [1, 2], in_stock=False)]
    sync_offers(db(), fake_odoo, notify=False)
    assert [o["id"] for o in client.get("/offers", headers=headers).json()] == [5]
    assert [p["name"] for p in client.get("/offers/5", headers=headers).json()["products"]] == ["Con stock"]
    assert client.get("/offers/6", headers=headers).status_code == 404
    fake_odoo.promotions[1]["in_stock"] = True  # llegó mercadería
    sync_offers(db(), fake_odoo, notify=False)
    assert client.get("/offers/6", headers=headers).status_code == 200


def test_new_offer_without_stock_is_not_notified(client, fake_odoo, catalog, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "push_dry_run", True)
    login(client)
    session = db()
    session.scalars(select(Customer)).one().push_offers_opt_in = True
    session.commit()
    sync_offers(db(), fake_odoo)  # la primera vez nunca avisa
    fake_odoo.promotions = [promo(5, [1], in_stock=True), promo(6, [2], in_stock=False)]
    sync_offers(db(), fake_odoo)
    links = [n.deep_link for n in db().scalars(select(Notification).where(Notification.kind == "new_offer"))]
    assert links == ["supercharly://ofertas/5"]
    assert db().get(Offer, 6).active is False


def test_price_check_ignores_stock(client, fake_odoo, catalog):
    headers, _ = login(client)
    catalog.append(row(10, "Bebida 1,5 L", in_stock=False))
    sync_catalog(db(), fake_odoo)
    r = client.get("/price-check", headers=headers, params={"code": "012345678905"})
    assert r.status_code == 200 and r.json()["product"]["name"] == "Bebida 1,5 L"
    # Si la oferta del producto está oculta, el precio sale igual pero sin enlace a ella
    fake_odoo.promotions = [promo(12, [10], in_stock=False)]
    sync_offers(db(), fake_odoo, notify=False)
    r = client.get("/price-check", headers=headers, params={"code": "012345678905"}).json()
    assert [p["offer_id"] for s in r["stores"] for p in s["promotions"]] == [None]
