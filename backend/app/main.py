from fastapi import FastAPI

from app.api import health

app = FastAPI(title="Super Charly API", version="0.1.0")
app.include_router(health.router)

# Próximos routers (ver docs/plan.md):
#   auth      -> registro con RUT, login, recuperación de contraseña
#   wallet    -> /saldo, /movimientos (leído en vivo desde loyalty.card de Odoo)
#   coupons   -> /cupones (canje de saldo por cupón)
#   catalog   -> /catalogo, /ofertas (desde la copia local, no desde Odoo)
#   devices   -> registro de tokens de Expo Push
