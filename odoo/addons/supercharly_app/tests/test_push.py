"""Push escritas por el encargado y novedades: destinatarios, envío una sola vez, bloqueo y permisos."""

from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged("post_install", "-at_install")
class TestAppPush(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["res.partner"].search([("x_app_registered", "=", True)]).write({"x_app_registered": False})
        cls.env["sc.app.push"].search([("state", "in", ("queued", "sending"))]).write({"state": "sent"})
        cls.api = cls.env["sc.app.api"].sudo()
        cls.old = cls._customer("PRUEBA Antiguo", 200)
        cls.new = cls._customer("PRUEBA Nuevo", 3)
        cls.minor = cls._customer("PRUEBA Menor", 200, x_birthdate=fields.Date.today() - timedelta(days=16 * 365))

    @classmethod
    def _customer(cls, name, days, **vals):
        return cls.env["res.partner"].create(dict({
            "name": name, "x_app_registered": True, "x_birthdate": "1990-05-05",
            "x_app_registered_at": fields.Datetime.now() - timedelta(days=days)}, **vals))

    def _push(self, **vals):
        return self.env["sc.app.push"].create(dict({"title": "Hola", "body": "Mensaje"}, **vals))

    def _order(self, partner, days, company=None):
        company = company or self.env.company
        config = self.env["pos.config"].search([("company_id", "=", company.id)], limit=1)
        session = self.env["pos.session"].search([("config_id", "=", config.id)], limit=1)
        if not session:
            self.skipTest("La base no tiene sesiones de caja")
        order = self.env["pos.order"].create({
            "session_id": session.id, "company_id": company.id, "partner_id": partner.id, "amount_total": 1000,
            "amount_tax": 0, "amount_paid": 1000, "amount_return": 0,
            "date_order": fields.Datetime.now() - timedelta(days=days)})
        order.state = "paid"
        return order

    def test_recipients(self):
        everyone = {self.old.id, self.new.id, self.minor.id}
        self.assertEqual(self._push()._sc_recipients(), everyone)
        self.assertEqual(self._push(adults_only=True)._sc_recipients(), everyone - {self.minor.id})
        self.assertEqual(self._push(audience="new", days=7)._sc_recipients(), {self.new.id})
        chosen = self._push(audience="partners", partner_ids=[(6, 0, self.old.ids)])
        self.assertEqual((chosen._sc_recipients(), chosen.audience_count), ({self.old.id}, 1))

    def test_recipients_by_purchases(self):
        self._order(self.old, 60)
        self._order(self.new, 2)
        store = [(6, 0, self.env.company.ids)]
        self.assertEqual(self._push(audience="inactive", days=30)._sc_recipients(), {self.old.id, self.minor.id})
        self.assertEqual(self._push(company_ids=store)._sc_recipients(), {self.old.id, self.new.id})
        self.assertEqual(self._push(company_ids=store, audience="inactive", days=30)._sc_recipients(), {self.old.id})

    def test_send_once(self):
        push = self._push(link_type="offers")
        self.assertFalse(self.api.push_pending())
        push.action_send()
        item, = self.api.push_pending()
        self.assertEqual((item["id"], item["deep_link"], len(item["partner_ids"])), (push.id, "supercharly://ofertas", 3))
        self.assertTrue(self.api.push_start(push.id))
        self.assertEqual(len(self.api.push_pending()), 1)  # si el backend se reinicia, la retoma
        with self.assertRaises(UserError):
            push.action_cancel()
        self.api.push_result(push.id, {"sent": 2, "no_device": 1, "failed": 0, "opened": 0, "no_consent": 0}, True)
        self.assertEqual((push.state, push.sent_count, push.no_device_count), ("sent", 2, 1))
        sent_at = push.sent_at
        self.api.push_result(push.id, {"sent": 2, "no_device": 1, "failed": 0, "opened": 1}, False)
        self.assertEqual((push.opened_count, push.sent_at), (1, sent_at))
        self.assertFalse(self.api.push_pending())

    def test_scheduled_and_cancelled(self):
        push = self._push(scheduled_at=fields.Datetime.now() + timedelta(hours=2))
        push.action_send()
        self.assertFalse(self.api.push_pending())
        with self.assertRaises(UserError):
            push.title = "Otro"
        with self.assertRaises(UserError):
            push.unlink()
        push.action_cancel()
        self.assertFalse(self.api.push_start(push.id))
        push.title = "Otro"

    def test_invalid(self):
        with self.assertRaises(ValidationError):
            self._push(body="x" * 241)
        with self.assertRaises(UserError):
            self._push(link_type="mission").action_send()
        with self.assertRaises(UserError):
            self._push(audience="partners").action_send()

    def test_news(self):
        mission = self.env["sc.app.mission"].create({"name": "PRUEBA", "control_pct": 0, "adults_only": True})
        self.assertNotIn(mission.id, [m["id"] for m in self.api.news()["missions"]])
        mission.action_publish()
        item = next(m for m in self.api.news()["missions"] if m["id"] == mission.id)
        self.assertTrue(item["adults_only"])
        self.assertEqual(set(self.api.news_audience("mission", mission.id)), {self.old.id, self.new.id})

    def test_access(self):
        push = self._push()
        push.with_user(new_test_user(self.env, "prueba_push_enc", groups="supercharly_app.group_app_manager")).action_send()
        cashier = new_test_user(self.env, "prueba_push_caja", groups="point_of_sale.group_pos_user")
        with self.assertRaises(AccessError):
            push.with_user(cashier).read(["title"])
        with self.assertRaises(AccessError):
            self.env["sc.app.api"].with_user(cashier).push_pending()
