# Datos de prueba para el Odoo LOCAL. Se corre con `odoo shell` (ver odoo/seed-local.sh).
# Crea el usuario técnico app-movil con su llave de API, nombres y horarios de los
# locales, y una promoción "Descuento 10% Super Clientes" solo para clientes de la app
# (en producción ya existe: ahí basta con agregarle el dominio de contacto).
import os

from odoo.addons.supercharly_app import ensure_barcode_rules

ensure_barcode_rules(env)

companies = env["res.company"].search([])
STORES = {
    "Super Charly": ("Súper Charly", "Lun-Vie 07:30–21:30 · Sáb, Dom y festivos 08:30–21:30"),
    "Charly Industries": ("Bomba de Charly", "Dom-Jue 11:00–21:00 · Vie y Sáb 11:00–00:30"),
}
for company in companies:
    for key, (name, hours) in STORES.items():
        if key.lower() in company.name.lower():
            company.write({
                "x_app_store_name": company.x_app_store_name or name,
                "x_app_hours": company.x_app_hours or hours,
            })

user = env["res.users"].with_context(active_test=False).search([("login", "=", "app-movil")], limit=1)
if not user:
    user = env["res.users"].with_context(no_reset_password=True).create({
        "name": "App móvil (técnico)",
        "login": "app-movil",
        "company_id": companies[0].id,
        "company_ids": [(6, 0, companies.ids)],
        "groups_id": [(6, 0, [env.ref("base.group_user").id, env.ref("supercharly_app.group_app_api").id])],
    })
key_file = os.environ.get("SC_KEY_FILE")
if key_file:
    key = env["res.users.apikeys"].with_user(user)._generate(None, "Backend local app-charly")
    with open(key_file, "w") as fh:
        fh.write(key)
    print("API key escrita en", key_file)

sc = companies.filtered(lambda c: "super charly" in c.name.lower())[:1]
if sc and "sc.promotion" in env:
    Promo = env["sc.promotion"].with_context(active_test=False)
    promo = Promo.search([("name", "ilike", "Super Clientes"), ("company_id", "=", sc.id)], limit=1)
    vals = {
        "use_partner_domain": True,
        "partner_domain": "[('x_app_registered', '=', True)]",
    }
    if not promo:
        vals.update({
            "name": "Descuento 10% Super Clientes",
            "company_id": sc.id,
            "promo_type": "uno_a_uno",
            "operation": "porcentaje",
            "reward_qty": 10,
            "min_qty": 1,
            "sequence": 50,
            "product_domain": "[('sc_is_cigarette', '=', False)]" if "sc_is_cigarette" in env["product.product"]._fields else "[]",
        })
        Promo.create(vals)
    else:
        promo.write(vals)
env.cr.commit()
print("Seed local listo. Usuario técnico:", user.login, user.id)
