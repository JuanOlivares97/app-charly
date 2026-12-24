"""Reglas del catálogo de la app: categorías iniciales, alcohol y textos de las ofertas."""

import unicodedata
from datetime import date, datetime
from zoneinfo import ZoneInfo

# Catálogo inicial (docs: Alcance del MVP). Se siembra una vez en app_categories y se edita ahí.
DEFAULT_CATEGORIES = [
    {
        "slug": "canasta-basica", "name": "Canasta básica", "subtitle": "Arroz, aceite, leche, pan",
        "adults_only": False, "sequence": 10,
        "odoo_prefixes": [
            "Súper Charly / Despensa / Arroz", "Súper Charly / Despensa / Aceites y vinagres",
            "Súper Charly / Despensa / Azúcar y endulzantes", "Súper Charly / Despensa / Harinas y repostería",
            "Súper Charly / Despensa / Legumbres", "Súper Charly / Despensa / Pastas",
            "Súper Charly / Despensa / Conservas", "Súper Charly / Lácteos y huevos / Leches",
            "Súper Charly / Panadería y pastelería / Pan envasado", "Súper Charly / Desayuno y once / Café",
            "Súper Charly / Desayuno y once / Té e infusiones",
        ],
    },
    {
        "slug": "bebidas", "name": "Bebidas", "subtitle": "Ambos locales", "adults_only": False, "sequence": 20,
        "odoo_prefixes": ["Súper Charly / Bebidas", "Bomba de Charly / Bebidas", "Bomba de Charly / Jugos"],
    },
    {
        "slug": "galletas", "name": "Galletas", "subtitle": "Ambos locales", "adults_only": False, "sequence": 30,
        "odoo_prefixes": ["Súper Charly / Desayuno y once / Galletas", "Bomba de Charly / Snacks / Galletas"],
    },
    {
        "slug": "destilados", "name": "Destilados", "subtitle": "Bomba de Charly", "adults_only": True,
        "sequence": 40, "odoo_prefixes": ["Bomba de Charly / Licores"],
    },
    {
        "slug": "cervezas", "name": "Cervezas", "subtitle": "Bomba de Charly", "adults_only": True,
        "sequence": 50, "odoo_prefixes": ["Bomba de Charly / Cervezas"],
    },
    {
        "slug": "vinos", "name": "Vinos", "subtitle": "Bomba de Charly", "adults_only": True,
        "sequence": 60, "odoo_prefixes": ["Bomba de Charly / Vinos"],
    },
]

# Rutas de Odoo que son alcohol aunque no estén en el catálogo de la app (Ley 21.363: solo mayores)
ALCOHOL_WORDS = ("licor", "cervez", "vino", "destilad", "pisco", "whisk", "ron ", "vodka", "espumant", "alcohol")
TOBACCO_WORDS = ("cigarr", "tabac", "tabaq", "vapo")

WEEKDAYS = ["domingos", "lunes", "martes", "miércoles", "jueves", "viernes", "sábados"]
MONTHS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sept", "oct", "nov", "dic"]


def plain(text: str) -> str:
    text = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in text if not unicodedata.combining(c)).lower()


def is_alcohol_path(path: str) -> bool:
    p = plain(path)
    return any(w in p for w in ALCOHOL_WORDS)


def is_tobacco_path(path: str) -> bool:
    p = plain(path)
    return any(w in p for w in TOBACCO_WORDS)


def clp(amount: float) -> str:
    return "$" + f"{round(amount):,}".replace(",", ".")


def offer_labels(p: dict) -> tuple[str, str | None]:
    """Textos de la tarjeta de oferta como en el prototipo: ('$1.000', 'las 2'), ('2x1', 'solo los lunes')."""
    op, kind, qty, reward = p["operation"], p["promo_type"], int(p.get("min_qty") or 1), p.get("reward_qty") or 0
    if kind == "mayorista":
        price, detail = clp(p["wholesale_price"]) + " c/u", f"desde {int(p['wholesale_min_qty'])}"
    elif kind == "combo":
        price = {"monto_nominal": clp(reward), "monto_descuento": f"-{clp(reward)}"}.get(op, "Regalo")
        detail = "en el combo"
    elif op == "producto_gratis":
        price, detail = f"{qty}x{qty - int(reward)}", None
    elif op == "porcentaje":
        price, detail = f"-{int(reward)}%", None
    elif op == "monto_nominal":
        price, detail = clp(reward), (f"las {qty}" if qty > 1 else None)
    else:
        price, detail = f"-{clp(reward)}", (f"llevando {qty}" if qty > 1 else None)
    days = p.get("weekdays") or []
    if days and len(days) < 7:
        txt = "solo los " + ", ".join(WEEKDAYS[d] for d in sorted(days))
        detail = f"{detail} · {txt}" if detail else txt
    elif p.get("date_type") == "range" and p.get("date_to"):
        d = date.fromisoformat(p["date_to"])
        txt = f"hasta el {d.day} {MONTHS[d.month - 1]}"
        detail = f"{detail} · {txt}" if detail else txt
    elif p.get("date_type") == "specific" and p.get("date_specific"):
        d = date.fromisoformat(p["date_specific"])
        txt = f"solo el {d.day} {MONTHS[d.month - 1]}"
        detail = f"{detail} · {txt}" if detail else txt
    return price, detail


def chile_now() -> datetime:
    """Hora de Chile. El servidor corre en UTC: ahí el día cambia 3 o 4 horas antes."""
    return datetime.now(ZoneInfo("America/Santiago"))


def offer_is_current(p: dict, today: date | None = None) -> bool:
    today = today or chile_now().date()
    if p.get("date_type") == "range":
        if p.get("date_from") and date.fromisoformat(p["date_from"]) > today:
            return False
        if p.get("date_to") and date.fromisoformat(p["date_to"]) < today:
            return False
    if p.get("date_type") == "specific" and p.get("date_specific"):
        return date.fromisoformat(p["date_specific"]) >= today
    return True
