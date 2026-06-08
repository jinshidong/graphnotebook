from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from .models import EdgeType, NodeStatus, NodeType


class WorkspaceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class WorkspaceRead(BaseModel):
    id: str
    name: str
    created_at: datetime
    updated_at: datetime


class NodeCreate(BaseModel):
    type: NodeType = NodeType.task
    title: str = Field(min_length=1, max_length=200)
    body: str = ""
    status: NodeStatus = NodeStatus.backlog
    tags: list[str] = Field(default_factory=list)
    x: float = 0
    y: float = 0


class NodePatch(BaseModel):
    type: NodeType | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    body: str | None = None
    status: NodeStatus | None = None
    tags: list[str] | None = None
    x: float | None = None
    y: float | None = None


class NodeRead(BaseModel):
    id: str
    workspace_id: str
    type: NodeType
    title: str
    body: str
    status: NodeStatus
    tags: list[str]
    x: float
    y: float
    created_at: datetime
    updated_at: datetime


class EdgeCreate(BaseModel):
    source_id: str
    target_id: str
    type: EdgeType = EdgeType.depends_on
    label: str = ""


class EdgePatch(BaseModel):
    type: EdgeType | None = None
    label: str | None = None


class EdgeRead(BaseModel):
    id: str
    workspace_id: str
    source_id: str
    target_id: str
    type: EdgeType
    label: str
    created_at: datetime


class GraphRead(BaseModel):
    workspace: WorkspaceRead
    nodes: list[NodeRead]
    edges: list[EdgeRead]


class ThreadEntryCreate(BaseModel):
    body: str = Field(min_length=1)


class ThreadEntryRead(BaseModel):
    id: str
    node_id: str
    body: str
    created_at: datetime
