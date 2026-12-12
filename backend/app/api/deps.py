from fastapi import HTTPException, status

from app.odoo.client import OdooError, OdooUnavailable, get_odoo


def odoo_call(method: str, *args):
    """Llama a Odoo y traduce sus errores a respuestas para la app."""
    try:
        return get_odoo().api(method, *args)
    except OdooUnavailable:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "No pudimos conectar con la tienda. Intenta en un rato.")
    except OdooError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc))
