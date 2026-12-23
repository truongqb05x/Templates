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
    """Create all database tables and apply lightweight column migrations."""
    from sqlalchemy import text
    from src.db import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    with engine.begin() as conn:
        cols = [row[1] for row in conn.execute(text("PRAGMA table_info(users)")).fetchall()]
        if "balance" not in cols:
            conn.execute(text("ALTER TABLE users ADD COLUMN balance INTEGER NOT NULL DEFAULT 0"))
            conn.execute(text("UPDATE users SET balance = 2500000 WHERE email = 'demo@codemarket.vn'"))
        rental_cols = [row[1] for row in conn.execute(text("PRAGMA table_info(rentals)")).fetchall()]
        if "auto_renew" not in rental_cols:
            conn.execute(text("ALTER TABLE rentals ADD COLUMN auto_renew BOOLEAN NOT NULL DEFAULT 1"))
