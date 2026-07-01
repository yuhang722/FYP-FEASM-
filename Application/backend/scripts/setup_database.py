"""
Create and upgrade the local application database.

This keeps the FYP demo database easy to set up while avoiding the common
SQLite issue where SQLAlchemy create_all creates new tables but does not add
new columns to existing tables.
"""

from pathlib import Path
import sqlite3
import sys


BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.database import Base, DB_PATH, engine  # noqa: E402
from app.models import content, logs, stress, user  # noqa: F401, E402


STRESS_RESULT_COLUMNS = {
    "confidence": "FLOAT",
    "low_probability": "FLOAT",
    "medium_probability": "FLOAT",
    "high_probability": "FLOAT",
    "valid_frame_count": "INTEGER",
    "total_frame_count": "INTEGER",
    "feature_count": "INTEGER",
    "model_name": "VARCHAR",
    "model_version": "VARCHAR",
}


def table_columns(connection: sqlite3.Connection, table_name: str) -> set:
    rows = connection.execute(f"PRAGMA table_info({table_name})").fetchall()
    return {row[1] for row in rows}


def add_missing_columns(connection: sqlite3.Connection, table_name: str, columns: dict) -> None:
    existing_columns = table_columns(connection, table_name)
    for column_name, column_type in columns.items():
        if column_name in existing_columns:
            continue
        connection.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_type}")
        print(f"Added column {table_name}.{column_name}")


def setup_database() -> None:
    Base.metadata.create_all(bind=engine)

    if not str(engine.url).startswith("sqlite"):
        print("Non-SQLite database detected. Tables were created through SQLAlchemy metadata.")
        return

    with sqlite3.connect(DB_PATH) as connection:
        add_missing_columns(connection, "stress_results", STRESS_RESULT_COLUMNS)
        connection.commit()

    print(f"Database setup complete: {DB_PATH}")


if __name__ == "__main__":
    setup_database()
