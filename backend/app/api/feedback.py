"""Libro de felicitaciones, reclamos, sugerencias y errores de la app.

El comentario se guarda en Odoo (App Charly Pay > Comentarios) y se avisa por correo a
`FEEDBACK_EMAIL`. Aquí no se guarda el texto: solo un evento, para limitar cuántos se envían.
"""

import base64
import binascii
import io
import logging
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from PIL import Image, ImageOps
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import odoo_call
from app.core.config import get_settings
from app.core.db import get_db, utcnow
from app.core.security import current_customer
from app.models import Customer, Event
from app.services.mailer import send_mail

log = logging.getLogger("feedback")
router = APIRouter(tags=["comentarios"])

KINDS = {
    "felicitacion": "Felicitación",
    "reclamo": "Reclamo",
    "sugerencia": "Sugerencia",
    "error_app": "Error de la app",
}
MAX_IMAGE_CHARS = 14_000_000  # ~10 MB en base64
MAX_PIXELS = 50_000_000
MAX_SIDE = 1600


class FeedbackIn(BaseModel):
    kind: Literal["felicitacion", "reclamo", "sugerencia", "error_app"]
    message: str = Field(max_length=2000)
    image: str | None = Field(default=None, max_length=MAX_IMAGE_CHARS)  # base64, solo para error_app
    platform: Literal["ios", "android", "web"] | None = None
    app_version: str | None = Field(default=None, max_length=20)

    @field_validator("message")
    @classmethod
    def _message(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 5:
            raise ValueError("Cuéntanos un poco más en el mensaje.")
        return v


def clean_image(raw: str) -> bytes:
    """JPEG de tamaño razonable y sin metadatos (una foto puede traer la ubicación)."""
    try:
        img = Image.open(io.BytesIO(base64.b64decode(raw, validate=True)), formats=("JPEG", "PNG", "WEBP"))
        if img.width * img.height > MAX_PIXELS:
            raise ValueError("imagen demasiado grande")
        img = ImageOps.exif_transpose(img).convert("RGB")
    except (binascii.Error, OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        raise HTTPException(422, "No pudimos leer la imagen. Prueba con otra o envía el comentario sin ella.")
    img.thumbnail((MAX_SIDE, MAX_SIDE))
    clean = Image.new("RGB", img.size)
    clean.paste(img)
    buf = io.BytesIO()
    clean.save(buf, "JPEG", quality=85)
    return buf.getvalue()


def _mail(subject: str, text: str, reply_to: str, image: bytes | None) -> None:
    """Se envía después de responder: si el correo falla, el comentario ya está en Odoo."""
    to = get_settings().feedback_email
    if not to:
        log.warning("FEEDBACK_EMAIL vacío: el comentario quedó en Odoo sin aviso por correo")
        return
    try:
        send_mail(to, subject, text, reply_to=reply_to, image=image)
    except Exception:
        log.exception("No se pudo avisar por correo de un comentario")


@router.post("/feedback", status_code=201)
def send_feedback(data: FeedbackIn, tasks: BackgroundTasks, customer: Customer = Depends(current_customer),
                  db: Session = Depends(get_db)):
    limit = get_settings().feedback_max_per_hour
    recent = db.scalar(select(func.count()).select_from(Event).where(
        Event.customer_id == customer.id, Event.type == "feedback", Event.created_at >= utcnow() - timedelta(hours=1)))
    if recent >= limit:
        raise HTTPException(429, "Ya recibimos varios comentarios tuyos. Intenta de nuevo en una hora.")
    image = clean_image(data.image) if data.image and data.kind == "error_app" else None
    created = odoo_call("feedback", customer.odoo_partner_id, {
        "kind": data.kind, "message": data.message, "platform": data.platform, "app_version": data.app_version,
        "image": base64.b64encode(image).decode() if image else None,
    })
    db.add(Event(customer_id=customer.id, type="feedback", data={"kind": data.kind}))
    db.commit()
    text = "\n".join([
        f"{KINDS[data.kind]} de {customer.name} ({customer.email})",
        f"App {data.app_version or '?'} en {data.platform or '?'}",
        "", data.message, "",
        "Está en Odoo: App Charly Pay > Comentarios. Al responder este correo le escribes al cliente.",
    ])
    tasks.add_task(_mail, f"[App] {KINDS[data.kind]} n.º {created['id']}", text, customer.email, image)
    return {"id": created["id"]}
