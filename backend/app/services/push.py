"""Único punto de envío de push (docs/marketing.md). Las alertas de la v1 y las campañas
futuras pasan por aquí: así cada envío queda en `notifications` y respeta los consentimientos."""

import logging
from collections.abc import Iterable

import httpx
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import utcnow
from app.models import Customer, Device, Notification

log = logging.getLogger("push")

MARKETING_KINDS = {"new_offer", "campaign"}


class PushService:
    def __init__(self, db: Session, http: httpx.Client | None = None) -> None:
        self.db = db
        self.s = get_settings()
        self.http = http

    def notify(
        self,
        customer: Customer,
        kind: str,
        title: str,
        body: str,
        deep_link: str | None = None,
        data: dict | None = None,
        dedupe_key: str | None = None,
        campaign_id: str | None = None,
    ) -> Notification | None:
        """Registra y envía una notificación. Las de marketing exigen el consentimiento de ofertas."""
        category = "marketing" if kind in MARKETING_KINDS else "transactional"
        if category == "marketing" and not customer.push_offers_opt_in:
            return None
        notif = Notification(
            customer_id=customer.id, kind=kind, category=category, title=title, body=body,
            deep_link=deep_link, data=data, dedupe_key=dedupe_key, campaign_id=campaign_id,
        )
        self.db.add(notif)
        try:
            self.db.flush()
        except IntegrityError:  # ya se envió (dedupe_key)
            self.db.rollback()
            return None
        self._send([notif])
        self.db.commit()
        return notif

    def notify_many(self, customers: Iterable[Customer], **kwargs) -> int:
        sent = 0
        for c in customers:
            key = kwargs.get("dedupe_key")
            n = self.notify(c, **{**kwargs, "dedupe_key": f"{key}:{c.id}" if key else None})
            sent += bool(n)
        return sent

    def _send(self, notifs: list[Notification]) -> None:
        for notif in notifs:
            devices = self.db.scalars(
                select(Device).where(Device.customer_id == notif.customer_id, Device.is_active.is_(True))
            ).all()
            if not devices:
                notif.status = "no_device"
                continue
            messages = [{
                "to": d.expo_token,
                "title": notif.title,
                "body": notif.body,
                "sound": "default",
                "data": {**(notif.data or {}), "url": notif.deep_link, "notification_id": notif.id},
            } for d in devices]
            if self.s.push_dry_run:
                notif.status, notif.sent_at = "dry_run", utcnow()
                log.info("PUSH (dry run) %s: %s", notif.title, [d.expo_token for d in devices])
                continue
            try:
                headers = {"Accept": "application/json"}
                if self.s.expo_access_token:
                    headers["Authorization"] = f"Bearer {self.s.expo_access_token}"
                http = self.http or httpx.Client(timeout=15)
                resp = http.post(self.s.expo_push_url, json=messages, headers=headers)
                resp.raise_for_status()
                tickets = resp.json().get("data", [])
                errors = []
                for device, ticket in zip(devices, tickets):
                    if ticket.get("status") == "error":
                        errors.append(ticket.get("message", "error"))
                        if (ticket.get("details") or {}).get("error") == "DeviceNotRegistered":
                            device.is_active = False
                notif.status = "sent" if len(errors) < len(devices) else "error"
                notif.error = "; ".join(errors)[:255] or None
                notif.sent_at = utcnow()
            except httpx.HTTPError as exc:
                notif.status, notif.error = "error", str(exc)[:255]
                log.warning("No se pudo enviar push %s: %s", notif.id, exc)
