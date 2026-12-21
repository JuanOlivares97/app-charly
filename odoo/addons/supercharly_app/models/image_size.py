"""Medidas en que la app muestra las imágenes: si se suben así, calzan sin recortes.

Si cambian aquí, cambiar también mobile/src/lib/image-sizes.ts.
"""

import base64
import io

from PIL import Image

from odoo import _

WIDE = (1200, 550)  # banner del inicio y encabezado del detalle de una misión
OFFER = (1080, 1350)  # tarjeta de "Ofertas de la semana"


def size_warning(value, expected, what):
    """Aviso (sin bloquear) para un onchange si la imagen subida no tiene la medida esperada."""
    if not value:
        return None
    try:
        width, height = Image.open(io.BytesIO(base64.b64decode(value))).size
    except Exception:  # aún no es una imagen (tamaño en texto, SVG…): nada que avisar
        return None
    ratio, wanted = width / height, expected[0] / expected[1]
    if abs(ratio - wanted) / wanted > 0.02:
        effect = _("La app recortará los bordes para llenar el espacio.")
    elif width < expected[0] * 0.6:
        effect = _("Es más chica que lo recomendado y se puede ver borrosa.")
    else:
        return None
    return {"warning": {
        "title": _("Medida de la imagen"),
        "message": _("%(what)s: subiste %(w)s × %(h)s px y lo recomendado es %(ew)s × %(eh)s px. %(effect)s") % {
            "what": what, "w": width, "h": height, "ew": expected[0], "eh": expected[1], "effect": effect},
    }}


def image_stamps(env, model, field, ids):
    """{id: versión} de los registros con imagen, sin leer los bytes (viven en ir.attachment)."""
    if not ids:
        return {}
    rows = env["ir.attachment"].sudo().search_read(
        [("res_model", "=", model), ("res_field", "=", field), ("res_id", "in", list(ids))], ["res_id", "checksum"],
    )
    return {r["res_id"]: (r["checksum"] or "0")[:12] for r in rows}
