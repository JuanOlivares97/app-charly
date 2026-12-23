from odoo import fields, models


class ScAppFeedback(models.Model):
    """Libro de felicitaciones, reclamos, sugerencias y errores que los clientes envían desde la app.

    Lo que escribe el cliente no se edita; el encargado solo cambia el estado y sus notas.
    """

    _name = "sc.app.feedback"
    _description = "Comentario de la app"
    _order = "id desc"
    _rec_name = "kind"

    kind = fields.Selection([
        ("felicitacion", "Felicitación"),
        ("reclamo", "Reclamo"),
        ("sugerencia", "Sugerencia"),
        ("error_app", "Error de la app"),
    ], string="Tipo", required=True, readonly=True, index=True)
    message = fields.Text("Mensaje", required=True, readonly=True)
    image = fields.Image("Imagen", max_width=1600, max_height=1600, readonly=True)
    partner_id = fields.Many2one(
        "res.partner", "Cliente", readonly=True, index=True, ondelete="set null",
        help="Vacío si el cliente eliminó su cuenta de la app.",
    )
    partner_email = fields.Char(related="partner_id.email", string="Correo")
    partner_phone = fields.Char(related="partner_id.phone", string="Teléfono")
    date = fields.Datetime("Fecha", default=fields.Datetime.now, required=True, readonly=True)
    platform = fields.Char("Sistema", readonly=True)
    app_version = fields.Char("Versión de la app", readonly=True)
    state = fields.Selection([
        ("new", "Nuevo"),
        ("review", "En revisión"),
        ("done", "Resuelto"),
    ], string="Estado", default="new", required=True, index=True)
    note = fields.Text("Notas internas", help="El cliente no las ve.")

    def _sc_forget_partner(self, partner):
        """Baja de la cuenta: el comentario queda sin cliente ni imagen.

        Los reclamos no cambian: la política de privacidad los guarda 3 años desde que se cierran.
        """
        self.sudo().search([("partner_id", "=", partner.id), ("kind", "!=", "reclamo")]).write({"partner_id": False, "image": False})
