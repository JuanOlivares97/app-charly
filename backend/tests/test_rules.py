from datetime import date

import pytest

from app.core.rut import format_rut, normalize_rut
from app.services.catalog_rules import (
    is_alcohol_path,
    is_tobacco_path,
    offer_is_current,
    offer_labels,
)


def test_rut():
    assert normalize_rut("12.345.678-5") == "12345678-5"
    assert format_rut("123456785") == "12.345.678-5"
    assert normalize_rut("11.111.112-k") == "11111112-K"
    with pytest.raises(ValueError):
        normalize_rut("12.345.678-9")


def base(**kw):
    p = {"operation": "monto_nominal", "promo_type": "grupo_a_uno", "min_qty": 2, "reward_qty": 1000,
         "weekdays": [0, 1, 2, 3, 4, 5, 6], "date_type": False}
    p.update(kw)
    return p


def test_offer_labels_like_prototype():
    assert offer_labels(base()) == ("$1.000", "las 2")
    assert offer_labels(base(operation="producto_gratis", reward_qty=1, weekdays=[1])) == ("2x1", "solo los lunes")
    assert offer_labels(base(min_qty=4, date_type="range", date_to="2026-12-27")) == ("$1.000", "las 4 · hasta el 27 dic")
    assert offer_labels(base(operation="porcentaje", reward_qty=10, min_qty=1)) == ("-10%", None)


def test_offer_dates():
    assert not offer_is_current(base(date_type="range", date_to="2026-01-01"), date(2026, 12, 12))
    assert offer_is_current(base(date_type="range", date_from="2026-12-01", date_to="2026-12-31"), date(2026, 12, 12))


def test_alcohol_and_tobacco_paths():
    assert is_alcohol_path("Bomba de Charly / Licores / Absolut")
    assert is_alcohol_path("Bomba de Charly / Cervezas")
    assert not is_alcohol_path("Súper Charly / Bebidas / Aguas")
    assert is_tobacco_path("Bomba de Charly / Cigarros y Tabaco")
    assert is_tobacco_path("Súper Charly / Tabaquería")
