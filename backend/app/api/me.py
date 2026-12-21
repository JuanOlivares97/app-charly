from datetime import date

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import delete, update
from sqlalchemy.orm import Session

from app.api import missions, purchases
from app.api.deps import odoo_call
from app.core.db import get_db, utcnow
from app.core.rut import format_rut
from app.core.security import current_customer
from app.models import (
    Customer,
    Device,
    Event,
    LoginAttempt,
    Notification,
    PasswordReset,
    PurchaseDetailCache,
    PurchaseDocumentCache,
    RefreshToken,
)
from app.services.super_cliente import super_cliente

router = APIRouter(tags=["cuenta"])


def profile_payload(c: Customer, points: float | None = None) -> dict:
    sc = super_cliente()  # % de la promoción Super Cliente en Odoo (en caché)
    return {
        "id": c.id,
        "name": c.name,
        "first_name": c.first_name,
        "rut": format_rut(c.rut),
        "email": c.email,
        "phone": c.phone,
        "birthdate": c.birthdate.isoformat(),
        "is_adult": c.is_adult,
        "super_cliente": bool(sc and sc["discount"]),
        "super_cliente_discount": sc["discount"] if sc else 0,
        "super_cliente_stores": sc["stores"] if sc else [],
        "preferred_store_id": c.preferred_store_id,
        "push_offers_opt_in": c.push_offers_opt_in,
        "email_marketing_opt_in": c.email_marketing_opt_in,
        "points": points,
    }


@router.get("/me")
def me(customer: Customer = Depends(current_customer)):
    return profile_payload(customer)


class ProfileIn(BaseModel):
    name: str | None = Field(default=None, min_length=3, max_length=120)
    phone: str | None = Field(default=None, max_length=30)
    preferred_store_id: int | None = None


@router.patch("/me")
def update_me(data: ProfileIn, customer: Customer = Depends(current_customer), db: Session = Depends(get_db)):
    changes = data.model_dump(exclude_unset=True)
    for key, value in changes.items():
        setattr(customer, key, value)
    if customer.odoo_partner_id and ({"name", "phone"} & changes.keys()):
        odoo_call("update_profile", customer.odoo_partner_id, {"name": customer.name, "phone": customer.phone})
    db.commit()
    return profile_payload(customer)


class PreferencesIn(BaseModel):
    push_offers_opt_in: bool | None = None
    email_marketing_opt_in: bool | None = None


@router.patch("/me/preferences")
def update_preferences(data: PreferencesIn, customer: Customer = Depends(current_customer), db: Session = Depends(get_db)):
    now = utcnow()
    if data.push_offers_opt_in is not None and data.push_offers_opt_in != customer.push_offers_opt_in:
        customer.push_offers_opt_in, customer.push_offers_updated_at = data.push_offers_opt_in, now
        db.add(Event(customer_id=customer.id, type="consent_push", data={"value": data.push_offers_opt_in}))
    if data.email_marketing_opt_in is not None and data.email_marketing_opt_in != customer.email_marketing_opt_in:
        customer.email_marketing_opt_in, customer.email_marketing_updated_at = data.email_marketing_opt_in, now
        db.add(Event(customer_id=customer.id, type="consent_email", data={"value": data.email_marketing_opt_in}))
    db.commit()
    return profile_payload(customer)


@router.get("/me/qr")
def my_qr(customer: Customer = Depends(current_customer)):
    """Lo que muestra la pantalla Identifícate en caja. El QR lleva el código propio, nunca el RUT."""
    code = customer.customer_code or ""
    short = code.removeprefix("042")
    return {
        "qr_value": code,
        "display_code": f"{short[:4]} {short[4:]}".strip(),
        "rut": format_rut(customer.rut),
    }


@router.delete("/me", status_code=204)
def delete_me(customer: Customer = Depends(current_customer), db: Session = Depends(get_db)):
    """Baja de la cuenta, como dice la política de privacidad (sección 7).

    Odoo deja de tratarlo como cliente de la app: pierde el Super Cliente, el QR deja de
    servir y el saldo de Charly Points se pierde. Aquí se borra todo lo personal (sesiones,
    teléfonos, notificaciones, compras y boletas guardadas) y la cuenta queda anónima: solo
    se conserva una fila sin datos para que los eventos de estadística no apunten a nadie.
    La venta y su boleta siguen en Odoo porque la ley obliga a guardarlas.
    """
    partner_id = customer.odoo_partner_id
    if partner_id:
        odoo_call("unregister", partner_id)
    for model in (RefreshToken, PasswordReset, Device, Notification, PurchaseDetailCache, PurchaseDocumentCache):
        db.execute(delete(model).where(model.customer_id == customer.id))
    db.execute(delete(LoginAttempt).where(LoginAttempt.email == customer.email))
    db.execute(update(Event).where(Event.customer_id == customer.id).values(customer_id=None))
    customer.is_active = False
    customer.odoo_partner_id = None  # si vuelve a registrarse con su RUT, Odoo lo enlaza de nuevo
    customer.email = f"baja-{customer.id}@supercharly.invalid"
    customer.rut = f"baja-{customer.id}"[:12]
    customer.name = "Cuenta eliminada"
    customer.birthdate = date(1900, 1, 1)
    customer.phone = None
    customer.password_hash = "!"  # no calza con ninguna clave
    customer.customer_code = None
    customer.preferred_store_id = None
    customer.push_offers_opt_in = customer.email_marketing_opt_in = False
    db.commit()
    purchases.forget_customer(customer.id)
    missions.forget_partner(partner_id)
