from datetime import date, datetime

from sqlalchemy import Boolean, Date, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base, utcnow


class Customer(Base):
    """Cuenta del cliente en la app. El saldo vive en Odoo; aquí la sesión y los consentimientos."""

    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(primary_key=True)
    odoo_partner_id: Mapped[int | None] = mapped_column(Integer, unique=True, index=True)
    rut: Mapped[str] = mapped_column(String(12), unique=True, index=True)  # 12345678-5
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    email_verified_at: Mapped[datetime | None] = mapped_column()  # con el código de 6 dígitos al registrarse
    phone: Mapped[str | None] = mapped_column(String(30))
    birthdate: Mapped[date] = mapped_column(Date)
    password_hash: Mapped[str] = mapped_column(String(255))
    customer_code: Mapped[str | None] = mapped_column(String(20), unique=True)  # va en el QR (042…)
    preferred_store_id: Mapped[int | None] = mapped_column(Integer)  # company_id de Odoo
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    # Consentimientos separados, con fecha (ley de datos personales; ver docs/marketing.md)
    terms_accepted_at: Mapped[datetime] = mapped_column()
    terms_version: Mapped[str] = mapped_column(String(20), default="2026-12")
    push_offers_opt_in: Mapped[bool] = mapped_column(Boolean, default=False)
    push_offers_updated_at: Mapped[datetime | None] = mapped_column()
    email_marketing_opt_in: Mapped[bool] = mapped_column(Boolean, default=False)
    email_marketing_updated_at: Mapped[datetime | None] = mapped_column()

    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    last_login_at: Mapped[datetime | None] = mapped_column()

    devices = relationship("Device", back_populates="customer", cascade="all, delete-orphan")

    @property
    def is_adult(self) -> bool:
        today = date.today()
        b = self.birthdate
        return (today.year - b.year - ((today.month, today.day) < (b.month, b.day))) >= 18

    @property
    def first_name(self) -> str:
        return (self.name or "").split(" ")[0]


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column()
    revoked_at: Mapped[datetime | None] = mapped_column()
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class PasswordReset(Base):
    __tablename__ = "password_resets"

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="CASCADE"), index=True)
    code_hash: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column()
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    used_at: Mapped[datetime | None] = mapped_column()
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class LoginAttempt(Base):
    __tablename__ = "login_attempts"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), index=True)
    ip: Mapped[str | None] = mapped_column(String(64))
    success: Mapped[bool] = mapped_column(Boolean)
    created_at: Mapped[datetime] = mapped_column(default=utcnow, index=True)


class EmailVerification(Base):
    """Código de 6 dígitos que se envía al correo antes de crear la cuenta.

    Así el cliente anota un correo que de verdad usa. No apunta a un cliente: la cuenta
    se crea recién cuando el código es correcto.
    """

    __tablename__ = "email_verifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), index=True)
    code_hash: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column()
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    used_at: Mapped[datetime | None] = mapped_column()
    created_at: Mapped[datetime] = mapped_column(default=utcnow, index=True)
