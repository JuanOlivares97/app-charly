# API de banners del carrusel (inicio de la app)

`GET /banners` (requiere sesión) devuelve los banners vigentes, ya ordenados, para el carrusel del inicio.
Se administran en Odoo (campañas de marketing). Si la lista viene vacía o el endpoint falla, la app muestra las ofertas vigentes.

```json
[
  {
    "id": 3,
    "title": "2x1 en bebidas 1,5 L",        // null si el banner es solo imagen
    "subtitle": "Súper Charly · hasta el domingo",
    "badge": "Solo esta semana",
    "image_url": "https://…/banner.png",
    "background_color": "#EEB80B",
    "text_style": "dark",                     // "dark" (texto azul) o "light" (texto blanco)
    "deep_link": "supercharly://ofertas/12"   // o supercharly://cupones, https://…, o null
  }
]
```

Campos en Odoo sugeridos: nombre, título, bajada, etiqueta, imagen, color de fondo, estilo de texto, enlace, secuencia, fecha inicio/fin, activo, empresa (Súper Charly / Bomba de Charly).
