"""Copia local del catálogo, ofertas y locales (la app nunca consulta Odoo en cada pantalla)."""

from datetime import datetime

from sqlalchemy import JSON, Boolean, Float, Integer, String, true
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, utcnow


class AppCategory(Base):
    """Categoría de la app armada con categorías de Odoo (prefijos de ruta). Editable sin tocar Odoo."""

    __tablename__ = "app_categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(60))
    subtitle: Mapped[str | None] = mapped_column(String(80))
    odoo_prefixes: Mapped[list] = mapped_column(JSON)  # ["Súper Charly / Despensa / Arroz", ...]
    adults_only: Mapped[bool] = mapped_column(Boolean, default=False)
    sequence: Mapped[int] = mapped_column(Integer, default=10)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(primary_key=True)  # product.product de Odoo
    name: Mapped[str] = mapped_column(String(255), index=True)
    search_name: Mapped[str] = mapped_column(String(255), index=True)  # sin tildes, minúsculas
    barcode: Mapped[str | None] = mapped_column(String(64))
    price: Mapped[float] = mapped_column(Float)
    odoo_category: Mapped[str] = mapped_column(String(255))
    category_slug: Mapped[str | None] = mapped_column(String(40), index=True)
    store_id: Mapped[int | None] = mapped_column(Integer, index=True)  # company_id
    is_alcohol: Mapped[bool] = mapped_column(Boolean, default=False)
    # Sin stock en la sala no se muestra. La fila se conserva: al reponerlo vuelve con su foto
    in_stock: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    image_path: Mapped[str | None] = mapped_column(String(255))
    odoo_write_date: Mapped[str | None] = mapped_column(String(25))
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)


class Offer(Base):
    __tablename__ = "offers"

    id: Mapped[int] = mapped_column(primary_key=True)  # sc.promotion de Odoo
    name: Mapped[str] = mapped_column(String(255))
    store_id: Mapped[int] = mapped_column(Integer, index=True)
    store_name: Mapped[str] = mapped_column(String(80))
    promo_type: Mapped[str] = mapped_column(String(30))
    price_label: Mapped[str] = mapped_column(String(40))  # "$1.000", "2x1", "-10%"
    detail_label: Mapped[str | None] = mapped_column(String(80))  # "las 2", "solo los lunes", "hasta el 27 dic"
    date_from: Mapped[str | None] = mapped_column(String(10))
    date_to: Mapped[str | None] = mapped_column(String(10))
    weekdays: Mapped[list] = mapped_column(JSON, default=list)
    is_alcohol: Mapped[bool] = mapped_column(Boolean, default=False)
    image_path: Mapped[str | None] = mapped_column(String(255))
    art_path: Mapped[str | None] = mapped_column(String(255))  # imagen hecha para la app (reemplaza foto y texto)
    raw: Mapped[dict] = mapped_column(JSON)
    first_seen_at: Mapped[datetime] = mapped_column(default=utcnow)
    notified_at: Mapped[datetime | None] = mapped_column()
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class Store(Base):
    __tablename__ = "stores"

    id: Mapped[int] = mapped_column(primary_key=True)  # company_id
    name: Mapped[str] = mapped_column(String(80))
    street: Mapped[str | None] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(40))
    email: Mapped[str | None] = mapped_column(String(120))
    hours: Mapped[str | None] = mapped_column(String(160))
    kind: Mapped[str] = mapped_column(String(20), default="super")  # super | bomba (ícono en la app)


class SyncState(Base):
    __tablename__ = "sync_state"

    key: Mapped[str] = mapped_column(String(40), primary_key=True)
    value: Mapped[str | None] = mapped_column(String(255))
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)
