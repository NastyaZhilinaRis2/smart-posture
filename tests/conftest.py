import os
import pytest

os.environ["DATABASE_URL"] = "sqlite:///./test.db"

from app.database import Base, engine
from app import models  # noqa: F401


@pytest.fixture(autouse=True)
def clean_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)
