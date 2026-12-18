import io
import random

import pytest
from PIL import Image, ImageDraw
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import Base
from app.models import Offer, Product
from app.services import sync
from app.services.image_bg import remove_flat_background


def jpg(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=90)
    return buf.getvalue()


def product_on(bg) -> Image.Image:
    """Una "lata" roja con una etiqueta blanca al centro, sobre el fondo dado."""
    img = Image.new("RGB", (300, 300), bg)
    d = ImageDraw.Draw(img)
    d.rectangle((100, 50, 200, 250), fill=(200, 20, 30))
    d.rectangle((120, 130, 180, 170), fill=(255, 255, 255))  # blanco dentro del producto
    return img


def test_white_background_becomes_transparent():
    out = remove_flat_background(jpg(product_on("white")))
    assert out and out[8:12] == b"WEBP"
    img = Image.open(io.BytesIO(out)).convert("RGBA")
    assert img.getpixel((0, 0))[3] == 0  # fondo
    w, h = img.size
    assert img.getpixel((w // 2, h // 2))[3] == 255  # la etiqueta blanca del producto se queda
    assert img.getpixel((w // 2, 20))[3] == 255
    assert w < 200  # recortado al producto con un margen


def test_photo_background_is_left_as_is():
    rnd = random.Random(1)
    img = product_on("white")
    for x in range(300):
        for y in range(300):
            if not (100 <= x <= 200 and 50 <= y <= 250):
                v = rnd.randint(60, 200)
                img.putpixel((x, y), (v, v - 10, v - 20))  # mesón con textura
    assert remove_flat_background(jpg(img)) is None


def test_already_transparent_or_not_an_image():
    buf = io.BytesIO()
    Image.new("RGBA", (50, 50), (0, 0, 0, 0)).save(buf, "PNG")
    assert remove_flat_background(buf.getvalue()) is None
    assert remove_flat_background(b"<svg></svg>") is None


@pytest.fixture()
def media(tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "media_dir", tmp_path)
    return tmp_path


def test_upgrade_reprocesses_once_and_keeps_offers_pointing_to_the_new_file(media):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    (media / "products").mkdir()
    (media / "products" / "5.jpg").write_bytes(jpg(product_on("white")))
    with Session(engine) as db:
        db.add(Product(id=5, name="Lata", search_name="lata", price=990, odoo_category="Bebidas", image_path="products/5.jpg"))
        db.add(Product(id=6, name="Sin archivo", search_name="x", price=1, odoo_category="X", image_path="products/6.jpg"))
        db.add(Offer(id=1, name="2x1", store_id=9, store_name="Súper Charly", promo_type="2x1",
                     price_label="2x1", raw={}, image_path="products/5.jpg"))
        db.commit()
        assert sync.upgrade_images(db) == 2
        p5 = db.get(Product, 5)
        assert p5.image_path == f"products/5-v{sync.IMAGE_VERSION}.webp" and (media / p5.image_path).is_file()
        assert db.scalar(select(Offer.image_path)) == p5.image_path
        assert db.get(Product, 6).image_path is None  # la próxima sincronización la vuelve a bajar
        assert not (media / "products" / "5.jpg").exists()
        assert sync.upgrade_images(db) == 0  # una sola vez


def test_banners_keep_their_background(media):
    import base64

    raw = jpg(product_on("white"))
    path = sync._save_image("3-abc", base64.b64encode(raw).decode(), "banners")
    assert path == "banners/3-abc.jpg" and (media / path).read_bytes() == raw
    assert sync._save_image(7, base64.b64encode(raw).decode()).endswith("-v2.webp")
