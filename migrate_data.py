"""Copy the old SQLite data (database.db) into PostgreSQL. Run once, on an empty database."""
import os
import sqlite3

from psycopg import sql

from app import init_db  # importing app also creates the tables
from db import get_db

SQLITE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "database.db")
# Parent tables first, because of foreign keys
TABLES = ["accounts", "vehicles", "drivers", "warehouses",
          "delivery_requests", "password_resets"]


def migrate():
    if not os.path.exists(SQLITE_FILE):
        print("database.db not found, nothing to copy.")
        return
    old = sqlite3.connect(SQLITE_FILE)
    try:
        with get_db() as db:  # one transaction: all rows are copied, or none
            for table in TABLES:
                if db.execute(sql.SQL("SELECT 1 FROM {} LIMIT 1").format(
                        sql.Identifier(table))).fetchone():
                    raise SystemExit(f"'{table}' already has data. Nothing was copied.")
                result = old.execute(f'SELECT * FROM "{table}"')
                columns = [column[0] for column in result.description]
                rows = result.fetchall()
                if rows:
                    query = sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(
                        sql.Identifier(table),
                        sql.SQL(", ").join(map(sql.Identifier, columns)),
                        sql.SQL(", ").join(sql.Placeholder() * len(columns)),
                    )
                    with db.cursor() as cursor:
                        cursor.executemany(query, rows)
                    # Continue ids after the highest copied one
                    db.execute(sql.SQL(
                        "SELECT setval(pg_get_serial_sequence(%s, 'id'), MAX(id)) FROM {}"
                    ).format(sql.Identifier(table)), (table,))
                print(f"{table}: {len(rows)} rows")
        print("Data copied successfully.")
    finally:
        old.close()


if __name__ == "__main__":
    migrate()
