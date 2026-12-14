from datetime import datetime, date, time
import logging

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Alert, Measurement
from app.schemas import Measure, Settings
from app.services import (
    get_state,
    update_state,
    get_setting,
    set_setting,
    check_posture,
    save_measurement,
    compute_posture_seconds,
)

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/")
def root():
    return {"message": "Posture server is running"}


@router.post("/measure")
def measure(data: Measure, db: Session = Depends(get_db)):
    logger.info(f"Получен новый замер: {data.distance} см")  # Лог запроса
    new_status = check_posture(db, data.distance)
    now = datetime.now()
    update_state(db, distance=data.distance, last_update=now)
    save_measurement(db, data.distance, new_status, now)
    return {"status": "ok", "current": new_status}


@router.get("/status")
def status(db: Session = Depends(get_db)):
    return get_state(db)


@router.get("/stats")
def stats(db: Session = Depends(get_db)):
    logger.info("Запрос статистики за сегодня")
    today = date.today()
    start = datetime.combine(today, time.min)
    end = datetime.combine(today, time.max)

    rows = (
        db.query(Measurement)
        .filter(Measurement.timestamp >= start, Measurement.timestamp <= end)
        .order_by(Measurement.timestamp)
        .all()
    )
    seconds = compute_posture_seconds(rows, min(datetime.now(), end))

    return {
        "date": today.isoformat(),
        "total_samples": len(rows),
        "good_seconds": round(seconds["good_seconds"]),
        "bad_seconds": round(seconds["bad_seconds"]),
        "good_minutes": round(seconds["good_seconds"] / 60, 1),
        "bad_minutes": round(seconds["bad_seconds"] / 60, 1),
    }


@router.get("/alerts")
def alerts(limit: int = Query(default=10, ge=1, le=100), db: Session = Depends(get_db)):
    """Журнал тревог: моменты, когда осанка стала плохой и было отправлено уведомление."""
    rows = db.query(Alert).order_by(Alert.id.desc()).limit(limit).all()

    return {
        "count": len(rows),
        "alerts": [
            {
                "id": r.id,
                "distance": r.distance,
                "bad_seconds": r.bad_seconds,
                "message": r.message,
                "timestamp": r.timestamp.isoformat(),
            }
            for r in rows
        ],
    }


@router.get("/settings")
def get_settings(db: Session = Depends(get_db)):
    return {
        "threshold": float(get_setting(db, "threshold", 10)),
        "duration": int(get_setting(db, "duration", 300)),
        "calibrated": float(get_setting(db, "calibrated", 40)),
    }


@router.post("/settings")
def update_settings(new: Settings, db: Session = Depends(get_db)):
    logger.info(f"Обновление настроек: {new.model_dump(exclude_unset=True)}")
    if new.threshold is not None:
        set_setting(db, "threshold", new.threshold)
    if new.duration is not None:
        set_setting(db, "duration", new.duration)
    return get_settings(db)


@router.post("/calibrate")
def calibrate(db: Session = Depends(get_db)):
    state = get_state(db)
    logger.info(f"Калибровка устройства. Текущая дистанция {state['distance']} сохранена как эталон.")
    set_setting(db, "calibrated", state["distance"])
    return {"status": "calibrated", "distance": state["distance"]}
