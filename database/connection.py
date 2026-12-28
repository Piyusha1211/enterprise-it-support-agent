import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

DATABASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = DATABASE_DIR / "enterprise_it_support.db"


def get_database_path() -> Path:
    """Return the configured database path."""
    configured_path = os.getenv("ENTERPRISE_IT_DB_PATH")

    if configured_path:
        return Path(configured_path).expanduser().resolve()

    return DEFAULT_DB_PATH


def get_connection() -> sqlite3.Connection:
    """Create and configure a SQLite database connection."""
    db_path = get_database_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(
        str(db_path),
        timeout=10,
        isolation_level=None,
    )

    try:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 10000")
        return connection
    except Exception:
        connection.close()
        raise


@contextmanager
def transaction(immediate: bool = True) -> Iterator[sqlite3.Connection]:
    """Manage a transaction with automatic commit or rollback."""
    connection = get_connection()

    try:
        if immediate:
            connection.execute("BEGIN IMMEDIATE")
        else:
            connection.execute("BEGIN")

        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
