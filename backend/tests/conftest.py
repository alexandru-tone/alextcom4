import pytest
from fastapi.testclient import TestClient

import main


# A client wired to a fresh, empty database, created separately for every test.
@pytest.fixture
def client(tmp_path, monkeypatch):
    # Point the app at a temporary database file instead of todos.db.
    # monkeypatch undoes this automatically when the test ends.
    monkeypatch.setattr(main, "DB_PATH", str(tmp_path / "test.db"))
    main.init_db()
    return TestClient(main.app)
