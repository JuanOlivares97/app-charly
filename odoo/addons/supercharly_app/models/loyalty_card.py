import logging
from datetime import timedelta

from odoo import _, api, fields, models

from .res_config_settings import get_param

_logger = logging.getLogger(__name__)


class LoyaltyCard(models.Model):
    _inherit = "loyalty.card"

    x_app_last_move_date = fields.Datetime(
        "Último movimiento (app)",
        help="Suma o canje. El saldo vence tras los días configurados sin movimientos.",
        index=True,
    )

    @api.model
    def _sc_wallet_card(self, partner, create=True):
        program = self.env["res.config.settings"].sc_app_wallet_program()
        if not program:
            return self.browse()
        card = self.sudo().search([("partner_id", "=", partner.id), ("program_id", "=", program.id)], limit=1)
        if not card and create:
            card = self.sudo().with_context(action_no_send_mail=True).create({
                "program_id": program.id,
                "partner_id": partner.id,
                "points": 0,
                "x_app_last_move_date": fields.Datetime.now(),
            })
        return card

    def _sc_add_points(self, points, move_type, name=None, **move_vals):
        """Suma (o resta) puntos a la tarjeta y deja el movimiento. Nunca deja el saldo bajo cero."""
        self.ensure_one()
        card = self.sudo()
        if points < 0:
            points = -min(-points, max(card.points, 0))
        if not points and move_type not in ("expire",):
            return self.env["sc.app.point.move"]
        card.write({"points": card.points + points, "x_app_last_move_date": fields.Datetime.now()})
        return self.env["sc.app.point.move"].sudo().create(dict(
            partner_id=card.partner_id.id,
            card_id=card.id,
            move_type=move_type,
            points=points,
            name=name,
            **move_vals,
        ))

    @api.model
    def _cron_expire_inactive_wallets(self):
        """Deja en cero el saldo de billeteras sin movimientos (sumar o canjear) en N días."""
        program = self.env["res.config.settings"].sc_app_wallet_program()
        if not program:
            return
        days = get_param(self.env, "expiry_days") or 183
        limit = fields.Datetime.now() - timedelta(days=days)
        cards = self.sudo().search([
            ("program_id", "=", program.id),
            ("points", ">", 0),
            "|",
            ("x_app_last_move_date", "<", limit),
            "&", ("x_app_last_move_date", "=", False), ("create_date", "<", limit),
        ])
        for card in cards:
            card._sc_add_points(-card.points, move_type="expire", name=_("Saldo vencido tras %s días sin uso", days))
        _logger.info("App Charly: %s billeteras vencidas", len(cards))
