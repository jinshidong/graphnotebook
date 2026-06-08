from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlmodel import SQLModel

from app.database import make_engine, set_engine
from app.main import app


@pytest.fixture()
def client(tmp_path: Path) -> TestClient:
    engine = make_engine(f"sqlite:///{tmp_path / 'test.db'}")
    SQLModel.metadata.drop_all(engine)
    set_engine(engine)
    with TestClient(app) as test_client:
        yield test_client
    set_engine(None)


def test_default_workspace_exists(client: TestClient) -> None:
    response = client.get("/api/workspaces")
    assert response.status_code == 200
    workspaces = response.json()
    assert len(workspaces) == 1
    assert workspaces[0]["id"] == "default"
    assert workspaces[0]["name"] == "Default"


def test_create_workspace_and_graph(client: TestClient) -> None:
    response = client.post("/api/workspaces", json={"name": "Paper projects"})
    assert response.status_code == 201
    workspace = response.json()
    assert workspace["name"] == "Paper projects"

    graph = client.get(f"/api/workspaces/{workspace['id']}/graph")
    assert graph.status_code == 200
    assert graph.json()["workspace"]["id"] == workspace["id"]
    assert graph.json()["nodes"] == []
    assert graph.json()["edges"] == []


def test_node_crud_and_position_save(client: TestClient) -> None:
    node = client.post(
        "/api/workspaces/default/nodes",
        json={
            "type": "task",
            "title": "Run experiment",
            "status": "active",
            "tags": ["paper", "reusable"],
            "x": 120,
            "y": 240,
        },
    )
    assert node.status_code == 201
    node_id = node.json()["id"]

    patched = client.patch(
        f"/api/nodes/{node_id}",
        json={"x": 320, "y": 400, "status": "blocked"},
    )
    assert patched.status_code == 200
    assert patched.json()["x"] == 320
    assert patched.json()["y"] == 400
    assert patched.json()["status"] == "blocked"

    deleted = client.delete(f"/api/nodes/{node_id}")
    assert deleted.status_code == 204
    assert client.patch(f"/api/nodes/{node_id}", json={"title": "gone"}).status_code == 404


def test_invalid_node_enum_is_rejected(client: TestClient) -> None:
    response = client.post(
        "/api/workspaces/default/nodes",
        json={"type": "idea", "title": "Bad enum"},
    )
    assert response.status_code == 422


def test_edge_crud_and_cross_workspace_rejection(client: TestClient) -> None:
    workspace = client.post("/api/workspaces", json={"name": "Other"}).json()
    source = client.post(
        "/api/workspaces/default/nodes",
        json={"type": "module", "title": "Reusable middle"},
    ).json()
    target = client.post(
        "/api/workspaces/default/nodes",
        json={"type": "project", "title": "Project A"},
    ).json()
    foreign = client.post(
        f"/api/workspaces/{workspace['id']}/nodes",
        json={"type": "task", "title": "Foreign task"},
    ).json()

    edge = client.post(
        "/api/workspaces/default/edges",
        json={
            "source_id": source["id"],
            "target_id": target["id"],
            "type": "depends_on",
        },
    )
    assert edge.status_code == 201
    edge_id = edge.json()["id"]

    patched = client.patch(f"/api/edges/{edge_id}", json={"type": "references", "label": "reuse"})
    assert patched.status_code == 200
    assert patched.json()["type"] == "references"
    assert patched.json()["label"] == "reuse"

    rejected = client.post(
        "/api/workspaces/default/edges",
        json={
            "source_id": source["id"],
            "target_id": foreign["id"],
            "type": "continues",
        },
    )
    assert rejected.status_code == 400

    deleted = client.delete(f"/api/edges/{edge_id}")
    assert deleted.status_code == 204


def test_thread_entries_only_attach_to_thread_nodes(client: TestClient) -> None:
    thread = client.post(
        "/api/workspaces/default/nodes",
        json={"type": "thread", "title": "Daily research log"},
    ).json()
    task = client.post(
        "/api/workspaces/default/nodes",
        json={"type": "task", "title": "Not a thread"},
    ).json()

    entry = client.post(
        f"/api/nodes/{thread['id']}/thread-entries",
        json={"body": "First checkpoint"},
    )
    assert entry.status_code == 201
    assert entry.json()["body"] == "First checkpoint"

    entries = client.get(f"/api/nodes/{thread['id']}/thread-entries")
    assert entries.status_code == 200
    assert len(entries.json()) == 1

    rejected = client.post(
        f"/api/nodes/{task['id']}/thread-entries",
        json={"body": "Should fail"},
    )
    assert rejected.status_code == 400
