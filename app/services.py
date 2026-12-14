from datetime import datetime
import logging
from sqlalchemy.orm import Session

from app.models import Alert, Setting, Measurement, DeviceState

logger = logging.getLogger(__name__)

PUSH_MESSAGE = "Плохая осанка! Пора выпрямиться."

# Если между замерами прошло больше этого времени, считаем, что датчик был выключен,
# и засчитываем замеру не больше MAX_SAMPLE_GAP_SECONDS секунд.
MAX_SAMPLE_GAP_SECONDS = 10


def send_push_notification_stub(message: str) -> None:
    """
    Заглушка для отправки push-уведомлений.
    """
    logger.warning(f"🔔 [PUSH STUB] Отправка уведомления: {message}")


def save_alert(db: Session, distance: float, bad_seconds: float, message: str, timestamp: datetime) -> None:
    alert = Alert(distance=distance, bad_seconds=int(bad_seconds), message=message, timestamp=timestamp)
    db.add(alert)
    db.commit()


def get_setting(db: Session, key: str, default) -> str:
    row = db.query(Setting).filter(Setting.key == key).first()
    if row is None:
        set_setting(db, key, default)
        return str(default)
    return row.value


def set_setting(db: Session, key: str, value) -> None:
    row = db.query(Setting).filter(Setting.key == key).first()
    if row is None:
        row = Setting(key=key, value=str(value))
        db.add(row)
    else:
        row.value = str(value)
    db.commit()
    logger.info(f"Настройка обновлена: {key} = {value}")


def get_state(db: Session) -> dict:
    row = db.query(DeviceState).first()
    if row is None:
        row = DeviceState(distance=0, status="ok", bad_since=None, last_update=None)
        db.add(row)
        db.commit()
        db.refresh(row)
    return {
        "distance": row.distance,
        "status": row.status,
        "bad_since": row.bad_since.isoformat() if row.bad_since else None,
        "last_update": row.last_update.isoformat() if row.last_update else None,
    }


def update_state(
    db: Session, distance=None, status=None, bad_since=None, last_update=None, set_bad_since=False
) -> None:
    row = db.query(DeviceState).first()
    if row is None:
        row = DeviceState()
        db.add(row)

    if distance is not None:
        row.distance = distance
    if status is not None:
        row.status = status
    if last_update is not None:
        row.last_update = last_update
    if set_bad_since:
        row.bad_since = bad_since

    db.commit()


def check_posture(db: Session, distance: float) -> str:
    state = get_state(db)
    old_status = state["status"]

    threshold = float(get_setting(db, "threshold", 10))
    duration = int(get_setting(db, "duration", 300))
    calibrated = float(get_setting(db, "calibrated", 40))

    diff = abs(distance - calibrated)
    is_bad_now = diff > threshold
    now = datetime.now()

    bad_seconds = 0.0
    if is_bad_now:
        bad_since = state["bad_since"]
        if bad_since is None:
            bad_since_dt = now
        else:
            bad_since_dt = datetime.fromisoformat(bad_since)

        bad_seconds = (now - bad_since_dt).total_seconds()
        new_status = "bad" if bad_seconds >= duration else "warning"
        update_state(db, status=new_status, bad_since=bad_since_dt, set_bad_since=True)
    else:
        new_status = "ok"
        update_state(db, status="ok", bad_since=None, set_bad_since=True)

    if new_status == "bad" and old_status != "bad":
        send_push_notification_stub(PUSH_MESSAGE)
        save_alert(db, distance, bad_seconds, PUSH_MESSAGE, now)
        logger.warning(f"Осанка испорчена! Дистанция: {distance} см. Держится уже {int(bad_seconds)} сек.")
    elif new_status == "ok" and old_status != "ok":
        logger.info(f"Осанка восстановлена. Дистанция: {distance} см.")

    return new_status


def save_measurement(db: Session, distance: float, status: str, timestamp: datetime) -> None:
    m = Measurement(distance=distance, status=status, timestamp=timestamp)
    db.add(m)
    db.commit()
    logger.debug(f"Измерение сохранено: dist={distance}, status={status}")


def compute_posture_seconds(rows: list, now: datetime) -> dict:
    """
    Считает, сколько секунд осанка была хорошей и плохой.

    Каждому замеру засчитывается время до следующего замера (для последнего — до now),
    но не больше MAX_SAMPLE_GAP_SECONDS. Статусы "ok" и "warning" считаются хорошей осанкой.
    """
    rows = sorted(rows, key=lambda r: r.timestamp)
    good_seconds = 0.0
    bad_seconds = 0.0
    for i, row in enumerate(rows):
        next_ts = rows[i + 1].timestamp if i + 1 < len(rows) else now
        seconds = min(max((next_ts - row.timestamp).total_seconds(), 0), MAX_SAMPLE_GAP_SECONDS)
        if row.status == "bad":
            bad_seconds += seconds
        else:
            good_seconds += seconds
    return {"good_seconds": good_seconds, "bad_seconds": bad_seconds}
