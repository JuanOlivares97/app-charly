from odoo import models


class PosSession(models.Model):
    _inherit = "pos.session"

    def sc_app_find_partner_by_barcode(self, barcode):
        """Respaldo de la caja: cliente registrado en la app después de abrir la caja.

        La caja busca el QR solo entre los clientes que cargó al abrir; si no lo
        encuentra, pregunta aquí (necesita conexión).
        """
        self.ensure_one()
        if not barcode:
            return []
        fields_list = self._loader_params_res_partner()["search_params"]["fields"]
        Partner = self.env["res.partner"].with_company(self.config_id.company_id)
        partners = Partner.search([("barcode", "=", barcode)], limit=1)
        if not partners:
            partners = Partner.sudo().search([("x_app_customer_code", "=", barcode)], limit=1)
            if partners:
                partners._sc_app_set_barcode()
        return partners.with_company(self.config_id.company_id).read(fields_list) if partners else []
