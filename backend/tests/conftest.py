# Shared pytest fixtures. pytest loads this file automatically, so every test
# file can use these fixtures just by naming them as parameters.
import pytest
from fastapi.testclient import TestClient

import main
from fakes import FakeClaude


# A client wired to a fresh, empty database, created separately for every test.
# (This is the test HTTP client, not the Claude client in main.client.)
@pytest.fixture
def client(tmp_path, monkeypatch):
    # Point the app at a temporary database file instead of todos.db.
    # monkeypatch undoes this automatically when the test ends.
    monkeypatch.setattr(main, "DB_PATH", str(tmp_path / "test.db"))
    main.init_db()
    return TestClient(main.app)


# Returns a function that installs a fake Claude with the given script and
# returns it, so the test can inspect fake.calls afterwards.
@pytest.fixture
def fake_claude(monkeypatch):
    # Replace main.client with the fake (restored automatically after the test).
    def install(*script):
        fake = FakeClaude(*script)
        monkeypatch.setattr(main, "client", fake)
        return fake

    return install
