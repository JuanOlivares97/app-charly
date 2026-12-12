import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings
from app.core.db import Base, get_db
from app.main import app
from app.odoo import client as odoo_client


class FakeOdoo:
    """Imita sc.app.api del módulo supercharly_app."""

    def __init__(self):
        self.partners = {}
        self.points = {}

    def api(self, method, *args):
        if method == "register":
            vals = args[0]
            pid = 100 + len(self.partners)
            self.partners[pid] = vals
            self.points[pid] = 1000
            return {"partner_id": pid, "customer_code": f"042{pid:08d}", "welcome_points": 1000}
        if method == "config":
            return {"amount_per_point": 1000, "welcome_bonus": 1000, "expiry_days": 183, "point_value": 1}
        if method == "wallet":
            return {"points": self.points[args[0]], "expires_on": None, "moves": []}
        if method == "profile":
            return {"points": self.points[args[0]]}
        if method == "coupons":
            return {"available": [], "mine": []}
        if method == "redeem_coupon":
            if self.points[args[0]] < 1000:
                raise odoo_client.OdooError("No tienes saldo suficiente para este cupón.")
            self.points[args[0]] -= 1000
            return {"id": 1, "code": "044a", "expires_on": "2027-01-01"}
        raise AssertionError(method)


@pytest.fixture()
def fake_odoo(monkeypatch):
    fake = FakeOdoo()
    monkeypatch.setattr("app.api.deps.get_odoo", lambda: fake)
    return fake


@pytest.fixture()
def client(fake_odoo, monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(engine, expire_on_commit=False)

    def _db():
        with Session() as s:
            yield s

    monkeypatch.setattr(get_settings(), "run_background_jobs", False)
    app.dependency_overrides[get_db] = _db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
