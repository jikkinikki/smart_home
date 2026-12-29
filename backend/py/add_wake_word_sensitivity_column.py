"""Add the "wake_word_sensitivity" column to an existing assistantsettings table.

create_tables.py only creates missing tables, it doesn't add new columns to existing
ones, so a database made before "wake_word_sensitivity" existed needs this once.

Run directly (from the project root):
    venv\\Scripts\\python backend/py/add_wake_word_sensitivity_column.py

Safe to run again: does nothing if the column is already there.
"""
from sqlalchemy import inspect, text

from db.database import engine


def main() -> None:
    columns = [column["name"] for column in inspect(engine).get_columns("assistantsettings")]

    if "wake_word_sensitivity" in columns:
        print("assistantsettings.wake_word_sensitivity already exists")
        return

    with engine.begin() as connection:
        connection.execute(text("ALTER TABLE assistantsettings ADD COLUMN wake_word_sensitivity INTEGER NOT NULL DEFAULT 10"))

    print("added assistantsettings.wake_word_sensitivity")


if __name__ == "__main__":
    main()
