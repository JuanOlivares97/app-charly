from odoo import api, fields, models


class ScAppPointsRule(models.Model):
    """Multiplicador de puntos para campañas (ej. puntos dobles en cervezas el viernes).

    En la v1 no hay reglas cargadas: todo suma x1. Si varias reglas calzan con una
    línea, se usa el multiplicador más alto (no se multiplican entre sí).
    """

    _name = "sc.app.points.rule"
    _description = "Regla de puntos extra (Charly Points)"
    _order = "sequence, id"

    name = fields.Char("Nombre", required=True)
    active = fields.Boolean(default=True)
    sequence = fields.Integer(default=10)
    multiplier = fields.Float("Multiplicador", default=2.0, required=True)
    date_from = fields.Date("Desde")
    date_to = fields.Date("Hasta")
    weekday_ids = fields.Char(
        "Días de la semana", help="Números separados por coma, 0 = lunes … 6 = domingo. Vacío: todos."
    )
    company_ids = fields.Many2many("res.company", string="Locales", help="Vacío: todos los locales.")
    categ_ids = fields.Many2many("product.category", string="Categorías", help="Incluye subcategorías. Vacío: todas.")
    product_ids = fields.Many2many("product.product", string="Productos", help="Vacío: todos.")

    @api.model
    def _sc_rules_for(self, when, company):
        day = when.date()
        rules = self.sudo().search([])
        result = self.browse()
        for rule in rules:
            if rule.date_from and day < rule.date_from:
                continue
            if rule.date_to and day > rule.date_to:
                continue
            if rule.weekday_ids:
                days = {int(d) for d in rule.weekday_ids.split(",") if d.strip().isdigit()}
                if day.weekday() not in days:
                    continue
            if rule.company_ids and company not in rule.company_ids:
                continue
            result |= rule
        return result

    def _sc_multiplier(self, product):
        best = 1.0
        for rule in self:
            if rule.product_ids and product not in rule.product_ids:
                continue
            if rule.categ_ids and not any(
                product.categ_id.parent_path.startswith(c.parent_path) for c in rule.categ_ids if c.parent_path
            ):
                continue
            best = max(best, rule.multiplier)
        return best
