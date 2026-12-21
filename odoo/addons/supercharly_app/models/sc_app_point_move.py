from odoo import fields, models

MOVE_TYPES = [
    ("earn", "Compra"),
    ("redeem", "Usaste saldo"),
    ("coupon", "Canje por cupón"),
    ("refund", "Devolución"),
    ("welcome", "Bono de bienvenida"),
    ("bonus", "Puntos extra"),
    ("expire", "Vencimiento"),
    ("adjust", "Ajuste"),
]


class ScAppPointMove(models.Model):
    """Historial de la billetera que ve el cliente en la app (pantalla Mi billetera).

    El saldo vive en loyalty.card (lo que la caja usa); aquí queda el porqué de
    cada cambio, con el monto de la compra y el local.
    """

    _name = "sc.app.point.move"
    _description = "Movimiento de Charly Points"
    _order = "date desc, id desc"

    partner_id = fields.Many2one("res.partner", "Cliente", required=True, index=True, ondelete="cascade")
    card_id = fields.Many2one("loyalty.card", "Tarjeta", index=True, ondelete="set null")
    date = fields.Datetime("Fecha", required=True, default=fields.Datetime.now, index=True)
    move_type = fields.Selection(MOVE_TYPES, "Tipo", required=True, index=True)
    points = fields.Float("Puntos", required=True, help="Positivo suma, negativo resta.")
    amount = fields.Float("Monto de la compra", help="Total pagado de la venta (con IVA).")
    base_amount = fields.Float("Base de cálculo", help="Monto que generó puntos (sin tabaco ni lo pagado con puntos).")
    company_id = fields.Many2one("res.company", "Local")
    pos_order_id = fields.Many2one("pos.order", "Venta", index=True, ondelete="set null")
    coupon_id = fields.Many2one("loyalty.card", "Cupón generado", ondelete="set null")
    mission_id = fields.Many2one("sc.app.mission", "Misión", index=True, ondelete="set null")
    name = fields.Char("Detalle")
