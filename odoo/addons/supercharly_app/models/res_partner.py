import re
import secrets
from datetime import date

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


def clean_rut(rut):
    """'12.345.678-5' -> ('12345678', '5'). Lanza ValueError si el dígito no cuadra."""
    value = re.sub(r"[^0-9kK]", "", rut or "").upper()
    if len(value) < 2:
        raise ValueError("RUT vacío")
    body, dv = value[:-1], value[-1]
    total, factor = 0, 2
    for digit in reversed(body):
        total += int(digit) * factor
        factor = 2 if factor == 7 else factor + 1
    expected = 11 - total % 11
    expected = "0" if expected == 11 else "K" if expected == 10 else str(expected)
    if dv != expected:
        raise ValueError("Dígito verificador inválido")
    return body.lstrip("0"), dv


def format_rut(body, dv):
    return "{:,}".format(int(body)).replace(",", ".") + "-" + dv


class ResPartner(models.Model):
    _inherit = "res.partner"

    x_app_registered = fields.Boolean(
        "Registrado en la app",
        index=True,
        copy=False,
        help="Lo marca el backend al registrarse. La promoción Super Cliente revisa este campo "
        "(dominio de contacto: [('x_app_registered', '=', True)]).",
    )
    x_app_registered_at = fields.Datetime("Fecha de registro en la app", copy=False)
    x_birthdate = fields.Date("Fecha de nacimiento")
    x_app_is_adult = fields.Boolean("Mayor de 18", compute="_compute_x_app_is_adult")
    x_app_customer_code = fields.Char(
        "Código de cliente app",
        copy=False,
        index=True,
        help="Código propio que va en el QR. No es el RUT, para no exponer datos personales.",
    )
    x_app_point_move_ids = fields.One2many("sc.app.point.move", "partner_id", "Movimientos Charly Points")
    x_app_points = fields.Float("Charly Points", compute="_compute_x_app_points")

    _sql_constraints = [
        ("x_app_customer_code_uniq", "unique(x_app_customer_code)", "El código de cliente app debe ser único."),
    ]

    @api.depends("x_birthdate")
    def _compute_x_app_is_adult(self):
        today = date.today()
        for partner in self:
            b = partner.x_birthdate
            partner.x_app_is_adult = bool(b) and (today.year - b.year - ((today.month, today.day) < (b.month, b.day))) >= 18

    def _compute_x_app_points(self):
        program = self.env["res.config.settings"].sc_app_wallet_program()
        for partner in self:
            card = self.env["loyalty.card"].sudo().search(
                [("partner_id", "=", partner.id), ("program_id", "=", program.id)], limit=1
            ) if program and partner.id else False
            partner.x_app_points = card.points if card else 0

    @api.model
    def _app_new_customer_code(self):
        """'042' + 8 dígitos. El 042 es el prefijo de cliente de la nomenclatura de
        códigos de barras; la app muestra solo los 8 dígitos (4821 7730)."""
        for _attempt in range(20):
            code = "042%08d" % secrets.randbelow(10**8)
            if not self.sudo().with_context(active_test=False).search_count([("x_app_customer_code", "=", code)]):
                return code
        raise ValidationError(_("No se pudo generar un código de cliente único."))

    def _sc_app_set_barcode(self):
        """Copia el código del QR al código de barras de cada empresa.

        `barcode` es dependiente de la empresa en Odoo 16: sin esto la caja de una
        de las sociedades no reconocería al cliente al escanear.
        """
        companies = self.env["res.company"].sudo().search([])
        for partner in self.filtered("x_app_customer_code"):
            for company in companies:
                partner.sudo().with_company(company).write({"barcode": partner.x_app_customer_code})

    @api.model
    def _sc_app_find_by_rut(self, rut):
        body, dv = clean_rut(rut)
        vat = "CL%s%s" % (body, dv)
        Partner = self.sudo().with_context(active_test=False)
        partner = Partner.search([("vat", "=", vat)], order="x_app_registered desc, id", limit=1)
        if not partner and "document_number" in self._fields:
            partner = Partner.search([("document_number", "=", format_rut(body, dv))], order="id", limit=1)
        return partner, body, dv
