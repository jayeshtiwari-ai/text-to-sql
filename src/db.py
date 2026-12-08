import sqlite3
import time
import pandas as pd
from src.config import DB_PATH, QUERY_TIMEOUT_SEC


# Open a read-only SQLite connection with a query timeout handler.
def get_connection():
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    start = time.time()
    conn.set_progress_handler(
        lambda: 1 if time.time() - start > QUERY_TIMEOUT_SEC else 0, 10000
    )
    return conn


# Return one formatted schema line per table in the database.
def get_schema_text():
    conn = get_connection()
    tables = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
    ).fetchall()
    lines = []
    for (table_name,) in tables:
        cols = conn.execute(f'PRAGMA table_info("{table_name}")').fetchall()
        col_defs = ", ".join(f"{col[1]} {col[2]}" for col in cols)
        lines.append(f"{table_name}({col_defs})")
    conn.close()
    return "\n".join(lines)


# Return a dict mapping lowercase table names to lowercase column lists.
def get_tables():
    conn = get_connection()
    tables = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
    ).fetchall()
    result = {}
    for (table_name,) in tables:
        cols = conn.execute(f'PRAGMA table_info("{table_name}")').fetchall()
        result[table_name.lower()] = [col[1].lower() for col in cols]
    conn.close()
    return result


# Execute a SQL query against the database and return a DataFrame.
def run_query(sql):
    conn = get_connection()
    df = pd.read_sql_query(sql, conn)
    conn.close()
    return df


if __name__ == "__main__":
    print(get_schema_text())
    print(run_query("SELECT * FROM Artist LIMIT 5"))
