"""Libro de comentarios: lo crea la API, lo ve el encargado y se desliga al eliminar la cuenta."""

from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, new_test_user, tagged

PNG = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="


@tagged("post_install", "-at_install")
class TestAppFeedback(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env["res.partner"].create({"name": "PRUEBA Cliente", "x_app_registered": True})
        cls.api = cls.env["sc.app.api"].sudo()

    def _send(self, **vals):
        fid = self.api.feedback(self.partner.id, dict({"kind": "error_app", "message": "Se cierra"}, **vals))["id"]
        return self.env["sc.app.feedback"].browse(fid)

    def test_create(self):
        fb = self._send(image=PNG, platform="ios", app_version="1.2.0")
        self.assertEqual((fb.partner_id, fb.kind, fb.state, fb.platform), (self.partner, "error_app", "new", "ios"))
        self.assertTrue(fb.image)

    def test_invalid(self):
        with self.assertRaises(UserError):
            self._send(kind="otro")
        with self.assertRaises(UserError):
            self._send(message="   ")

    def test_unregister_detaches(self):
        fb, complaint = self._send(image=PNG), self._send(kind="reclamo")
        self.api.unregister(self.partner.id)
        self.assertEqual(complaint.partner_id, self.partner)
        self.assertFalse(fb.partner_id)
        self.assertFalse(fb.image)
        self.assertEqual(fb.message, "Se cierra")

    def test_access(self):
        fb = self._send()
        manager = new_test_user(self.env, "prueba_fb_enc", groups="supercharly_app.group_app_manager")
        cashier = new_test_user(self.env, "prueba_fb_caja", groups="point_of_sale.group_pos_user")
        fb.with_user(manager).write({"state": "done", "note": "Listo"})
        with self.assertRaises(AccessError):
            fb.with_user(cashier).read(["message"])
        with self.assertRaises(AccessError):
            self.env["sc.app.api"].with_user(cashier).feedback(self.partner.id, {"kind": "reclamo", "message": "x"})
