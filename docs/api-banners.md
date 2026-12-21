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

## Medida de la imagen

| Banner | Medida |
|---|---|
| Solo imagen (sin título) | **1200 × 550 px**. Llena el banner justo, sin recortes, en cualquier teléfono |
| Imagen al lado del texto | **600 × 600 px**, PNG con fondo transparente |

El formulario de Odoo muestra estas medidas y avisa si la imagen tiene otra proporción.

## Cómo está hecho (backend y Odoo)

- Odoo: menú App Charly Pay → Beneficios → **Banners del inicio** (modelo `sc.app.banner`).
  Campos: nombre interno, campaña (código para medir), título, bajada, etiqueta, imagen, color de fondo,
  estilo de texto, enlace, orden, desde/hasta (hora de Chile), local, solo mayores de 18, activo.
  La lista muestra el estado: Programado, En la app o Terminado.
- Los banners "solo mayores de 18" no se le muestran a los menores.
- Backend: pide los banners a Odoo como mucho una vez cada 5 minutos para todos los clientes
  (`BANNERS_CACHE_SECONDS`), y cada imagen solo cuando el banner cambia. Las imágenes quedan en
  `media/banners/<id>-<fecha de cambio>.<ext>`, así una imagen nueva tiene otra URL.
  Si Odoo no responde, sigue entregando los últimos banners.
- Respuesta con `Cache-Control: private, max-age=300`.
- Base local: hay 4 banners de prueba ("Prueba: …"), uno programado a futuro que no se ve y uno solo para adultos.
