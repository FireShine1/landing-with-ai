import logging

from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError, ProgrammingError
from sqlalchemy.orm import declarative_base, sessionmaker

from app.config import settings

logger = logging.getLogger(__name__)

connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}

engine = create_engine(settings.database_url, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()


def init_db() -> None:
    """Create tables if missing.

    Multiple worker processes (--workers N) run this at startup independently, so on
    a fresh database they can race to CREATE TABLE at the same time. The loser gets
    an "already exists" error even though the desired end state — table present — is
    reached either way, so it's safe to log and ignore rather than crash the worker.
    """
    try:
        Base.metadata.create_all(bind=engine)
    except (OperationalError, ProgrammingError) as exc:
        logger.warning("Table creation raced with another worker process, ignoring: %s", exc)
