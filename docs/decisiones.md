# Decisiones tomadas

| Fecha | Tema | Decisión |
|---|---|---|
| 12-dic-2026 | Locales | Super Charly y Bomba de Charly desde la v1, una sola cuenta y un solo saldo |
| 12-dic-2026 | Puntos | 1 punto por cada $1.000; cada punto vale $1; vence tras 6 meses sin uso |
| 12-dic-2026 | Billetera | Solo descuento; cada local absorbe su descuento, sin cobros cruzados entre sociedades |
| 12-dic-2026 | Edad | Fecha de nacimiento obligatoria; menores de 18 no ven alcohol |
| 12-dic-2026 | Tabaco y vapers | Fuera de la app y sin sumar puntos |
| 12-dic-2026 | Super Cliente | El 10% solo para clientes registrados en la app; se aplica al poner al cliente en la venta |
| 12-dic-2026 | Identificación en caja | v1 solo con QR del cliente (código propio, no el RUT); escanear la caja queda para después |
| 12-dic-2026 | Contactos | Compartidos entre Super Charly SpA y Charly Industries |
| 12-dic-2026 | Backend | FastAPI en el VPS de Odoo, base Postgres separada |
| 12-dic-2026 | App | Expo (React Native + TypeScript) |
| 12-dic-2026 | Correos | SMTP de Google Workspace (no-reply@supercharly.cl) |
| 12-dic-2026 | Cuenta de tiendas | A nombre de Sociedad Comercial Super Charly SpA, como organización |
| 12-dic-2026 | Push | Entra en la v1 |
| 12-dic-2026 | Campañas de marketing | Después de la v1, pero el diseño de datos las considera desde ya |
| 12-dic-2026 | Fecha objetivo | Febrero 2027 |

## Promociones y Charly Points (12-dic-2026)

| Tema | Decisión |
|---|---|
| Motores de descuento | El módulo de promociones propio es el único motor de ofertas de producto (2x1, packs, combos, mayorista, Super Cliente). El programa de lealtad de Odoo se usa solo como billetera de Charly Points, sin promociones dentro |
| Orden en caja | Primero las promociones por producto; al final, si el cliente quiere, el canje de Charly Points sobre el total restante |
| Base de cálculo | Puntos sobre lo pagado, con IVA, después de promociones y del 10%. La parte pagada con puntos no genera puntos. El tabaco nunca suma |
| Redondeo | 1 punto por cada $1.000 completos, hacia abajo ($12.345 → 12 puntos). Canje en pesos enteros |
| Super Cliente y Colaborador | No se acumulan: se aplica un solo 10% |
| Devoluciones | Restan los puntos que generó la venta |
| Puntos extra | El backend y el módulo dejan prevista una regla de multiplicador (por categoría, local o día) para campañas después de la v1 |
| Tasa y bienvenida | Se mantiene $1 por cada $1.000 (0,1%) más un bono de bienvenida al registrarse (propuesta: $1.000, monto por confirmar); los puntos dobles en campañas dan el empuje |

## Política de privacidad 3.0 (18-dic-2026)

Publicada en https://supercharly.cl/politica-de-privacidad, una sola para los dos locales, los dos sitios y la app.
La app y el backend la siguen así:

| Tema | Cómo queda |
|---|---|
| Edad mínima | 14 años para crear una cuenta (backend `MIN_AGE_YEARS`, app `MIN_AGE`). De 14 a 17 no ven alcohol |
| Versión aceptada | El registro guarda `terms_version = 3.0` (backend `TERMS_VERSION`) |
| Eliminar la cuenta | En el momento: Odoo quita el registro en la app, el QR y la fecha de nacimiento, y deja el saldo en cero (movimiento "Ajuste"). El backend borra sesiones, teléfonos, notificaciones, compras y boletas guardadas, y deja la cuenta anónima. El contacto en Odoo, sus ventas y boletas quedan porque la ley obliga a guardarlas |
| Textos en la app | Cuenta > Términos y privacidad es un resumen con enlaces a la política y a los términos del sitio; el registro enlaza a los dos |
| Permisos | Solo cámara (escanear), internet, vibración y notificaciones. Sin micrófono, almacenamiento, ventanas superpuestas ni Face ID |

## Verificar el correo al registrarse (20-dic-2026)

| Tema | Decisión |
|---|---|
| Para qué | Que el cliente anote un correo que de verdad usa |
| Cómo | El registro tiene dos pasos: `POST /auth/register/code` revisa los datos (RUT, correo, edad, términos) y envía un código de 6 números; `POST /auth/register` crea la cuenta solo con el código correcto |
| Cuándo se crea la cuenta | Recién con el código: antes no se toca Odoo, así que un correo falso no recibe el bono de bienvenida |
| Límites | El código dura 15 minutos y acepta 5 intentos; para pedir otro hay que esperar 60 segundos, y se pueden pedir 5 por hora por correo (todo configurable en el backend) |
| Cuentas antiguas | Siguen igual; `email_verified_at` queda vacío para las creadas antes de este cambio |
| Sin SMTP | En desarrollo el código queda en el log del backend; en producción responde 503 |

## Misiones e imágenes de ofertas (20-dic-2026)

