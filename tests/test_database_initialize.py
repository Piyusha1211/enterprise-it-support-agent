import sqlite3
from contextlib import closing

import pytest

import database.initialize as initialize_module
from database.connection import transaction
from database.initialize import initialize_database


def test_initialize_new_database_and_preserve_existing_data(monkeypatch, tmp_path):
    database_path = tmp_path / "nested" / "support.db"
    monkeypatch.setenv("ENTERPRISE_IT_DB_PATH", str(database_path))

    assert initialize_database() == database_path.resolve()

    with transaction() as connection:
        table_names = {
            row["name"]
            for row in connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name NOT LIKE 'sqlite_%'
                """
            )
        }
        assert table_names == {
            "users",
            "assets",
            "categories",
            "incidents",
            "incident_history",
            "incident_sla",
        }
        assert connection.execute(
            "SELECT type FROM sqlite_master WHERE name = 'incident_sla_status'"
        ).fetchone()["type"] == "view"
        connection.execute("INSERT INTO categories(name) VALUES ('Hardware')")

    assert initialize_database() == database_path.resolve()

    with transaction() as connection:
        assert connection.execute(
            "SELECT name FROM categories WHERE name = 'Hardware'"
        ).fetchone()["name"] == "Hardware"


def test_refuse_preexisting_partial_database_without_modifying_it(
    monkeypatch, tmp_path
):
    database_path = tmp_path / "partial.db"
    monkeypatch.setenv("ENTERPRISE_IT_DB_PATH", str(database_path))

    with closing(sqlite3.connect(database_path)) as connection:
        connection.execute("CREATE TABLE users (user_id INTEGER PRIMARY KEY)")
        connection.execute("INSERT INTO users VALUES (1)")
        connection.commit()

    with pytest.raises(RuntimeError, match="Incompatible database"):
        initialize_database()

    with closing(sqlite3.connect(database_path)) as connection:
        assert connection.execute("SELECT user_id FROM users").fetchone() == (1,)
        assert connection.execute(
            "SELECT count(*) FROM sqlite_master "
            "WHERE type = 'table' AND name = 'incidents'"
        ).fetchone()[0] == 0


def test_refuse_preexisting_empty_database(monkeypatch, tmp_path):
    database_path = tmp_path / "empty.db"
    database_path.touch()
    monkeypatch.setenv("ENTERPRISE_IT_DB_PATH", str(database_path))

    with pytest.raises(RuntimeError, match="has no application schema"):
        initialize_database()


def test_failed_initialization_rolls_back_and_retries_cleanly(
    monkeypatch, tmp_path
):
    database_path = tmp_path / "failed-init.db"
    broken_schema_path = tmp_path / "broken-schema.sql"
    broken_schema_path.write_text(
        "CREATE TABLE incomplete_marker (id INTEGER PRIMARY KEY);\n"
        "THIS IS NOT SQL;\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("ENTERPRISE_IT_DB_PATH", str(database_path))
    original_schema_path = initialize_module.SCHEMA_PATH
    monkeypatch.setattr(initialize_module, "SCHEMA_PATH", broken_schema_path)

    with pytest.raises(sqlite3.OperationalError):
        initialize_database()

    with closing(sqlite3.connect(database_path)) as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 1
        assert connection.execute(
            "SELECT count(*) FROM sqlite_master "
            "WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        ).fetchone()[0] == 0

    monkeypatch.setattr(initialize_module, "SCHEMA_PATH", original_schema_path)
    assert initialize_database() == database_path.resolve()

    with transaction() as connection:
        table_names = {
            row["name"]
            for row in connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name NOT LIKE 'sqlite_%'
                """
            )
        }
        assert table_names == {
            "users",
            "assets",
            "categories",
            "incidents",
            "incident_history",
            "incident_sla",
        }
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 1


def test_reject_incompatible_schema_version_without_changing_data(
    monkeypatch, tmp_path
):
    database_path = tmp_path / "wrong-version.db"
    monkeypatch.setenv("ENTERPRISE_IT_DB_PATH", str(database_path))
    initialize_database()

    with transaction() as connection:
        connection.execute("INSERT INTO categories(name) VALUES ('Hardware')")
        connection.execute("PRAGMA user_version = 2")

    with pytest.raises(RuntimeError, match="Incompatible database schema version"):
        initialize_database()

    with transaction() as connection:
        assert connection.execute(
            "SELECT name FROM categories WHERE name = 'Hardware'"
        ).fetchone()["name"] == "Hardware"
