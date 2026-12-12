from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "dev"
    database_url: str = "postgresql+psycopg://charly:charly@localhost:5433/charly_app"
    jwt_secret: str = "cambia-esto"
    jwt_expire_minutes: int = 60

    odoo_url: str = ""
    odoo_db: str = ""
    odoo_user: str = "app-movil"
    odoo_api_key: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
