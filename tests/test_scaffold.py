from fastapi.testclient import TestClient

from app.database import connect
from app.main import create_app


def test_health_and_users(tmp_path):
    db_path = tmp_path / "test.db"
    with TestClient(create_app(db_path)) as client:
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}
        response = client.get("/users")
        assert response.status_code == 200
        assert response.json() == [
            {"id": 1, "name": "Agent A"},
            {"id": 2, "name": "Agent B"},
        ]
    assert db_path.is_file()


def test_initialization_preserves_data(tmp_path):
    db_path = tmp_path / "test.db"
    with TestClient(create_app(db_path)):
        with connect(db_path) as connection:
            connection.execute(
                "INSERT INTO issues (title, created_at) VALUES (?, ?)",
                ("Test issue", "2026-12-29T12:00:00Z"),
            )
    with TestClient(create_app(db_path)) as client:
        assert len(client.get("/users").json()) == 2
        with connect(db_path) as connection:
            assert connection.execute("SELECT title FROM issues").fetchone()[0] == "Test issue"
            assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
