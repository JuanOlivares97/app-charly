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

# Exigen que el cliente haya aceptado las ofertas por notificación
MARKETING_KINDS = {"new_offer", "campaign", "mission_new", "mission_near", "coupon_new"}
BATCH = 100  # máximo de mensajes por llamada a Expo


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

    def notify_many(self, customers: Iterable[Customer], kind: str, title: str, body: str, dedupe_key: str,
                    deep_link: str | None = None, data: dict | None = None, campaign_id: str | None = None) -> int:
        """El mismo aviso a muchos clientes, en lotes. Repetirlo no lo envía dos veces: si el
        servidor se reinicia a la mitad, la próxima pasada sigue con los que faltan."""
        category = "marketing" if kind in MARKETING_KINDS else "transactional"
        targets = [c for c in customers if category != "marketing" or c.push_offers_opt_in]
        count = 0
        for i in range(0, len(targets), BATCH):
            keys = {f"{dedupe_key}:{c.id}": c for c in targets[i : i + BATCH]}
            done = set(self.db.scalars(select(Notification.dedupe_key).where(Notification.dedupe_key.in_(keys))))
            notifs = [Notification(
                customer_id=c.id, kind=kind, category=category, title=title, body=body, deep_link=deep_link,
                data=data, dedupe_key=key, campaign_id=campaign_id,
            ) for key, c in keys.items() if key not in done]
            if notifs:
                self.db.add_all(notifs)
                self.db.flush()
                self._send(notifs)
                self.db.commit()
                count += len(notifs)
        return count

    def _send(self, notifs: list[Notification]) -> None:
        devices: dict[int, list[Device]] = {}
        for d in self.db.scalars(select(Device).where(
                Device.customer_id.in_({n.customer_id for n in notifs}), Device.is_active.is_(True))):
            devices.setdefault(d.customer_id, []).append(d)
        outbox = []
        for notif in notifs:
            mine = devices.get(notif.customer_id, [])
            if not mine:
                notif.status = "no_device"
            elif self.s.push_dry_run:
                notif.status, notif.sent_at = "dry_run", utcnow()
                log.info("PUSH (dry run) %s: %s", notif.title, [d.expo_token for d in mine])
            else:
                outbox += [(notif, d) for d in mine]
        if not outbox:
            return
        http = self.http or httpx.Client(timeout=15)
        results: dict[int, list[str | None]] = {}  # notificación -> error de cada teléfono (None: aceptado)
        try:
            for i in range(0, len(outbox), BATCH):
                chunk = outbox[i : i + BATCH]
                for (notif, device), error in zip(chunk, self._post(http, chunk)):
                    results.setdefault(notif.id, []).append(error)
        finally:
            if not self.http:
                http.close()
        for notif in {n.id: n for n, _ in outbox}.values():
            errors = [e for e in results[notif.id] if e]
            accepted = len(errors) < len(results[notif.id])
            notif.status = "sent" if accepted else "error"
            notif.error = "; ".join(errors)[:255] or None
            notif.sent_at = utcnow() if accepted else None

    def _post(self, http: httpx.Client, chunk: list[tuple[Notification, Device]]) -> list[str | None]:
        """Envía un lote a Expo. Devuelve un error (o None) por mensaje, en el mismo orden."""
        messages = [{
            "to": d.expo_token,
            "title": n.title,
            "body": n.body,
            "sound": "default",
            "data": {**(n.data or {}), "url": n.deep_link, "notification_id": n.id},
        } for n, d in chunk]
        headers = {"Accept": "application/json"}
        if self.s.expo_access_token:
            headers["Authorization"] = f"Bearer {self.s.expo_access_token}"
        try:
            resp = http.post(self.s.expo_push_url, json=messages, headers=headers)
            resp.raise_for_status()
            tickets = resp.json().get("data", [])
        except (httpx.HTTPError, ValueError) as exc:
            log.warning("No se pudo enviar un lote de %s push: %s", len(chunk), exc)
            return [str(exc)[:255] or "error"] * len(chunk)
        errors: list[str | None] = []
        for i, (_, device) in enumerate(chunk):
            ticket = tickets[i] if i < len(tickets) else {"status": "error", "message": "sin respuesta de Expo"}
            failed = ticket.get("status") == "error"
            if failed and (ticket.get("details") or {}).get("error") == "DeviceNotRegistered":
                device.is_active = False
            errors.append(ticket.get("message", "error") if failed else None)
        return errors
