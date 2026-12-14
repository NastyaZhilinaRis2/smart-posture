import logging
from fastapi import FastAPI

from app.database import Base, engine
from app import models  # noqa: F401
from app.routes import router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
logger = logging.getLogger(__name__)

# Создаем таблицы в базе при старте
Base.metadata.create_all(bind=engine)

app = FastAPI(title="Posture server")

app.include_router(router)

logger.info("Приложение FastAPI успешно запущено и готово к работе!")