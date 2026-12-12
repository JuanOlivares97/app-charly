from datetime import timedelta

from odoo import api, fields, models

INACTIVITY_DAYS = 183  # 6 meses sin uso


class LoyaltyCard(models.Model):
    _inherit = "loyalty.card"

    @api.model
    def _cron_expire_inactive_wallets(self):
        """Deja en cero el saldo de billeteras sin movimientos en 6 meses.

        TODO paso 2: definir "uso" (¿sumar o canjear?), registrar el ajuste en el
        historial y probar en la copia de la base antes de activar el cron.
        """
        limit = fields.Datetime.now() - timedelta(days=INACTIVITY_DAYS)
        return limit
