from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import event, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app.core.config import get_settings


@lru_cache
def get_engine():
    settings = get_settings()
    url = settings.database_url
    kwargs: dict = {}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
        if url in {"sqlite://", "sqlite:///:memory:"}:
            kwargs["poolclass"] = StaticPool
    engine = create_engine(url, **kwargs)
    if url.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


def init_db() -> None:
    # Import models so SQLModel registers every table before create_all.
    import app.models  # noqa: F401

    if get_settings().database_url.startswith("sqlite"):
        SQLModel.metadata.create_all(get_engine())
        _ensure_sqlite_columns()


def _ensure_sqlite_columns() -> None:
    statements = (
        "ALTER TABLE companies ADD COLUMN plan_started_on DATE",
        "ALTER TABLE companies ADD COLUMN plan_duration_days INTEGER",
        "ALTER TABLE companies ADD COLUMN revision_count INTEGER NOT NULL DEFAULT 2",
        "ALTER TABLE roadmap_items ADD COLUMN checkpoints_done INTEGER NOT NULL DEFAULT 0",
    )
    engine = get_engine()
    with engine.connect() as connection:
        for statement in statements:
            try:
                connection.execute(text(statement))
                connection.commit()
            except OperationalError:
                connection.rollback()


def get_session() -> Iterator[Session]:
    with Session(get_engine()) as session:
        yield session
