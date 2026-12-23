from contextlib import contextmanager
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from src.config import Config

Config.DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)

engine = create_engine(
    Config.DATABASE_URL,
    connect_args={"check_same_thread": False},
    echo=False,
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""


@contextmanager
def get_db():
    """Yield a database session and ensure it closes cleanly."""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def init_db() -> None:
    """Create all database tables and seed initial data if empty."""
    from src.db import models  # noqa: F401
    from src.db.seed import seed_initial_data

    Base.metadata.create_all(bind=engine)
    seed_initial_data()
