import json
import logging
import math

from odoo import _, api, fields, models

from .res_config_settings import get_param

_logger = logging.getLogger(__name__)

TOBACCO_WORDS = ("cigarr", "tabac", "tabaq", "vapo")


class PosOrderLine(models.Model):
    _inherit = "pos.order.line"

    # Canje como descuento por línea (static/src/js/redeem_discount.js): la boleta
    # no admite ítems negativos, así que el canje se reparte en los productos.
    sc_reward_discount = fields.Float(
        "Descuento por canje", help="Pesos (con IVA) de canjes de puntos o cupones descontados en esta línea.")
    sc_reward_points_discount = fields.Float(
        "Descuento por Charly Points", help="Parte del descuento por canje pagada con puntos de la billetera.")


class PosOrder(models.Model):
    _inherit = "pos.order"

    sc_redeem_data = fields.Text("Canjes de la venta", readonly=True, copy=False,
                                 help="Puntos y cupones canjeados en la caja (como descuento por línea).")
    sc_redeem_done = fields.Boolean("Canje descontado", readonly=True, copy=False)
    sc_app_wallet_points = fields.Float("Charly Points usados", readonly=True, copy=False)

    sc_app_missions_done = fields.Boolean("Misiones revisadas", readonly=True, copy=False)

    # ------------------------------------------------------------------ reglas
    @api.model
    def _sc_app_is_tobacco(self, product):
        """El tabaco y los vapers nunca suman (Ley 19.419)."""
        if "sc_is_cigarette" in product._fields and product.sc_is_cigarette:
            return True
        path = (product.categ_id.complete_name or "").lower()
        return any(w in path for w in TOBACCO_WORDS)

    def _sc_app_app_programs(self):
        program = self.env["res.config.settings"].sc_app_wallet_program()
        coupon_programs = self.env["sc.app.coupon.template"].sudo().with_context(active_test=False).search([]).program_id
        return program | coupon_programs

    def _sc_app_points_for(self):
        """Puntos que genera la venta (negativo en devoluciones) y la base usada.

        Base = lo pagado con IVA de las líneas que suman (sin tabaco, después de
        promociones y del 10%), menos lo pagado con Charly Points o cupones de la
        app. 1 punto por cada N pesos completos, hacia abajo.
        """
        self.ensure_one()
        per_point = get_param(self.env, "amount_per_point") or 1000
        app_programs = self._sc_app_app_programs()
        rules = self.env["sc.app.points.rule"]._sc_rules_for(self.date_order, self.company_id)
        eligible = weighted = paid_with_points = 0.0
        for line in self.lines:
            if line.is_reward_line:
                if line.reward_id.program_id in app_programs:
                    paid_with_points += line.price_subtotal_incl
                continue
            if self._sc_app_is_tobacco(line.product_id):
                continue
            eligible += line.price_subtotal_incl
            weighted += line.price_subtotal_incl * (rules._sc_multiplier(line.product_id) if rules else 1.0)
        sign = -1 if eligible < 0 else 1
        eligible, weighted, paid_with_points = abs(eligible), abs(weighted), abs(paid_with_points)
        if eligible <= 0:
            return 0, 0.0
        base = max(eligible - paid_with_points, 0.0)
        # La parte pagada con puntos se descuenta en proporción (también del multiplicador)
        weighted_base = weighted * (base / eligible)
        points = math.floor(round(weighted_base, 2) / per_point)
        return sign * points, sign * base

    # ------------------------------------------------------------------ ganchos
    @api.model
    def _order_fields(self, ui_order):
        res = super()._order_fields(ui_order)
        redeem = ui_order.get("sc_redeem")
        if redeem and isinstance(redeem, list):
            res["sc_redeem_data"] = json.dumps(redeem)
        return res

    @api.model
    def _process_order(self, order, draft, existing_order):
        order_id = super()._process_order(order, draft, existing_order)
        if not draft:
            pos_order = self.browse(order_id)
            try:
                with self.env.cr.savepoint():
                    pos_order._sc_apply_redeem()
            except Exception:  # nunca impedir que la venta se sincronice
                _logger.exception("App Charly: no se descontó el canje de la venta %s", order_id)
            try:
                with self.env.cr.savepoint():
                    pos_order._sc_app_award_points()
            except Exception:  # nunca impedir que la venta se sincronice
                _logger.exception("App Charly: no se pudieron sumar puntos a la venta %s", order_id)
            try:
                with self.env.cr.savepoint():
                    pos_order._sc_app_award_missions()
            except Exception:  # la retoma _cron_app_missions
                _logger.exception("App Charly: no se pudo sumar la venta %s a las misiones", order_id)
        return order_id

    def _sc_app_award_missions(self):
        """Mueve el avance de las misiones del cliente. Una sola vez por venta."""
        Mission = self.env["sc.app.mission"].sudo()
        for order in self.sudo():
            if order.sc_app_missions_done or order.state not in ("paid", "done", "invoiced"):
                continue
            originals = order.lines.refunded_orderline_id.order_id
            if originals:
                Mission._sc_apply_refund(originals)
            partner = order.partner_id.commercial_partner_id if order.partner_id else False
            registered = partner and partner.x_app_registered
            if registered and order.date_order >= (partner.x_app_registered_at or order.date_order):
                Mission._sc_apply_order(order, partner)
            if originals or registered:
                order.sc_app_missions_done = True

    @api.model
    def _cron_app_missions(self):
        """Repasa las ventas de clientes de la app de los últimos dos días que fallaron
        al llegar (ej. dos cajas atendiendo a la vez al mismo cliente)."""
        since = fields.Datetime.subtract(fields.Datetime.now(), days=2)
        orders = self.sudo().search([
            ("date_order", ">=", since), ("sc_app_missions_done", "=", False),
            ("state", "in", ("paid", "done", "invoiced")), ("partner_id.x_app_registered", "=", True),
        ], order="id")
        for order in orders:
            try:
                with self.env.cr.savepoint():
                    order._sc_app_award_missions()
            except Exception:
                _logger.exception("App Charly: no se pudo sumar la venta %s a las misiones", order.id)

    def _sc_apply_redeem(self):
        """Descuenta lo canjeado en la caja (descuento por línea): puntos de la
        billetera (con su movimiento "Usaste saldo") y cupones, que quedan en 0.

        pos_loyalty lo hacía con la línea negativa en confirm_coupon_programs; como
        la caja ya no la manda, se hace aquí, también para ventas sin conexión.
        Una sola vez por venta.
        """
        Card = self.env["loyalty.card"].sudo()
        wallet = self.env["res.config.settings"].sc_app_wallet_program()
        for order in self.sudo():
            if order.sc_redeem_done or not order.sc_redeem_data:
                continue
            try:
                items = json.loads(order.sc_redeem_data) or []
            except ValueError:
                items = []
            wallet_points = 0.0
            for item in items:
                try:
                    card_id = int(item.get("coupon_id") or 0)
                    points = float(item.get("points") or 0.0)
                except (TypeError, ValueError):
                    continue
                card = Card.browse(card_id).exists() if card_id > 0 else Card
                if not card or points <= 0:
                    continue
                if wallet and card.program_id == wallet:
                    move = card._sc_add_points(
                        -points, "redeem", name=_("Usaste saldo"), pos_order_id=order.id,
                        amount=order.amount_total, company_id=order.company_id.id,
                    )
                    wallet_points += -sum(move.mapped("points"))
                else:
                    card.points = max(card.points - points, 0.0)
            order.write({"sc_redeem_done": True, "sc_app_wallet_points": wallet_points})

    def _sc_app_award_points(self):
        Move = self.env["sc.app.point.move"].sudo()
        for order in self.sudo():
            partner = order.partner_id.commercial_partner_id if order.partner_id else False
            if not partner or not partner.x_app_registered:
                continue
            if order.state not in ("paid", "done", "invoiced"):
                continue
            if Move.search_count([("pos_order_id", "=", order.id), ("move_type", "in", ("earn", "refund"))]):
                continue  # ya procesada
            points, base = order._sc_app_points_for()
            card = self.env["loyalty.card"]._sc_wallet_card(partner)
            if not card:
                continue
            store = order.company_id
            common = dict(pos_order_id=order.id, amount=order.amount_total, base_amount=base, company_id=store.id)
            if points > 0:
                card._sc_add_points(points, "earn", name=_("Compra de $%s", "{:,.0f}".format(order.amount_total).replace(",", ".")), **common)
            elif points < 0:
                # Devolución: resta lo que generaron las ventas originales, como máximo
                originals = order.lines.refunded_orderline_id.order_id
                earned = sum(Move.search([("pos_order_id", "in", originals.ids), ("move_type", "=", "earn")]).mapped("points"))
                refunded = -sum(Move.search([
                    ("move_type", "=", "refund"), ("pos_order_id.lines.refunded_orderline_id.order_id", "in", originals.ids)
                ]).mapped("points"))
                to_remove = min(-points, max(earned - refunded, 0)) if originals else -points
                if to_remove:
                    card._sc_add_points(-to_remove, "refund", name=_("Devolución de $%s", "{:,.0f}".format(-order.amount_total).replace(",", ".")), **common)

    def confirm_coupon_programs(self, coupon_data):
        """Deja en el historial los canjes de saldo hechos en la caja."""
        result = super().confirm_coupon_programs(coupon_data)
        try:
            # Un cupón de la app es de un solo uso: la regla de su programa (solo la
            # condición del mínimo) le devolvería el punto gastado.
            coupon_programs = self._sc_app_app_programs() - self.env["res.config.settings"].sc_app_wallet_program()
            used = self.lines.filtered(lambda l: l.is_reward_line and l.reward_id.program_id in coupon_programs).coupon_id
            if used:
                used.sudo().write({"points": 0})
        except Exception:
            _logger.exception("App Charly: no se cerró el cupón de la venta %s", self.id)
        try:
            wallet = self.env["res.config.settings"].sc_app_wallet_program()
            spent = sum(-l.points_cost for l in self.lines if l.is_reward_line and l.reward_id.program_id == wallet)
            card = self.lines.filtered(lambda l: l.is_reward_line and l.reward_id.program_id == wallet).coupon_id[:1]
            if card and spent:
                card = card.sudo()
                card.x_app_last_move_date = self.env.cr.now()
                self.env["sc.app.point.move"].sudo().create({
                    "partner_id": card.partner_id.id,
                    "card_id": card.id,
                    "move_type": "redeem",
                    "points": spent,
                    "amount": self.amount_total,
                    "company_id": self.company_id.id,
                    "pos_order_id": self.id,
                    "name": _("Usaste saldo"),
                })
        except Exception:
            _logger.exception("App Charly: no se registró el canje de la venta %s", self.id)
        return result
