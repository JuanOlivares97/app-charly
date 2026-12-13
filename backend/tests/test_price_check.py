from app.api import price_check as pc
from app.services.barcodes import InvalidCode, candidates, upce_to_upca
from tests.test_auth_wallet import auth, register

import pytest


def test_candidates_cover_upc_ean_and_zeros():
    c = candidates("012345678905", "upc_a")
    assert c[0] == "012345678905" and "0012345678905" in c and "12345678905" in c
    assert "012345678905" in candidates("0012345678905", "ean13")
    assert candidates(" 7802100003539 ")[0] == "7802100003539"
    assert candidates("*ABC-12*", "code39")[0] == "ABC-12"
    assert candidates("abc123")[:2] == ["abc123", "ABC123"]
    for bad in ("", "   ", "x" * 65, "ñandú"):
        with pytest.raises(InvalidCode):
            candidates(bad)


def test_upce_expansion():
    # Ejemplos GS1: 0425261(4) -> 042100005264
    assert upce_to_upca("04252614") == "042100005264"
    assert upce_to_upca("425261") == "042100005264"
    assert "042100005264" in candidates("04252614", "upc_e")
    assert upce_to_upca("94252614") is None


def setup_function():
    pc.clear_cache()


def test_found_with_offer_and_cache(client, fake_odoo):
    token = register(client).json()["access_token"]
    r = client.get("/price-check?code=012345678905&type=upc_a", headers=auth(token))
    assert r.status_code == 200, r.text
    body = r.json()
    assert [s["store_id"] for s in body["stores"]] == [9, 1]  # Súper Charly primero
    sup = body["stores"][0]
    assert sup["price"] == 1990 and sup["regular_price"] == 2290 and sup["has_offer"] and sup["discount_pct"] == 13
    assert sup["promotions"][0]["offer_id"] is None  # no está en la pestaña Ofertas
    assert body["stores"][1]["has_offer"] is False and body["stores"][1]["offer_name"] is None
    assert body["product"]["image_url"].endswith("/media/products/10.png") and body["product"]["warning"] is None
    assert r.headers["cache-control"] == "private, max-age=60"
    # Otra forma del mismo código y otro cliente: sin volver a preguntar a Odoo
    client.get("/price-check?code=012345678905&type=upc_a", headers=auth(token))
    assert fake_odoo.calls.count("price_lookup") == 1 and fake_odoo.calls.count("product_images") == 1


def test_not_found_and_invalid(client, fake_odoo):
    token = register(client).json()["access_token"]
    r = client.get("/price-check?code=7800000000000", headers=auth(token))
    assert r.status_code == 404 and r.json()["detail"]["code"] == "not_found"
    r = client.get("/price-check?code=%C3%B1", headers=auth(token))
    assert r.status_code == 422 and r.json()["detail"]["code"] == "invalid_code"
    assert client.get("/price-check?code=1").status_code == 401


def test_tobacco_and_alcohol_rules(client, fake_odoo):
    adult = register(client).json()["access_token"]
    minor = register(client, rut="11.111.111-1", email="menor@x.cl", birthdate="2012-01-01").json()["access_token"]
    r = client.get("/price-check?code=7801234000012", headers=auth(adult))
    assert r.status_code == 404 and r.json()["detail"]["code"] == "not_available"
    r = client.get("/price-check?code=7802100003539", headers=auth(adult))
    assert r.status_code == 200 and r.json()["product"]["is_alcohol"] and "21.363" in r.json()["product"]["warning"]
    r = client.get("/price-check?code=7802100003539", headers=auth(minor))
    assert r.status_code == 403 and r.json()["detail"]["code"] == "adults_only"


def test_rate_limit(client, fake_odoo, monkeypatch):
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "price_check_per_minute", 3)
    token = register(client).json()["access_token"]
    codes = [client.get("/price-check?code=7802100003539", headers=auth(token)).status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]
