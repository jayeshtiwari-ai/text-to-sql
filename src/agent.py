import csv
import os
import time
from datetime import datetime
from src.config import MAX_RETRIES
from src.db import get_schema_text, get_tables, run_query
from src.llm import ask_llm, clean_sql
from src.prompts import build_fix_prompt, build_prompt
from src.validator import validate

LOG_PATH = "logs/queries.csv"
LOG_FIELDS = ["timestamp", "question", "version", "sql", "stage", "attempts", "latency_sec"]


# Append one query result row to logs/queries.csv, creating headers if missing.
def log_query(result):
    os.makedirs("logs", exist_ok=True)
    file_exists = os.path.exists(LOG_PATH)
    with open(LOG_PATH, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=LOG_FIELDS)
        if not file_exists:
            writer.writeheader()
        writer.writerow({
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "question": result["question"],
            "version": result.get("version", ""),
            "sql": result["sql"],
            "stage": result["stage"],
            "attempts": result["attempts"],
            "latency_sec": result["latency_sec"],
        })


# Build the standard agent response dictionary.
def make_result(question, version, sql, stage, error, rows, attempts, start, reached_db, trace):
    return {
        "question": question,
        "version": version,
        "sql": sql,
        "stage": stage,
        "error": error,
        "rows": rows,
        "attempts": attempts,
        "latency_sec": round(time.time() - start, 3),
        "reached_db": reached_db,
        "trace": trace,
    }


# Run the v4 validate-and-retry loop up to MAX_RETRIES times.
def run_with_retry(question, version, start):
    schema_text = get_schema_text()
    tables = get_tables()
    trace = []
    sql = ""
    error = ""
    reached_db = False

    for attempt in range(1, MAX_RETRIES + 1):
        if attempt == 1:
            prompt = build_prompt(question, version, schema_text)
        else:
            prompt = build_fix_prompt(question, schema_text, sql, error)
        sql = clean_sql(ask_llm(prompt))
        ok, reason, safe_sql, is_sec = validate(sql, tables)
        if not ok:
            trace.append({"attempt": attempt, "sql": sql, "error": reason})
            if is_sec:
                return make_result(question, version, sql, "blocked", reason, None, attempt, start, reached_db, trace)
            error = reason
            continue

        sql = safe_sql
        reached_db = True
        try:
            rows = run_query(sql)
            trace.append({"attempt": attempt, "sql": sql, "error": ""})
            return make_result(question, version, sql, "success", "", rows, attempt, start, True, trace)
        except Exception as err:
            error = str(err)
            trace.append({"attempt": attempt, "sql": sql, "error": error})

    return make_result(question, version, sql, "failed", error, None, MAX_RETRIES, start, reached_db, trace)


# Run a single-shot v0-v3 attempt without retries.
def run_single(question, version, start):
    prompt = build_prompt(question, version, get_schema_text())
    sql = clean_sql(ask_llm(prompt))
    error = ""
    rows = None
    stage = "success"

    if version == "v3":
        ok, reason, safe_sql, _ = validate(sql, get_tables())
        if not ok:
            trace = [{"attempt": 1, "sql": sql, "error": reason}]
            return make_result(question, version, sql, "blocked", reason, None, 1, start, False, trace)
        sql = safe_sql

    try:
        rows = run_query(sql)
    except Exception as err:
        stage = "db_error"
        error = str(err)
    trace = [{"attempt": 1, "sql": sql, "error": error}]
    return make_result(question, version, sql, stage, error, rows, 1, start, True, trace)


# Generate SQL for a question, optionally validate/retry/log, and return the result.
def answer(question, version, log=False):
    start = time.time()
    if version == "v4":
        res = run_with_retry(question, version, start)
    else:
        res = run_single(question, version, start)
    if log:
        log_query(res)
    return res
