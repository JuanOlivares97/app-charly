"""Misiones: avance por venta, premio una sola vez, topes, devoluciones y grupo de control.

Usan las utilidades de caja de supercharly_tests (repo del ERP).
"""

import base64
import io
from datetime import timedelta
from unittest.mock import patch

from PIL import Image

from odoo import fields
from odoo.addons.supercharly_tests.tests.common import ScCommon
from odoo.exceptions import UserError
from odoo.tests import tagged


def picture(width, height):
    out = io.BytesIO()
    Image.new("RGB", (width, height), "#0E1C97").save(out, "PNG")
    return base64.b64encode(out.getvalue())


@tagged("post_install", "-at_install")
class TestMissions(ScCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Las misiones y clientes que ya existan en la base no deben mezclarse con los de la prueba
        cls.env["sc.app.mission"].search([]).write({"state": "ended"})
        cls.env["res.partner"].search([("x_app_registered", "=", True)]).write({"x_app_registered": False})
        cls.env["ir.config_parameter"].sudo().search([("key", "like", "%mission_monthly_cap")]).unlink()
        cls.partner = cls._customer("PRUEBA Cliente Misiones")
        cls.session = None

    @classmethod
    def _customer(cls, name, **vals):
        return cls.env["res.partner"].create(dict({
            "name": name, "x_app_registered": True, "x_birthdate": "1990-05-05",
            "x_app_registered_at": fields.Datetime.now() - timedelta(days=60),
        }, **vals))

    def _mission(self, publish=True, **vals):
        mission = self.env["sc.app.mission"].create(dict({
            "name": "PRUEBA Misión", "goal_type": "orders", "target": 2, "points": 500, "control_pct": 0,
        }, **vals))
        if publish:
            mission.action_publish()
            mission.published_at = fields.Datetime.now() - timedelta(hours=1)
        return mission

    def _sale(self, qty=5, product=None, partner=None, price=None, **kw):
        type(self).session = self.session or self.open_session()
        product = product or self.product_a
        price = price or product.list_price
        return self.ui_order(self.session, [(product, qty, price, 0)], [(self.cash_pm, qty * price)],
                             partner=partner or self.partner, **kw)

    def _progress(self, mission, partner=None):
        return self.env["sc.app.mission.progress"].search(
            [("mission_id", "=", mission.id), ("partner_id", "=", (partner or self.partner).id)])

    def _moves(self, mission, partner=None):
        return self.env["sc.app.point.move"].search(
            [("mission_id", "=", mission.id), ("partner_id", "=", (partner or self.partner).id)])

    def _refund(self, order):
        """Devuelve la venta completa con el reembolso de Odoo."""
        refund = self.env["pos.order"].browse(order.refund()["res_id"])
        self.assertEqual(refund.lines.refunded_orderline_id, order.lines)
        refund.state = "paid"
        return refund

    # ------------------------------------------------------------------ avance y premio
    def test_premio_una_sola_vez(self):
        mission = self._mission()
        first = self._sale()
        self.assertTrue(first.sc_app_missions_done)
        self.assertEqual(self._progress(mission).value, 1)
        self.assertFalse(self._moves(mission))
        order = self._sale()
        self.assertEqual(self._moves(mission).points, 500)
        self.assertEqual(self._moves(mission).move_type, "bonus")
        self.assertTrue(self._progress(mission).completed_at)
        # Reproceso de la misma venta y una compra más: no hay otro premio
        order.sc_app_missions_done = False
        order._sc_app_award_missions()
        self.env["pos.order"]._cron_app_missions()
        self._sale()
        self.assertEqual(len(self._moves(mission)), 1)
        self.assertEqual(self._progress(mission).value, 3)

    def test_monto_minimo_y_monto_acumulado(self):
        by_orders = self._mission(target=1, min_amount=6000)
        by_amount = self._mission(goal_type="amount", target=10000, points=300)
        self._sale(qty=5)  # 5.950
        self.assertFalse(self._progress(by_orders))
        self.assertEqual(self._progress(by_amount).value, 5950)
        self._sale(qty=6)  # 7.140
        self.assertTrue(self._progress(by_orders).completed_at)
        self.assertEqual(self._moves(by_amount).points, 300)

    def test_productos_y_categorias(self):
        other = self.env["product.category"].create({"name": "PRUEBA Otra"})
        self.product_b.categ_id = other
        units = self._mission(goal_type="product_qty", target=4, product_ids=[(6, 0, self.product_a.ids)])
        amount = self._mission(goal_type="product_amount", target=5000, categ_ids=[(6, 0, other.ids)])
        self._sale(qty=3)
        self._sale(qty=1, product=self.product_b)
        self.assertEqual(self._progress(units).value, 3)
        self.assertEqual(self._progress(amount).value, 5800)
        self.assertTrue(self._progress(amount).completed_at)

    def test_tabaco_no_cuenta(self):
        mission = self._mission(goal_type="amount", target=100000)
        with patch.object(type(self.env["pos.order"]), "_sc_app_is_tobacco", lambda s, p: p == self.product_a):
            self._sale()
        self.assertFalse(self._progress(mission))

    def test_escalones(self):
        mission = self._mission(reward_type="tiers", tier_ids=[
            (0, 0, {"target": 1, "points": 100}), (0, 0, {"target": 3, "points": 200}),
            (0, 0, {"target": 2, "points": 150})])
        self._sale()
        self.assertEqual(self._moves(mission).mapped("points"), [100])
        self.assertFalse(self._progress(mission).completed_at)
        self._sale()
        self._sale()
        self.assertEqual(sum(self._moves(mission).mapped("points")), 450)
        self.assertEqual(self._progress(mission).awarded_points, 450)
        self.assertTrue(self._progress(mission).completed_at)

    def test_no_es_retroactiva_ni_cuenta_fuera_de_fecha(self):
        order = self._sale()
        order.sc_app_missions_done = False
        future = self._mission(date_from=self.env["sc.app.mission"]._sc_today() + timedelta(days=2))
        now = self._mission()
        now.published_at = fields.Datetime.now() + timedelta(minutes=5)
        order._sc_app_award_missions()
        self.assertFalse(self._progress(now))
        self.assertFalse(self._progress(future))
        self.assertEqual(future.status, "scheduled")

    def test_dia_y_local(self):
        Mission = self.env["sc.app.mission"]
        other_day = self.env["sc.app.weekday"].search([("code", "=", (Mission._sc_today().weekday() + 2) % 7)])
        self.assertEqual(len(other_day), 1)
        other_company = self.env["res.company"].create({"name": "PRUEBA Otro local"})
        by_day = self._mission(weekday_ids=[(6, 0, other_day.ids)])
        by_store = self._mission(company_ids=[(6, 0, other_company.ids)])
        self._sale()
        self.assertFalse(self._progress(by_day) | self._progress(by_store))

    def test_se_repite_por_periodo(self):
        mission = self._mission(target=1, repeat="weekly", points=100)
        order = self._sale()
        self._sale()
        self.assertEqual(len(self._moves(mission)), 1)
        # La misma venta como si fuera de la semana que viene
        order.write({"date_order": order.date_order + timedelta(days=7), "sc_app_missions_done": False})
        order._sc_app_award_missions()
        self.assertEqual(len(self._moves(mission)), 2)
        self.assertEqual(len(self._progress(mission)), 2)

    # ------------------------------------------------------------------ límites
    def test_tope_mensual(self):
        self.env["res.config.settings"].create({"sc_app_mission_monthly_cap": 700}).execute()
        first = self._mission(target=1, points=500)
        second = self._mission(target=1, points=500, sequence=20)
        third = self._mission(target=1, points=500, sequence=30)
        self.assertEqual(first.monthly_cap, 700)
        self._sale()
        self.assertEqual(self._moves(first).points, 500)
        self.assertEqual(self._moves(second).points, 200)
        self.assertFalse(self._moves(third))
        self.assertTrue(self._progress(third).completed_at)  # completada, aunque sin puntos

    def test_presupuesto_termina_la_mision(self):
        mission = self._mission(target=1, points=500, points_budget=900)
        self._sale()
        self.assertEqual(mission.state, "ended")
        self.assertIn("presupuesto", mission.end_reason)
        other = self._customer("PRUEBA Otro")
        self._sale(partner=other)
        self.assertFalse(self._moves(mission, other))

    def test_maximo_de_clientes(self):
        mission = self._mission(target=1, max_customers=1)
        self._sale()
        self.assertEqual(mission.state, "ended")

    # ------------------------------------------------------------------ a quién
    def test_grupo_de_control(self):
        mission = self._mission(target=1, control_pct=50)
        inside = outside = None
        while not (inside and outside):
            partner = self._customer("PRUEBA control")
            if mission._sc_in_control(partner.id):
                inside = inside or partner
            else:
                outside = outside or partner
        self._sale(partner=inside)
        self._sale(partner=outside)
        self.assertFalse(self._progress(mission, inside))
        self.assertEqual(self._moves(mission, outside).points, 500)
        api = self.env["sc.app.api"].with_context(lang="es_CL")
        self.assertNotIn(mission.id, [m["id"] for m in api.mission_progress(inside.id)])
        report = self.env["sc.app.mission.report"].browse(mission.action_report()["res_id"])
        self.assertTrue(report.has_control)
        self.assertEqual(report.line_ids.mapped("buyers"), [1, 1])
        self.assertEqual(report.points_given, 500)

    def test_segmentos(self):
        new = self._mission(segment="new", segment_days=30)
        inactive = self._mission(segment="inactive", segment_days=30)
        recent = self._customer("PRUEBA nuevo", x_app_registered_at=fields.Datetime.now() - timedelta(days=5))
        self.assertFalse(new._sc_visible_for(self.partner))
        self.assertTrue(new._sc_visible_for(recent))
        self.assertTrue(inactive._sc_visible_for(self.partner))
        self._sale().date_order = fields.Datetime.now() - timedelta(days=3)
        self.assertFalse(inactive._sc_visible_for(self.partner))

    def test_alcohol_solo_mayores(self):
        beer = self.env["product.category"].create({"name": "Cervezas"})
        mission = self._mission(goal_type="product_qty", target=1, categ_ids=[(6, 0, beer.ids)])
        self.assertTrue(mission.adults_only)
        minor = self._customer("PRUEBA menor", x_birthdate=fields.Date.today() - timedelta(days=365 * 16))
        unknown = self._customer("PRUEBA sin fecha", x_birthdate=False)
        self.assertFalse(mission._sc_visible_for(minor))
        self.assertFalse(mission._sc_visible_for(unknown))
        self.assertTrue(mission._sc_visible_for(self.partner))

    def test_cliente_sin_app_no_participa(self):
        mission = self._mission(target=1)
        self._sale(partner=self._customer("PRUEBA sin app", x_app_registered=False))
        self.assertFalse(mission.progress_ids)

    # ------------------------------------------------------------------ devoluciones y fallas
    def test_devolucion_baja_el_avance(self):
        mission = self._mission(target=2)
        order = self._sale()
        self._refund(order)._sc_app_award_missions()
        self.assertEqual(self._progress(mission).value, 0)
        self._sale()
        self.assertFalse(self._moves(mission))
        self._sale()
        self.assertEqual(self._moves(mission).points, 500)

    def test_devolucion_mantiene_el_premio(self):
        mission = self._mission(target=1)
        order = self._sale()
        self._refund(order)._sc_app_award_missions()
        self.assertEqual(self._progress(mission).value, 0)
        self.assertEqual(self._moves(mission).points, 500)
        self._sale()
        self.assertEqual(len(self._moves(mission)), 1)

    def test_una_falla_no_impide_la_venta(self):
        mission = self._mission(target=1)
        with patch.object(type(mission), "_sc_apply_order", side_effect=ValueError("falla")), \
                self.assertLogs("odoo.addons.supercharly_app.models.pos_order", "ERROR"):
            order = self._sale()
        self.assertEqual(order.state, "paid")
        self.assertFalse(order.sc_app_missions_done)
        self.env["pos.order"]._cron_app_missions()
        self.assertEqual(self._moves(mission).points, 500)

    # ------------------------------------------------------------------ administración
    def test_reglas_fijas_al_publicar(self):
        mission = self._mission()
        with self.assertRaises(UserError):
            mission.target = 1
        mission.name = "Nuevo título"
        self._sale()
        with self.assertRaises(UserError):
            mission.unlink()
        with self.assertRaises(UserError):
            mission.action_draft()
        copy = self.env["sc.app.mission"].browse(mission.action_duplicate()["res_id"])
        self.assertEqual((copy.state, copy.published_at, copy.target), ("draft", False, 2))
        mission.action_pause()
        self._sale()
        self.assertEqual(self._progress(mission).value, 1)
        mission.action_resume()
        self.assertEqual(mission.status, "live")

    def test_no_publica_incompleta(self):
        for vals in ({"target": 0}, {"points": 0}, {"goal_type": "product_qty"}, {"reward_type": "tiers"},
                     {"points_budget": 100}):
            with self.assertRaises(UserError):
                self._mission(**vals)

    def test_aviso_de_medidas(self):
        Mission = self.env["sc.app.mission"]
        self.assertFalse(Mission.new({"image": picture(1200, 550)})._onchange_image())
        self.assertIn("1200 × 550", Mission.new({"image": picture(800, 800)})._onchange_image()["warning"]["message"])
        Promotion = self.env["sc.promotion"]
        self.assertFalse(Promotion.new({"x_app_image": picture(1080, 1350)})._onchange_x_app_image())
        self.assertTrue(Promotion.new({"x_app_image": picture(400, 500)})._onchange_x_app_image())
        Banner = self.env["sc.app.banner"]
        self.assertTrue(Banner.new({"image": picture(600, 600)})._onchange_image())
        self.assertFalse(Banner.new({"image": picture(600, 600), "title": "Con texto"})._onchange_image())

    # ------------------------------------------------------------------ API
    def test_api(self):
        mission = self._mission(target=2, image=picture(1200, 550), goal_type="product_qty",
                                product_ids=[(6, 0, self.product_a.ids)])
        api = self.env["sc.app.api"].with_context(lang="es_CL")
        data = next(m for m in api.missions() if m["id"] == mission.id)
        self.assertEqual(data["prizes"], [{"target": 2, "points": 500}])
        self.assertTrue(data["image_stamp"])
        self.assertTrue(data["products"])
        self.assertTrue(api.mission_images([mission.id])[str(mission.id)])
        self.assertEqual(api.mission_progress(self.partner.id)[0]["value"], 0)
        last = self.env["sc.app.point.move"].search([], order="id desc", limit=1).id
        self._sale(qty=2)
        mine = next(m for m in api.mission_progress(self.partner.id) if m["id"] == mission.id)
        self.assertTrue(mine["completed"])
        self.assertEqual(mine["awards"], [{"target": 2, "points": 500}])
        self.assertEqual(len(api.mission_entries(self.partner.id, mission.id)), 1)
        bonus = [m for m in api.moves_since(last) if m.get("mission")]
        self.assertEqual(bonus[0]["mission"], {"id": mission.id, "title": mission.name, "completed": True})
        mission.action_end()
        with self.assertRaises(UserError):
            api.mission_entries(self.partner.id, mission.id)
