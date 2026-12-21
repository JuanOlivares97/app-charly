from odoo import api, fields, models

PARAM = "supercharly_app."

DEFAULTS = {
    "amount_per_point": 1000,  # $ pagados (con IVA) por cada punto
    "welcome_bonus": 1000,  # puntos al registrarse en la app (por confirmar)
    "expiry_days": 183,  # 6 meses sin movimientos
    "mission_monthly_cap": 0,  # puntos de misiones por cliente al mes (0 = sin tope)
    "history_months": 12,  # meses de compras que la app muestra (cuida el servidor)
}


def get_param(env, key, cast=int):
    value = env["ir.config_parameter"].sudo().get_param(PARAM + key)
    if value in (None, False, ""):
        return DEFAULTS.get(key)
    try:
        return cast(value)
    except (TypeError, ValueError):
        return DEFAULTS.get(key)


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    sc_app_amount_per_point = fields.Integer(
        "Pesos por punto",
        config_parameter=PARAM + "amount_per_point",
        default=DEFAULTS["amount_per_point"],
        help="Monto pagado (con IVA, después de promociones) que da 1 punto. Se redondea hacia abajo.",
    )
    sc_app_welcome_bonus = fields.Integer(
        "Bono de bienvenida (puntos)",
        config_parameter=PARAM + "welcome_bonus",
        default=DEFAULTS["welcome_bonus"],
        help="Puntos que recibe el cliente al registrarse en la app. 0 = sin bono.",
    )
    sc_app_expiry_days = fields.Integer(
        "Días sin movimientos para vencer",
        config_parameter=PARAM + "expiry_days",
        default=DEFAULTS["expiry_days"],
    )
    sc_app_history_months = fields.Integer(
        "Meses de historial de compras",
        config_parameter=PARAM + "history_months",
        default=DEFAULTS["history_months"],
        help="Cuántos meses hacia atrás ve el cliente sus compras en la app. Menos meses = consultas más livianas.",
    )
    sc_app_mission_monthly_cap = fields.Integer(
        "Tope mensual de puntos por cliente",
        config_parameter=PARAM + "mission_monthly_cap",
        default=DEFAULTS["mission_monthly_cap"],
        help="Suma los premios de todas las misiones del mes. Si un premio pasa el tope, se entrega solo lo que queda. "
        "0 = sin tope.",
    )
    sc_app_wallet_program_id = fields.Many2one(
        "loyalty.program",
        "Programa billetera",
        config_parameter=PARAM + "wallet_program_id",
        domain=[("program_type", "=", "loyalty")],
    )

    @api.model
    def sc_app_wallet_program(self):
        program_id = get_param(self.env, "wallet_program_id")
        program = self.env["loyalty.program"].sudo().browse(program_id or 0).exists()
        if not program:
            program = self.env.ref("supercharly_app.wallet_program", raise_if_not_found=False)
        return program.sudo() if program else self.env["loyalty.program"]


class ResCompany(models.Model):
    _inherit = "res.company"

    x_app_store_name = fields.Char("Nombre del local en la app", help="Ej. Súper Charly, Bomba de Charly.")
    x_app_hours = fields.Char("Horario del local (app)", help="Ej. Lun-Vie 07:30–21:30 · Sáb, Dom y festivos 08:30–21:30")
    x_app_show = fields.Boolean("Mostrar en la app", default=True)
