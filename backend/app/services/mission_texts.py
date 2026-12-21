"""Textos y números de una misión, listos para pintar en la app.

Se arman aquí y no en el teléfono para poder corregir una frase sin publicar otra versión.
"""

from datetime import date, datetime
from zoneinfo import ZoneInfo

from app.services.catalog_rules import MONTHS, clp

# 0 = lunes, como lo entrega Odoo
DAYS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábados", "domingos"]


def today() -> date:
    return datetime.now(ZoneInfo("America/Santiago")).date()


def _num(value: float) -> str:
    return f"{value:g}".replace(".", ",")


def _day(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day} de {MONTHS[d.month - 1]}"


def _join(names: list[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} y {names[-1]}" if names else ""


def _amount(mission: dict, value: float) -> str:
    """"2 compras de $10.000", "$15.500", "3 unidades"."""
    goal = mission["goal"]
    if goal == "orders":
        minimum = f" de {clp(mission['min_amount'])} o más" if mission["min_amount"] else ""
        return f"{_num(value)} compra{'' if value == 1 else 's'}{minimum}"
    if goal == "product_qty":
        return f"{_num(value)} unidad{'' if value == 1 else 'es'}"
    return clp(value)


def _progress_label(mission: dict, value: float, target: int) -> str:
    if mission["goal"] == "orders":
        return f"{_num(value)} de {target} compra{'' if target == 1 else 's'}"
    if mission["goal"] == "product_qty":
        return f"{_num(value)} de {target} unidad{'' if target == 1 else 'es'}"
    return f"Llevas {clp(value)} de {clp(target)}"


def _days_left(progress: dict) -> int | None:
    return max((date.fromisoformat(progress["ends_on"]) - today()).days, 0) if progress["ends_on"] else None


def card(mission: dict, progress: dict) -> dict:
    won = {a["target"]: a["points"] for a in progress["awards"]}
    prizes = [{**p, "reached": p["target"] in won, "given": won.get(p["target"])} for p in mission["prizes"]]
    completed = progress["completed"]
    index = next((i for i, p in enumerate(prizes) if not p["reached"]), len(prizes) - 1)
    current = prizes[index]
    value = progress["value"]
    days = _days_left(progress)
    given = sum(won.values())
    if completed:
        hint = "Completada, ya están en tu saldo" if given else "Completada. Ya llegaste al tope de puntos del mes"
        note = {"weekly": "Vuelve el lunes", "monthly": "Vuelve el otro mes"}.get(mission["repeat"])
        if note and mission["date_to"] and progress["ends_on"] == mission["date_to"]:
            note = None  # termina antes de volver a empezar
    else:
        missing = max(current["target"] - value, 0)
        verb = "falta" if missing == 1 and mission["goal"] in ("orders", "product_qty") else "faltan"
        hint = f"Te {verb} {_amount(mission, missing)}"
        if len(prizes) > 1:
            note = f"Escalón {index + 1} de {len(prizes)}"
        elif days is None:
            note = None
        else:
            note = "Último día" if days == 0 else f"{days} día{'' if days == 1 else 's'}"
    return {
        "id": mission["id"],
        "title": mission["title"],
        "color": mission["color"],
        "goal": mission["goal"],
        "value": value,
        "target": prizes[-1]["target"],
        "prizes": prizes,
        "points": given if completed else current["points"],
        "completed": completed,
        "hint": hint,
        "note": note,
        "progress_label": _progress_label(mission, value, current["target"]),
        "days_left": days,
        "deep_link": f"supercharly://misiones/{mission['id']}",
    }


def rules(mission: dict) -> list[str]:
    goal, last = mission["goal"], mission["prizes"][-1]["target"]
    if goal == "orders":
        first = f"Haz {_amount(mission, last)}."
    elif goal == "amount":
        first = f"Junta {clp(last)} en compras."
    elif goal == "product_qty":
        first = f"Lleva {_amount(mission, last)} de los productos de la misión."
    else:
        first = f"Junta {clp(last)} en los productos de la misión."
    result = [first]
    if goal != "orders" and mission["min_amount"]:
        result.append(f"Cuentan las compras de {clp(mission['min_amount'])} o más.")
    if mission["weekdays"]:
        result.append(f"Cuentan las compras de los {_join([DAYS[d] for d in mission['weekdays']])}.")
    result.append("Identifícate con tu QR en caja antes de pagar.")
    result.append("No cuentan el tabaco, los vapers ni lo que pagas con puntos.")
    result.append("Si devuelves una compra, se descuenta de tu avance.")
    return result


def dates(mission: dict) -> str:
    start, end = mission["date_from"], mission["date_to"]
    if start and end:
        text = f"Del {_day(start)} al {_day(end)}"
    elif end:
        text = f"Hasta el {_day(end)}"
    else:
        text = "Sin fecha de término"
    extra = {"weekly": "Puedes ganarla una vez por semana", "monthly": "Puedes ganarla una vez por mes"}
    return f"{text}. {extra[mission['repeat']]}." if mission["repeat"] in extra else f"{text}."
