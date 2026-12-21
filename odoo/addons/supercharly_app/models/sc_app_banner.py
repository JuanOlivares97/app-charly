import re

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

from .image_size import WIDE, size_warning

COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


class ScAppBanner(models.Model):
    """Banner del carrusel del inicio de la app (campañas de marketing).

    La app los pide al backend, que los guarda en caché unos minutos: cambiar uno
    aquí se ve en la app en menos de 5 minutos, sin publicar una versión nueva.
    """

    _name = "sc.app.banner"
    _description = "Banner de la app"
    _order = "sequence, id"

    name = fields.Char("Nombre interno", required=True, help="Para encontrarlo en Odoo, ej. Campaña bebidas diciembre")
    campaign = fields.Char("Campaña", help="Código para medir la campaña (opcional), ej. navidad-2026")
    title = fields.Char("Título", help="Texto grande. Vacío si el banner es solo imagen.")
    subtitle = fields.Char("Bajada", help="Ej. Súper Charly · hasta el domingo")
    badge = fields.Char("Etiqueta", help="Ej. Solo esta semana")
    image = fields.Image("Imagen", max_width=1200, max_height=1200,
                         help="Sin título, la imagen ocupa todo el banner: 1200 × 550 px. Con título, va a la derecha "
                              "del texto: 600 × 600 px, PNG con fondo transparente.")
    background_color = fields.Char("Color de fondo", default="#EEB80B", required=True)
    text_style = fields.Selection(
        [("dark", "Texto azul (fondo claro)"), ("light", "Texto blanco (fondo oscuro)")],
        "Estilo del texto", default="dark", required=True,
    )
    deep_link = fields.Char(
        "Enlace al tocar",
        help="supercharly://ofertas/12, supercharly://cupones, supercharly://billetera, una página https://… o vacío.",
    )
    sequence = fields.Integer(default=10)
    date_from = fields.Date("Desde", help="Vacío: desde ya.")
    date_to = fields.Date("Hasta", help="Último día que se muestra. Vacío: sin fin.")
    active = fields.Boolean(default=True)
    company_id = fields.Many2one("res.company", "Local", help="Solo informativo. Vacío: los dos locales.")
    adults_only = fields.Boolean("Solo mayores de 18", help="Marcar si el banner es de alcohol: los menores no lo ven.")
    state = fields.Selection(
        [("scheduled", "Programado"), ("live", "En la app"), ("ended", "Terminado")],
        compute="_compute_state", string="Estado",
    )

    @api.depends("date_from", "date_to", "active")
    def _compute_state(self):
        today = self._sc_today()
        for b in self:
            if b.date_to and b.date_to < today:
                b.state = "ended"
            elif b.date_from and b.date_from > today:
                b.state = "scheduled"
            else:
                b.state = "live" if b.active else "ended"

    @api.model
    def _sc_today(self):
        return fields.Date.context_today(self.with_context(tz="America/Santiago"))

    @api.onchange("image", "title")
    def _onchange_image(self):
        if self.title:
            return None  # con texto, la imagen se ajusta entera dentro del círculo
        return size_warning(self.image, WIDE, _("Banner solo con imagen"))

    @api.constrains("background_color")
    def _check_color(self):
        for b in self:
            if not COLOR_RE.match(b.background_color or ""):
                raise ValidationError(_("El color de fondo debe ser como #EEB80B."))

    @api.constrains("date_from", "date_to")
    def _check_dates(self):
        for b in self:
            if b.date_from and b.date_to and b.date_to < b.date_from:
                raise ValidationError(_("La fecha 'Hasta' no puede ser antes de 'Desde'."))

    @api.constrains("title", "image")
    def _check_content(self):
        for b in self:
            if not b.title and not b.image:
                raise ValidationError(_("El banner necesita un título o una imagen."))
