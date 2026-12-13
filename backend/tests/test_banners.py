from app.api import banners as banners_api
from app.core.config import get_settings
from tests.test_auth_wallet import auth, register


def test_banners_cached_and_filtered(client, fake_odoo, tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "media_dir", tmp_path)
    banners_api.clear_cache()
    adult = register(client).json()["access_token"]
    r = client.get("/banners", headers=auth(adult))
    assert r.status_code == 200
    items = r.json()
    assert [b["id"] for b in items] == [1, 2]
    assert items[0]["image_url"].endswith("/media/banners/1-20261212100000.png")
    assert (tmp_path / "banners" / "1-20261212100000.png").exists()
    assert items[1]["image_url"] is None and items[1]["text_style"] == "light"
    assert set(items[0]) == {"id", "title", "subtitle", "badge", "image_url", "background_color", "text_style", "deep_link"}

    minor = register(client, rut="11.111.111-1", email="menor@x.cl", birthdate="2012-01-01").json()["access_token"]
    assert [b["id"] for b in client.get("/banners", headers=auth(minor)).json()] == [1]
    # Una sola consulta a Odoo para todos, y la imagen se baja una vez
    assert fake_odoo.calls.count("banners") == 1 and fake_odoo.calls.count("banner_images") == 1


def test_banners_require_login(client):
    assert client.get("/banners").status_code == 401
