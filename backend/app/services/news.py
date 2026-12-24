"""Avisos que parten de lo que el encargado hace en Odoo y del avance de las misiones.

- send_campaigns: envía las push escritas en Odoo (App Charly Pay > Notificaciones push).
- report_results: devuelve a Odoo cuántas se entregaron y abrieron.
- notify_news: misiones y cupones recién publicados.
- notify_mission_progress: después de una compra, "te falta poco" y la misión completada sin puntos.

Si el módulo de Odoo es anterior a estas funciones, no se avisa nada y el resto sigue igual.
"""

import logging
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.db import utcnow
from app.models import Customer, Notification, Offer
from app.odoo.client import OdooClient, OdooError
from app.services import mission_texts
from app.services.catalog_rules import clp
from app.services.push import PushService
from app.services.sync import can_notify_now, get_state, set_state

log = logging.getLogger("news")

MODERATION = "Beber con moderación"
RESULTS_DAYS = 7  # hasta cuándo se actualizan las abiertas de una push


def _customers(db: Session, partner_ids: list[int]) -> list[Customer]:
    wanted = set(partner_ids)
    rows = db.scalars(select(Customer).where(Customer.is_active.is_(True), Customer.odoo_partner_id.is_not(None)))
    return [c for c in rows if c.odoo_partner_id in wanted]


def _with_moderation(body: str, alcohol: bool) -> str:
    return f"{body} · {MODERATION}" if alcohol and MODERATION.lower() not in body.lower() else body


# ---------------------------------------------------------------------- push escritas en Odoo
def _campaign(push_id: int) -> str:
    return f"odoo-{push_id}"


def _results(db: Session, push_id: int) -> dict:
    status = dict(db.execute(
        select(Notification.status, func.count()).where(Notification.campaign_id == _campaign(push_id))
        .group_by(Notification.status)).all())
    opened = db.scalar(select(func.count()).where(
        Notification.campaign_id == _campaign(push_id), Notification.opened_at.is_not(None)))
    return {"sent": status.get("sent", 0) + status.get("dry_run", 0), "no_device": status.get("no_device", 0),
            "failed": status.get("error", 0), "opened": opened or 0}


def _links_to_alcohol(db: Session, deep_link: str | None) -> bool:
    """Si abre una oferta de alcohol va solo a mayores de 18, aunque no lo hayan marcado."""
    offer_id = (deep_link or "").removeprefix("supercharly://ofertas/")
    offer = db.get(Offer, int(offer_id)) if offer_id.isdigit() else None
    return bool(offer and offer.is_alcohol)


def send_campaigns(db: Session, odoo: OdooClient) -> int:
    try:
        pending = odoo.api("push_pending")
    except OdooError as exc:
        log.debug("Odoo sin push personalizadas: %s", exc)
        return 0
    for p in pending:
        if not odoo.api("push_start", p["id"]):
            continue  # la cancelaron recién
        customers = _customers(db, p["partner_ids"])
        adults_only = p["adults_only"] or _links_to_alcohol(db, p["deep_link"])
        if adults_only:
            customers = [c for c in customers if c.is_adult]
        PushService(db).notify_many(
            customers, kind="campaign", title=p["title"], body=_with_moderation(p["body"], adults_only)[:500],
            deep_link=p["deep_link"], data={"push_id": p["id"]}, dedupe_key=f"odoo:{p['id']}",
            campaign_id=_campaign(p["id"]))
        no_consent = sum(not c.push_offers_opt_in for c in customers)
        odoo.api("push_result", p["id"], {**_results(db, p["id"]), "no_consent": no_consent}, True)
        log.info("Push de Odoo %s enviada a %s clientes", p["id"], len(customers) - no_consent)
    return len(pending)


def report_results(db: Session, odoo: OdooClient) -> int:
    since = utcnow() - timedelta(days=RESULTS_DAYS)
    campaigns = db.scalars(select(Notification.campaign_id).where(
        Notification.campaign_id.like("odoo-%"), Notification.created_at >= since).distinct()).all()
    for campaign in campaigns:
        push_id = int(campaign.removeprefix("odoo-"))
        odoo.api("push_result", push_id, _results(db, push_id), False)
    return len(campaigns)


