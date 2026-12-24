from datetime import timedelta

from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

PAID = ("paid", "done", "invoiced")
STORE_MONTHS = 12  # "compró en el local" mira estos meses


class ScAppPush(models.Model):
    """Notificación push que escribe el encargado.

    Aquí se define el mensaje y a quién va. El backend de la app la recoge cada minuto,
    la envía solo a quienes aceptaron ofertas por notificación y devuelve los resultados.
    """

    _name = "sc.app.push"
    _description = "Notificación push de la app"
    _order = "id desc"
    _rec_name = "title"

    # Lo que recibe el cliente: queda fijo desde que se manda a enviar
    LOCKED = {
        "title", "body", "link_type", "mission_id", "promotion_id", "audience", "days", "partner_ids", "company_ids",
        "adults_only", "scheduled_at",
    }

    title = fields.Char("Título", required=True, size=65, help="Hasta 40 caracteres se ve completo en casi todos los teléfonos.")
    body = fields.Text("Mensaje", required=True, help="Hasta 240 caracteres. Lo más importante, al principio.")
    link_type = fields.Selection([
        ("home", "El inicio"),
        ("offers", "Las ofertas"),
        ("offer", "Una oferta"),
        ("mission", "Una misión"),
        ("coupons", "Los cupones"),
        ("wallet", "La billetera"),
    ], "Al tocarla abre", default="home", required=True)
    mission_id = fields.Many2one("sc.app.mission", "Misión", domain=[("state", "=", "published")], ondelete="set null")
    promotion_id = fields.Many2one("sc.promotion", "Oferta", domain=[("enabled", "=", True)], ondelete="set null")

    audience = fields.Selection([
        ("all", "Todos"),
        ("partners", "Clientes que elijo"),
        ("inactive", "Sin comprar hace tiempo"),
        ("new", "Nuevos en la app"),
    ], "Clientes", default="all", required=True)
    days = fields.Integer("Días", default=30, help="Sin comprar: ninguna compra identificada en estos días. "
                                                   "Nuevos: registrados en estos últimos días.")
    partner_ids = fields.Many2many("res.partner", string="Clientes elegidos", domain=[("x_app_registered", "=", True)])
    company_ids = fields.Many2many(
        "res.company", string="Compraron en",
        help="Clientes con alguna compra identificada en estos locales en los últimos 12 meses. Vacío: todos.")
    adults_only = fields.Boolean(
        "Es de alcohol", help="Solo llega a mayores de 18 y se agrega “Beber con moderación”.")
    audience_count = fields.Integer("Clientes que calzan", compute="_compute_audience_count")

    scheduled_at = fields.Datetime("Enviar el", copy=False, help="Vacío: apenas aprietes Enviar.")
    state = fields.Selection([
        ("draft", "Borrador"), ("queued", "Por enviar"), ("sending", "Enviando"), ("sent", "Enviada"),
    ], "Estado", default="draft", required=True, readonly=True, copy=False, index=True)
    sent_at = fields.Datetime("Enviada el", readonly=True, copy=False)
    sent_count = fields.Integer("Enviadas", readonly=True, copy=False)
    opened_count = fields.Integer("Abiertas", readonly=True, copy=False, help="Se actualiza durante 7 días.")
    no_consent_count = fields.Integer("No aceptan ofertas", readonly=True, copy=False)
    no_device_count = fields.Integer(
        "Sin teléfono activo", readonly=True, copy=False,
        help="No dieron permiso de notificaciones o cerraron sesión. La ven igual en la app, en Notificaciones.")
    failed_count = fields.Integer("Con error", readonly=True, copy=False)

    @api.constrains("body")
    def _check_body(self):
        for p in self:
            if not (p.body or "").strip() or len(p.body) > 240:
                raise ValidationError(_("El mensaje debe tener entre 1 y 240 caracteres."))

    @api.constrains("audience", "days")
    def _check_days(self):
        for p in self:
            if p.audience in ("inactive", "new") and p.days <= 0:
                raise ValidationError(_("Los días deben ser mayores que cero."))

    def write(self, vals):
        if self.LOCKED & vals.keys() and any(p.state != "draft" for p in self):
            raise UserError(_("Esta notificación ya se mandó a enviar. Cancélala o duplícala para cambiarla."))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_check(self):
        if any(p.state in ("queued", "sending") for p in self):
            raise UserError(_("Cancela el envío antes de eliminarla."))

    # ------------------------------------------------------------------ destinatarios
    @api.depends("audience", "days", "partner_ids", "company_ids", "adults_only")
    def _compute_audience_count(self):
        for p in self:
            p.audience_count = len(p._sc_recipients())

    def _sc_buyers(self, domain):
        groups = self.env["pos.order"].sudo().read_group(
            [("partner_id.x_app_registered", "=", True), ("state", "in", PAID)] + domain, ["partner_id"], ["partner_id"])
        return {g["partner_id"][0] for g in groups}

    def _sc_recipients(self):
        """Ids de los clientes de la app que calzan. El consentimiento lo revisa el backend."""
        self.ensure_one()
        now = fields.Datetime.now()
        domain = [("x_app_registered", "=", True)]
        if self.audience == "partners":
            domain.append(("id", "in", self.partner_ids._origin.ids))
        elif self.audience == "new":
            domain.append(("x_app_registered_at", ">=", now - timedelta(days=self.days)))
        if self.adults_only:
            today = fields.Date.context_today(self.with_context(tz="America/Santiago"))
            domain.append(("x_birthdate", "<=", today - relativedelta(years=18)))
        ids = set(self.env["res.partner"].sudo().search(domain).ids)
        if self.audience == "inactive":
            ids -= self._sc_buyers([("date_order", ">=", now - timedelta(days=self.days))])
        if self.company_ids and self.audience != "partners":
            ids &= self._sc_buyers([("date_order", ">=", now - relativedelta(months=STORE_MONTHS)),
                                    ("company_id", "in", self.company_ids._origin.ids)])
        return ids

    # ------------------------------------------------------------------ envío
    def _sc_deep_link(self):
        self.ensure_one()
        return {
            "home": None,
            "offers": "supercharly://ofertas",
            "offer": "supercharly://ofertas/%s" % self.promotion_id.id,
            "mission": "supercharly://misiones/%s" % self.mission_id.id,
            "coupons": "supercharly://cupones",
            "wallet": "supercharly://billetera",
        }[self.link_type]

    def action_send(self):
        for p in self:
            if p.state != "draft":
                raise UserError(_("Esta notificación ya se mandó a enviar."))
            if (p.link_type == "offer" and not p.promotion_id) or (p.link_type == "mission" and not p.mission_id):
                raise UserError(_("Elige qué se abre al tocar la notificación."))
            if p.link_type == "mission" and p.mission_id.adults_only:
                p.adults_only = True
            if not p._sc_recipients():
                raise UserError(_("Ningún cliente de la app calza con lo que elegiste."))
            p.state = "queued"

    def action_cancel(self):
        # Bloquea la fila: el backend podría estar tomándola en este momento
        self.env.cr.execute("SELECT id FROM sc_app_push WHERE id IN %s FOR UPDATE", (tuple(self.ids),))
        self.invalidate_recordset(["state"])
        if any(p.state != "queued" for p in self):
            raise UserError(_("Ya se empezó a enviar: no se puede cancelar."))
        self.write({"state": "draft"})

    def action_duplicate(self):
        self.ensure_one()
        return {"type": "ir.actions.act_window", "res_model": self._name, "res_id": self.copy().id, "view_mode": "form"}
