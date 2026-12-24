# Registro de cambios

Qué trae cada versión de Charly Pay. Lo más nuevo va arriba.

## Cómo numeramos

- **1.3.1, 1.3.2…**: arreglos en la app que se suben a las tiendas.
- **1.4.0, 1.5.0…**: funciones nuevas en la app.
- **Backend y módulo de Odoo**: se publican aparte y no suben la versión de la app. Se anotan aquí con su fecha
  y, si cambia, con la versión del módulo (`16.0.1.x.y`).

Todo cambio se anota primero en "Sin publicar" y pasa a su versión o fecha cuando se publica. La versión de la app
está en `mobile/app.json` y `mobile/package.json`; la del módulo, en
`odoo/addons/supercharly_app/__manifest__.py`.

Las fechas son las del commit que cerró cada cambio, no las de aprobación en las tiendas. Hasta la 1.3.0 este
registro se reconstruyó desde el historial de git.

## Sin publicar

Nada por ahora. Lo próximo es la 1.4.0.

## Backend y módulo de Odoo 16.0.1.9.0 (2026-12-24)

Funciona con la app 1.3.0, sin una versión nueva. Detalle en
[docs/notificaciones-push.md](docs/notificaciones-push.md).

Nuevo:

- Notificaciones push personalizadas desde Odoo (App Charly Pay > Notificaciones push): a todos, a clientes
  elegidos, por local, a quienes no compran hace tiempo o a los nuevos, al momento o programadas, con resultados.
- Avisos de misión nueva, cupón nuevo y "¡Te falta poco!".
- Avisos de bono de bienvenida, puntos regalados, devoluciones y ajustes de saldo.
- Las ofertas programadas y las que recuperan stock avisan cuando empiezan a verse en la app.
- Los avisos de ofertas, misiones nuevas y cupones salen solo entre las 9:00 y las 21:00, y 3 o más ofertas nuevas
  llegan en un solo aviso.

Arreglado:

- Completar una misión avisa aunque el premio sea de 0 puntos por el tope mensual.
- La vigencia de las ofertas se calcula con la fecha de Chile y no con la del servidor.

## App 1.3.0 (2026-12-23)

La app pasa a llamarse Charly Pay. Va con el módulo de Odoo 16.0.1.8.0.

Nuevo:

- Comentarios y reclamos desde la app, con foto opcional, registro en Odoo y aviso por correo.
- La pestaña Catálogo pasa a ser Precios y abre directo el consultor.
- Soporte por WhatsApp e íconos nuevos.

Arreglado:

- Las fechas de las notificaciones mostraban "NaN undefined".
- Ajustes para la revisión de Apple, paquetes de Expo al día y política de privacidad 3.1.

## Backend y Odoo entre la 1.2.0 y la 1.3.0

- **2026-12-22, módulo 16.0.1.7.0:** los productos y ofertas sin stock en la sala no salen en la app.
- **2026-12-20, backend:** los correos salen desde no-reply@supercharly.cl.

## App 1.2.0 (2026-12-20)

Va con el módulo de Odoo 16.0.1.6.0.

Nuevo:

- Misiones: metas de compra con premio en Charly Points, con su pantalla de detalle y aviso al ganar.
- Registro con verificación del correo mediante un código de 6 dígitos.
- Imágenes propias para las ofertas.

Cambios por la política de privacidad 3.0 (módulo 16.0.1.3.2):

- Edad mínima de 14 años para crear una cuenta.
- Eliminar la cuenta borra los datos y deja el saldo en cero; ventas y boletas se conservan por ley.
- La app deja de pedir micrófono, almacenamiento, ventanas superpuestas y Face ID.

## Backend entre la 1.1.0 y la 1.2.0

- **2026-12-18, backend:** las fotos de productos y ofertas se muestran sin fondo. El commit dice "1.1.1", pero la
  app nunca llevó ese número: el cambio fue solo del backend.

## App 1.1.0 (2026-12-18)

Va con el módulo de Odoo 16.0.1.3.1.

Nuevo:

- Historial de compras con detalle y boleta en PDF para ver, descargar o compartir.
- Consultor de precios con la cámara: precio y promociones por local.
- Banners del inicio administrables desde Odoo.
- Menú inferior con escáner central, cuenta en menú lateral y pantalla de carga animada.
- El porcentaje de Super Cliente se lee de la promoción de Odoo; antes era un 10% fijo.

Arreglado:

- El inicio quedaba vacío justo después de iniciar sesión.
- El consultor lee cada código una sola vez.

Backend:

- **2026-12-15:** configuración para desplegar en Coolify.

## App 1.0.0 (2026-12-12)

Primera versión. Módulo de Odoo 16.0.1.0.1.

- Cuenta con RUT, inicio de sesión y recuperación de contraseña.
- Billetera Charly Points, cupones canjeables y QR para identificarse en caja.
- Inicio, ofertas, catálogo con búsqueda y locales.
- Notificaciones de puntos sumados, ofertas nuevas y cupones por vencer.
