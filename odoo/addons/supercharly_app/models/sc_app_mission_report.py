from datetime import timedelta

from odoo import _, fields, models

from .sc_app_mission import PAID, utc_start


class ScAppMissionReport(models.TransientModel):
    """Compara lo que compraron los clientes que ven la misión con el grupo de control.

    Se calcula solo al abrirlo. Cuenta a todos los que ven la misión, participen o no:
    comparar solo a quienes la completaron la haría ver mejor de lo que es.
    """

    _name = "sc.app.mission.report"
    _description = "Informe de misión"

    mission_id = fields.Many2one("sc.app.mission", "Misión", required=True, ondelete="cascade")
    date_start = fields.Datetime("Desde")
    date_end = fields.Datetime("Hasta")
    participants = fields.Integer("Clientes con avance")
    completed = fields.Integer("Misiones completadas")
    points_given = fields.Integer("Puntos entregados")
    line_ids = fields.One2many("sc.app.mission.report.line", "report_id")
    ticket_diff = fields.Float("Ticket promedio (% de diferencia)", digits=(16, 1))
    visits_diff = fields.Float("Compras por cliente (% de diferencia)", digits=(16, 1))
    sales_diff = fields.Float("Ventas por cliente (% de diferencia)", digits=(16, 1))
    has_control = fields.Boolean()

    def _sc_group(self, partner_ids, start, end):
        rows, orders = [], 0
        if partner_ids:
            Order = self.env["pos.order"].sudo()
            domain = [
                ("partner_id", "in", list(partner_ids)), ("state", "in", PAID),
                ("date_order", ">=", start), ("date_order", "<", end),
            ]
            if self.mission_id.company_ids:
                domain.append(("company_id", "in", self.mission_id.company_ids.ids))
            rows = Order.read_group(domain, ["amount_total:sum"], ["partner_id"])
            orders = Order.search_count(domain + [("amount_total", ">", 0)])
        total, count = sum(r["amount_total"] for r in rows), len(partner_ids)
        return {
            "customers": count, "buyers": len(rows), "orders": orders, "sales": total,
            "ticket": total / orders if orders else 0.0,
            "visits_per_customer": orders / count if count else 0.0,
            "sales_per_customer": total / count if count else 0.0,
        }

    def _sc_compute(self):
        self.ensure_one()
        mission = self.mission_id.sudo()
        start, end = mission._sc_start(), fields.Datetime.now() + timedelta(seconds=1)
        if mission.date_to:
            end = min(end, utc_start(mission.date_to + timedelta(days=1)))
        end = max(end, start)
        population = mission._sc_population()
        control = {pid for pid in population if mission._sc_in_control(pid)}
        groups = []
        for label, ids in ((_("Ven la misión"), population - control), (_("Grupo de control"), control)):
            before = self._sc_group(ids, start - (end - start), start)
            groups.append(dict(self._sc_group(ids, start, end), name=label, sales_before=before["sales_per_customer"]))
        seen, ctrl = groups

        def diff(key):
            return (seen[key] / ctrl[key] - 1) * 100 if ctrl[key] else 0.0

        self.write({
            "date_start": start, "date_end": end, "has_control": bool(ctrl["buyers"]),
            "line_ids": [(5, 0, 0)] + [(0, 0, g) for g in groups],
            "participants": mission.participant_count, "completed": mission.completed_count,
            "points_given": mission.points_given, "ticket_diff": diff("ticket"),
            "visits_diff": diff("visits_per_customer"), "sales_diff": diff("sales_per_customer"),
        })


class ScAppMissionReportLine(models.TransientModel):
    _name = "sc.app.mission.report.line"
    _description = "Grupo del informe de misión"

    report_id = fields.Many2one("sc.app.mission.report", required=True, ondelete="cascade")
    name = fields.Char("Grupo")
    customers = fields.Integer("Clientes")
    buyers = fields.Integer("Compraron")
    orders = fields.Integer("Compras")
    sales = fields.Float("Ventas", digits=(16, 0))
    ticket = fields.Float("Ticket promedio", digits=(16, 0))
    visits_per_customer = fields.Float("Compras por cliente", digits=(16, 2))
    sales_per_customer = fields.Float("Ventas por cliente", digits=(16, 0))
    sales_before = fields.Float("Ventas por cliente antes", digits=(16, 0),
                                help="En un período igual de largo, justo antes de la misión.")
