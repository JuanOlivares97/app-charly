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
        self.calls = []
        self.unregistered = []
        self.missions = []  # definiciones que entrega Odoo
        self.progress = {}  # partner -> avance
        self.moves = []
        self.feedback = []  # (cliente, comentario)
        self.promotions = []
        self.pushes = []  # escritas en Odoo, por enviar
        self.push_results = []  # (id, resultados, terminada)
        self.news = {"missions": [], "coupons": []}
        self.audience = []
        # 45 compras del primer cliente (ids 1..45); la 7 es de otro cliente
        self.orders = {i: 100 for i in range(1, 46)}
        self.orders[7] = 999
        # Consultor de precios: código guardado en Odoo -> filas por local
        def row(pid, company, store, name, category, price, regular=None, **kw):
            return {"company_id": company, "store": store, "product_id": pid, "name": name, "matched_barcode": None,
                    "category": category, "is_tobacco": False, "age_restricted": False, "has_image": True,
                    "write_date": "2026-12-01 10:00:00", "promotions": [], "offer_name": None,
                    "unit_price_label": None, "price": price, "regular_price": regular or price, **kw}
        self.prices = {
            "0012345678905": [
                row(10, 1, "Bomba de Charly", "Bebida 1,5 L", "Bomba de Charly / Bebidas", 2290),
                row(10, 9, "Súper Charly", "Bebida 1,5 L", "Súper Charly / Bebidas", 1990, 2290,
                    offer_name="Oferta semana", unit_price_label="$1.327 por litro",
                    promotions=[{"id": 12, "name": "3 bebidas", "text": "3 x $5.000 ($1.667 c/u)"}]),
            ],
            "7802100003539": [row(916, 1, "Bomba de Charly", "6PACK COORS", "Bomba de Charly / Cervezas", 6600)],
            "7801234000012": [row(50, 9, "Súper Charly", "Cigarros X", "Súper Charly / Tabaquería", 4000, is_tobacco=True)],
        }

    def api(self, method, *args):
        self.calls.append(method)
        if method == "banners":
            return [
                {"id": 1, "title": "2x1 en bebidas", "subtitle": "Súper Charly", "badge": "Solo esta semana",
                 "background_color": "#EEB80B", "text_style": "dark", "deep_link": "supercharly://ofertas/12",
                 "adults_only": False, "campaign": None, "has_image": True, "write_date": "2026-12-12 10:00:00"},
                {"id": 2, "title": "Cervezas", "subtitle": None, "badge": None, "background_color": "#1D3C8F",
                 "text_style": "light", "deep_link": None, "adults_only": True, "campaign": "navidad",
                 "has_image": False, "write_date": "2026-12-12 10:00:00"},
            ]
        if method == "super_cliente":
            return {"discount": 10.0, "stores": [{"company_id": 9, "store": "Súper Charly", "discount": 10.0,
                                                  "promotion_id": 514, "name": "Descuento 10% Super Clientes"}]}
        if method == "missions":
            return self.missions
        if method == "mission_progress":
            return self.progress.get(args[0], [])
        if method == "mission_entries":
            return [{"date": "2026-12-11 18:03:00", "store": "Súper Charly", "total": 12500, "value": 1}]
        if method in ("mission_images", "promotion_images"):
            return {str(i): "iVBORw0KGgo=" for i in args[0]}
        if method == "moves_since":
            return [m for m in self.moves if m["id"] > args[0]]
        if method == "push_pending":
            return self.pushes
        if method == "push_start":
            return True
        if method == "push_result":
            self.push_results.append(args)
            if args[2]:
                self.pushes = [p for p in self.pushes if p["id"] != args[0]]
            return True
        if method == "news":
            return self.news
        if method == "news_audience":
            return self.audience
        if method == "promotions":
            return self.promotions
        if method == "price_lookup":
            return [dict(r) for code in args[0] for r in self.prices.get(code, [])][:2]
        if method == "product_images":
            return {str(i): "iVBORw0KGgo=" for i in args[0]}
        if method == "banner_images":
            return {str(i): "iVBORw0KGgo=" for i in args[0]}
        if method == "purchases":
            partner, before, limit = args
            ids = sorted((i for i, p in self.orders.items() if p == partner and (not before or i < before)), reverse=True)
            page = ids[:limit]
            items = [{"id": i, "date": "2026-12-11 18:03:00", "store": "Súper Charly", "company_id": 9,
                      "reference": f"Orden {i}", "total": 1000 * i, "items_count": 2, "points": i,
                      "is_refund": False} for i in page]
            return {"items": items, "next_before_id": page[-1] if len(ids) > limit else None, "months": 12}
        if method == "purchase_detail":
            partner, oid = args
            if self.orders.get(oid) != partner:
                raise odoo_client.OdooError("Compra no encontrada.")
            return {"id": oid, "total": 2180, "points": 2, "points_used": 0, "is_refund": False,
                    "lines": [{"name": "Leche", "qty": 2, "unit_price": 1090, "discount": 0, "total": 2180, "is_reward": False}],
                    "payments": [{"method": "Efectivo", "amount": 3000}], "change": 820}
        if method == "purchase_pdf":
            partner, oid = args
            if self.orders.get(oid) != partner:
                raise odoo_client.OdooError("Compra no encontrada.")
            if oid == 3:
                raise odoo_client.OdooError("Esta compra no tiene boleta electrónica.")
            import base64
            import io

            from PIL import Image
            buf = io.BytesIO()
            Image.new("RGB", (227, 600), "white").save(buf, "PDF")
            return {"filename": f"Boleta Electrónica {1000 + oid}.pdf", "pdf": base64.b64encode(buf.getvalue()).decode(),
                    "document": {"type": "Boleta Electrónica", "sii_code": 39, "folio": 1000 + oid, "has_pdf": True}}
        if method == "feedback":
            self.feedback.append(args)
            return {"id": len(self.feedback)}
        if method == "unregister":
            self.unregistered.append(args[0])
            self.points[args[0]] = 0  # el saldo se pierde
            return True
        if method == "register":
            vals = args[0]
            same_rut = [p for p, v in self.partners.items() if v["rut"] == vals["rut"]]
            if same_rut:  # Odoo enlaza el contacto por RUT
                self.partners[same_rut[0]] = vals
                return {"partner_id": same_rut[0], "customer_code": f"042{same_rut[0]:08d}", "welcome_points": 0}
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
    from app.services import super_cliente

    fake = FakeOdoo()
    monkeypatch.setattr("app.api.deps.get_odoo", lambda: fake)
    super_cliente.clear_cache()
    return fake


@pytest.fixture(autouse=True)
def daytime(monkeypatch):
    """Los avisos automáticos solo salen de día: que las pruebas no dependan de la hora."""
    monkeypatch.setattr("app.services.sync.can_notify_now", lambda: True)
    monkeypatch.setattr("app.services.news.can_notify_now", lambda: True)


# Correos "enviados" durante un test: (para, asunto, texto)
OUTBOX: list[tuple[str, str, str]] = []


@pytest.fixture()
def client(fake_odoo, monkeypatch):
    OUTBOX.clear()
    monkeypatch.setattr("app.api.auth.send_mail", lambda to, subject, text: OUTBOX.append((to, subject, text)) or True)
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
