# Misiones de la app

Metas de compra con premio en Charly Points. Se administran en Odoo (App Charly Pay → Beneficios → **Misiones**)
y avanzan solas con las compras de caja identificadas. Las decisiones están en `docs/decisiones.md`.

## Crear una misión en Odoo

| Parte | Opciones |
|---|---|
| Meta | Número de compras, monto en pesos, unidades o monto de productos/categorías. Monto mínimo por compra y días de la semana opcionales |
| Premio | Puntos fijos o por escalones (se suman). Una vez, una vez por semana (lunes a domingo) o una vez por mes |
| Cuándo y dónde | Inicio, término y locales. Todo opcional |
| Clientes | Todos, nuevos en la app o sin comprar hace X días. Solo mayores de 18 |
| Límites | Máximo de clientes, presupuesto de puntos y grupo de control (%). El tope mensual por cliente está en Configuración > Ajustes |
| Cómo se ve | Título (24 caracteres se ven completos), descripción, color, orden e imagen de 1200 × 550 px |

**Ver informe** compara a todos los que ven la misión con el grupo de control: ticket promedio, compras y ventas
por cliente, y lo que vendían en un período igual de largo justo antes. Con pocos clientes, las diferencias pueden ser casualidad.

## API para la app

`GET /missions` (requiere sesión): lo que ve el cliente, con las completadas al final. `[]` si no hay.

```json
[{
  "id": 2, "title": "Junta $30.000", "color": "#0E1C97",
  "goal": "amount",                       // orders | amount | product_qty | product_amount
  "value": 13980, "target": 30000,        // target: el último escalón
  "prizes": [{"target": 5000, "points": 100, "reached": true, "given": 100}],
  "points": 200,                          // el próximo premio, o lo ganado si está completada
  "completed": false,
  "hint": "Te faltan $1.020", "note": "Escalón 2 de 3",
  "progress_label": "Llevas $13.980 de $15.000",
  "days_left": 12, "deep_link": "supercharly://misiones/2"
}]
```

`GET /missions/{id}` agrega `description`, `image_url`, `rules`, `dates`, `stores`, `products` y `entries`
(hasta 20 compras que ya cuentan). Responde 404 si el cliente no la ve o ya terminó.

Los textos se arman en el backend (`services/mission_texts.py`): se corrigen sin publicar otra versión de la app.

## Carga en el servidor de Odoo

- Las misiones se piden una vez cada 5 minutos para todos (`MISSIONS_CACHE_SECONDS`); la imagen, solo cuando cambia.
- El avance de cada cliente queda 60 segundos en memoria y se borra antes si la misión le entrega puntos.
- Sin misiones activas no se consulta nada por cliente.
- Si Odoo no responde, se usan las últimas misiones.

## Cómo avanza (módulo `supercharly_app`)

- `pos.order._process_order` llama a `_sc_app_award_missions` después de sumar los puntos, en su propio savepoint:
  si falla, la venta entra igual y una tarea cada hora la retoma (últimos 2 días).
- `sc.app.mission.progress` (uno por cliente y período), `.entry` (una por venta) y `.award` (uno por premio) tienen
  claves únicas: repetir una venta no suma ni premia dos veces.
- El premio entra a la billetera con un movimiento "Puntos extra" ligado a la misión. El backend avisa por push
  "¡Misión completada!" (o "¡Ganaste un premio de tu misión!" en un escalón), que abre la misión.

## Imágenes de ofertas

En la promoción de Odoo, "Imagen para la app": **1080 × 1350 px**. `GET /offers` la entrega en `art_url` y la app la
muestra sola, sin texto. No se le quita el fondo. Sin ella, `art_url` es `null` y se ve la foto con nombre y precio.
