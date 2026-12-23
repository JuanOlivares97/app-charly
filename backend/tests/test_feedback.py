import base64
import io

import pytest
from PIL import Image

from app.core.config import get_settings
from tests.test_auth_wallet import auth, register

BODY = {"kind": "sugerencia", "message": "Agreguen pan amasado", "platform": "ios", "app_version": "1.2.0"}


@pytest.fixture()
def sent(monkeypatch):
    out = []
    monkeypatch.setattr("app.api.feedback.send_mail", lambda *a, **kw: out.append((a, kw)))
    monkeypatch.setattr(get_settings(), "feedback_email", "equipo@local.test")
    return out


def photo(fmt="JPEG", size=(3000, 1500)) -> str:
    exif = Image.Exif()
    exif[0x010F] = "MarcaSecreta"
    buf = io.BytesIO()
    Image.new("RGB", size, "red").save(buf, fmt, exif=exif)
    return base64.b64encode(buf.getvalue()).decode()


def test_feedback_goes_to_odoo_and_mail(client, fake_odoo, sent):
    token = register(client).json()["access_token"]
    r = client.post("/feedback", headers=auth(token), json=BODY)
    assert r.status_code == 201, r.text
    partner, vals = fake_odoo.feedback[0]
    assert partner == 100 and vals["kind"] == "sugerencia" and vals["image"] is None
    (to, subject, text), kw = sent[0]
    assert to == "equipo@local.test" and "Sugerencia" in subject and "pan amasado" in text
    assert kw["reply_to"] == "camila@correo.cl"


@pytest.mark.parametrize("fmt", ["JPEG", "PNG"])
def test_image_is_resized_and_without_metadata(client, fake_odoo, sent, fmt):
    token = register(client).json()["access_token"]
    r = client.post("/feedback", headers=auth(token), json={**BODY, "kind": "error_app", "image": photo(fmt)})
    assert r.status_code == 201, r.text
    raw = base64.b64decode(fake_odoo.feedback[0][1]["image"])
    img = Image.open(io.BytesIO(raw))
    assert img.format == "JPEG" and img.size == (1600, 800)
    assert not img.getexif() and b"MarcaSecreta" not in raw
    assert sent[0][1]["image"] == raw


def test_image_only_for_app_errors(client, fake_odoo, sent):
    token = register(client).json()["access_token"]
    client.post("/feedback", headers=auth(token), json={**BODY, "image": photo()})
    assert fake_odoo.feedback[0][1]["image"] is None


def test_invalid(client, fake_odoo, sent):
    token = register(client).json()["access_token"]
    for bad in ({"kind": "otro"}, {"message": "  a  "}, {"message": "x" * 2001},
                {"kind": "error_app", "image": "no-es-base64"},
                {"kind": "error_app", "image": base64.b64encode(b"hola").decode()}):
        assert client.post("/feedback", headers=auth(token), json={**BODY, **bad}).status_code == 422, bad
    assert client.post("/feedback", json=BODY).status_code == 401
    assert not fake_odoo.feedback and not sent


def test_hourly_limit(client, fake_odoo, sent):
    token = register(client).json()["access_token"]
    codes = [client.post("/feedback", headers=auth(token), json=BODY).status_code for _ in range(6)]
    assert codes == [201] * 5 + [429]


def test_mail_failure_does_not_lose_feedback(client, fake_odoo, sent, monkeypatch):
    def boom(*a, **kw):
        raise OSError("smtp caído")
    monkeypatch.setattr("app.api.feedback.send_mail", boom)
    token = register(client).json()["access_token"]
    assert client.post("/feedback", headers=auth(token), json=BODY).status_code == 201
    assert len(fake_odoo.feedback) == 1


def test_mailer_builds_reply_to_and_attachment(monkeypatch):
    from app.services import mailer

    box = []

    class FakeSMTP:
        def __init__(self, *a, **kw): ...
        def __enter__(self): return self
        def __exit__(self, *a): ...
        def starttls(self): ...
        def login(self, *a): ...
        def send_message(self, m): box.append(m)

    monkeypatch.setattr(mailer.smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(get_settings(), "smtp_host", "x")
    monkeypatch.setattr(get_settings(), "smtp_password", "x")
    assert mailer.send_mail("a@b.test", "Hola", "Texto", reply_to="c@d.test", image=b"\xff\xd8jpg")
    msg = box[0]
    assert msg["Reply-To"] == "c@d.test"
    assert [p.get_content_type() for p in msg.iter_attachments()] == ["image/jpeg"]
