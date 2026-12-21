import logging
import secrets
from datetime import UTC, date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import odoo_call
from app.core.config import get_settings
from app.core.db import get_db, utcnow
from app.core.rut import normalize_rut
from app.core.security import (
    create_access_token,
    current_customer,
    hash_password,
    new_token,
    sha256,
    verify_password,
)
from app.models import Customer, EmailVerification, Event, LoginAttempt, PasswordReset, RefreshToken
from app.services.mailer import send_mail

router = APIRouter(prefix="/auth", tags=["cuenta"])
log = logging.getLogger("auth")


def _aware(dt):
    """SQLite (tests) devuelve fechas sin zona; Postgres con zona."""
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


class RegisterIn(BaseModel):
    rut: str
    name: str = Field(min_length=3, max_length=120)
    birthdate: date
    phone: str | None = Field(default=None, max_length=30)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    accept_terms: bool
    push_offers_opt_in: bool = False
    email_marketing_opt_in: bool = False
    preferred_store_id: int | None = None
    email_code: str | None = Field(default=None, max_length=6)  # el que llegó al correo

    @field_validator("rut")
    @classmethod
    def _rut(cls, v: str) -> str:
        try:
            return normalize_rut(v)
        except ValueError:
            raise ValueError("RUT inválido")

    @field_validator("birthdate")
    @classmethod
    def _birth(cls, v: date) -> date:
        if v >= date.today() or v.year < 1900:
            raise ValueError("Fecha de nacimiento inválida")
        min_age = get_settings().min_age_years
        today = date.today()
        if today.year - v.year - ((today.month, today.day) < (v.month, v.day)) < min_age:
            raise ValueError(f"Debes tener al menos {min_age} años para crear una cuenta")
        return v


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class TokenOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    welcome_points: int = 0


class RefreshIn(BaseModel):
    refresh_token: str


class ForgotIn(BaseModel):
    email: EmailStr


class ResetIn(BaseModel):
    email: EmailStr
    code: str = Field(min_length=6, max_length=6)
    new_password: str = Field(min_length=8, max_length=128)


def issue_tokens(db: Session, customer: Customer, welcome_points: int = 0) -> TokenOut:
    s = get_settings()
    refresh = new_token()
    db.add(RefreshToken(customer_id=customer.id, token_hash=sha256(refresh),
                        expires_at=utcnow() + timedelta(days=s.refresh_expire_days)))
    db.commit()
    return TokenOut(access_token=create_access_token(customer.id), refresh_token=refresh,
                    expires_in=s.jwt_expire_minutes * 60, welcome_points=welcome_points)


def _check_new_account(data: RegisterIn, db: Session) -> str:
    """Lo que se revisa antes de enviar el código y otra vez al crear la cuenta."""
    if not data.accept_terms:
        raise HTTPException(422, "Debes aceptar los términos y el uso de datos")
    email = data.email.lower()
    if db.scalar(select(Customer.id).where(Customer.email == email)):
        raise HTTPException(409, "Ya existe una cuenta con ese correo")
    if db.scalar(select(Customer.id).where(Customer.rut == data.rut)):
        raise HTTPException(409, "Ya existe una cuenta con ese RUT. Ingresa con tu correo.")
    return email


