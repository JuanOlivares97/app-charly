from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db, utcnow
from app.core.security import current_customer
from app.models import Customer, Device, Event, Notification

router = APIRouter(tags=["notificaciones"])


class DeviceIn(BaseModel):
    expo_token: str = Field(min_length=10, max_length=255)
    platform: Literal["ios", "android", "web"]
    app_version: str | None = None


@router.post("/devices", status_code=204)
def register_device(data: DeviceIn, customer: Customer = Depends(current_customer), db: Session = Depends(get_db)):
    device = db.scalar(select(Device).where(Device.expo_token == data.expo_token))
    if device:  # el mismo teléfono con otra cuenta: pasa a la cuenta actual
        device.customer_id, device.is_active, device.last_seen_at = customer.id, True, utcnow()
        device.platform, device.app_version = data.platform, data.app_version
    else:
        db.add(Device(customer_id=customer.id, expo_token=data.expo_token, platform=data.platform, app_version=data.app_version))
    db.commit()


@router.delete("/devices/{expo_token}", status_code=204)
def unregister_device(expo_token: str, customer: Customer = Depends(current_customer), db: Session = Depends(get_db)):
    device = db.scalar(select(Device).where(Device.expo_token == expo_token, Device.customer_id == customer.id))
    if device:
        db.delete(device)
        db.commit()


@router.get("/notifications")
def notifications(customer: Customer = Depends(current_customer), db: Session = Depends(get_db)):
    rows = db.scalars(select(Notification).where(Notification.customer_id == customer.id)
                      .order_by(Notification.id.desc()).limit(50)).all()
    return [{"id": n.id, "kind": n.kind, "title": n.title, "body": n.body, "deep_link": n.deep_link,
             "created_at": n.created_at.isoformat(), "read": bool(n.read_at)} for n in rows]


@router.post("/notifications/read-all", status_code=204)
def read_all(customer: Customer = Depends(current_customer), db: Session = Depends(get_db)):
    for n in db.scalars(select(Notification).where(Notification.customer_id == customer.id, Notification.read_at.is_(None))):
        n.read_at = utcnow()
    db.commit()


@router.post("/notifications/{notification_id}/opened", status_code=204)
def opened(notification_id: int, customer: Customer = Depends(current_customer), db: Session = Depends(get_db)):
    n = db.get(Notification, notification_id)
    if n and n.customer_id == customer.id:
        n.opened_at = n.opened_at or utcnow()
        n.read_at = n.read_at or utcnow()
        db.commit()


class EventIn(BaseModel):
    type: Literal["view_offer", "view_product", "open_qr", "open_app", "share"]
    data: dict | None = None


@router.post("/events", status_code=204)
def track(data: EventIn, customer: Customer = Depends(current_customer), db: Session = Depends(get_db)):
    db.add(Event(customer_id=customer.id, type=data.type, data=data.data))
    db.commit()
