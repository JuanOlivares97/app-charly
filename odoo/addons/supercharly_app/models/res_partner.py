import secrets

from odoo import api, fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    x_app_registered = fields.Boolean(
        "Registrado en la app",
        help="Lo marca el backend al registrarse. Tu módulo de promociones lo revisa para el 10% Super Cliente.",
        index=True,
    )
    x_app_registered_at = fields.Datetime("Fecha de registro en la app")
    x_birthdate = fields.Date("Fecha de nacimiento")
    x_app_customer_code = fields.Char(
        "Código de cliente app",
        copy=False,
        index=True,
        help="Código propio que va en el QR. No es el RUT, para no exponer datos personales.",
    )

    _sql_constraints = [
        ("x_app_customer_code_uniq", "unique(x_app_customer_code)", "El código de cliente app debe ser único."),
    ]

    @api.model
    def _app_new_customer_code(self):
        return secrets.token_hex(6).upper()

    # TODO paso 2: al registrar, copiar x_app_customer_code a `barcode`
    # para que el PdV lo reconozca al escanear el QR (ProductScreen.js).
