from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError


class ScAppCouponTemplate(models.Model):
    """Cupón que el cliente canjea con sus Charly Points desde la app.

    Cada plantilla usa un programa nativo de tipo Cupones (el que la caja sabe
    leer): al canjear se crea una loyalty.card de ese programa con 1 punto, a
    nombre del cliente, y la app muestra su código como QR.
    """

    _name = "sc.app.coupon.template"
    _description = "Cupón canjeable en la app"
    _order = "sequence, id"

    name = fields.Char("Título en la app", required=True, help="Ej. $1.000 de descuento")
    description = fields.Char("Condición", help="Ej. En compras sobre $10.000")
    active = fields.Boolean(default=True)
    published = fields.Boolean("Visible en la app", default=True)
    sequence = fields.Integer(default=10)
    points_cost = fields.Integer("Cuesta (puntos)", required=True)
    validity_days = fields.Integer("Días de vigencia", default=30, required=True)
    program_id = fields.Many2one(
        "loyalty.program",
        "Programa de cupones",
        required=True,
        domain=[("program_type", "=", "coupons")],
        help="Define el descuento o producto que aplica la caja. Su empresa vacía = vale en todos los locales.",
    )
    stores_label = fields.Char(
        "Dónde vale", compute="_compute_stores_label", store=True, readonly=False,
        help="Texto para la app, ej. Súper Charly y Bomba de Charly",
    )
    adults_only = fields.Boolean("Solo mayores de 18", help="Marcar si el cupón es de alcohol.")
    max_per_customer = fields.Integer("Máximo activos por cliente", default=0, help="0 = sin límite")
    image_1920 = fields.Image("Imagen", max_width=512, max_height=512)

    @api.depends("program_id.company_id")
    def _compute_stores_label(self):
        for tmpl in self:
            company = tmpl.program_id.company_id
            tmpl.stores_label = (company.x_app_store_name or company.name) if company else _(
                "Súper Charly y Bomba de Charly"
            )

    @api.constrains("points_cost", "validity_days")
    def _check_values(self):
        for tmpl in self:
            if tmpl.points_cost <= 0 or tmpl.validity_days <= 0:
                raise ValidationError(_("El costo y la vigencia del cupón deben ser mayores que cero."))

    def _sc_issue(self, partner):
        """Descuenta los puntos de la billetera y crea el cupón. Devuelve la loyalty.card."""
        self.ensure_one()
        if not self.active or not self.published:
            raise UserError(_("Este cupón ya no está disponible."))
        if self.adults_only and not partner.x_app_is_adult:
            raise UserError(_("Este cupón es solo para mayores de 18."))
        Card = self.env["loyalty.card"].sudo()
        if self.max_per_customer:
            active = Card.search_count([
                ("program_id", "=", self.program_id.id),
                ("partner_id", "=", partner.id),
                ("points", ">", 0),
            ])
            if active >= self.max_per_customer:
                raise UserError(_("Ya tienes el máximo de cupones activos de este tipo."))
        wallet = Card._sc_wallet_card(partner)
        # Bloquea la fila: dos canjes al mismo tiempo no pueden gastar el mismo saldo
        self.env.cr.execute("SELECT id FROM loyalty_card WHERE id = %s FOR UPDATE", (wallet.id,))
        wallet.invalidate_recordset(["points"])
        if wallet.points < self.points_cost:
            raise UserError(_("No tienes saldo suficiente para este cupón."))
        coupon = Card.with_context(action_no_send_mail=True).create({
            "program_id": self.program_id.id,
            "partner_id": partner.id,
            "points": 1,
            "expiration_date": fields.Date.context_today(self) + timedelta(days=self.validity_days),
        })
        wallet._sc_add_points(
            -self.points_cost,
            move_type="coupon",
            name=_("Cupón: %s", self.name),
            coupon_id=coupon.id,
        )
        return coupon
