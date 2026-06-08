from __future__ import annotations

import os
from pathlib import Path
from typing import Generator

from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel, create_engine

from .models import Workspace

_engine: Engine | None = None


def _default_database_url() -> str:
    backend_dir = Path(__file__).resolve().parents[1]
    return f"sqlite:///{backend_dir / 'notebook.db'}"


def make_engine(database_url: str | None = None) -> Engine:
    url = database_url or os.environ.get("NOTEBOOK_DATABASE_URL") or _default_database_url()
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    return create_engine(url, connect_args=connect_args)


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        _engine = make_engine()
    return _engine


def set_engine(engine: Engine | None) -> None:
    global _engine
    _engine = engine


def init_db(engine: Engine | None = None) -> None:
    db_engine = engine or get_engine()
    SQLModel.metadata.create_all(db_engine)
    with Session(db_engine) as session:
        existing = session.get(Workspace, "default")
        if existing is None:
            session.add(Workspace(id="default", name="Default"))
            session.commit()


def get_session() -> Generator[Session, None, None]:
    with Session(get_engine()) as session:
        yield session
