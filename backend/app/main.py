import asyncio
import logging
import mimetypes
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api import (
    admin,
    auth,
    banners,
    catalog,
    engagement,
    feedback,
    health,
    me,
    missions,
    price_check,
    purchases,
    wallet,
)
from app.core.config import get_settings
from app.core.db import SessionLocal
from app.odoo.client import get_odoo
from app.services import news, sync

log = logging.getLogger("jobs")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


async def _every(seconds: int, name: str, fn) -> None:
    """Tarea periódica simple. En producción puede pasar a cron o a un worker aparte."""
    if seconds <= 0:
        return
    while True:
        try:
            await asyncio.to_thread(fn)
        except Exception:
            log.exception("Falló la tarea %s", name)
        await asyncio.sleep(seconds)


def _with_db(job):
    def run():
        with SessionLocal() as db:
            job(db, get_odoo())
    return run


def _sync_all(db, odoo):
    if sync.upgrade_images(db):
        price_check.clear_cache()  # guardaba las rutas de las fotos anteriores
    sync.sync_stores(db, odoo)
    sync.sync_catalog(db, odoo)
    sync.sync_offers(db, odoo)


@asynccontextmanager
async def lifespan(_: FastAPI):
    s = get_settings()
    s.media_dir.mkdir(parents=True, exist_ok=True)
    tasks = []
    if s.run_background_jobs and s.odoo_url:
        tasks = [
            asyncio.create_task(_every(s.sync_catalog_every, "catálogo", _with_db(_sync_all))),
            asyncio.create_task(_every(s.poll_moves_every, "movimientos", _with_db(sync.poll_point_moves))),
            asyncio.create_task(_every(s.coupon_reminder_every, "cupones por vencer", _with_db(sync.remind_expiring_coupons))),
            asyncio.create_task(_every(s.campaigns_every, "push de Odoo", _with_db(news.send_campaigns))),
            asyncio.create_task(_every(s.news_every, "novedades", _with_db(news.notify_news))),
            asyncio.create_task(_every(s.campaign_results_every, "resultados de push", _with_db(news.report_results))),
        ]
    yield
    for t in tasks:
        t.cancel()


settings = get_settings()
app = FastAPI(title="Super Charly API", version="1.0.0", lifespan=lifespan)
if settings.app_env == "dev":
    # Solo para probar la app en el navegador (Expo web). Las apps nativas no usan CORS.
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

settings.media_dir.mkdir(parents=True, exist_ok=True)
mimetypes.add_type("image/webp", ".webp")  # la imagen python:3.12-slim no lo trae
app.mount("/media", StaticFiles(directory=settings.media_dir), name="media")

for module in (health, auth, me, wallet, purchases, banners, missions, price_check, catalog, engagement, feedback, admin):
    app.include_router(module.router)
