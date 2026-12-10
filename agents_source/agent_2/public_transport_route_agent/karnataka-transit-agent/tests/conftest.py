import pytest
from app.storage.transit_db import transit_db
from app.storage.task_store import task_store


@pytest.fixture(autouse=True)
def reset_state():
    transit_db.reset()
    task_store.clear()
    yield
    transit_db.reset()
    task_store.clear()
