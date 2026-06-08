from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4

from sqlalchemy import Column, JSON
from sqlmodel import Field, SQLModel


def new_id() -> str:
    return uuid4().hex


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class NodeType(str, Enum):
    project = "project"
    task = "task"
    note = "note"
    thread = "thread"
    module = "module"


class NodeStatus(str, Enum):
    backlog = "backlog"
    active = "active"
    blocked = "blocked"
    done = "done"
    archived = "archived"


class EdgeType(str, Enum):
    depends_on = "depends_on"
    references = "references"
    continues = "continues"


class Workspace(SQLModel, table=True):
    id: str = Field(default_factory=new_id, primary_key=True)
    name: str = Field(index=True)
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)


class Node(SQLModel, table=True):
    __tablename__ = "nodes"

    id: str = Field(default_factory=new_id, primary_key=True)
    workspace_id: str = Field(foreign_key="workspace.id", index=True)
    type: NodeType = Field(default=NodeType.task)
    title: str = Field(index=True)
    body: str = ""
    status: NodeStatus = Field(default=NodeStatus.backlog, index=True)
    tags: list[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    x: float = 0
    y: float = 0
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)


class Edge(SQLModel, table=True):
    __tablename__ = "edges"

    id: str = Field(default_factory=new_id, primary_key=True)
    workspace_id: str = Field(foreign_key="workspace.id", index=True)
    source_id: str = Field(foreign_key="nodes.id", index=True)
    target_id: str = Field(foreign_key="nodes.id", index=True)
    type: EdgeType = Field(default=EdgeType.depends_on, index=True)
    label: str = ""
    created_at: datetime = Field(default_factory=utcnow)


class ThreadEntry(SQLModel, table=True):
    __tablename__ = "thread_entries"

    id: str = Field(default_factory=new_id, primary_key=True)
    node_id: str = Field(foreign_key="nodes.id", index=True)
    body: str
    created_at: datetime = Field(default_factory=utcnow)
