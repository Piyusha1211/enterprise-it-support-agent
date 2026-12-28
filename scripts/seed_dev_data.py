"""Seed synthetic master data into an empty development database."""

import os
import sys
from pathlib import Path

repository_root = str(Path(__file__).resolve().parents[1])
if repository_root not in sys.path:
    sys.path.insert(0, repository_root)

from database.connection import get_database_path, transaction
from database.initialize import initialize_database

USERS = [
    ("EMP-DEV-001", "Alex Morgan (Synthetic)", "alex.employee@example.invalid", "employee"),
    ("ANA-DEV-001", "Jordan Lee (Synthetic)", "jordan.analyst@example.invalid", "support_analyst"),
    ("ANA-DEV-002", "Taylor Smith (Synthetic)", "taylor.analyst@example.invalid", "support_analyst"),
    ("ADM-DEV-001", "Casey Brown (Synthetic)", "casey.admin@example.invalid", "admin"),
]

CATEGORIES = [
    ("Hardware", "Synthetic development category."),
    ("Software", "Synthetic development category."),
    ("Network", "Synthetic development category."),
    ("Access & Security", "Synthetic development category."),
]


def main():
    if os.environ.get("ALLOW_SYNTHETIC_DEV_SEED") != "YES":
        raise SystemExit("Blocked: explicit seed permission is required.")

    database_path = get_database_path()
    if "enterprise_it_support_dev.db" not in str(database_path).lower():
        raise SystemExit(f"Blocked: unexpected database path: {database_path}")

    initialize_database()

    with transaction() as connection:
        counts = {
            table: connection.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]
            for table in ("users", "categories", "incidents")
        }

        if any(counts.values()):
            raise SystemExit(
                f"Blocked: database is not empty: {counts}"
            )

        connection.executemany(
            """
            INSERT INTO users (employee_id, full_name, email, role)
            VALUES (?, ?, ?, ?)
            """,
            USERS,
        )

        connection.executemany(
            """
            INSERT INTO categories (name, description)
            VALUES (?, ?)
            """,
            CATEGORIES,
        )

    print("Inserted 4 synthetic users and 4 categories.")
    print("No incidents created.")
    print(f"Database: {database_path}")


if __name__ == "__main__":
    main()