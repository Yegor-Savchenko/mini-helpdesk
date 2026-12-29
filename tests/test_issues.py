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


def _new_issue(client):
    response = client.post("/issues", json={"title": "Original", "description": "Keep me"})
    assert response.status_code == 201
    return response.json()


def test_t07_partial_patch(client):
    original = _new_issue(client)
    url = f"/issues/{original['id']}"
    response = client.patch(url, json={"title": "  Renamed  ", "priority": "high"})
    assert response.status_code == 200
    assert response.json() == {**original, "title": "Renamed", "priority": "high"}
    response = client.patch(url, json={"description": ""})
    assert response.status_code == 200
    assert response.json() == {**original, "title": "Renamed", "priority": "high", "description": ""}


@pytest.mark.parametrize("body", [
    {"title": None}, {"priority": None}, {"description": None},
    {"title": "ab"}, {"title": "x" * 121}, {"description": "x" * 2001},
    {"title": "Valid change", "priority": "urgent"},
    {"title": "Valid change", "assignee_id": 3},
])
def test_t07_invalid_patch_is_atomic(client, body):
    original = _new_issue(client)
    url = f"/issues/{original['id']}"
    response = client.patch(url, json=body)
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)
    assert client.get(url).json() == original


def test_t08_assignment(client):
    original = _new_issue(client)
    url = f"/issues/{original['id']}"
    for value in (1, 2, None):
        response = client.patch(url, json={"assignee_id": value})
        assert response.status_code == 200
        assert response.json() == {**original, "assignee_id": value}
    for invalid in (3, 0, -1, "1", True, 1.0):
        assert client.patch(url, json={"assignee_id": invalid}).status_code == 422
        assert client.get(url).json() == original


@pytest.mark.parametrize("initial,target,expected", [
    ("OPEN", "OPEN", 200), ("OPEN", "IN_PROGRESS", 200), ("OPEN", "CLOSED", 200),
    ("IN_PROGRESS", "OPEN", 409), ("IN_PROGRESS", "IN_PROGRESS", 200),
    ("IN_PROGRESS", "CLOSED", 200), ("CLOSED", "OPEN", 409),
    ("CLOSED", "IN_PROGRESS", 409), ("CLOSED", "CLOSED", 200),
])
def test_t09_t10_transition_matrix(client, initial, target, expected):
    original = _new_issue(client)
    url = f"/issues/{original['id']}"
    if initial != "OPEN":
        assert client.patch(url + "/status", json={"status": initial}).status_code == 200
    before = client.get(url).json()
    response = client.patch(url + "/status", json={"status": target})
    assert response.status_code == expected
    after = {**before, "status": target} if expected == 200 else before
    assert client.get(url).json() == after
    if expected == 200:
        assert response.json() == after


@pytest.mark.parametrize("body", [{"title": "New"}, {"description": ""},
                                  {"priority": "low"}, {"assignee_id": None}])
def test_closed_issue_cannot_be_edited(client, body):
    original = _new_issue(client)
    url = f"/issues/{original['id']}"
    assert client.patch(url + "/status", json={"status": "CLOSED"}).status_code == 200
    before = client.get(url).json()
    assert client.patch(url, json=body).status_code == 409
    assert client.get(url).json() == before


@pytest.mark.parametrize("body", [{}, {"extra": 1}, {"status": "OPEN"},
                                  {"id": 1}, {"created_at": "now"}])
def test_t14_invalid_patch_fields(client, body):
    original = _new_issue(client)
    url = f"/issues/{original['id']}"
    assert client.patch(url, json=body).status_code == 422
    assert client.get(url).json() == original


@pytest.mark.parametrize("body", [{}, {"status": None}, {"status": "open"},
                                  {"status": "OPEN", "extra": 1}])
def test_invalid_status_input(client, body):
    original = _new_issue(client)
    url = f"/issues/{original['id']}"
    assert client.patch(url + "/status", json=body).status_code == 422
    assert client.get(url).json() == original


def test_patch_missing_and_validation_order(client):
    assert client.patch("/issues/999", json={"title": "Valid"}).status_code == 404
    assert client.patch("/issues/999/status", json={"status": "CLOSED"}).status_code == 404
    assert client.patch("/issues/999", json={"assignee_id": 3}).status_code == 422
    assert client.patch("/issues/0", json={"title": "Valid"}).status_code == 422
    assert client.patch(f"/issues/{2**63}", json={"title": "Valid"}).status_code == 404
    original = _new_issue(client)
    url = f"/issues/{original['id']}"
    assert client.patch(url, content=b"").status_code == 422
    assert client.patch(url + "/status", json={"status": "CLOSED"}).status_code == 200
    assert client.patch(url, json={"title": None}).status_code == 422
    assert client.get(url).json() == {**original, "status": "CLOSED"}


def test_invalid_patch_atomic_after_restart(tmp_path):
    db_path = tmp_path / "patch.db"
    with TestClient(create_app(db_path)) as client:
        original = _new_issue(client)
        url = f"/issues/{original['id']}"
        assert client.patch(url, json={"title": "Modified", "assignee_id": 3}).status_code == 422
    with TestClient(create_app(db_path)) as client:
        assert client.get(url).json() == original