@router.post("/register/code", status_code=202)
def send_register_code(data: RegisterIn, db: Session = Depends(get_db)):
    """Paso 1 del registro: revisa los datos y envía un código de 6 dígitos al correo."""
    s = get_settings()
    email = _check_new_account(data, db)
    now = utcnow()
    recent = db.scalars(select(EmailVerification).where(
        EmailVerification.email == email, EmailVerification.created_at >= now - timedelta(hours=1)
    ).order_by(EmailVerification.id.desc())).all()
    if recent:
        wait = s.email_code_resend_seconds - int((now - _aware(recent[0].created_at)).total_seconds())
        if wait > 0:
            raise HTTPException(429, f"Ya te enviamos un código. Espera {wait} segundos para pedir otro.")
    if len(recent) >= s.email_code_max_per_hour:
        raise HTTPException(429, "Pediste muchos códigos. Intenta de nuevo en una hora.")
    code = f"{secrets.randbelow(10**6):06d}"
    db.add(EmailVerification(email=email, code_hash=sha256(code),
                             expires_at=now + timedelta(minutes=s.email_code_minutes)))
    first = data.name.strip().split(" ")[0]
    try:
        sent = send_mail(email, f"Tu código para crear tu cuenta: {code}",
                  f"Hola {first}:\n\nTu código para crear tu cuenta en la app Súper Charly es {code}. "
                  f"Vence en {s.email_code_minutes} minutos.\n\n"
                  "Si no fuiste tú, ignora este correo: sin el código no se crea ninguna cuenta.\n\nSúper Charly")
    except Exception:
        log.exception("No se pudo enviar el código de registro a %s", email)
        db.rollback()
        raise HTTPException(503, "No pudimos enviar el correo. Revisa que esté bien escrito e intenta de nuevo.")
    if not sent and s.app_env != "dev":
        # Sin SMTP el código solo queda en el log: en producción nadie podría registrarse
        log.error("SMTP sin configurar: no se envió el código de registro a %s", email)
        db.rollback()
        raise HTTPException(503, "No pudimos enviar el correo. Intenta de nuevo en un rato.")
    db.commit()
    return {"email": email, "expires_minutes": s.email_code_minutes, "resend_seconds": s.email_code_resend_seconds}


def _use_register_code(email: str, code: str | None, db: Session) -> EmailVerification:
    s = get_settings()
    row = db.scalar(select(EmailVerification).where(
        EmailVerification.email == email, EmailVerification.used_at.is_(None),
        EmailVerification.expires_at >= utcnow(),
    ).order_by(EmailVerification.id.desc()))
    if not code:
        raise HTTPException(422, {"code": "email_code_required", "message": "Ingresa el código que te enviamos al correo."})
    if not row or row.attempts >= s.email_code_max_attempts:
        raise HTTPException(400, {"code": "email_code_expired", "message": "El código venció. Pide uno nuevo."})
    if not secrets.compare_digest(row.code_hash, sha256(code.strip())):
        row.attempts += 1
        db.commit()
        left = s.email_code_max_attempts - row.attempts
        msg = f"Código incorrecto. Te quedan {left} intentos." if left > 0 else "Código incorrecto. Pide uno nuevo."
        raise HTTPException(400, {"code": "email_code_invalid", "message": msg})
    return row


@router.post("/register", response_model=TokenOut, status_code=201)
def register(data: RegisterIn, db: Session = Depends(get_db)):
    """Paso 2 del registro: con el código correcto crea la cuenta (y el contacto en Odoo)."""
    email = _check_new_account(data, db)
    verification = _use_register_code(email, data.email_code, db) if get_settings().require_email_verification else None
    # Primero Odoo: enlaza (o crea) el contacto por RUT y le da su código de QR
    odoo = odoo_call("register", {
        "rut": data.rut, "name": data.name.strip(), "birthdate": data.birthdate.isoformat(),
        "phone": data.phone, "email": email,
    })
    now = utcnow()
    customer = Customer(
        odoo_partner_id=odoo["partner_id"], rut=data.rut, name=data.name.strip(), email=email,
        phone=data.phone, birthdate=data.birthdate, password_hash=hash_password(data.password),
        customer_code=odoo["customer_code"], preferred_store_id=data.preferred_store_id,
        terms_accepted_at=now, terms_version=get_settings().terms_version,
        email_verified_at=now if verification else None,
        push_offers_opt_in=data.push_offers_opt_in, push_offers_updated_at=now,
        email_marketing_opt_in=data.email_marketing_opt_in, email_marketing_updated_at=now,
        last_login_at=now,
    )
    db.add(customer)
    db.flush()
    db.add(Event(customer_id=customer.id, type="register", data={"welcome_points": odoo.get("welcome_points", 0)}))
    if verification:
        verification.used_at = now
    db.commit()
    return issue_tokens(db, customer, int(odoo.get("welcome_points") or 0))


