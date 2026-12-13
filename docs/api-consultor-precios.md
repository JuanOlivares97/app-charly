# API del consultor de precios (escáner de la app)

El cliente escanea (o escribe) el código de barras de un producto y ve su precio con IVA
y las promociones vigentes hoy, en cada local (Súper Charly y Bomba de Charly).

## `GET /price-check?code=<código>&type=<tipo>` (requiere sesión)

| Parámetro | Obligatorio | Detalle |
|---|---|---|
| `code` | sí | Lo que leyó la cámara o escribió el cliente. 1 a 64 caracteres. |
| `type` | no | Tipo que informó la cámara: `ean13`, `ean8`, `upc_a`, `upc_e`, `code128`, `code39`, `code93`, `itf14`, `codabar`, `qr`, `datamatrix` o `manual`. Ayuda a expandir UPC-E; si no viene, se prueban todas las formas. |

El backend normaliza el código, así que la app manda lo que lee tal cual:

- Solo dígitos: prueba el código exacto y sus formas con o sin ceros a la izquierda
  (EAN-8, UPC-A de 12, EAN-13, GTIN-14). Así un UPC-A `012345678905` encuentra el
  EAN-13 `0012345678905` y al revés.
- UPC-E (6 a 8 dígitos) se expande a UPC-A y EAN-13.
- Code39 sin los `*` de inicio y fin; los alfanuméricos se prueban tal cual y en mayúsculas.
- Busca en el código principal, los códigos adicionales y los de empaque del producto, y al
  final en la referencia interna.

### 200: encontrado

```json
{
  "code": "7802800716300",
  "matched_barcode": "7802800716300",
  "product": {
    "name": "Coca-Cola Original 1,5 L",
    "image_url": "http://192.168.101.4:8000/media/products/1234.png",
    "is_alcohol": false,
    "warning": null
  },
  "stores": [
    {
      "store_id": 9,
      "store_name": "Súper Charly",
      "kind": "super",
      "product_id": 1234,
      "price": 1990,
      "regular_price": 2290,
      "has_offer": true,
      "offer_name": "Oferta semana",
      "discount_pct": 13,
      "unit_price_label": "$1.327 por litro",
      "promotions": [
        {"id": 12, "name": "3 bebidas 1,5 L", "text": "3 x $5.000 ($1.667 c/u)", "offer_id": 12}
      ]
    },
    {
      "store_id": 1,
      "store_name": "Bomba de Charly",
      "kind": "bomba",
      "product_id": 1234,
      "price": 2290,
      "regular_price": 2290,
      "has_offer": false,
      "offer_name": null,
      "discount_pct": 0,
      "unit_price_label": "$1.527 por litro",
      "promotions": []
    }
  ],
  "checked_at": "2026-12-13T16:55:00-03:00"
}
```

- `stores` trae solo los locales donde se vende ese código (puede ser uno solo), Súper Charly primero.
- `price`: lo que se paga por **una** unidad hoy, en pesos enteros con IVA. Si hay oferta directa,
  `regular_price` es el precio normal (para tacharlo) y `has_offer` es `true`; si no, son iguales.
- `promotions`: otras promociones vigentes hoy en que participa (3 x $2.000, combos, mayorista,
  lleva 2 paga 1…), máximo 4, con el texto listo para mostrar. `offer_id` no es null cuando la
  promoción está en la pestaña Ofertas: la app puede abrir `supercharly://ofertas/<offer_id>`.
- `unit_price_label`: precio por litro o kilo (puede ser null).
- `warning`: con alcohol trae la advertencia de la Ley 21.363 para mostrarla debajo del precio.
- `image_url` puede ser null.

### Errores

Siempre con `detail.code` para que la app elija el mensaje:

| HTTP | `detail.code` | Cuándo | Mensaje sugerido |
|---|---|---|---|
| 404 | `not_found` | Ningún local vende ese código | "No encontramos ese producto. Revisa el código o pregunta en caja." |
| 404 | `not_available` | Tabaco o vapeadores (no se muestran en la app, Ley 19.419) | "Este producto no se puede consultar en la app." |
| 403 | `adults_only` | Alcohol y el cliente es menor de 18 | "Este producto es solo para mayores de 18 años." |
| 422 | `invalid_code` | Código vacío, muy largo o con caracteres raros | "Ese código no es válido." |
| 429 | `too_many` | Más de 30 consultas por minuto del mismo cliente | "Espera un momento antes de seguir escaneando." |
| 503 | (texto) | Odoo no responde | "No pudimos conectar con la tienda. Intenta en un rato." |
| 401 | (texto) | Sin sesión | (flujo normal de refresco de sesión) |

`detail` es `{"code": "...", "message": "..."}`; `message` ya viene en español para mostrarlo.

### Caché y carga del servidor

- El backend guarda cada código consultado (encontrado o no) 10 minutos para todos los clientes
  (`PRICE_CHECK_CACHE_SECONDS`, `PRICE_CHECK_MISS_SECONDS` = 5 min para los no encontrados), y la
  caché se renueva al cambiar el día en Chile (las promociones dependen del día). Odoo solo se
  consulta la primera vez.
- La foto se pide a Odoo una sola vez por producto y queda en `media/products`.
- Respuesta con `Cache-Control: private, max-age=60`: la app puede guardar el último resultado
  y no repetir la consulta si el mismo código se lee dos veces seguidas.
- Límite por cliente: 30 consultas por minuto (`PRICE_CHECK_PER_MINUTE`).
- La app debe ignorar lecturas repetidas del mismo código mientras muestra el resultado.

## Cómo está hecho (Odoo)

- `sc.app.api.price_lookup(candidatos)` en el módulo `supercharly_app` (v16.0.1.3.0). Reutiliza el
  consultor de precios de la sala (`supercharly_price_checker`): misma búsqueda de códigos,
  precio con IVA de la empresa y promociones de `supercharly_promotions` vigentes hoy, con sus
  textos.
- Por empresa de la app (las marcadas "Mostrar en la app"). Si en Odoo hay un **Consultor de
  precios** activo de esa empresa, se usa su caja de referencia (lista de precios y promociones
  de esa caja); si no, el precio de la ficha y las promociones de todas las cajas.
- Tabaco (`sc_is_cigarette` o categoría) y alcohol (categoría o "solo mayores") se marcan en Odoo
  y el backend aplica la regla según la edad del cliente.
