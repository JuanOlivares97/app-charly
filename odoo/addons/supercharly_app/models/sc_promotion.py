from odoo import _, api, fields, models

from .image_size import OFFER, size_warning


class ScPromotion(models.Model):
    _inherit = "sc.promotion"

    x_app_image = fields.Image(
        "Imagen para la app", max_width=OFFER[0], max_height=OFFER[1],
        help="1080 × 1350 px. Con esta imagen la oferta se muestra sin texto en la app; "
        "si falta, la app muestra la foto del producto, el nombre y el precio.",
    )

    @api.onchange("x_app_image")
    def _onchange_x_app_image(self):
        return size_warning(self.x_app_image, OFFER, _("Imagen para la app"))
