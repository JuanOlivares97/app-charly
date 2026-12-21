USER = {
    "rut": "12.345.678-5", "name": "Camila Rojas", "birthdate": "1990-05-04", "phone": "+56912345678",
    "email": "Camila@Correo.cl", "password": "clave1234", "accept_terms": True,
}


def last_code(email: str) -> str:
    """El código de 6 dígitos del último correo enviado a `email`."""
    import re

    from tests.conftest import OUTBOX

    text = next(t for to, _s, t in reversed(OUTBOX) if to == email.lower())
    return re.search(r"\b(\d{6})\b", text).group(1)


def register(client, **kw):
    """Registro completo: pide el código, lo lee del correo y crea la cuenta."""
    body = {**USER, **kw}
    sent = client.post("/auth/register/code", json=body)
    if sent.status_code != 202:
        return sent
    return client.post("/auth/register", json={**body, "email_code": last_code(body["email"])})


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


def test_minimum_age(client):
    from datetime import date

    today = date.today()
    too_young = date(today.year - 13, 1, 1).isoformat()
    r = register(client, birthdate=too_young)
    assert r.status_code == 422 and "14 años" in r.text
    ok = date(today.year - 15, 1, 1).isoformat()
    r = register(client, birthdate=ok)
    assert r.status_code == 201, r.text
    assert client.get("/me", headers=auth(r.json()["access_token"])).json()["is_adult"] is False


def test_delete_account_erases_personal_data(client, fake_odoo, monkeypatch):
    from sqlalchemy import func, select

    from app.core.db import get_db
    from app.main import app
    from app.models import (
        Customer,
        Device,
        Event,
        Notification,
        PurchaseDetailCache,
        PurchaseDocumentCache,
        RefreshToken,
    )

    r = register(client)
    token = r.json()["access_token"]
    h = auth(token)
    assert client.post("/devices", json={"expo_token": "ExponentPushToken[abc]", "platform": "android"}, headers=h).status_code < 300
    order_id = client.get("/purchases", headers=h).json()["items"][0]["id"]
    assert client.get(f"/purchases/{order_id}", headers=h).status_code == 200
    assert client.get(f"/purchases/{order_id}/boleta.pdf", headers=h).status_code == 200

    assert client.delete("/me", headers=h).status_code == 204
    assert fake_odoo.unregistered == [100]
    assert client.get("/me", headers=h).status_code == 401
    assert client.post("/auth/login", json={"email": "camila@correo.cl", "password": "clave1234"}).status_code == 401

    db = next(app.dependency_overrides[get_db]())
    c = db.scalar(select(Customer))
    assert not c.is_active and c.odoo_partner_id is None and c.name == "Cuenta eliminada"
    assert c.phone is None and c.birthdate.year == 1900 and "camila" not in c.email
    for model in (RefreshToken, Device, Notification, PurchaseDetailCache, PurchaseDocumentCache):
        assert db.scalar(select(func.count()).select_from(model).where(model.customer_id == c.id)) == 0, model
    assert db.scalar(select(func.count()).select_from(Event).where(Event.customer_id == c.id)) == 0

    # Puede volver a registrarse con el mismo RUT y correo: Odoo lo enlaza al mismo contacto
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "email_code_resend_seconds", 0)
    r = register(client)
    assert r.status_code == 201, r.text


def test_register_needs_email_code(client, fake_odoo):
    # Sin código no se crea la cuenta ni se toca Odoo
    r = client.post("/auth/register", json=USER)
    assert r.status_code == 422 and r.json()["detail"]["code"] == "email_code_required"
    assert "register" not in fake_odoo.calls

    assert client.post("/auth/register/code", json=USER).status_code == 202
    to, subject, text = __import__("tests.conftest", fromlist=["OUTBOX"]).OUTBOX[-1]
    code = last_code(USER["email"])
    assert to == "camila@correo.cl" and code in subject and code in text

    # Pedir otro de inmediato: hay que esperar
    r = client.post("/auth/register/code", json=USER)
    assert r.status_code == 429 and "segundos" in r.json()["detail"]

    wrong = "000000" if code != "000000" else "111111"
    r = client.post("/auth/register", json={**USER, "email_code": wrong})
    assert r.status_code == 400 and r.json()["detail"]["code"] == "email_code_invalid"
    assert "4 intentos" in r.json()["detail"]["message"]

    r = client.post("/auth/register", json={**USER, "email_code": code})
    assert r.status_code == 201, r.text
    # El código ya se usó: no sirve para otra cuenta con el mismo correo
    assert client.post("/auth/register", json={**USER, "rut": "11.111.111-1", "email_code": code}).status_code == 409


def test_email_code_locks_after_attempts(client, fake_odoo):
    assert client.post("/auth/register/code", json=USER).status_code == 202
    code = last_code(USER["email"])
    wrong = "000000" if code != "000000" else "111111"
    for _ in range(5):
        assert client.post("/auth/register", json={**USER, "email_code": wrong}).status_code == 400
    r = client.post("/auth/register", json={**USER, "email_code": code})
    assert r.status_code == 400 and r.json()["detail"]["code"] == "email_code_expired"
    assert "register" not in fake_odoo.calls


def test_email_code_checks_data_first(client):
    assert register(client).status_code == 201
    OUTBOX = __import__("tests.conftest", fromlist=["OUTBOX"]).OUTBOX
    sent = len(OUTBOX)
    # Mismo RUT o mismo correo: no se envía código
    assert client.post("/auth/register/code", json={**USER, "email": "otra@correo.cl"}).status_code == 409
    assert client.post("/auth/register/code", json={**USER, "rut": "11.111.111-1"}).status_code == 409
    assert client.post("/auth/register/code", json={**USER, "accept_terms": False}).status_code == 422
    assert len(OUTBOX) == sent


def test_email_code_send_failure(client, monkeypatch):
    def broken(*_a):
        raise OSError("smtp caído")

    monkeypatch.setattr("app.api.auth.send_mail", broken)
    r = client.post("/auth/register/code", json=USER)
    assert r.status_code == 503
    # No quedó un código guardado que obligue a esperar
    monkeypatch.setattr("app.api.auth.send_mail", lambda *a: True)
    assert client.post("/auth/register/code", json=USER).status_code == 202


def test_email_code_without_smtp_in_prod(client, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr("app.api.auth.send_mail", lambda *a: False)  # SMTP sin configurar
    monkeypatch.setattr(get_settings(), "app_env", "prod")
    assert client.post("/auth/register/code", json=USER).status_code == 503
    monkeypatch.setattr(get_settings(), "app_env", "dev")  # en desarrollo el código queda en el log
    assert client.post("/auth/register/code", json=USER).status_code == 202