| Tema | Decisión |
|---|---|
| Quién las crea | El encargado, en Odoo (App Charly Pay > Beneficios > Misiones). No viene ninguna cargada |
| Inicio de la app | Tarjetas con hasta 3 misiones que se deslizan de lado. El inicio ya no lleva el logo. Sin misiones, la sección desaparece |
| Cuentan solas | El cliente no acepta ni activa nada. Cuentan las compras desde que se publica: no es retroactiva |
| Tope mensual por cliente | Es un ajuste (0 = sin tope) y suma todas las misiones. Si un premio lo pasa, se entrega solo lo que queda |
| Escalones | Los premios se suman |
| Presupuesto agotado | La misión termina sola, también para quienes iban a medio camino |
| Misión completada | Se sigue viendo, en verde, hasta que termina o se renueva |
| Grupo de control | No ve la misión ni gana el premio. Es fijo por cliente y misión |
| Devoluciones | Bajan el avance que dio esa compra. El premio ya entregado no se quita |
| Tabaco, puntos y alcohol | El tabaco y lo pagado con puntos no cuentan. Con productos de alcohol, la misión queda solo para mayores de 18 |
| Cambiar una misión publicada | Se puede cambiar título, textos, imagen, orden, término y límites. La meta, el premio y los clientes quedan fijos: se termina y se duplica |
| Para después | Rachas, acciones dentro de la app, cupones o multiplicadores como premio, recordatorios y misiones pagadas por proveedores |
| Ofertas | Con imagen propia (1080 × 1350 px) la tarjeta va sin texto. Las de alcohol mantienen la franja "+18 · Beber con moderación". Sin imagen, se ve la foto, el nombre y el precio |

## Productos sin stock (22-dic-2026)

| Tema | Decisión |
|---|---|
| Regla | Un producto con stock 0 o negativo no sale en el catálogo, las búsquedas ni los contadores de categorías, aunque se siga vendiendo en caja. Es estricta: el catálogo depende de que el inventario esté cuadrado |
| Qué stock cuenta | Solo la bodega de venta del local, sin el galpón (como la tienda en línea). Los packs usan el stock de sus componentes |
| Por local | Cada producto pertenece a un local y se mira el stock de ese local. Uno compartido se muestra si queda en alguno |
| Sin control de stock | Servicios y consumibles se muestran siempre |
| Ofertas | Se ocultan, sin aviso push, si ninguno de sus productos tiene stock; un combo, si un grupo completo no tiene. El detalle solo lista los que tienen |
| Consultor de precios | No aplica la regla: siempre responde el precio, porque el cliente tiene el producto en la mano |
| Cuándo cambia | En cada copia del catálogo (30 minutos, `SYNC_CATALOG_EVERY`), tanto al agotarse como al reponerse |

## Comentarios desde la app (23-dic-2026)

| Tema | Decisión |
|---|---|
| Qué es | Libro de felicitaciones, reclamos, sugerencias y errores de la app. En la app: menú de la cuenta > Comentarios y reclamos |
| Dónde se leen | Odoo, App Charly Pay > Comentarios (módulo 16.0.1.8.0), con estado Nuevo, En revisión o Resuelto y notas internas. Además llega un correo a `FEEDBACK_EMAIL`; al responderlo se le escribe al cliente |
| Imagen | Solo en errores de la app. Se pide, pero se puede enviar sin ella. El backend la achica a 1600 px y le quita los metadatos |
| Límite | 5 por hora por cliente (`FEEDBACK_MAX_PER_HOUR`) |
| Al eliminar la cuenta | El comentario queda sin cliente ni imagen. Los reclamos no cambian, porque la política los guarda 3 años desde que se cierran |
| Orden para publicar | Primero el módulo de Odoo, después el backend y al final la app |

## Sin catálogo en la app (23-dic-2026)

| Tema | Decisión |
|---|---|
| Qué cambia | La app ya no tiene catálogo, categorías ni buscador de productos. Esa pestaña ahora es "Precios" y abre directo el consultor de precios |
| Backend | Sigue copiando los productos desde Odoo, porque las ofertas los usan y el consultor toma de ahí las fotos. `/catalog/categories` y `/catalog/products` quedan solo para las versiones de prueba ya instaladas; se pueden quitar cuando nadie las use |
| Productos sin stock | La regla del 22-dic-2026 sigue valiendo para las ofertas |

## Más notificaciones push (24-dic-2026)

| Tema | Decisión |
|---|---|
| Personalizadas | Se escriben en Odoo, App Charly Pay > Notificaciones push (módulo 16.0.1.9.0). Detalle en `docs/notificaciones-push.md` |
| Consentimiento | Las personalizadas, las novedades y "Te falta poco" son marketing: solo a quien aceptó ofertas por notificación |
| Por local | Según dónde compró en los últimos 12 meses, porque la app no permite elegir un local preferido |
| Horario | Ofertas, misiones y cupones, de 9:00 a 21:00. No aplica a las personalizadas ni a lo que sigue a una compra |
| Vigencia de las ofertas | Se calcula con la fecha de Chile, no la UTC del servidor |

## Beneficios solo para familiares directos (29-dic-2026)

| Tema | Decisión |
|---|---|
| Regla | El QR, los puntos, los cupones y el Super Cliente son personales; se pueden usar solo para compras propias o de familiares directos por consanguinidad (padres, hijos, abuelos, nietos y hermanos) |
| Dónde queda | Sección 10 de supercharly.cl/terminos-y-condiciones (borrador en `docs/terminos-y-condiciones.md`) y una tarjeta en Cuenta > Términos y privacidad |
| Si no se cumple | Se anula el beneficio de esa compra, se descuentan los puntos mal ganados, suspensión de hasta 90 días y cierre si se repite, con aviso previo por correo |
| Pendiente | Revisión de un abogado antes de publicar |
