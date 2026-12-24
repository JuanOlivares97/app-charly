# Preparado para marketing (sin construirlo en v1)

Las campañas llegan después de la v1. Para no reescribir, la v1 deja estas bases:

| Base | En v1 | Lo que habilita después |
|---|---|---|
| Consentimientos separados | Al registrarse: términos (obligatorio), push de ofertas y correos de marketing (opcionales), con fecha | Enviar solo a quien aceptó, cumpliendo la ley de datos personales |
| Tabla `devices` | Token de Expo Push por dispositivo, plataforma, última vez visto | Envíos masivos y por segmento |
| Tabla `notifications` | Cada push enviado queda registrado (tipo, cliente, fecha, abierto) | Medir campañas |
| Tabla `events` | Eventos simples: registro, login, ver oferta, canje, compra identificada | Segmentos por comportamiento |
| Atributos del cliente | Local preferido, mayor de 18, Super Cliente, fecha de registro | Segmentar sin tocar Odoo |
| Envío de push detrás de un servicio | Un solo `PushService` en el backend; las alertas de v1 (oferta nueva, cupón por vencer) pasan por él | Agregar campañas programadas sin cambiar la app |
| Enlaces profundos | Esquema `supercharly://` y rutas tipo `supercharly://ofertas/123` | Que una campaña abra la oferta exacta |

Las push personalizadas ya existen (24-dic-2026): ver `docs/notificaciones-push.md`.

Reglas que aplican siempre: avisos de alcohol solo a mayores de 18 y con la advertencia de la
Ley 21.363; nunca tabaco.
