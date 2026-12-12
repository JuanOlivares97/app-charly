# Arquitectura y seguridad

## Piezas

1. **App Expo**: solo muestra. Guarda el JWT del cliente en `expo-secure-store`.
2. **FastAPI** (`api.supercharly.cl`, detrás de Nginx con HTTPS): cuentas, copia del catálogo y
   ofertas, tokens push, y llamadas a Odoo con el usuario técnico.
3. **Postgres de la app**: base separada de la de Odoo, con respaldo diario.
4. **Odoo 16**: fuente de productos, precios, promociones, clientes, ventas y la billetera
   (programa nativo de Puntos y Cupones del PdV).

## Reglas

- La llave de API de Odoo vive solo en variables de entorno del backend.
- Usuario técnico `app-movil` sin admin: lee productos y promociones; crea y edita contactos y tarjetas de lealtad.
- Contraseñas con Argon2 (pwdlib), sesiones con JWT (PyJWT), límite de intentos de login.
- El backend calcula y valida saldo, cupones y edad; cada cliente ve solo lo suyo.
- El catálogo se lee de la copia local; solo saldo y cupones se piden a Odoo en vivo.
- El QR lleva `x_app_customer_code`, nunca el RUT.

## Riesgos a vigilar

- Tus promociones propias y el programa de lealtad aplicando descuentos sobre la misma venta (se prueba en el paso 1).
- Cliente registrado hoy que la caja aún no tiene cargado (respaldo en el módulo, paso 2).
- Redondeo a pesos enteros y si los puntos se calculan con o sin IVA.
- FastAPI y Odoo en el mismo VPS: una caída apaga ambos; vigilar memoria y CPU.