# ---------------------------------------------------------------------- misiones y cupones nuevos
def notify_news(db: Session, odoo: OdooClient) -> int:
    if not can_notify_now():
        return 0
    try:
        news = odoo.api("news")
    except OdooError as exc:
        log.debug("Odoo sin avisos de novedades: %s", exc)
        return 0
    first_run = get_state(db, "news_ready") is None  # no avisar lo que ya estaba publicado
    items = [("mission", m) for m in news["missions"]] + [("coupon", c) for c in news["coupons"]]
    count = 0
    for kind, item in items:
        key = f"news_{kind}:{item['id']}"
        if get_state(db, key):
            continue
        if not first_run:
            customers = _customers(db, odoo.api("news_audience", kind, item["id"]))
            title, body = (_mission_text if kind == "mission" else _coupon_text)(item)
            count += PushService(db).notify_many(
                customers, kind=f"{kind}_new", title=title[:120], body=_with_moderation(body, item["adults_only"])[:500],
                deep_link=f"supercharly://misiones/{item['id']}" if kind == "mission" else "supercharly://cupones",
                data={f"{kind}_id": item["id"]}, dedupe_key=key)
        set_state(db, key, "1")
        db.commit()
    if first_run:
        set_state(db, "news_ready", "1")
        db.commit()
    return count


def _mission_text(m: dict) -> tuple[str, str]:
    total = clp(sum(p["points"] for p in m["prizes"]))
    prize = f"Gana hasta {total}" if len(m["prizes"]) > 1 else f"Gana {total}"
    return f"Nueva misión: {m['title']}", f"{mission_texts.rules(m)[0]} {prize} de saldo."


def _coupon_text(c: dict) -> tuple[str, str]:
    return f"Nuevo cupón: {c['name']}", f"Canjéalo con {clp(c['points_cost'])} de tu saldo. {c['description'] or ''}".strip()


# ---------------------------------------------------------------------- avance de misiones
def _is_near(mission: dict, value: float, target: float) -> bool:
    """Falta una compra o unidad, o ya lleva 3/4 del monto."""
    if not 0 < value < target:
        return False
    return target - value <= 1 if mission["goal"] in ("orders", "product_qty") else value >= target * 0.75


def notify_mission_progress(db: Session, customer: Customer) -> None:
    from app.api import missions

    try:
        missions.forget_partner(customer.odoo_partner_id)
        pairs = missions._mine(customer.odoo_partner_id)
    except Exception:  # Odoo no responde: el aviso del saldo ya salió
        log.warning("No se pudo leer el avance de misiones del cliente %s", customer.id)
        return
    push = PushService(db)
    for mission, progress in pairs:
        key = f"{mission['id']}:{progress['ends_on'] or 'once'}"
        link = dict(deep_link=f"supercharly://misiones/{mission['id']}", data={"mission_id": mission["id"]})
        if progress["completed"]:
            # Los premios con puntos ya se avisan por su movimiento; sin puntos no hay movimiento
            if progress["awards"] and not progress["awards"][-1]["points"]:
                push.notify(customer, kind="mission", title="¡Misión completada!",
                            body=f"{mission['title']}. Ya habías llegado al tope de puntos del mes, así que esta no suma saldo.",
                            dedupe_key=f"mission_zero:{key}:{customer.id}", **link)
            continue
        won = {a["target"] for a in progress["awards"]}
        prize = next((p for p in mission["prizes"] if p["target"] not in won), None)
        if prize and _is_near(mission, progress["value"], prize["target"]):
            hint = mission_texts.card(mission, progress)["hint"]
            push.notify(customer, kind="mission_near", title="¡Te falta poco!",
                        body=f"{mission['title']}: {hint[0].lower()}{hint[1:]} para ganar {clp(prize['points'])}.",
                        dedupe_key=f"mission_near:{key}:{prize['target']}:{customer.id}", **link)
