from __future__ import annotations

import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv

load_dotenv()


def main() -> None:
    database_url = os.environ["DATABASE_URL"]
    schema = Path(__file__).resolve().parents[1] / "schema.sql"
    with psycopg.connect(database_url) as conn:
        conn.execute(schema.read_text(encoding="utf-8"))
    print("Application schema initialized.")


if __name__ == "__main__":
    main()
