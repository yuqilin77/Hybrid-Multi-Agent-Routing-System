import pytest

from app import app as flask_app
from tools import calendar_store, location


@pytest.fixture(autouse=True)
def isolate(tmp_path, monkeypatch):
    # keep tests away from the real calendar.db and from the IP lookup service
    monkeypatch.setattr(calendar_store, "DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setattr(location, "_city", "Testville")


@pytest.fixture
def client():
    return flask_app.test_client()
