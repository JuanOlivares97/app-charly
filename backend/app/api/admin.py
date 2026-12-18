"""Herramientas de operación (sincronizar ahora, probar push). Protegidas con X-Admin-Key."""

import secrets

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.models import Customer
from app.odoo.client import get_odoo
from app.services import sync
from app.services.push import PushService


def require_admin(x_admin_key: str = Header(default="")) -> None:
    key = get_settings().admin_api_key
    if not key or not secrets.compare_digest(x_admin_key, key):
        raise HTTPException(403, "No autorizado")


router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


@router.post("/sync")
def run_sync(images: bool = True, db: Session = Depends(get_db)):
    odoo = get_odoo()
    return {
        "images_upgraded": sync.upgrade_images(db),
        "stores": sync.sync_stores(db, odoo),
        "products": sync.sync_catalog(db, odoo, with_images=images),
        "offers": sync.sync_offers(db, odoo),
        "moves": sync.poll_point_moves(db, odoo),
    }


@router.post("/poll-moves")
def poll(db: Session = Depends(get_db)):
    return {"moves": sync.poll_point_moves(db, get_odoo())}


class PushTestIn(BaseModel):
    email: str
    title: str = "Prueba Súper Charly"
    body: str = "Si ves esto, las notificaciones funcionan."
    deep_link: str | None = "supercharly://billetera"


@router.post("/push/test")
def push_test(data: PushTestIn, db: Session = Depends(get_db)):
    customer = db.scalar(select(Customer).where(Customer.email == data.email.lower()))
    if not customer:
        raise HTTPException(404, "Cliente no encontrado")
    n = PushService(db).notify(customer, kind="test", title=data.title, body=data.body, deep_link=data.deep_link)
    return {"status": n.status if n else "skipped", "error": n.error if n else None}
