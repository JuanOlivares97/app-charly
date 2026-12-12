from . import models

# Reglas que la caja necesita para reconocer el QR del cliente (042…) y los
# cupones de la app (043/044…). La nomenclatura "Super Charly" de chile_setup
# solo trae balanza y producto, así que sin esto el QR se leería como producto.
APP_BARCODE_RULES = [
    ("Clientes app (QR)", "client", "042", 30),
    ("Cupones app", "coupon", "043|044", 31),
]


def ensure_barcode_rules(env):
    Rule = env["barcode.rule"].sudo()
    nomenclatures = env["res.company"].sudo().search([]).mapped("nomenclature_id")
    for nomenclature in nomenclatures:
        for name, rule_type, pattern, sequence in APP_BARCODE_RULES:
            if nomenclature.rule_ids.filtered(lambda r: r.type == rule_type):
                continue
            Rule.create({
                "name": name,
                "type": rule_type,
                "pattern": pattern,
                "encoding": "any",
                "sequence": sequence,
                "barcode_nomenclature_id": nomenclature.id,
            })


def post_init_hook(cr, registry):
    from odoo import SUPERUSER_ID, api

    ensure_barcode_rules(api.Environment(cr, SUPERUSER_ID, {}))
