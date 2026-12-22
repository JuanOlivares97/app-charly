"""Stock que ve la app: bodega de venta, sin galpón; packs por componentes; sin control de stock siempre.

Usan las utilidades de caja de supercharly_tests (repo del ERP).
"""

from odoo.addons.supercharly_tests.tests.common import ScCommon
from odoo.tests import tagged


@tagged("post_install", "-at_install")
class TestAppStock(ScCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.warehouse = cls.env["stock.warehouse"]._sc_sale_warehouse(cls.company)
        cls.stock_loc = cls.warehouse.lot_stock_id
        cls.own = cls._product("PRUEBA Propio", 1000, company_id=cls.company.id)
        cls.api = cls.env["sc.app.api"].sudo()

    def _catalog(self):
        self.env.invalidate_all()  # cada llamada del backend parte sin caché; el ajuste directo de quants no la limpia
        return {r["id"]: r["in_stock"] for r in self.api.catalog(0, 5000, [self.categ.complete_name])}

    def _promo(self, products, **vals):
        promo = self.env["sc.promotion"].create(dict({
            "name": "PRUEBA Promo", "company_id": self.company.id, "promo_type": "grupo_a_uno",
            "operation": "porcentaje", "min_qty": 1, "reward_qty": 10,
            "product_domain": str([("id", "in", products.ids)]),
        }, **vals))
        self.env.invalidate_all()
        return next(p for p in self.api.promotions() if p["id"] == promo.id)

    def test_zero_negative_and_restock(self):
        self.assertIs(self._catalog()[self.own.id], False)
        self._add_stock(self.own, 2)
        self.assertIs(self._catalog()[self.own.id], True)
        self._add_stock(self.own, -5)
        self.assertIs(self._catalog()[self.own.id], False)

    def test_backstock_does_not_count(self):
        backstock = self.env["stock.warehouse"].create({
            "name": "PRUEBA Galpón", "code": "PGAL", "company_id": self.company.id})
        self.env["stock.quant"]._update_available_quantity(self.own, backstock.lot_stock_id, 50)
        self.assertIs(self._catalog()[self.own.id], False)

    def test_other_company_stock_does_not_count(self):
        other = self.env["res.company"].search([("id", "!=", self.company.id)], limit=1)
        if not other:
            self.skipTest("Necesita dos empresas")
        warehouse = self.env["stock.warehouse"]._sc_sale_warehouse(other)
        (self.company | other).write({"x_app_show": True})
        self.env["stock.quant"].with_company(other)._update_available_quantity(self.product_a, warehouse.lot_stock_id, 3)
        # Compartido: basta un local para el catálogo, pero la oferta es de su empresa
        self.assertIs(self._catalog()[self.product_a.id], True)
        self.assertIs(self._promo(self.product_a)["in_stock"], False)

    def test_untracked_products_stay(self):
        service = self._product("PRUEBA Servicio", 500, detailed_type="service")
        consumable = self._product("PRUEBA Consumible", 500, detailed_type="consu", company_id=self.company.id)
        catalog = self._catalog()
        self.assertIs(catalog[service.id], True)
        self.assertIs(catalog[consumable.id], True)

    def test_kit_uses_components(self):
        if "mrp.bom" not in self.env:
            self.skipTest("Necesita mrp")
        pack = self._product("PRUEBA Sixpack", 5000, company_id=self.company.id)
        self.env["mrp.bom"].create({
            "product_tmpl_id": pack.product_tmpl_id.id, "type": "phantom", "product_qty": 1,
            "company_id": self.company.id, "bom_line_ids": [(0, 0, {"product_id": self.own.id, "product_qty": 6})]})
        self._add_stock(self.own, 5)
        self.assertIs(self._catalog()[pack.id], False)
        self._add_stock(self.own, 1)
        self.assertIs(self._catalog()[pack.id], True)

    def test_promotion(self):
        both = self.product_a | self.product_b
        self.assertIs(self._promo(both)["in_stock"], False)
        self._add_stock(self.product_b, 1)
        data = self._promo(both)
        self.assertIs(data["in_stock"], True)
        self.assertEqual([p["id"] for p in data["sample_products"]], self.product_b.ids)

    def test_combo_needs_every_group(self):
        a, b = self.product_a.id, self.product_b.id
        combo = {"product_ids": [a, b], "reward_product_ids": [],
                 "groups": [{"product_ids": [a]}, {"product_ids": [b]}]}
        self.assertFalse(self.api._promotion_in_stock(combo, {a}))
        self.assertTrue(self.api._promotion_in_stock(combo, {a, b}))

    def test_reward_group_needs_stock(self):
        self._add_stock(self.product_a, 1)
        vals = {"promo_type": "grupo_a_grupo", "reward_product_domain": str([("id", "=", self.product_b.id)])}
        self.assertIs(self._promo(self.product_a, **vals)["in_stock"], False)
        self._add_stock(self.product_b, 1)
        self.assertIs(self._promo(self.product_a, **vals)["in_stock"], True)
