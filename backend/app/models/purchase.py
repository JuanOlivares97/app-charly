"""Caché del detalle de compras: una venta de caja cerrada no cambia, así que se pide a Odoo una sola vez."""

from datetime import datetime

from sqlalchemy import JSON, ForeignKey, Integer, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, utcnow


class PurchaseDetailCache(Base):
    __tablename__ = "purchase_detail_cache"
    __table_args__ = (UniqueConstraint("customer_id", "order_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"))  # el índice único (customer_id, order_id) ya lo cubre
    order_id: Mapped[int] = mapped_column(Integer)  # pos.order de Odoo
    data: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
