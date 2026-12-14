from sqlalchemy import Column, Integer, Float, String, DateTime
from app.database import Base


class Measurement(Base):
    __tablename__ = "measurements"
    id = Column(Integer, primary_key=True, index=True)
    distance = Column(Float)
    status = Column(String)
    timestamp = Column(DateTime)


class Setting(Base):
    __tablename__ = "settings"
    key = Column(String, primary_key=True)
    value = Column(String)


class DeviceState(Base):
    __tablename__ = "device_state"
    id = Column(Integer, primary_key=True)
    distance = Column(Float, default=0)
    status = Column(String, default="ok")
    bad_since = Column(DateTime, nullable=True)
    last_update = Column(DateTime, nullable=True)


class Alert(Base):
    """Тревога: момент, когда осанка стала плохой и было отправлено уведомление."""

    __tablename__ = "alerts"
    id = Column(Integer, primary_key=True, index=True)
    distance = Column(Float)
    bad_seconds = Column(Integer)
    message = Column(String)
    timestamp = Column(DateTime)
