import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from fastapi import Request
from sqlalchemy import URL, Engine, create_engine, event
from sqlalchemy.orm import Session

from app.models import Base
from app.migrations import upgrade_database


DEFAULT_DATABASE_PATH = Path(__file__).resolve().parents[1] / "data" / "local" / "resolveai.sqlite3"


def make_engine(path: Path | None = None) -> Engine:
    if path is None:
        path = Path(os.getenv("RESOLVEAI_DB_PATH") or DEFAULT_DATABASE_PATH)
    path = path.resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(
        URL.create("sqlite+pysqlite", database=str(path)),
        connect_args={"check_same_thread": False, "timeout": 5, "isolation_level": None},
        hide_parameters=True,
    )

    @event.listens_for(engine, "connect")
    def configure_sqlite(dbapi_connection, _connection_record):
        dbapi_connection.execute("PRAGMA foreign_keys = ON").close()

    @event.listens_for(engine, "begin")
    def start_sqlite_transaction(connection):
        # Begin writes before reading mutable state so writers cannot validate stale status.
        connection.exec_driver_sql(
            "BEGIN IMMEDIATE" if connection.get_execution_options().get("sqlite_write") else "BEGIN"
        )

    return engine


def initialize_database(engine: Engine) -> None:
    with engine.connect().execution_options(sqlite_write=True) as connection, connection.begin():
        upgrade_database(connection)
        Base.metadata.create_all(connection)


def get_session(request: Request) -> Iterator[Session]:
    with Session(request.app.state.engine, expire_on_commit=False) as session:
        yield session


@contextmanager
def write_transaction(session: Session) -> Iterator[None]:
    with session.begin():
        session.connection(execution_options={"sqlite_write": True})
        yield
