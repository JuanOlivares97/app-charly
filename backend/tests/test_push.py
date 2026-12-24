"""Push: campañas de Odoo, novedades, avance de misiones, ofertas programadas y movimientos de saldo."""

from datetime import timedelta

import httpx
import pytest
from sqlalchemy import select

from app.api import missions as missions_api
from app.core.config import get_settings
from app.models import Customer, Device, Notification
from app.odoo.client import OdooError
from app.services import news, sync
from app.services.catalog_rules import chile_now
from app.services.push import PushService
from tests.test_missions import db, login, mission, progress
from tests.test_stock import promo


@pytest.fixture(autouse=True)
def setup(monkeypatch, tmp_path):
    monkeypatch.setattr(get_settings(), "media_dir", tmp_path)
    monkeypatch.setattr(get_settings(), "push_dry_run", True)
    missions_api.clear_cache()
    yield
    missions_api.clear_cache()


@pytest.fixture()
def customer(client):
    """Cliente con un teléfono que aceptó las ofertas. Devuelve su id en Odoo."""
    headers, partner = login(client)
    client.post("/devices", json={"expo_token": "ExponentPushToken[abc]", "platform": "ios"}, headers=headers)
    client.patch("/me/preferences", json={"push_offers_opt_in": True}, headers=headers)
    return partner


def sent(kind=None):
    rows = db().scalars(select(Notification).order_by(Notification.id)).all()
    return [n for n in rows if not kind or n.kind == kind]


def campaign(partner, **kw):
    return {"id": 7, "title": "Hoy 2x1", "body": "Solo por hoy", "deep_link": "supercharly://ofertas",
            "adults_only": False, "partner_ids": [partner, 9999], **kw}


def test_campaign_once_with_results(client, fake_odoo, customer):
    fake_odoo.pushes = [campaign(customer)]
    news.send_campaigns(db(), fake_odoo)
    fake_odoo.pushes = [campaign(customer)]  # el servidor se reinició antes de cerrarla
    news.send_campaigns(db(), fake_odoo)
    n, = sent()
    assert (n.kind, n.title, n.category, n.status, n.campaign_id) == ("campaign", "Hoy 2x1", "marketing", "dry_run", "odoo-7")
    result = {"sent": 1, "no_device": 0, "failed": 0, "opened": 0, "no_consent": 0}
    assert fake_odoo.push_results == [(7, result, True)] * 2
    session = db()
    session.get(Notification, n.id).opened_at = chile_now()
    session.commit()
    news.report_results(db(), fake_odoo)
    assert fake_odoo.push_results[-1] == (7, {"sent": 1, "no_device": 0, "failed": 0, "opened": 1}, False)


def test_campaign_respects_consent_and_age(client, fake_odoo, customer):
    session = db()
    c = session.scalars(select(Customer)).one()
    c.push_offers_opt_in = False
    session.commit()
    fake_odoo.pushes = [campaign(customer)]
    news.send_campaigns(db(), fake_odoo)
    assert not sent() and fake_odoo.push_results[-1][1]["no_consent"] == 1
    c.push_offers_opt_in, c.birthdate = True, chile_now().date() - timedelta(days=16 * 365)
    session.commit()
    fake_odoo.promotions = [promo(5, [1], category_paths=["Súper Charly / Cervezas"])]
    sync.sync_offers(db(), fake_odoo, notify=False)
    fake_odoo.pushes = [campaign(customer, id=8, adults_only=True),
                        campaign(customer, id=9, deep_link="supercharly://ofertas/5")]
    news.send_campaigns(db(), fake_odoo)
    assert not sent()


def test_cancelled_campaign_is_not_sent(client, fake_odoo, customer, monkeypatch):
    real = fake_odoo.api
    monkeypatch.setattr(fake_odoo, "api", lambda m, *a: False if m == "push_start" else real(m, *a))
    fake_odoo.pushes = [campaign(customer)]
    news.send_campaigns(db(), fake_odoo)
    assert not sent()


def test_old_odoo_module(client, fake_odoo, monkeypatch):
    def old(method, *args):
        raise OdooError("no existe")
    monkeypatch.setattr(fake_odoo, "api", old)
    assert news.send_campaigns(db(), fake_odoo) == news.notify_news(db(), fake_odoo) == 0


def test_batches_and_expo_errors(client, monkeypatch, customer):
    monkeypatch.setattr(get_settings(), "push_dry_run", False)
    session = db()
    first = session.scalars(select(Customer)).one()
    skip = {"id", "odoo_partner_id", "rut", "email", "customer_code"}
    base = {c.name: getattr(first, c.name) for c in Customer.__table__.columns if c.name not in skip}
    for i in range(149):
        extra = Customer(**base, rut=str(i), email=f"{i}@x.cl", odoo_partner_id=1000 + i)
        session.add(extra)
        session.flush()
        session.add(Device(customer_id=extra.id, expo_token=f"token-{i}", platform="ios"))
    session.commit()
    sizes = []

    def expo(request):
        import json
        items = json.loads(request.content)
        sizes.append(len(items))
        return httpx.Response(200, json={"data": [
            {"status": "error", "message": "no registrado", "details": {"error": "DeviceNotRegistered"}}
            if m["to"] == "token-5" else {"status": "ok"} for m in items]})

    push = PushService(session, http=httpx.Client(transport=httpx.MockTransport(expo)))
    everyone = session.scalars(select(Customer)).all()
    assert push.notify_many(everyone, kind="campaign", title="t", body="b", dedupe_key="x") == 150
    assert sizes == [100, 50]
    assert sorted({n.status for n in sent()}) == ["error", "sent"] and sum(n.status == "error" for n in sent()) == 1
    assert [d.expo_token for d in db().scalars(select(Device).where(Device.is_active.is_(False)))] == ["token-5"]


