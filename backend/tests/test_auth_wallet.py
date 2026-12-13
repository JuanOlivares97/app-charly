USER = {
    "rut": "12.345.678-5", "name": "Camila Rojas", "birthdate": "1990-05-04", "phone": "+56912345678",
    "email": "Camila@Correo.cl", "password": "clave1234", "accept_terms": True,
}


def register(client, **kw):
    return client.post("/auth/register", json={**USER, **kw})


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_register_login_wallet(client):
    r = register(client)
    assert r.status_code == 201, r.text
    assert r.json()["welcome_points"] == 1000
    token = r.json()["access_token"]
    me = client.get("/me", headers=auth(token)).json()
    assert me["rut"] == "12.345.678-5" and me["is_adult"] and me["email"] == "camila@correo.cl"
    qr = client.get("/me/qr", headers=auth(token)).json()
    assert qr["qr_value"].startswith("042") and "12.345.678" not in qr["qr_value"]
    w = client.get("/wallet", headers=auth(token)).json()
    assert w["balance"] == 1000 and w["rules"]["earn_text"] == "$1 por cada $1.000 de compra"
    assert client.post("/auth/login", json={"email": "camila@correo.cl", "password": "clave1234"}).status_code == 200


def test_duplicates_and_terms(client):
    assert register(client, accept_terms=False).status_code == 422
    assert register(client).status_code == 201
    assert register(client, email="otra@correo.cl").status_code == 409  # mismo RUT
    assert register(client, rut="11.111.111-1").status_code == 409  # mismo correo
    assert register(client, rut="12.345.678-9", email="x@y.cl").status_code == 422  # DV malo


def test_login_rate_limit(client):
    register(client)
    for _ in range(5):
        assert client.post("/auth/login", json={"email": "camila@correo.cl", "password": "mala-clave"}).status_code == 401
    assert client.post("/auth/login", json={"email": "camila@correo.cl", "password": "clave1234"}).status_code == 429


def test_refresh_rotates(client):
    tokens = register(client).json()
    r = client.post("/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert r.status_code == 200
    assert client.post("/auth/refresh", json={"refresh_token": tokens["refresh_token"]}).status_code == 401


def test_redeem_coupon_balance(client):
    token = register(client).json()["access_token"]
    assert client.post("/coupons/1/redeem", headers=auth(token)).status_code == 201
    r = client.post("/coupons/1/redeem", headers=auth(token))
    assert r.status_code == 400 and "saldo" in r.json()["detail"]


def test_requires_login(client):
    assert client.get("/wallet").status_code == 401


def test_super_cliente_discount_comes_from_odoo(client, fake_odoo):
    from app.services import super_cliente as sc

    sc.clear_cache()
    token = register(client).json()["access_token"]
    me = client.get("/me", headers=auth(token)).json()
    assert me["super_cliente"] and me["super_cliente_discount"] == 10
    assert me["super_cliente_stores"] == [{"store_id": 9, "store_name": "Súper Charly", "discount": 10}]
    client.get("/me", headers=auth(token))
    assert fake_odoo.calls.count("super_cliente") == 1  # en caché
    # Sin promoción vigente en Odoo: no es Super Cliente y la app oculta el descuento
    sc.clear_cache()
    fake_odoo.api_orig = fake_odoo.api
    fake_odoo.api = lambda m, *a: {"discount": 0, "stores": []} if m == "super_cliente" else fake_odoo.api_orig(m, *a)
    me = client.get("/me", headers=auth(token)).json()
    assert me["super_cliente"] is False and me["super_cliente_discount"] == 0
    sc.clear_cache()
