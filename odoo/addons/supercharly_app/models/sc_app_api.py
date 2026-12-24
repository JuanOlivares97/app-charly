"""API que usa el backend FastAPI (execute_kw sobre `sc.app.api`).

Solo el usuario técnico (grupo `group_app_api`) puede llamarla. Cada método
valida sus datos y trabaja con sudo, así el usuario técnico no necesita
permisos sobre contactos, productos ni tarjetas.
"""

import re
import base64
from datetime import date

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from .image_size import image_stamps
from .res_config_settings import get_param
from .res_partner import clean_rut, format_rut


def _date(value):
    return fields.Date.to_string(value) if value else None


CODE_PREFIX = re.compile(r"^\[[^\]]*\]\s*")


def _dt(value):
    return fields.Datetime.to_string(value) if value else None


class ScAppApi(models.AbstractModel):
    _name = "sc.app.api"
    _description = "API de la app Super Charly"

    # ------------------------------------------------------------------ util
    def _check(self):
        if not (self.env.is_superuser() or self.env.user.has_group("supercharly_app.group_app_api")):
            raise AccessError(_("Solo el usuario técnico de la app puede usar esta API."))

    def _partner(self, partner_id):
        partner = self.env["res.partner"].sudo().browse(int(partner_id)).exists()
        if not partner or not partner.x_app_registered:
            raise UserError(_("Cliente no encontrado."))
        return partner

    def _partner_payload(self, partner):
        card = self.env["loyalty.card"]._sc_wallet_card(partner, create=False)
        return {
            "partner_id": partner.id,
            "name": partner.name,
            "rut": partner.document_number if "document_number" in partner._fields else partner.vat,
            "email": partner.email,
            "phone": partner.phone or partner.mobile,
            "birthdate": _date(partner.x_birthdate),
            "is_adult": partner.x_app_is_adult,
            "customer_code": partner.x_app_customer_code,
            "registered_at": _dt(partner.x_app_registered_at),
            "points": card.points if card else 0,
        }

    @api.model
    def ping(self):
        self._check()
        program = self.env["res.config.settings"].sc_app_wallet_program()
        return {"ok": True, "wallet_program_id": program.id, "config": self.config()}

    @api.model
    def config(self):
        self._check()
        return {
            "amount_per_point": get_param(self.env, "amount_per_point"),
            "welcome_bonus": get_param(self.env, "welcome_bonus"),
            "expiry_days": get_param(self.env, "expiry_days"),
            "point_value": 1,
        }

    @api.model
    def super_cliente(self):
        """Descuento Super Cliente vigente hoy, leído de las promociones de cada local.

        Es la promoción por porcentaje cuyo dominio de contacto revisa x_app_registered
        (ej. "Descuento 10% Super Clientes"). Cambiarla o apagarla en Odoo se ve en la app.
        """
        self._check()
        if "sc.promotion" not in self.env:
            return {"discount": 0, "stores": []}
        promos = self.env["sc.promotion"].sudo().search([
            ("enabled", "=", True),
            ("use_partner_domain", "=", True),
            ("partner_domain", "ilike", "x_app_registered"),
            ("operation", "=", "porcentaje"),
        ], order="sequence, id")
        stores = {}
        for promo in promos:
            if hasattr(promo, "sc_is_active_today") and not promo.sc_is_active_today():
                continue
            company = promo.company_id
            pct = float(promo.reward_qty or 0)
            if pct > 0 and pct > stores.get(company.id, {}).get("discount", 0):
                stores[company.id] = {
                    "company_id": company.id,
                    "store": company.x_app_store_name or company.name,
                    "discount": pct,
                    "promotion_id": promo.id,
                    "name": promo.name,
                }
        items = sorted(stores.values(), key=lambda s: -s["company_id"])
        return {"discount": max((s["discount"] for s in items), default=0), "stores": items}

    # ------------------------------------------------------------------ cuenta
    @api.model
    def register(self, vals):
        """Crea o enlaza el contacto por RUT y lo marca como cliente de la app.

        vals: rut, name, birthdate (YYYY-MM-DD), phone, email.
        Devuelve los datos del cliente; `welcome_points` > 0 si recibió el bono.
        """
        self._check()
        try:
            body, dv = clean_rut(vals.get("rut"))
        except ValueError:
            raise ValidationError(_("RUT inválido."))
        birthdate = fields.Date.to_date(vals.get("birthdate"))
        if not birthdate or birthdate > date.today():
            raise ValidationError(_("Fecha de nacimiento inválida."))
        Partner = self.env["res.partner"]
        partner, body, dv = Partner._sc_app_find_by_rut(vals["rut"])
        values = {
            "name": (vals.get("name") or "").strip() or partner.name,
            "email": vals.get("email") or partner.email,
            "phone": vals.get("phone") or partner.phone,
            "x_birthdate": birthdate,
            "company_id": False,  # contactos compartidos entre las sociedades
            "active": True,
        }
        if partner:
            if partner.is_company:
                raise ValidationError(_("Ese RUT es de una empresa; la app es para personas."))
            partner.sudo().write(values)
        else:
            values.update({"vat": "CL%s%s" % (body, dv), "customer_rank": 1})
            if "document_number" in Partner._fields:
                values["document_number"] = format_rut(body, dv)
            if "document_type_id" in Partner._fields:
                rut_type = self.env["sii.document_type"].sudo().search([("name", "=", "RUT")], limit=1)
                if rut_type:
                    values["document_type_id"] = rut_type.id
            if "country_id" in Partner._fields:
                values["country_id"] = self.env.ref("base.cl").id
            partner = Partner.sudo().create(values)
        welcome = 0
        if not partner.x_app_registered:
            partner.write({
                "x_app_registered": True,
                "x_app_registered_at": fields.Datetime.now(),
                "x_app_customer_code": partner.x_app_customer_code or Partner._app_new_customer_code(),
            })
            card = self.env["loyalty.card"]._sc_wallet_card(partner)
            bonus = get_param(self.env, "welcome_bonus") or 0
            already = self.env["sc.app.point.move"].sudo().search_count(
                [("partner_id", "=", partner.id), ("move_type", "=", "welcome")]
            )
            if bonus > 0 and card and not already:
                card._sc_add_points(bonus, "welcome", name=_("Bono de bienvenida"))
                welcome = bonus
        partner._sc_app_set_barcode()
        result = self._partner_payload(partner)
        result["welcome_points"] = welcome
        return result

    @api.model
    def find_by_rut(self, rut):
        self._check()
        try:
            partner, _b, _d = self.env["res.partner"]._sc_app_find_by_rut(rut)
        except ValueError:
            raise ValidationError(_("RUT inválido."))
        return {"exists": bool(partner), "registered": bool(partner and partner.x_app_registered)}

    @api.model
    def profile(self, partner_id):
        self._check()
        return self._partner_payload(self._partner(partner_id))

    @api.model
    def update_profile(self, partner_id, vals):
        self._check()
        partner = self._partner(partner_id)
        allowed = {k: vals[k] for k in ("name", "email", "phone") if vals.get(k)}
        if allowed:
            partner.write(allowed)
        return self._partner_payload(partner)

    @api.model
    def unregister(self, partner_id):
        """Baja de la app: deja de ser Super Cliente, el QR deja de servir y el saldo se pierde.

        Así lo dice la política de privacidad 3.0 (sección 7). El contacto queda, con su
        RUT y nombre, porque sus ventas y boletas se guardan por ley; se borra la fecha de
        nacimiento, que solo pedía la app.
        """
        self._check()
        partner = self._partner(partner_id)
        card = self.env["loyalty.card"]._sc_wallet_card(partner, create=False)
        if card and card.points > 0:
            card._sc_add_points(-card.points, "adjust", name=_("Saldo perdido al eliminar la cuenta de la app"))
        partner.write({"x_app_registered": False, "x_app_customer_code": False, "x_birthdate": False})
        for company in self.env["res.company"].sudo().search([]):
            partner.with_company(company).write({"barcode": False})
        self.env["sc.app.feedback"]._sc_forget_partner(partner)
        return True

    # ------------------------------------------------------------------ comentarios
    @api.model
    def feedback(self, partner_id, vals):
        """Guarda un comentario del cliente. vals: kind, message, image (base64), platform, app_version."""
        self._check()
        partner = self._partner(partner_id)
        Feedback = self.env["sc.app.feedback"].sudo()
        message = (vals.get("message") or "").strip()
        if vals.get("kind") not in dict(Feedback._fields["kind"].selection) or not message:
            raise UserError(_("Elige el tipo de comentario y escribe un mensaje."))
        feedback = Feedback.create({
            "partner_id": partner.id,
            "kind": vals["kind"],
            "message": message,
            "image": vals.get("image") or False,
            "platform": vals.get("platform") or False,
            "app_version": vals.get("app_version") or False,
        })
        return {"id": feedback.id}

    # ------------------------------------------------------------------ billetera
    @api.model
    def wallet(self, partner_id, limit=50):
        self._check()
        partner = self._partner(partner_id)
        card = self.env["loyalty.card"]._sc_wallet_card(partner)
        moves = self.env["sc.app.point.move"].sudo().search([("partner_id", "=", partner.id)], limit=min(int(limit), 200))
        days = get_param(self.env, "expiry_days") or 183
        last = card.x_app_last_move_date or card.create_date
        return {
            "points": card.points,
            "expires_on": _date(fields.Datetime.add(last, days=days)) if last and card.points > 0 else None,
            "moves": [self._move_payload(m) for m in moves],
        }

    def _move_payload(self, m):
        company = m.company_id
        return {
            "id": m.id,
            "date": _dt(m.date),
            "type": m.move_type,
            "points": m.points,
            "amount": m.amount,
            "name": m.name or dict(m._fields["move_type"].selection).get(m.move_type),
            "store": (company.x_app_store_name or company.name) if company else None,
            "company_id": company.id or None,
        }

    @api.model
    def moves_since(self, last_id=0, limit=500):
        """Movimientos nuevos (para avisar por push 'Sumaste $23')."""
        self._check()
        moves = self.env["sc.app.point.move"].sudo().search([("id", ">", int(last_id))], order="id asc", limit=int(limit))
        result = []
        for m in moves:
            data = dict(self._move_payload(m), partner_id=m.partner_id.id)
            if m.mission_id:
                award = self.env["sc.app.mission.award"].sudo().search([("move_id", "=", m.id)], limit=1)
                data["mission"] = {"id": m.mission_id.id, "title": m.mission_id.name,
                                   "completed": bool(award.progress_id.completed_at)}
            result.append(data)
        return result

    # ------------------------------------------------------------------ misiones
    # Dos llamadas livianas: missions() es igual para todos (el backend la guarda
    # unos minutos) y mission_progress() trae solo los números de un cliente.
    @api.model
    def missions(self):
        self._check()
        Mission = self.env["sc.app.mission"]
        missions = Mission._sc_live(Mission._sc_today())
        stamps = image_stamps(self.env, "sc.app.mission", "image", missions.ids)
        return [{
            "id": m.id,
            "title": m.name,
            "description": m.description or None,
            "color": m.color,
            "image_stamp": stamps.get(m.id),
            "goal": m.goal_type,
            "min_amount": m.min_amount,
            "prizes": [{"target": t, "points": p} for t, p in m._sc_prizes()],
            "repeat": m.repeat,
            "date_from": _date(m.date_from),
            "date_to": _date(m.date_to),
            "weekdays": sorted(m.weekday_ids.mapped("code")),
            "stores": [c.x_app_store_name or c.name for c in m.company_ids],
            "products": self._mission_products(m),
        } for m in missions]

    def _mission_products(self, mission):
        if not mission.goal_type.startswith("product"):
            return []
        products = mission.product_ids.with_context(display_default_code=False, lang="es_CL")
        return (mission.categ_ids.mapped("name") + products.mapped("display_name"))[:12]

    @api.model
    def mission_images(self, mission_ids):
        self._check()
        missions = self.env["sc.app.mission"].sudo().browse([int(i) for i in mission_ids]).exists()
        return {str(m.id): (m.image.decode() if m.image else None) for m in missions}

    @api.model
    def mission_progress(self, partner_id):
        """Misiones que ve el cliente, con su avance en el período actual."""
        self._check()
        partner = self._partner(partner_id)
        Mission = self.env["sc.app.mission"]
        today = Mission._sc_today()
        result = []
        for m in Mission._sc_live(today):
            if not m._sc_visible_for(partner):
                continue
            period, last_day = m._sc_period(today)
            progress = m._sc_progress(partner, period)
            result.append({
                "id": m.id,
                "value": progress.value,
                "ends_on": _date(last_day),
                "completed": bool(progress.completed_at),
                "awards": [{"target": a.target, "points": a.points} for a in progress.award_ids.sorted("target")],
            })
        return result

    @api.model
    def mission_entries(self, partner_id, mission_id):
        """Compras que ya cuentan en el período actual (detalle de la misión)."""
        self._check()
        partner = self._partner(partner_id)
        Mission = self.env["sc.app.mission"]
        today = Mission._sc_today()
        mission = Mission._sc_live(today).filtered(lambda m: m.id == int(mission_id))
        if not mission or not mission._sc_visible_for(partner):
            raise UserError(_("Esta misión ya no está disponible."))
        entries = mission._sc_progress(partner, mission._sc_period(today)[0]).entry_ids.filtered(lambda e: e.value > 0)
        return [{
            "date": _dt(e.pos_order_id.date_order),
            "store": e.pos_order_id.company_id.x_app_store_name or e.pos_order_id.company_id.name,
            "total": e.pos_order_id.amount_total,
            "value": e.value,
        } for e in entries[:20]]

    # ------------------------------------------------------------------ push y novedades
    @api.model
    def push_pending(self):
        """Push por enviar ahora, con sus clientes. Incluye las que quedaron a medias."""
        self._check()
        pushes = self.env["sc.app.push"].sudo().search([
            "|", ("state", "=", "sending"),
            "&", ("state", "=", "queued"),
            "|", ("scheduled_at", "=", False), ("scheduled_at", "<=", fields.Datetime.now()),
        ], order="id")
        return [{
            "id": p.id,
            "title": p.title,
            "body": p.body.strip(),
            "deep_link": p._sc_deep_link(),
            "adults_only": p.adults_only,
            "partner_ids": sorted(p._sc_recipients()),
        } for p in pushes]

    @api.model
    def push_start(self, push_id):
        """El backend empieza a enviarla: ya no se puede cancelar. False si la cancelaron antes."""
        self._check()
        self.env.cr.execute("SELECT id FROM sc_app_push WHERE id = %s FOR UPDATE", (int(push_id),))
        push = self.env["sc.app.push"].sudo().browse(int(push_id)).exists()
        push.invalidate_recordset(["state"])
        if push.state not in ("queued", "sending"):
            return False
        push.state = "sending"
        return True

    @api.model
    def push_result(self, push_id, result, finished=False):
        self._check()
        push = self.env["sc.app.push"].sudo().browse(int(push_id)).exists()
        names = {"sent": "sent_count", "opened": "opened_count", "no_consent": "no_consent_count",
                 "no_device": "no_device_count", "failed": "failed_count"}
        vals = {names[k]: int(v) for k, v in result.items() if k in names}
        if finished:
            vals.update(state="sent", sent_at=fields.Datetime.now())
        push.write(vals)
        return True

    @api.model
    def news(self):
        """Misiones y cupones publicados, para avisar una vez los que aparecen."""
        self._check()
        Mission = self.env["sc.app.mission"]
        adults = {m.id: m.adults_only for m in Mission._sc_live(Mission._sc_today())}
        coupons = self.env["sc.app.coupon.template"].sudo().search([("published", "=", True)])
        return {
            "missions": [dict(m, adults_only=adults.get(m["id"], False)) for m in self.missions()],
            "coupons": [self._template_payload(t) for t in coupons],
        }

    @api.model
    def news_audience(self, kind, record_id):
        """Clientes que pueden ver esa misión o cupón."""
        self._check()
        if kind == "mission":
            mission = self.env["sc.app.mission"].sudo().browse(int(record_id)).exists()
            if not mission or mission.state != "published":
                return []
            return sorted(i for i in mission._sc_population() if not mission._sc_in_control(i))
        domain = [("x_app_registered", "=", True)]
        partners = self.env["res.partner"].sudo().search(domain)
        if self.env["sc.app.coupon.template"].sudo().browse(int(record_id)).adults_only:
            partners = partners.filtered("x_app_is_adult")
        return partners.ids

    # ------------------------------------------------------------------ compras
    # Odoo comparte el servidor: todo con search_read/read_group (solo los campos
    # pedidos, sin cargar registros completos), paginado por id y con ventana de meses.

    def _purchase_domain(self, partner):
        months = get_param(self.env, "history_months") or 12
        since = fields.Datetime.subtract(fields.Datetime.now(), months=months)
        return [
            ("partner_id", "child_of", partner.id),
            ("state", "in", ("paid", "done", "invoiced")),
            ("date_order", ">=", since),
        ], months

    def _purchase_points(self, order_ids):
        """{order_id: (ganados, usados)} con una sola consulta agrupada."""
        groups = self.env["sc.app.point.move"].sudo().read_group(
            [("pos_order_id", "in", order_ids), ("move_type", "in", ("earn", "refund", "redeem"))],
            ["points:sum"], ["pos_order_id", "move_type"], lazy=False,
        )
        result = {}
        for g in groups:
            oid = g["pos_order_id"][0]
            earned, used = result.get(oid, (0, 0))
            if g["move_type"] == "redeem":
                used += -g["points"]
            else:
                earned += g["points"]
            result[oid] = (earned, used)
        return result

    def _purchase_head(self, order, points):
        company = order["company_id"]
        store = self.env["res.company"].sudo().browse(company[0]) if company else None
        earned, used = points.get(order["id"], (0, 0))
        return {
            "id": order["id"],
            "date": _dt(order["date_order"]),
            "store": (store.x_app_store_name or store.name) if store else None,
            "company_id": company[0] if company else None,
            "reference": order["pos_reference"] or order["name"],
            "total": order["amount_total"],
            "points": int(earned),
            "points_used": int(used),
            "is_refund": order["amount_total"] < 0,
        }

    @api.model
    def purchases(self, partner_id, before_id=0, limit=20):
        """Compras de caja del cliente, de la más nueva a la más antigua.

        Paginado por id (before_id = último id de la página anterior). Devuelve
        limit+1 para saber si hay otra página sin contar todo.
        """
        self._check()
        partner = self._partner(partner_id)
        limit = max(1, min(int(limit), 30))
        domain, months = self._purchase_domain(partner)
        if before_id:
            domain.append(("id", "<", int(before_id)))
        Order = self.env["pos.order"].sudo()
        orders = Order.search_read(
            domain, ["name", "pos_reference", "date_order", "amount_total", "company_id"],
            order="id desc", limit=limit + 1,
        )
        more = len(orders) > limit
        orders = orders[:limit]
        ids = [o["id"] for o in orders]
        counts = {}
        if ids:
            for g in self.env["pos.order.line"].sudo().read_group(
                [("order_id", "in", ids), ("is_reward_line", "=", False)], ["order_id"], ["order_id"],
            ):
                counts[g["order_id"][0]] = g["order_id_count"]
        points = self._purchase_points(ids) if ids else {}
        items = []
        for o in orders:
            head = self._purchase_head(o, points)
            head.pop("points_used")
            head["items_count"] = counts.get(o["id"], 0)
            items.append(head)
        return {"items": items, "next_before_id": ids[-1] if more else None, "months": months}

    @api.model
    def purchase_detail(self, partner_id, order_id):
        self._check()
        partner = self._partner(partner_id)
        domain, _months = self._purchase_domain(partner)
        Order = self.env["pos.order"].sudo()
        found = Order.search_read(
            domain + [("id", "=", int(order_id))],
            ["name", "pos_reference", "date_order", "amount_total", "company_id", "amount_return"],
            limit=1,
        )
        if not found:
            raise UserError(_("Compra no encontrada."))
        order = found[0]
        result = self._purchase_head(order, self._purchase_points([order["id"]]))
        lines = self.env["pos.order.line"].sudo().with_context(lang="es_CL").search_read(
            [("order_id", "=", order["id"])],
            ["full_product_name", "product_id", "qty", "price_unit", "discount", "price_subtotal_incl", "is_reward_line"],
            order="id",
        )
        result["lines"] = [{
            "name": CODE_PREFIX.sub("", l["full_product_name"] or (l["product_id"][1] if l["product_id"] else "")),
            "qty": l["qty"],
            "unit_price": l["price_unit"],
            "discount": round(l["discount"], 2),
            "total": l["price_subtotal_incl"],
            "is_reward": l["is_reward_line"],
        } for l in lines]
        payments = self.env["pos.payment"].sudo().with_context(lang="es_CL").read_group(
            [("pos_order_id", "=", order["id"])], ["amount:sum"], ["payment_method_id"],
        )
        result["payments"] = [
            {"method": str(p["payment_method_id"][1]) if p["payment_method_id"] else "", "amount": p["amount"]}
            for p in payments
        ]
        result["change"] = abs(order["amount_return"] or 0)
        result["document"] = self._purchase_document(Order.browse(order["id"]))
        return result

    # ------------------------------------------------------------------ boleta en PDF
    # La representación impresa es la misma de la oficina y de /consulta-boleta
    # (supercharly_reports.report_boleta_pdf): recuadro con RUT, tipo y folio, unidad
    # del SII, emisor con casa matriz y sucursal, detalle, IVA, total y timbre PDF417.
    BOLETA_REPORT = "supercharly_reports.action_report_boleta_pdf"

    def _purchase_document(self, order):
        """Documento tributario de la venta, o None si no tiene (ticket interno, sin timbrar)."""
        if "sii_document_number" not in order._fields:
            return None
        move = order.account_move
        dte = move if move and move.sii_document_number else order
        if not dte.sii_document_number or not dte.sii_barcode_img:
            return None
        doc_class = dte.document_class_id or order.document_class_id
        return {
            "type": doc_class.name or "Boleta Electrónica",
            "sii_code": doc_class.sii_code or None,
            "folio": int(dte.sii_document_number),
            "has_pdf": bool(self.env.ref(self.BOLETA_REPORT, raise_if_not_found=False)),
        }

    @api.model
    def purchase_pdf(self, partner_id, order_id):
        """PDF de la boleta (o factura/nota de crédito de caja) de una compra del cliente, en base64."""
        self._check()
        partner = self._partner(partner_id)
        domain, _months = self._purchase_domain(partner)
        order = self.env["pos.order"].sudo().search(domain + [("id", "=", int(order_id))], limit=1)
        if not order:
            raise UserError(_("Compra no encontrada."))
        doc = self._purchase_document(order)
        if not doc:
            raise UserError(_("Esta compra no tiene boleta electrónica."))
        if not doc["has_pdf"]:
            raise UserError(_("La boleta en PDF no está disponible por ahora."))
        pdf, _type = self.env["ir.actions.report"].sudo().with_context(lang="es_CL")._render_qweb_pdf(
            self.BOLETA_REPORT, order.ids
        )
        name = "%s %s.pdf" % (doc["type"], doc["folio"])
        return {"filename": name, "document": doc, "pdf": base64.b64encode(pdf).decode()}

    # ------------------------------------------------------------------ cupones
    @api.model
    def coupons(self, partner_id):
        self._check()
        partner = self._partner(partner_id)
        templates = self.env["sc.app.coupon.template"].sudo().search([("published", "=", True)])
        if not partner.x_app_is_adult:
            templates = templates.filtered(lambda t: not t.adults_only)
        today = fields.Date.context_today(self)
        mine = self.env["loyalty.card"].sudo().search([
            ("partner_id", "=", partner.id),
            ("program_id", "in", templates.with_context(active_test=False).program_id.ids
             or self.env["sc.app.coupon.template"].sudo().with_context(active_test=False).search([]).program_id.ids),
            ("points", ">", 0),
            "|", ("expiration_date", "=", False), ("expiration_date", ">=", today),
        ], order="expiration_date asc, id desc")
        by_program = {t.program_id.id: t for t in self.env["sc.app.coupon.template"].sudo().with_context(active_test=False).search([])}
        return {
            "available": [self._template_payload(t) for t in templates],
            "mine": [{
                "id": c.id,
                "code": c.code,
                "expires_on": _date(c.expiration_date),
                "template": self._template_payload(by_program[c.program_id.id]) if c.program_id.id in by_program else None,
                "name": by_program[c.program_id.id].name if c.program_id.id in by_program else c.program_id.name,
            } for c in mine],
        }

    def _template_payload(self, t):
        return {
            "id": t.id,
            "name": t.name,
            "description": t.description,
            "points_cost": t.points_cost,
            "validity_days": t.validity_days,
            "stores": t.stores_label,
            "adults_only": t.adults_only,
        }

    @api.model
    def redeem_coupon(self, partner_id, template_id):
        self._check()
        partner = self._partner(partner_id)
        template = self.env["sc.app.coupon.template"].sudo().browse(int(template_id)).exists()
        if not template:
            raise UserError(_("Cupón no encontrado."))
        coupon = template._sc_issue(partner)
        return {"id": coupon.id, "code": coupon.code, "expires_on": _date(coupon.expiration_date)}

    # ------------------------------------------------------------------ stock
    def _in_stock_ids(self, products, company):
        """Ids de `products` que se muestran en la app por stock en ese local.

        Cuenta lo que hay en la bodega de venta, sin el galpón (como la tienda en línea).
        Los packs (kits) usan el stock de sus componentes, que es como lo calcula Odoo.
        Lo que no lleva control de stock (servicios, consumibles) siempre está disponible.
        """
        tracked = products.filtered(lambda p: p.type == "product")
        Warehouse = self.env["stock.warehouse"].sudo()
        if hasattr(Warehouse, "_sc_sale_warehouse"):  # supercharly_stock
            warehouse = Warehouse._sc_sale_warehouse(company)
        else:
            warehouse = Warehouse.search([("company_id", "=", company.id)], limit=1)
        if not warehouse:
            return set(products.ids)
        located = tracked.with_company(company).with_context(location=warehouse.lot_stock_id.id)
        return set((products - tracked).ids) | {p.id for p in located if p.qty_available > 0}

    def _catalog_in_stock_ids(self, products):
        """Cada producto según su empresa; uno compartido basta con que esté en un local de la app."""
        result = set()
        for company in products.company_id:
            result |= self._in_stock_ids(products.filtered(lambda p, c=company: p.company_id == c), company)
        shared = products.filtered(lambda p: not p.company_id)
        if shared:
            for company in self.env["res.company"].sudo().search([("x_app_show", "=", True)]):
                result |= self._in_stock_ids(shared, company)
        return result

    @staticmethod
    def _promotion_in_stock(data, in_stock):
        """Una oferta se muestra si queda algún producto; con varios grupos (combo o recompensa), alguno de cada uno."""
        needed = [g["product_ids"] for g in data["groups"]] or [data["product_ids"]]
        needed.append(data["reward_product_ids"])
        return all(any(pid in in_stock for pid in ids) for ids in needed if ids)

    # ------------------------------------------------------------------ catálogo
    @api.model
    def catalog(self, offset=0, limit=1000, category_prefixes=None):
        """Productos vendibles en caja. La app no habla con Odoo: el backend los copia.

        category_prefixes: lista de rutas de categoría a incluir (ej. 'Súper Charly / Despensa').
        """
        self._check()
        domain = [("available_in_pos", "=", True), ("sale_ok", "=", True)]
        if category_prefixes:
            or_domain = []
            for prefix in category_prefixes:
                or_domain = (["|"] + or_domain if or_domain else []) + [("categ_id.complete_name", "=like", prefix + "%")]
            domain += or_domain
        Product = self.env["product.product"].sudo().with_context(active_test=True, lang="es_CL")
        products = Product.search(domain, offset=int(offset), limit=int(limit), order="id")
        Order = self.env["pos.order"]
        in_stock = self._catalog_in_stock_ids(products)
        return [{
            "id": p.id,
            "name": p.with_context(display_default_code=False).display_name,
            "barcode": p.barcode,
            "price": p.lst_price,  # con IVA (el impuesto de venta incluye precio)
            "category": p.categ_id.complete_name,
            "category_id": p.categ_id.id,
            "company_id": p.company_id.id or None,
            "is_tobacco": Order._sc_app_is_tobacco(p),
            "age_restricted": bool(p.product_tmpl_id["sc_age_restricted"]) if "sc_age_restricted" in p.product_tmpl_id._fields else False,
            "has_image": bool(p.image_128),
            "in_stock": p.id in in_stock,
            "write_date": _dt(max(p.write_date, p.product_tmpl_id.write_date)),
        } for p in products]

    @api.model
    def product_images(self, product_ids, size=512):
        self._check()
        size = int(size) if int(size) in (128, 256, 512, 1024) else 512
        products = self.env["product.product"].sudo().browse([int(i) for i in product_ids]).exists()
        field = "image_%s" % size
        return {p.id: (p[field].decode() if p[field] else None) for p in products}

    @api.model
    def promotions(self):
        """Promociones propias vigentes (o futuras), sin las que dependen del cliente (Super Cliente)."""
        self._check()
        if "sc.promotion" not in self.env:
            return []
        today = fields.Date.context_today(self)
        promos = self.env["sc.promotion"].sudo().search([
            ("enabled", "=", True),
            ("use_partner_domain", "=", False),
            "|", ("date_type", "!=", "range"), "|", ("date_to", "=", False), ("date_to", ">=", today),
        ])
        app_images = image_stamps(self.env, "sc.promotion", "x_app_image", promos.ids)
        result = []
        payloads = promos._pos_payload()
        in_stock = {}  # empresa -> productos con stock de todas sus promociones
        for company in promos.company_id:
            ids = {pid for data, promo in zip(payloads, promos) if promo.company_id == company
                   for pid in data["product_ids"] + data["reward_product_ids"]}
            in_stock[company.id] = self._in_stock_ids(self.env["product.product"].sudo().browse(sorted(ids)), company)
        for data, promo in zip(payloads, promos):
            if promo.date_type == "specific" and promo.date_specific and promo.date_specific < today:
                continue
            company = promo.company_id
            products = self.env["product.product"].sudo().with_context(lang="es_CL").browse(data["product_ids"][:300])
            available = in_stock[company.id]
            data.update({
                "category_paths": sorted(set(products.mapped("categ_id.complete_name"))),
                "has_tobacco": any(self.env["pos.order"]._sc_app_is_tobacco(p) for p in products),
                "sample_products": [{"id": p.id, "name": p.with_context(display_default_code=False).display_name, "price": p.lst_price}
                                    for p in products.filtered(lambda p, a=available: p.id in a)[:5]],
                "in_stock": self._promotion_in_stock(data, available),
                "company_id": company.id,
                "store": company.x_app_store_name or company.name,
                "write_date": _dt(promo.write_date),
                "app_image_stamp": app_images.get(promo.id),
                "image_product_id": next((g["featured_ids"][0] for g in data["groups"] if g["featured_ids"]), None)
                or (data["product_ids"][0] if data["product_ids"] else None),
            })
            result.append(data)
        return result

    @api.model
    def promotion_images(self, promotion_ids):
        """Imágenes hechas para la app (1080 × 1350 px), en base64."""
        self._check()
        promos = self.env["sc.promotion"].sudo().browse([int(i) for i in promotion_ids]).exists()
        return {str(p.id): (p.x_app_image.decode() if p.x_app_image else None) for p in promos}

    # ------------------------------------------------------------------ consultor de precios
    def _price_checker_for(self, company):
        """Consultor de la sala de esa empresa (su caja de referencia) o uno en memoria."""
        Checker = self.env["sc.price.checker"].sudo()
        checker = Checker.search([("company_id", "=", company.id)], order="id", limit=1)
        return checker or Checker.new({
            "name": "App", "company_id": company.id, "show_promotions": True, "show_unit_price": True,
        })

    def _price_find(self, company, codes):
        """Producto de la empresa con alguno de los códigos (en orden de preferencia)."""
        scope = [("company_id", "in", (False, company.id)), ("sale_ok", "=", True)]
        Product = self.env["product.product"].sudo().with_company(company).with_context(active_test=True)
        found = Product.search([("barcode", "in", codes)] + scope, order="company_id, id")
        by_code = {}
        for p in found:
            by_code.setdefault(p.barcode, p)
        if "sc.product.barcode" in self.env:
            extras = self.env["sc.product.barcode"].sudo().search([
                ("name", "in", codes), ("company_id", "in", (False, company.id)),
                ("product_id.active", "=", True), ("product_id.sale_ok", "=", True),
            ], order="company_id, id")
            for e in extras:
                by_code.setdefault(e.name, e.product_id.with_company(company))
        packs = self.env["product.packaging"].sudo().search([
            ("barcode", "in", codes), ("company_id", "in", (False, company.id)),
        ])
        for pk in packs:
            p = pk.product_id
            if p.active and p.sale_ok and p.company_id.id in (False, company.id):
                by_code.setdefault(pk.barcode, p.with_company(company))
        for code in codes:
            if code in by_code:
                return by_code[code], code
        product = Product.search([("default_code", "=ilike", codes[0])] + scope, order="company_id, id", limit=1)
        return (product, codes[0]) if product else (Product, None)

    def _price_store(self, company, product, code):
        Order = self.env["pos.order"]
        tmpl = product.product_tmpl_id
        payload = {
            "company_id": company.id,
            "store": company.x_app_store_name or company.name,
            "product_id": product.id,
            "name": product.with_context(display_default_code=False, lang="es_CL").display_name,
            "matched_barcode": code,
            "category": product.categ_id.complete_name,
            "is_tobacco": Order._sc_app_is_tobacco(product),
            "age_restricted": bool(tmpl["sc_age_restricted"]) if "sc_age_restricted" in tmpl._fields else False,
            "has_image": bool(product.image_128),
            "write_date": _dt(max(product.write_date, tmpl.write_date)),
            "promotions": [],
            "offer_name": None,
            "unit_price_label": None,
        }
        if "sc.price.checker" not in self.env:
            # Sin el consultor de la sala: precio de la ficha con IVA y sin promociones
            taxes = product.taxes_id.filtered(lambda t: t.company_id == company)
            price = product.lst_price
            if taxes:
                price = taxes.compute_all(price, company.currency_id, 1.0, product=product)["total_included"]
            payload.update(price=round(price), regular_price=round(price))
            return payload
        checker = self._price_checker_for(company)
        price = checker._sc_price(product)
        offer_price, offer_name, promos = None, None, []
        for promo in checker._sc_active_promotions():
            try:
                match = checker._sc_promo_match(promo, product)
                if not match:
                    continue
                unit = checker._sc_offer_price(promo, price) if match == "main" else None
                # La caja aplica una sola promoción por unidad: la de mayor prioridad
                if unit is not None and offer_price is None and unit < price:
                    offer_price, offer_name = unit, promo.sc_web_badge or promo.name
                    continue
                promos.append({"id": promo.id, "name": promo.name,
                               "text": checker._sc_promo_text(promo, match, price)})
            except Exception:  # pylint: disable=broad-except
                continue
        final = offer_price if offer_price is not None else price
        unit_label = None
        if hasattr(tmpl, "_sc_content"):
            qty, uom = tmpl._sc_content()
            if qty and (uom != "u" or qty > 1):
                unit_price, word = tmpl._sc_unit_price(final)
                if unit_price:
                    from odoo.addons.supercharly_stock.models.fleje_format import format_clp
                    unit_label = "%s por %s" % (format_clp(unit_price), word)
        payload.update(price=final, regular_price=price, offer_name=offer_name,
                       promotions=promos[:4], unit_price_label=unit_label)
        return payload

    @api.model
    def price_lookup(self, codes):
        """Precio con IVA y promociones de hoy de un código escaneado en la app, por local.

        codes: formas posibles del código, la más probable primero (el backend las arma:
        con y sin ceros a la izquierda, UPC-A ↔ EAN-13, UPC-E expandido…).
        """
        self._check()
        codes = [str(c).strip()[:64] for c in (codes or []) if str(c).strip()][:12]
        if not codes:
            return []
        result = []
        companies = self.env["res.company"].sudo().search([("x_app_show", "=", True)])
        for company in companies:
            product, code = self._price_find(company, codes)
            if product:
                result.append(self._price_store(company, product, code))
        return result

    @api.model
    def banners(self):
        """Banners vigentes del carrusel, sin imágenes (el backend las pide solo si cambiaron)."""
        self._check()
        Banner = self.env["sc.app.banner"].sudo()
        today = Banner._sc_today()
        rows = Banner.search_read(
            [
                ("active", "=", True),
                "|", ("date_from", "=", False), ("date_from", "<=", today),
                "|", ("date_to", "=", False), ("date_to", ">=", today),
            ],
            ["title", "subtitle", "badge", "background_color", "text_style", "deep_link",
             "adults_only", "campaign", "sequence", "write_date"],
        )
        # La imagen vive en ir.attachment: preguntar ahí evita leer los bytes
        with_image = set(self.env["ir.attachment"].sudo().search([
            ("res_model", "=", "sc.app.banner"), ("res_field", "=", "image"),
            ("res_id", "in", [r["id"] for r in rows]),
        ]).mapped("res_id")) if rows else set()
        return [{
            "id": r["id"],
            "title": r["title"] or None,
            "subtitle": r["subtitle"] or None,
            "badge": r["badge"] or None,
            "background_color": r["background_color"],
            "text_style": r["text_style"],
            "deep_link": r["deep_link"] or None,
            "adults_only": r["adults_only"],
            "campaign": r["campaign"] or None,
            "has_image": r["id"] in with_image,
            "write_date": _dt(r["write_date"]),
        } for r in rows]

    @api.model
    def banner_images(self, banner_ids):
        self._check()
        banners = self.env["sc.app.banner"].sudo().browse([int(i) for i in banner_ids]).exists()
        return {b.id: (b.image.decode() if b.image else None) for b in banners}

    @api.model
    def stores(self):
        self._check()
        companies = self.env["res.company"].sudo().search([("x_app_show", "=", True)])
        return [{
            "company_id": c.id,
            "name": c.x_app_store_name or c.name,
            "legal_name": c.name,
            "street": ", ".join(filter(None, [c.street, c.street2, c.city])) or None,
            "phone": c.phone or None,
            "email": c.email or None,
            "hours": c.x_app_hours or None,
        } for c in companies]