def test_news(client, fake_odoo, customer):
    fake_odoo.audience = [customer]
    m = {**mission(id=1), "adults_only": False}
    coupon = {"id": 3, "name": "$1.000 de descuento", "description": "En compras sobre $10.000", "points_cost": 1000,
              "adults_only": True}
    fake_odoo.news = {"missions": [m], "coupons": []}
    news.notify_news(db(), fake_odoo)
    assert not sent()  # ya estaba publicada al activar los avisos
    tiers = [{"target": 2, "points": 100}, {"target": 4, "points": 400}]
    fake_odoo.news = {"missions": [m, {**m, "id": 2, "prizes": tiers}], "coupons": [coupon]}
    news.notify_news(db(), fake_odoo)
    news.notify_news(db(), fake_odoo)
    assert [(n.kind, n.title, n.body, n.deep_link) for n in sent()] == [
        ("mission_new", "Nueva misión: Ven 4 veces", "Haz 4 compras. Gana hasta $500 de saldo.", "supercharly://misiones/2"),
        ("coupon_new", "Nuevo cupón: $1.000 de descuento",
         "Canjéalo con $1.000 de tu saldo. En compras sobre $10.000 · Beber con moderación", "supercharly://cupones"),
    ]


def buy(fake_odoo, partner, move_id, **kw):
    session = db()
    if not sync.get_state(session, "last_point_move_id"):
        sync.set_state(session, "last_point_move_id", "1")
        session.commit()
    fake_odoo.moves = [{"id": move_id, "partner_id": partner, "type": "earn", "points": 5, "name": "Compra de $5.000",
                        "store": "Súper Charly", "company_id": 9, "amount": 5000, **kw}]
    sync.poll_point_moves(session, fake_odoo)


def test_mission_near_once(client, fake_odoo, customer):
    fake_odoo.missions, fake_odoo.progress[customer] = [mission()], [progress(value=2)]
    buy(fake_odoo, customer, 11)
    assert not sent("mission_near")
    fake_odoo.progress[customer] = [progress(value=3)]
    buy(fake_odoo, customer, 12)
    buy(fake_odoo, customer, 13)
    n, = sent("mission_near")
    assert n.body == "Ven 4 veces: te falta 1 compra para ganar $1.000."
    assert len(sent("points_earn")) == 3


def test_mission_completed_without_points(client, fake_odoo, customer):
    fake_odoo.missions = [mission()]
    fake_odoo.progress[customer] = [progress(value=4, completed=True, awards=[{"target": 4, "points": 0}])]
    buy(fake_odoo, customer, 11)
    buy(fake_odoo, customer, 12)
    n, = sent("mission")
    assert n.title == "¡Misión completada!" and "tope" in n.body
    fake_odoo.progress[customer] = [progress(id=1, ends_on="2027-03-01", completed=True, awards=[{"target": 4, "points": 9}])]
    buy(fake_odoo, customer, 13)
    assert len(sent("mission")) == 1  # con puntos, lo avisa su movimiento


@pytest.mark.parametrize("kw,title", [
    ({"type": "welcome", "points": 1000}, "Te regalamos $1.000 de saldo"),
    ({"type": "bonus", "points": 500}, "Te regalamos $500 de saldo"),
    ({"type": "refund", "points": -5}, "Descontamos $5 de tu saldo"),
    ({"type": "adjust", "points": -20}, "Ajustamos tu saldo"),
    ({"type": "coupon", "points": -1000}, None),
])
def test_move_texts(client, fake_odoo, customer, kw, title):
    buy(fake_odoo, customer, 11, **kw)
    assert [n.title for n in sent()] == ([title] if title else [])


def test_scheduled_and_restocked_offers(client, fake_odoo, customer, monkeypatch):
    today = chile_now().date()
    later = str(today + timedelta(days=3))
    old = [promo(1, [1]), promo(2, [1], in_stock=False)]
    scheduled = promo(3, [1], date_type="range", date_from=later, date_to=None)
    fake_odoo.promotions = [*old, scheduled]
    sync.sync_offers(db(), fake_odoo)
    fake_odoo.promotions = [*old, scheduled, promo(4, [1], in_stock=False)]
    sync.sync_offers(db(), fake_odoo)
    assert not sent()
    scheduled["date_from"] = str(today)  # llegó el día
    fake_odoo.promotions[3] = promo(4, [1], in_stock=True)  # llegó mercadería
    monkeypatch.setattr(sync, "can_notify_now", lambda: False)
    sync.sync_offers(db(), fake_odoo)
    assert not sent()  # de noche espera
    monkeypatch.setattr(sync, "can_notify_now", lambda: True)
    sync.sync_offers(db(), fake_odoo)
    sync.sync_offers(db(), fake_odoo)
    assert [n.deep_link for n in sent()] == ["supercharly://ofertas/3", "supercharly://ofertas/4"]


def test_many_offers_are_grouped(client, fake_odoo, customer):
    sync.sync_offers(db(), fake_odoo)
    fake_odoo.promotions = [promo(i, [1]) for i in range(1, 6)]
    sync.sync_offers(db(), fake_odoo)
    n, = sent()
    assert (n.title, n.body) == ("5 ofertas nuevas", "Oferta 1, Oferta 2, Oferta 3…")
