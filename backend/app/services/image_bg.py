"""Fotos de productos sin fondo, para que se vean sobre el marco gris de la app.

Las fotos que se suben a Odoo suelen venir con fondo blanco (o de un color parejo).
Aquí se borra ese fondo partiendo desde los bordes y se guarda como WebP con transparencia.
Solo se borra el color del fondo que toca el borde y está conectado a él: un blanco
dentro del producto (una etiqueta, el brillo de una lata) no se toca.

Si el borde no es de un color parejo (foto sacada sobre un mesón o un estante), la foto
se deja tal cual: es mejor un rectángulo que un producto recortado a medias.
La foto original de Odoo nunca se modifica; esto trabaja sobre la copia del backend.
"""

import io

from PIL import Image, ImageChops, ImageDraw, ImageFilter

# Distancia máxima (por canal, 0-255) para considerar un píxel "del fondo".
TOLERANCE = 18
# Parte del borde que debe ser del color del fondo para atreverse a recortar.
MIN_FLAT_BORDER = 0.80
# Si se borraría casi todo o casi nada, no vale la pena (o algo salió mal).
MIN_REMOVED, MAX_REMOVED = 0.04, 0.92
# Margen alrededor del producto después de recortar lo transparente.
PADDING = 0.04
_MARK = (255, 0, 254)  # color de marca para el relleno; no aparece en fotos reales


def _close(a: tuple, b: tuple, tol: int = TOLERANCE) -> bool:
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]), abs(a[2] - b[2])) <= tol


def _border(img: Image.Image) -> list[tuple[int, int]]:
    w, h = img.size
    step = max(1, min(w, h) // 128)
    pts = [(x, y) for x in range(0, w, step) for y in (0, h - 1)]
    pts += [(x, y) for y in range(0, h, step) for x in (0, w - 1)]
    return pts


def remove_flat_background(raw: bytes) -> bytes | None:
    """WebP con el fondo transparente, o None si la foto debe quedar como está."""
    try:
        src = Image.open(io.BytesIO(raw))
        src.load()
    except Exception:
        return None  # SVG u otro formato que Pillow no abre
    if src.mode in ("RGBA", "LA", "PA") or "transparency" in src.info:
        alpha = src.convert("RGBA").getchannel("A")
        if alpha.getextrema()[0] < 250:
            return None  # ya viene con transparencia
    rgb = src.convert("RGB")
    pts = _border(rgb)
    colors = [rgb.getpixel(p) for p in pts]
    # Color del fondo: la mediana de cada canal del borde
    bg = tuple(sorted(c[i] for c in colors)[len(colors) // 2] for i in range(3))
    if sum(_close(c, bg) for c in colors) / len(colors) < MIN_FLAT_BORDER:
        return None  # fondo con textura (foto real): se deja igual

    work = rgb.copy()
    for p, c in zip(pts, colors, strict=True):
        if _close(c, bg) and work.getpixel(p) != _MARK:
            ImageDraw.floodfill(work, p, _MARK, thresh=TOLERANCE)
    # Máscara del fondo: lo que quedó marcado
    r, g, b = work.split()
    bgmask = ImageChops.multiply(
        ImageChops.multiply(r.point(lambda v: 255 if v == 255 else 0), g.point(lambda v: 255 if v == 0 else 0)),
        b.point(lambda v: 255 if v == 254 else 0),
    )
    removed = bgmask.histogram()[255] / (work.size[0] * work.size[1])
    if not MIN_REMOVED <= removed <= MAX_REMOVED:
        return None

    # Borde suave: el antialias entre producto y fondo no deja un halo duro
    alpha = Image.eval(bgmask, lambda v: 255 - v).filter(ImageFilter.GaussianBlur(0.7))
    out = rgb.convert("RGBA")
    out.putalpha(alpha)

    # Recorta lo transparente y deja un margen parejo, así todos los productos se ven del mismo tamaño
    box = alpha.point(lambda v: 255 if v > 16 else 0).getbbox()
    if box:
        out = out.crop(box)
        pad = round(max(out.size) * PADDING)
        framed = Image.new("RGBA", (out.width + 2 * pad, out.height + 2 * pad), (0, 0, 0, 0))
        framed.paste(out, (pad, pad))
        out = framed
    buf = io.BytesIO()
    out.save(buf, "WEBP", quality=88, method=4)
    return buf.getvalue()
