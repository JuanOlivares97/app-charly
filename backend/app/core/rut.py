import re


def clean_rut(value: str) -> tuple[str, str]:
    """'12.345.678-5' -> ('12345678', '5'). ValueError si el dígito verificador no cuadra."""
    v = re.sub(r"[^0-9kK]", "", value or "").upper()
    if len(v) < 2 or not v[:-1].isdigit():
        raise ValueError("RUT inválido")
    body, dv = v[:-1].lstrip("0"), v[-1]
    total, factor = 0, 2
    for d in reversed(body):
        total += int(d) * factor
        factor = 2 if factor == 7 else factor + 1
    exp = 11 - total % 11
    expected = "0" if exp == 11 else "K" if exp == 10 else str(exp)
    if dv != expected or not body:
        raise ValueError("RUT inválido")
    return body, dv


def normalize_rut(value: str) -> str:
    body, dv = clean_rut(value)
    return f"{body}-{dv}"


def format_rut(value: str) -> str:
    body, dv = clean_rut(value)
    return f"{int(body):,}".replace(",", ".") + "-" + dv
