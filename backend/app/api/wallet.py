from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import odoo_call
from app.core.db import get_db
from app.core.security import current_customer
from app.models import Customer, Event

router = APIRouter(tags=["billetera"])


def _partner(customer: Customer) -> int:
    if not customer.odoo_partner_id:
        raise HTTPException(409, "Tu cuenta aún no está enlazada con la tienda")
    return customer.odoo_partner_id


@router.get("/wallet")
def wallet(customer: Customer = Depends(current_customer)):
    data = odoo_call("wallet", _partner(customer), 50)
    cfg = odoo_call("config")
    data["rules"] = {
        "amount_per_point": cfg["amount_per_point"],
        "point_value": cfg["point_value"],
        "expiry_days": cfg["expiry_days"],
        "earn_text": f"$1 por cada ${cfg['amount_per_point']:,}".replace(",", ".") + " de compra",
        "expiry_text": "Tras 6 meses sin usarlo" if cfg["expiry_days"] in (180, 181, 182, 183, 184) else f"Tras {cfg['expiry_days']} días sin usarlo",
    }
    data["balance"] = int(data["points"] * cfg["point_value"])
    return data


@router.get("/coupons")
def coupons(customer: Customer = Depends(current_customer)):
    data = odoo_call("coupons", _partner(customer))
    data["points"] = odoo_call("profile", _partner(customer))["points"]
    return data


@router.post("/coupons/{template_id}/redeem", status_code=201)
def redeem(template_id: int, customer: Customer = Depends(current_customer), db: Session = Depends(get_db)):
    result = odoo_call("redeem_coupon", _partner(customer), template_id)
    db.add(Event(customer_id=customer.id, type="redeem_coupon", data={"template_id": template_id, "coupon_id": result["id"]}))
    db.commit()
    return result
