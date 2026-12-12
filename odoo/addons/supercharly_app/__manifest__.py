{
    "name": "Super Charly App",
    "summary": "Campos y tareas que la app de fidelización necesita en Odoo 16",
    "version": "16.0.0.1.0",
    "license": "LGPL-3",
    "author": "Super Charly",
    "depends": ["contacts", "point_of_sale", "pos_loyalty"],
    "data": [
        "security/ir.model.access.csv",
        "data/ir_cron.xml",
    ],
    "installable": True,
    "application": False,
}
