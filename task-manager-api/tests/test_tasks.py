from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.database import Base, get_db
from app.main import app


@pytest.fixture()
def client(tmp_path: Path) -> Generator[TestClient, None, None]:
    """Provide a TestClient backed by an isolated temporary SQLite database."""
    db_file = tmp_path / "test_tasks.db"
    engine = create_engine(
        f"sqlite:///{db_file}", connect_args={"check_same_thread": False}
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    engine.dispose()


def test_create_task_defaults_and_custom_fields(client: TestClient) -> None:
    res = client.post("/tasks", json={"title": "  Write API docs  "})
    assert res.status_code == 201
    data = res.json()
    assert data["id"] == 1
    assert data["title"] == "Write API docs"
    assert data["description"] is None
    assert data["status"] == "pending"
    assert data["priority"] == "medium"
    assert data["due_date"] is None
    assert data["created_at"]
    assert data["updated_at"]

    res2 = client.post(
        "/tasks",
        json={
            "title": "Deploy service",
            "description": "Push container image",
            "priority": "high",
            "due_date": "2026-12-31",
        },
    )
    assert res2.status_code == 201
    data2 = res2.json()
    assert data2["priority"] == "high"
    assert data2["due_date"] == "2026-12-31"
    assert data2["status"] == "pending"


def test_create_task_validation_errors(client: TestClient) -> None:
    assert client.post("/tasks", json={"title": "   "}).status_code == 422
    assert client.post("/tasks", json={"title": ""}).status_code == 422
    assert (
        client.post("/tasks", json={"title": "Valid", "priority": "urgent"}).status_code
        == 422
    )


def test_get_task_and_404(client: TestClient) -> None:
    created = client.post("/tasks", json={"title": "Read logs"}).json()
    res = client.get(f"/tasks/{created['id']}")
    assert res.status_code == 200
    assert res.json()["title"] == "Read logs"

    missing = client.get("/tasks/999")
    assert missing.status_code == 404


def test_list_tasks_filtering_and_sorting(client: TestClient) -> None:
    t1 = client.post(
        "/tasks",
        json={"title": "No due date", "priority": "low"},
    ).json()
    t2 = client.post(
        "/tasks",
        json={"title": "Later task", "priority": "high", "due_date": "2026-12-20"},
    ).json()
    t3 = client.post(
        "/tasks",
        json={"title": "Earlier task", "priority": "medium", "due_date": "2026-12-10"},
    ).json()

    # Move t2 to in_progress
    client.put(f"/tasks/{t2['id']}", json={"status": "in_progress"})

    # Filter by status
    pending = client.get("/tasks", params={"status": "pending"}).json()
    assert [t["id"] for t in pending] == [t1["id"], t3["id"]]

    in_progress = client.get("/tasks", params={"status": "in_progress"}).json()
    assert [t["id"] for t in in_progress] == [t2["id"]]

    # Filter by priority
    high = client.get("/tasks", params={"priority": "high"}).json()
    assert [t["id"] for t in high] == [t2["id"]]

    # Sort by due_date (nulls last)
    by_due_asc = client.get("/tasks", params={"sort": "due_date"}).json()
    assert [t["id"] for t in by_due_asc] == [t3["id"], t2["id"], t1["id"]]

    by_due_desc = client.get("/tasks", params={"sort": "-due_date"}).json()
    assert [t["id"] for t in by_due_desc] == [t2["id"], t3["id"], t1["id"]]

    # Sort by priority (low -> medium -> high and reverse)
    by_prio_asc = client.get("/tasks", params={"sort": "priority"}).json()
    assert [t["id"] for t in by_prio_asc] == [t1["id"], t3["id"], t2["id"]]

    by_prio_desc = client.get("/tasks", params={"sort": "-priority"}).json()
    assert [t["id"] for t in by_prio_desc] == [t2["id"], t3["id"], t1["id"]]

    # Sort by created_at descending
    by_created_desc = client.get("/tasks", params={"sort": "-created_at"}).json()
    assert len(by_created_desc) == 3

    # Invalid sort option
    assert client.get("/tasks", params={"sort": "unknown"}).status_code == 422


def test_update_task_partial_and_validation(client: TestClient) -> None:
    created = client.post(
        "/tasks", json={"title": "Initial", "description": "Old", "priority": "low"}
    ).json()
    task_id = created["id"]

    updated = client.put(
        f"/tasks/{task_id}",
        json={"title": "Updated", "priority": "high"},
    )
    assert updated.status_code == 200
    body = updated.json()
    assert body["title"] == "Updated"
    assert body["description"] == "Old"
    assert body["priority"] == "high"
    assert body["status"] == "pending"

    assert client.put(f"/tasks/{task_id}", json={"title": None}).status_code == 422
    assert client.put(f"/tasks/{task_id}", json={"status": None}).status_code == 422
    assert client.put("/tasks/999", json={"title": "Missing"}).status_code == 404


def test_status_workflow_enforcement(client: TestClient) -> None:
    task_id = client.post("/tasks", json={"title": "Workflow task"}).json()["id"]

    # Invalid jump: pending -> done
    bad_jump = client.put(f"/tasks/{task_id}", json={"status": "done"})
    assert bad_jump.status_code == 400
    assert "Invalid status transition" in bad_jump.json()["detail"]

    # Idempotent same-status: pending -> pending
    assert (
        client.put(f"/tasks/{task_id}", json={"status": "pending"}).status_code == 200
    )

    # Valid transition: pending -> in_progress
    step1 = client.put(f"/tasks/{task_id}", json={"status": "in_progress"})
    assert step1.status_code == 200
    assert step1.json()["status"] == "in_progress"

    # Invalid backward transition: in_progress -> pending
    assert (
        client.put(f"/tasks/{task_id}", json={"status": "pending"}).status_code == 400
    )

    # Valid transition: in_progress -> done
    step2 = client.put(f"/tasks/{task_id}", json={"status": "done"})
    assert step2.status_code == 200
    assert step2.json()["status"] == "done"

    # Invalid backward transitions from done
    assert (
        client.put(f"/tasks/{task_id}", json={"status": "in_progress"}).status_code
        == 400
    )
    assert (
        client.put(f"/tasks/{task_id}", json={"status": "pending"}).status_code == 400
    )

    # Idempotent done -> done
    assert client.put(f"/tasks/{task_id}", json={"status": "done"}).status_code == 200


def test_delete_task(client: TestClient) -> None:
    task_id = client.post("/tasks", json={"title": "Temp task"}).json()["id"]

    res = client.delete(f"/tasks/{task_id}")
    assert res.status_code == 204
    assert client.get(f"/tasks/{task_id}").status_code == 404
    assert client.delete(f"/tasks/{task_id}").status_code == 404


def test_openapi_docs_available(client: TestClient) -> None:
    assert client.get("/docs").status_code == 200
    assert client.get("/openapi.json").status_code == 200
