from __future__ import annotations

from contextlib import asynccontextmanager
from collections.abc import Sequence
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, HTTPException, Response, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import delete, or_
from sqlmodel import Session, select

from .database import get_session, init_db
from .models import Edge, EdgeType, Node, NodeType, ThreadEntry, Workspace
from .schemas import (
    EdgeCreate,
    EdgePatch,
    EdgeRead,
    GraphRead,
    NodeCreate,
    NodePatch,
    NodeRead,
    ThreadEntryCreate,
    ThreadEntryRead,
    WorkspaceCreate,
    WorkspaceRead,
)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def create_app() -> FastAPI:
    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        init_db()
        yield

    app = FastAPI(title="Notebook Graph API", lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://127.0.0.1:5173",
            "http://localhost:5173",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/workspaces", response_model=list[WorkspaceRead])
    def list_workspaces(session: Session = Depends(get_session)) -> Sequence[Workspace]:
        return session.exec(select(Workspace).order_by(Workspace.created_at)).all()

    @app.post(
        "/api/workspaces",
        response_model=WorkspaceRead,
        status_code=status.HTTP_201_CREATED,
    )
    def create_workspace(payload: WorkspaceCreate, session: Session = Depends(get_session)) -> Workspace:
        workspace = Workspace(name=payload.name)
        session.add(workspace)
        session.commit()
        session.refresh(workspace)
        return workspace

    @app.get("/api/workspaces/{workspace_id}/graph", response_model=GraphRead)
    def get_graph(workspace_id: str, session: Session = Depends(get_session)) -> dict[str, object]:
        workspace = require_workspace(session, workspace_id)
        nodes = session.exec(
            select(Node).where(Node.workspace_id == workspace_id).order_by(Node.created_at)
        ).all()
        edges = session.exec(
            select(Edge).where(Edge.workspace_id == workspace_id).order_by(Edge.created_at)
        ).all()
        return {"workspace": workspace, "nodes": nodes, "edges": edges}

    @app.post(
        "/api/workspaces/{workspace_id}/nodes",
        response_model=NodeRead,
        status_code=status.HTTP_201_CREATED,
    )
    def create_node(
        workspace_id: str,
        payload: NodeCreate,
        session: Session = Depends(get_session),
    ) -> Node:
        require_workspace(session, workspace_id)
        node = Node(workspace_id=workspace_id, **payload.model_dump())
        session.add(node)
        session.commit()
        session.refresh(node)
        return node

    @app.patch("/api/nodes/{node_id}", response_model=NodeRead)
    def patch_node(
        node_id: str,
        payload: NodePatch,
        session: Session = Depends(get_session),
    ) -> Node:
        node = require_node(session, node_id)
        changes = payload.model_dump(exclude_unset=True)
        for key, value in changes.items():
            setattr(node, key, value)
        node.updated_at = utcnow()
        session.add(node)
        session.commit()
        session.refresh(node)
        return node

    @app.delete("/api/nodes/{node_id}", status_code=status.HTTP_204_NO_CONTENT)
    def delete_node(node_id: str, session: Session = Depends(get_session)) -> Response:
        node = require_node(session, node_id)
        session.exec(delete(ThreadEntry).where(ThreadEntry.node_id == node_id))
        session.exec(
            delete(Edge).where(or_(Edge.source_id == node_id, Edge.target_id == node_id))
        )
        session.delete(node)
        session.commit()
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @app.post(
        "/api/workspaces/{workspace_id}/edges",
        response_model=EdgeRead,
        status_code=status.HTTP_201_CREATED,
    )
    def create_edge(
        workspace_id: str,
        payload: EdgeCreate,
        session: Session = Depends(get_session),
    ) -> Edge:
        require_workspace(session, workspace_id)
        source = require_node(session, payload.source_id)
        target = require_node(session, payload.target_id)
        if source.workspace_id != workspace_id or target.workspace_id != workspace_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Edges must connect nodes in the same workspace.",
            )
        edge = Edge(workspace_id=workspace_id, **payload.model_dump())
        session.add(edge)
        session.commit()
        session.refresh(edge)
        return edge

    @app.patch("/api/edges/{edge_id}", response_model=EdgeRead)
    def patch_edge(
        edge_id: str,
        payload: EdgePatch,
        session: Session = Depends(get_session),
    ) -> Edge:
        edge = require_edge(session, edge_id)
        changes = payload.model_dump(exclude_unset=True)
        for key, value in changes.items():
            setattr(edge, key, value)
        session.add(edge)
        session.commit()
        session.refresh(edge)
        return edge

    @app.delete("/api/edges/{edge_id}", status_code=status.HTTP_204_NO_CONTENT)
    def delete_edge(edge_id: str, session: Session = Depends(get_session)) -> Response:
        edge = require_edge(session, edge_id)
        session.delete(edge)
        session.commit()
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @app.get("/api/nodes/{node_id}/thread-entries", response_model=list[ThreadEntryRead])
    def list_thread_entries(
        node_id: str,
        session: Session = Depends(get_session),
    ) -> Sequence[ThreadEntry]:
        node = require_thread_node(session, node_id)
        return session.exec(
            select(ThreadEntry)
            .where(ThreadEntry.node_id == node.id)
            .order_by(ThreadEntry.created_at)
        ).all()

    @app.post(
        "/api/nodes/{node_id}/thread-entries",
        response_model=ThreadEntryRead,
        status_code=status.HTTP_201_CREATED,
    )
    def create_thread_entry(
        node_id: str,
        payload: ThreadEntryCreate,
        session: Session = Depends(get_session),
    ) -> ThreadEntry:
        node = require_thread_node(session, node_id)
        entry = ThreadEntry(node_id=node.id, body=payload.body)
        session.add(entry)
        session.commit()
        session.refresh(entry)
        return entry

    return app


def require_workspace(session: Session, workspace_id: str) -> Workspace:
    workspace = session.get(Workspace, workspace_id)
    if workspace is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workspace not found.")
    return workspace


def require_node(session: Session, node_id: str) -> Node:
    node = session.get(Node, node_id)
    if node is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Node not found.")
    return node


def require_thread_node(session: Session, node_id: str) -> Node:
    node = require_node(session, node_id)
    if node.type != NodeType.thread:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Thread entries can only be attached to thread nodes.",
        )
    return node


def require_edge(session: Session, edge_id: str) -> Edge:
    edge = session.get(Edge, edge_id)
    if edge is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Edge not found.")
    return edge


app = create_app()