@router.post("/login", response_model=TokenOut)
def login(data: LoginIn, request: Request, db: Session = Depends(get_db)):
    s = get_settings()
    email = data.email.lower()
    since = utcnow() - timedelta(minutes=s.login_window_minutes)
    failures = db.scalar(select(func.count(LoginAttempt.id)).where(
        LoginAttempt.email == email, LoginAttempt.success.is_(False), LoginAttempt.created_at >= since))
    if failures >= s.login_max_attempts:
        raise HTTPException(429, f"Demasiados intentos. Espera {s.login_window_minutes} minutos o recupera tu contraseña.")
    customer = db.scalar(select(Customer).where(Customer.email == email))
    ok = bool(customer and customer.is_active and verify_password(data.password, customer.password_hash))
    db.add(LoginAttempt(email=email, ip=request.client.host if request.client else None, success=ok))
    db.commit()
    if not ok:
        raise HTTPException(401, "Correo o contraseña incorrectos")
    customer.last_login_at = utcnow()
    db.add(Event(customer_id=customer.id, type="login"))
    db.commit()
    return issue_tokens(db, customer)


@router.post("/refresh", response_model=TokenOut)
def refresh(data: RefreshIn, db: Session = Depends(get_db)):
    row = db.scalar(select(RefreshToken).where(
        RefreshToken.token_hash == sha256(data.refresh_token), RefreshToken.expires_at >= utcnow()))
    if not row or row.revoked_at:
        raise HTTPException(401, "Sesión vencida. Vuelve a ingresar.")
    customer = db.get(Customer, row.customer_id)
    if not customer or not customer.is_active:
        raise HTTPException(401, "Cuenta no disponible")
    row.revoked_at = utcnow()  # rotación: cada refresh entrega uno nuevo
    return issue_tokens(db, customer)


@router.post("/logout", status_code=204)
def logout(data: RefreshIn, db: Session = Depends(get_db)):
    row = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == sha256(data.refresh_token)))
    if row and not row.revoked_at:
        row.revoked_at = utcnow()
        db.commit()


@router.post("/password/forgot", status_code=202)
def forgot_password(data: ForgotIn, db: Session = Depends(get_db)):
    """Siempre responde igual, exista o no la cuenta (no revela qué correos están registrados)."""
    customer = db.scalar(select(Customer).where(Customer.email == data.email.lower()))
    if customer and customer.is_active:
        code = f"{secrets.randbelow(10**6):06d}"
        db.add(PasswordReset(customer_id=customer.id, code_hash=sha256(code), expires_at=utcnow() + timedelta(minutes=15)))
        db.commit()
        send_mail(customer.email, "Tu código para recuperar la contraseña",
                  f"Hola {customer.first_name}:\n\nTu código es {code}. Vence en 15 minutos.\n\n"
                  "Si no lo pediste, ignora este correo.\n\nSúper Charly")
    return {"detail": "Si el correo está registrado, te enviamos un código."}


@router.post("/password/reset", status_code=204)
def reset_password(data: ResetIn, db: Session = Depends(get_db)):
    customer = db.scalar(select(Customer).where(Customer.email == data.email.lower()))
    reset = customer and db.scalar(select(PasswordReset).where(
        PasswordReset.customer_id == customer.id, PasswordReset.used_at.is_(None),
        PasswordReset.expires_at >= utcnow()).order_by(PasswordReset.id.desc()))
    if not reset or reset.attempts >= 5:
        raise HTTPException(400, "Código inválido o vencido")
    if reset.code_hash != sha256(data.code):
        reset.attempts += 1
        db.commit()
        raise HTTPException(400, "Código inválido o vencido")
    reset.used_at = utcnow()
    customer.password_hash = hash_password(data.new_password)
    for token in db.scalars(select(RefreshToken).where(RefreshToken.customer_id == customer.id, RefreshToken.revoked_at.is_(None))):
        token.revoked_at = utcnow()
    db.commit()


@router.get("/check-rut")
def check_rut(rut: str, db: Session = Depends(get_db)):
    """Para el formulario: avisa si el RUT ya tiene cuenta en la app."""
    try:
        norm = normalize_rut(rut)
    except ValueError:
        raise HTTPException(422, "RUT inválido")
    return {"valid": True, "has_account": bool(db.scalar(select(Customer.id).where(Customer.rut == norm)))}


__all__ = ["current_customer", "router"]
