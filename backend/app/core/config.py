from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", extra="ignore")

    app_env: str = "dev"
    database_url: str = "postgresql+psycopg://charly:charly@localhost:5433/charly_app"
    jwt_secret: str = "cambia-esto"
    jwt_expire_minutes: int = 60
    refresh_expire_days: int = 30
    public_base_url: str = "http://localhost:8000"  # para armar URLs de fotos

    odoo_url: str = ""
    odoo_db: str = ""
    odoo_user: str = "app-movil"
    odoo_api_key: str = ""

    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    mail_from: str = "Súper Charly <no-reply@supercharly.cl>"

    # Comentarios desde la app: a quién se avisa (vacío = solo quedan en Odoo) y tope por cliente
    feedback_email: str = ""
    feedback_max_per_hour: int = 5

    # Expo Push: el access token es opcional (solo si se activa "enhanced security" en Expo)
    expo_push_url: str = "https://exp.host/--/api/v2/push/send"
    expo_access_token: str = ""
    push_dry_run: bool = False  # True: no envía, solo registra (pruebas)

    # Horario (Chile) de los avisos automáticos de ofertas, misiones y cupones
    push_from_hour: int = 9
    push_to_hour: int = 21

    admin_api_key: str = ""  # para /admin (sincronizar, probar push). Vacío = deshabilitado
    media_dir: Path = BASE_DIR / "media"

    # Tareas periódicas (segundos). 0 = apagada.
    sync_catalog_every: int = 1800
    poll_moves_every: int = 60
    coupon_reminder_every: int = 3 * 3600
    campaigns_every: int = 60  # push escritas en Odoo
    news_every: int = 600  # misiones y cupones nuevos
    campaign_results_every: int = 1800  # cuántos abrieron cada push
    run_background_jobs: bool = True
    missions_cache_seconds: int = 300  # cada cuánto se piden las misiones a Odoo
    banners_cache_seconds: int = 300  # cada cuánto se piden los banners a Odoo
    price_check_cache_seconds: int = 600  # consultor de precios: un código encontrado
    price_check_miss_seconds: int = 300  # un código que no existe
    price_check_per_minute: int = 30  # consultas por cliente
    super_cliente_cache_seconds: int = 300  # cada cuánto se lee el % Super Cliente en Odoo

    # Política de privacidad (supercharly.cl/politica-de-privacidad): versión aceptada al
    # registrarse y edad mínima para crear una cuenta.
    terms_version: str = "3.1"
    min_age_years: int = 14

    # Verificación del correo al registrarse (código de 6 dígitos)
    require_email_verification: bool = True
    email_code_minutes: int = 15  # cuánto dura un código
    email_code_resend_seconds: int = 60  # espera para pedir otro
    email_code_max_per_hour: int = 5  # códigos por correo en una hora
    email_code_max_attempts: int = 5  # intentos por código

    login_max_attempts: int = 5
    login_window_minutes: int = 15


@lru_cache
def get_settings() -> Settings:
    return Settings()
