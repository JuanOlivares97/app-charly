"""API que usa el backend FastAPI (execute_kw sobre `sc.app.api`).

Solo el usuario técnico (grupo `group_app_api`) puede llamarla. Cada método
valida sus datos y trabaja con sudo, así el usuario técnico no necesita
permisos sobre contactos, productos ni tarjetas.
"""

from datetime import date

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from .res_config_settings import get_param
from .res_partner import clean_rut, format_rut


def _date(value):
    return fields.Date.to_string(value) if value else None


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
        """Baja de la app: deja de ser Super Cliente y el QR deja de servir (el contacto queda)."""
        self._check()
        partner = self._partner(partner_id)
        partner.write({"x_app_registered": False, "x_app_customer_code": False})
        for company in self.env["res.company"].sudo().search([]):
            partner.with_company(company).write({"barcode": False})
        return True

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
        return [dict(self._move_payload(m), partner_id=m.partner_id.id) for m in moves]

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
        result = []
        for data, promo in zip(promos._pos_payload(), promos):
            if promo.date_type == "specific" and promo.date_specific and promo.date_specific < today:
                continue
            company = promo.company_id
            products = self.env["product.product"].sudo().with_context(lang="es_CL").browse(data["product_ids"][:300])
            data.update({
                "category_paths": sorted(set(products.mapped("categ_id.complete_name"))),
                "has_tobacco": any(self.env["pos.order"]._sc_app_is_tobacco(p) for p in products),
                "sample_products": [{"id": p.id, "name": p.with_context(display_default_code=False).display_name, "price": p.lst_price} for p in products[:5]],
                "company_id": company.id,
                "store": company.x_app_store_name or company.name,
                "write_date": _dt(promo.write_date),
                "image_product_id": next((g["featured_ids"][0] for g in data["groups"] if g["featured_ids"]), None)
                or (data["product_ids"][0] if data["product_ids"] else None),
            })
            result.append(data)
        return result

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
