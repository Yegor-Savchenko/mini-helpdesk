from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


def test_t01_minimal_issue(client):
    response = client.post("/issues", json={"title": "  Login problem  "})
    assert response.status_code == 201
    issue = response.json()
    assert issue["id"] > 0
    assert issue["title"] == "Login problem"
    assert issue["description"] == ""
    assert issue["status"] == "OPEN"
    assert issue["priority"] == "medium"
    assert issue["assignee_id"] is None
    assert datetime.fromisoformat(issue["created_at"]).utcoffset() == timedelta(0)


@pytest.mark.parametrize("length, expected", [(2, 422), (3, 201), (120, 201), (121, 422)])
def test_t02_title_boundaries(client, length, expected):
    response = client.post("/issues", json={"title": "  " + "x" * length + "  "})
    assert response.status_code == expected
    if expected == 201:
        assert response.json()["title"] == "x" * length
    else:
        assert client.get("/issues").json() == []


@pytest.mark.parametrize("body", [
    {}, {"title": 123}, {"title": None}, {"title": "   "},
    {"title": "Test", "description": None},
    {"title": "Test", "description": "x" * 2001},
    {"title": "Test", "priority": "HIGH"}, {"title": "Test", "priority": None},
    {"title": "Test", "status": "OPEN"}, {"title": "Test", "id": 10},
    {"title": "Test", "assignee_id": 1}, {"title": "Test", "created_at": "now"},
    {"title": "Test", "extra": True},
])
def test_create_rejects_invalid_input(client, body):
    response = client.post("/issues", json=body)
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)
    assert client.get("/issues").json() == []


def test_t03_list_and_detail(client):
    assert client.get("/issues").json() == []
    first = client.post("/issues", json={"title": "First", "priority": "low"}).json()
    second = client.post("/issues", json={
        "title": "Second", "description": "  " + "x" * 1998, "priority": "high",
    }).json()
    assert second["description"] == "  " + "x" * 1998
    assert client.get("/issues").json() == [first, second]
    response = client.get(f"/issues/{second['id']}")
    assert response.status_code == 200
    assert response.json() == second
    assert client.get("/issues/999").status_code == 404
    assert client.get("/issues/0").status_code == 422
    assert client.get("/issues/abc").status_code == 422


def test_t13_persistence(tmp_path):
    db_path = tmp_path / "persistent.db"
    with TestClient(create_app(db_path)) as client:
        issue = client.post("/issues", json={"title": "Persistent issue"}).json()
    with TestClient(create_app(db_path)) as client:
        assert client.get(f"/issues/{issue['id']}").json() == issue
        assert len(client.get("/users").json()) == 2
