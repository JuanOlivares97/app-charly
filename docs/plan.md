# Plan hasta febrero 2027

Orden: primero lo que puede botar el proyecto (la billetera en Odoo), después el código.

| # | Paso | Fechas | Listo cuando |
|---|---|---|---|
| 0 | Trámites que tardan (en paralelo desde ya) | 14 dic → | Cuenta Apple Developer de organización (pide número D-U-N-S, puede tardar 1 a 2 semanas), cuenta Google Play de organización, subdominio `api.supercharly.cl` |
| 1 | Prueba de la billetera en una copia de Odoo | 14 – 23 dic | Ventas de prueba en Caja 1 y Caja Botillería suman y descuentan del mismo saldo, sin chocar con tus promociones |
| 2 | Módulo Odoo `supercharly_app` | 28 dic – 10 ene | Contactos compartidos y sin duplicados por RUT, código QR, vencimiento a 6 meses, respaldo para clientes nuevos en caja, regla Super Cliente, usuario técnico |
| 3a | Backend FastAPI | 4 – 24 ene | Registro, login, saldo, cupones, catálogo y ofertas copiados, tokens push; desplegado con HTTPS en el VPS |
| 3b | App Expo | 11 ene – 7 feb | Las 9 pantallas del prototipo conectadas, filtro de menores de 18, push funcionando en iOS y Android |
| 4 | Piloto interno y publicación | 1 – 28 feb | Trabajadores y familia usan la app en ambas cajas; política de privacidad publicada (hecho: supercharly.cl/politica-de-privacidad); app aprobada en ambas tiendas |

## Alcance v1

Cuenta, identificación en caja con QR, puntos ($1 por cada $1.000), cupones, ofertas y consultor de precios,
**notificaciones push** (ofertas y cupones por vencer) y datos del local.

## Después de v1

Campañas de marketing (segmentos, envíos programados, correo masivo), cliente escanea la caja,
misiones, pedido para retirar, boleta digital, ofertas personalizadas.
El código de v1 deja listas las bases para campañas: ver [marketing.md](marketing.md).

## Pendiente fuera del código

- Confirmar con un abogado las reglas de alcohol (Ley 21.363) y tabaco (Ley 19.419).
- Cargar fotos en Odoo para los productos que más se consultan y los de las ofertas.
