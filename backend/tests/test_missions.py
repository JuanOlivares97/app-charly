from datetime import date, timedelta

import pytest
from sqlalchemy import select

from app.api import missions as missions_api
from app.core.config import get_settings
from app.core.db import get_db
from app.main import app
from app.models import Notification, Offer
from app.services import mission_texts
from app.services.sync import poll_point_moves, set_state, sync_offers
from tests.test_auth_wallet import auth, register

TODAY = date(2027, 2, 10)


@pytest.fixture(autouse=True)
def setup(monkeypatch, tmp_path):
    monkeypatch.setattr(get_settings(), "media_dir", tmp_path)
    monkeypatch.setattr(mission_texts, "today", lambda: TODAY)
    missions_api.clear_cache()
    yield
    missions_api.clear_cache()


def mission(**kw):
    return {"id": 1, "title": "Ven 4 veces", "description": "Compra y gana", "color": "#0E1C97", "image_stamp": None,
            "goal": "orders", "min_amount": 0, "prizes": [{"target": 4, "points": 1000}], "repeat": "once",
            "date_from": None, "date_to": "2027-02-22", "weekdays": [], "stores": [], "products": [], **kw}


def progress(**kw):
    return {"id": 1, "value": 2, "ends_on": "2027-02-22", "completed": False, "awards": [], **kw}


def login(client):
    data = register(client).json()
    return auth(data["access_token"]), 100


def db():
    return next(app.dependency_overrides[get_db]())


def test_list_is_light_and_cached(client, fake_odoo):
    headers, partner = login(client)
    fake_odoo.missions = [mission(min_amount=10000), mission(id=2, title="Otra"), mission(id=3)]
    fake_odoo.progress[partner] = [
        progress(completed=True, value=4, awards=[{"target": 4, "points": 700}]), progress(id=2, value=0)]
    items = client.get("/missions", headers=headers).json()
    # La 3 no la ve este cliente (grupo de control); la completada va al final
    assert [m["id"] for m in items] == [2, 1]
    assert items[0]["hint"] == "Te faltan 4 compras" and items[0]["note"] == "12 días"
    assert items[1]["points"] == 700 and items[1]["hint"] == "Completada, ya están en tu saldo"
    client.get("/missions", headers=headers)
    assert fake_odoo.calls.count("missions") == 1 and fake_odoo.calls.count("mission_progress") == 1


def test_without_missions_asks_nothing_per_customer(client, fake_odoo):
    headers, _ = login(client)
    assert client.get("/missions", headers=headers).json() == []
    assert "mission_progress" not in fake_odoo.calls


def test_requires_login(client):
    assert client.get("/missions").status_code == 401


def test_odoo_down_keeps_last_definitions(client, fake_odoo, monkeypatch):
    headers, partner = login(client)
    fake_odoo.missions = [mission()]
    fake_odoo.progress[partner] = [progress()]
    client.get("/missions", headers=headers)
    missions_api._defs["until"] = 0
    real = missions_api.odoo_call
    monkeypatch.setattr(missions_api, "odoo_call", lambda m, *a: 1 / 0 if m == "missions" else real(m, *a))
    assert len(client.get("/missions", headers=headers).json()) == 1


def test_detail(client, fake_odoo, tmp_path):
    headers, partner = login(client)
    fake_odoo.missions = [mission(image_stamp="abc", min_amount=10000, weekdays=[0, 4, 5], date_from="2027-02-01")]
    fake_odoo.progress[partner] = [progress()]
    d = client.get("/missions/1", headers=headers).json()
    assert d["image_url"].endswith("/media/missions/1-abc.png") and (tmp_path / "missions" / "1-abc.png").exists()
    assert d["rules"][:2] == ["Haz 4 compras de $10.000 o más.", "Cuentan las compras de los lunes, viernes y sábados."]
    assert d["dates"] == "Del 1 de feb al 22 de feb."
    assert d["progress_label"] == "2 de 4 compras" and len(d["entries"]) == 1
    assert client.get("/missions/9", headers=headers).status_code == 404


@pytest.mark.parametrize("m,p,hint,note", [
    ({"prizes": [{"target": 3, "points": 5}]}, {}, "Te falta 1 compra", "12 días"),
    ({"goal": "amount", "prizes": [{"target": 100000, "points": 5}]}, {"value": 84500}, "Te faltan $15.500", "12 días"),
    ({"goal": "product_qty", "prizes": [{"target": 3, "points": 5}]}, {"value": 0.5}, "Te faltan 2,5 unidades", "12 días"),
    ({"prizes": [{"target": 1, "points": 1}, {"target": 3, "points": 5}]}, {"awards": [{"target": 1, "points": 1}]},
     "Te falta 1 compra", "Escalón 2 de 2"),
    ({}, {"ends_on": "2027-02-10"}, "Te faltan 2 compras", "Último día"),
    ({"date_to": None}, {"ends_on": None}, "Te faltan 2 compras", None),
    ({}, {"completed": True, "awards": [{"target": 4, "points": 0}]},
     "Completada. Ya llegaste al tope de puntos del mes", None),
    ({"repeat": "weekly"}, {"completed": True, "ends_on": "2027-02-14", "awards": [{"target": 4, "points": 9}]},
     "Completada, ya están en tu saldo", "Vuelve el lunes"),
])
def test_texts(m, p, hint, note):
    card = mission_texts.card(mission(**m), progress(**p))
    assert (card["hint"], card["note"]) == (hint, note)


def test_push_once_and_progress_refreshed(client, fake_odoo):
    headers, partner = login(client)
    fake_odoo.missions, fake_odoo.progress[partner] = [mission()], [progress()]
    client.get("/missions", headers=headers)
    session = db()
    set_state(session, "last_point_move_id", "10")
    session.commit()
    fake_odoo.moves = [{"id": 11, "partner_id": partner, "type": "bonus", "points": 1000, "name": "Misión: Ven 4 veces",
                        "store": "Súper Charly", "company_id": 9, "amount": 0,
                        "mission": {"id": 1, "title": "Ven 4 veces", "completed": True}}]
    poll_point_moves(session, fake_odoo)
    set_state(session, "last_point_move_id", "10")
    poll_point_moves(session, fake_odoo)  # repetido: no avisa dos veces
    notif = session.scalars(select(Notification)).one()
    assert (notif.title, notif.category) == ("¡Misión completada!", "transactional")
    assert notif.body == "Ven 4 veces: sumaste $1.000 a tu saldo."
    assert notif.deep_link == "supercharly://misiones/1"
    client.get("/missions", headers=headers)
    assert fake_odoo.calls.count("mission_progress") == 2


def test_offer_art(client, fake_odoo):
    headers, _ = login(client)
    promo = {"id": 5, "name": "Oferta", "company_id": 9, "store": "Súper Charly", "promo_type": "cantidad",
             "operation": "porcentaje", "min_qty": 1, "reward_qty": 10, "category_paths": [], "date_type": "always",
             "date_to": str(date.today() + timedelta(days=5)), "app_image_stamp": "aa"}
    session = db()
    for stamp, expected in (("aa", "offer-art/5-aa.png"), ("aa", "offer-art/5-aa.png"), ("bb", "offer-art/5-bb.png"),
                            (None, None)):
        fake_odoo.promotions = [{**promo, "app_image_stamp": stamp}]
        sync_offers(session, fake_odoo, notify=False)
        assert session.get(Offer, 5).art_path == expected
    assert fake_odoo.calls.count("promotion_images") == 2
    assert client.get("/offers", headers=headers).json()[0]["art_url"] is None
