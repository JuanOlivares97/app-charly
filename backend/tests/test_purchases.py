from app.api import purchases as purchases_api
from tests.test_auth_wallet import auth, register


def login(client, fake_odoo):
    purchases_api.clear_list_cache()
    token = register(client).json()["access_token"]
    return token


def test_pages_with_cursor(client, fake_odoo):
    token = login(client, fake_odoo)  # el FakeOdoo le da partner_id 100
    r = client.get("/purchases", headers=auth(token))
    assert r.status_code == 200 and r.headers["cache-control"].startswith("private")
    page = r.json()
    assert len(page["items"]) == 20 and page["items"][0]["id"] == 45 and page["months"] == 12
    seen = [i["id"] for i in page["items"]]
    while page["next_cursor"]:
        page = client.get(f"/purchases?cursor={page['next_cursor']}", headers=auth(token)).json()
        seen += [i["id"] for i in page["items"]]
    assert seen == [i for i in range(45, 0, -1) if i != 7]
    assert client.get("/purchases?limit=31", headers=auth(token)).status_code == 422
    assert client.get("/purchases?cursor=abc", headers=auth(token)).status_code == 400


def test_list_is_cached(client, fake_odoo):
    token = login(client, fake_odoo)
    client.get("/purchases", headers=auth(token))
    client.get("/purchases", headers=auth(token))
    assert fake_odoo.calls.count("purchases") == 1


def test_detail_cached_in_db_and_private(client, fake_odoo):
    token = login(client, fake_odoo)
    r = client.get("/purchases/5", headers=auth(token))
    assert r.status_code == 200 and r.json()["lines"][0]["name"] == "Leche" and r.json()["change"] == 820
    client.get("/purchases/5", headers=auth(token))
    assert fake_odoo.calls.count("purchase_detail") == 1
    # La compra de otro cliente no se ve
    assert client.get("/purchases/7", headers=auth(token)).status_code == 404


def test_requires_login(client):
    assert client.get("/purchases").status_code == 401
    assert client.get("/purchases/1").status_code == 401


def test_boleta_pdf_and_png_cached(client, fake_odoo):
    token = login(client, fake_odoo)
    r = client.get("/purchases/5/boleta.pdf", headers=auth(token))
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"
    assert r.content.startswith(b"%PDF") and r.headers["content-disposition"].startswith("inline")
    assert "Boleta%20Electr%C3%B3nica%201005.pdf" in r.headers["content-disposition"]
    d = client.get("/purchases/5/boleta.pdf?download=1", headers=auth(token))
    assert d.headers["content-disposition"].startswith("attachment")
    png = client.get("/purchases/5/boleta.png", headers=auth(token))
    assert png.status_code == 200 and png.content.startswith(b"\x89PNG")
    import io

    from PIL import Image
    assert Image.open(io.BytesIO(png.content)).width == 900
    client.get("/purchases/5/boleta.png", headers=auth(token))
    assert fake_odoo.calls.count("purchase_pdf") == 1


def test_boleta_not_found_or_missing(client, fake_odoo):
    token = login(client, fake_odoo)
    assert client.get("/purchases/7/boleta.pdf", headers=auth(token)).status_code == 404  # de otro cliente
    r = client.get("/purchases/3/boleta.pdf", headers=auth(token))
    assert r.status_code == 404 and "no tiene boleta" in r.json()["detail"]
    assert client.get("/purchases/5/boleta.pdf").status_code == 401
