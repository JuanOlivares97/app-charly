"""Formas posibles de un código de barras leído por la cámara o escrito a mano.

La cámara puede entregar el mismo producto como UPC-A (12 dígitos) o EAN-13
(13, con un 0 adelante), con o sin ceros a la izquierda, o como UPC-E
comprimido. En Odoo el código puede estar guardado en cualquiera de esas
formas, así que se prueban todas, la más probable primero.
"""

import re

MAX_LEN = 64
MAX_CANDIDATES = 12
_PRINTABLE = re.compile(r"^[\x20-\x7e]+$")
NUMERIC_TYPES = {"ean13", "ean8", "upc_a", "upc_e", "itf14", "manual"}


class InvalidCode(ValueError):
    pass


def check_digit(body: str) -> str:
    """Dígito verificador GS1 (EAN-8, UPC-A, EAN-13, GTIN-14)."""
    total = sum(int(d) * (3 if i % 2 == 0 else 1) for i, d in enumerate(reversed(body)))
    return str((10 - total % 10) % 10)


def upce_to_upca(code: str) -> str | None:
    """Expande un UPC-E (6, 7 u 8 dígitos) a UPC-A de 12. None si no es válido."""
    if not code.isdigit() or len(code) not in (6, 7, 8):
        return None
    if len(code) == 6:
        ns, d, check = "0", code, None
    else:
        ns, d, check = code[0], code[1:7], code[7] if len(code) == 8 else None
    if ns not in "01":
        return None
    last = d[5]
    if last in "012":
        body = d[0:2] + last + "0000" + d[2:5]
    elif last == "3":
        body = d[0:3] + "00000" + d[3:5]
    elif last == "4":
        body = d[0:4] + "00000" + d[4]
    else:
        body = d[0:5] + "0000" + last
    upca = ns + body
    upca += check_digit(upca) if check is None else check
    return upca


def candidates(raw: str, kind: str | None = None) -> list[str]:
    """Códigos a buscar en Odoo, en orden de preferencia (el exacto primero)."""
    code = (raw or "").strip()
    if not code or len(code) > MAX_LEN or not _PRINTABLE.match(code):
        raise InvalidCode(code)
    kind = (kind or "").lower().replace("-", "_") or None
    out: list[str] = []
    digits = re.sub(r"[\s-]", "", code)
    if digits.isdigit():
        out.append(digits)
        short = digits.lstrip("0") or "0"
        for size in (13, 12, 8, 14):
            if len(short) <= size:
                out.append(short.zfill(size))
        out.append(short)
        maybe_upce = len(digits) in (6, 7, 8) and (kind == "upc_e" or (kind in (None, "manual") and digits[0] in "01"))
        if maybe_upce:
            upca = upce_to_upca(digits)
            if upca:
                out += [upca, "0" + upca]
        if code != digits:
            out.insert(0, code)
    else:
        if kind == "code39" or (code.startswith("*") and code.endswith("*") and len(code) > 2):
            code = code.strip("*") or code
        out += [code, code.upper()]
    seen: set[str] = set()
    return [c for c in out if not (c in seen or seen.add(c))][:MAX_CANDIDATES]
