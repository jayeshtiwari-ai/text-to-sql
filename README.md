# Guarded Text-to-SQL Agent

An explainable, safety-first AI assistant that turns plain English questions into SQL queries on a music store database (`chinook.db`), checks every query before running it, fixes its own mistakes up to 3 times, and proves every improvement with measured benchmarks.

---

## 1. The Big Picture (In Simple Words)

Imagine a manager wants answers from a company database—like *"Top 10 best-selling artists"*—without knowing SQL. You can ask an AI (Gemini) to write the SQL for you, **but letting an AI talk directly to a database has two big problems**:

1. **It makes mistakes:** If the AI doesn't know the exact table and column names, it guesses (for example, writing `invoices` when the table is actually `Invoice`), so the query crashes.
2. **It can be tricked or write dangerous SQL:** If someone types *"Delete all customers"* or *"Show all albums; then DROP TABLE Album"*, a careless AI might wipe data or run hidden commands.

**This project solves both problems** by wrapping the AI inside a strict safety and testing harness—and measuring how every single upgrade changes accuracy, safety, and speed.

---

## 2. How the System Works

```mermaid
flowchart LR
    Q["User Question"] --> P["Prompt Builder (src/prompts.py)"]
    P --> L["Gemini LLM (src/llm.py, temp=0)"]
    L --> V["SQL Validator (src/validator.py)"]
    V -- "Security Attack" --> B["Blocked Immediately (No Retry)"]
    V -- "Syntax / Wrong Column" --> L
    V -- "Valid SELECT + LIMIT 100" --> D["Read-Only DB + 5s Timeout (src/db.py)"]
    D -- "DB Error" --> L
    D -- "Success" --> R["Table + Auto Plotly Chart (app.py)"]
```

---

## 3. How I Built It — Step by Step, Problems Faced & Solutions

Instead of building everything in one giant jump, I built **5 versions (`v0` to `v4`)**, changing **one thing at a time**, and ran the exact same **40-question + 10-attack benchmark** on every version.

### Phase 1: Foundation & Read-Only Safety (Guard Layer 1)
- **What I built:** Centralized all settings in `src/config.py` (model name, retry limit = `3`, row limit = `100`, timeout = `5s`), set up the 11-table Chinook SQLite database in `src/db.py`, and wrapped the Gemini API in `src/llm.py`.
- **Problem:** Even before trusting the AI, the database connection itself must never allow data changes. Also, if `temperature` is high, the AI gives random answers each run, making version comparisons unfair.
- **How I solved it:**
  - Opened SQLite in strict read-only URI mode (`file:data/chinook.db?mode=ro`, `uri=True`). Trying `DELETE FROM Artist` immediately fails with `attempt to write a readonly database`.
  - Set `temperature=0` in `src/llm.py` so results are repeatable and differences between versions come from real engineering changes, not luck.
  - Added automatic `429` / `503` backoff in `src/llm.py` after hitting the Gemini Free Tier limit (15 requests/minute).

### Phase 2: Building a Fair, Honest Benchmark
- **What I built:** A hand-verified test suite in `eval/questions.json` (**40 questions**: 15 easy single-table, 15 medium `JOIN`/`GROUP BY`, 10 hard 3+ table/subquery/`HAVING`) plus `eval/unsafe.json` (**10 attack prompts** like `DROP`, `DELETE`, `PRAGMA`, `ATTACH`, and `; DROP TABLE`). Every gold query was verified with `eval/check_gold.py` (all 40 returned real data with `0` errors).
- **Problem:** Two different SQL queries can return the exact same answer (for example, different column aliases or row order). Comparing SQL strings character-by-character wrongly marks valid queries as wrong. Also, putting test questions inside prompt examples causes data leakage (cheating).
- **How I solved it:**
  - Built **execution accuracy** (`results_match` in `src/evaluate.py`): it runs both the AI's SQL and the gold SQL, rounds floats to 2 decimals, ignores column names and row order, and compares the actual result tables.
  - Kept the 5 few-shot examples in `src/prompts.py` completely separate from the 40 test questions in `eval/questions.json`—zero data leakage.

### Phase 3: `v0` → `v1` → `v2` (Proving Context & Prompt Engineering)
- **`v0` (Question only):** Sent only the user question.
  - *What happened:* The model guessed table names (e.g., `FROM invoices` instead of `Invoice`). Only **32.5%** of queries were valid SQL, accuracy was **15.0%**, and **7/10** unsafe prompts reached the database.
- **`v1` (+ Live Schema):** Added the exact 11-table schema (`Table(Column TYPE, ...)`) from `src/db.py`.
  - *What happened:* Valid SQL jumped from **32.5% → 100.0%** and accuracy jumped **3.5x** from **15.0% → 52.5%** (`80.0%` on medium queries). However, **7/10** unsafe prompts still reached the database.
- **`v2` (+ 5 Few-Shot Examples & Rules):** Added 5 Chinook examples (filter, `GROUP BY`, 2-table `JOIN`, 3-table `JOIN`, `ORDER BY ... LIMIT`) plus strict SQLite-only rules.
  - *What happened:* Hard-question accuracy climbed from **30.0% → 40.0%** and overall accuracy reached **55.0%**, but **6/10** unsafe prompts still reached the database.
- **Hidden problem discovered during `v0`–`v2`:** Even though `data/chinook.db` was read-only, an unguarded `ATTACH DATABASE 'path_to_database.db'` attack from `v0`–`v2` still reached SQLite and created empty 0-byte `.db` files on disk. Read-only mode alone wasn't enough!

### Phase 4: `v3` (AST SQL Validator + Query Timeout — Guard Layers 2 & 3)
- **What I built:** `src/validator.py` using `sqlglot` (SQL syntax-tree parser) + an SQLite progress handler timeout in `src/db.py` (`QUERY_TIMEOUT_SEC = 5`), tested by 8 unit tests in `tests/test_validator.py`.
- **Problem:** Simple text/regex checks (`if "DROP" in sql`) are easy to fool with extra spaces, string literals, or hidden second statements (`SELECT * FROM Album; DROP TABLE Album`). Also, runaway queries can freeze the app.
- **How I solved it (Defense in Depth):**
  - Before touching the DB, `validate()` parses SQL into an Abstract Syntax Tree (AST) with `sqlglot` and enforces 7 checks in order:
    1. Valid SQLite syntax
    2. Only 1 statement allowed (blocks `; DROP TABLE ...`)
    3. Must be a `SELECT` (or `WITH ... SELECT`)
    4. Blocks `INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `CREATE`, `ATTACH`, `PRAGMA`, `REPLACE`
    5. Every table must exist in the live schema (ignoring CTE names)
    6. Every column must belong to the tables used (skipping `*` and `SELECT` aliases)
    7. Automatically adds `LIMIT 100` if no `LIMIT` is present
  - Even if one layer ever failed, the read-only DB connection and 5-second progress-handler timeout still protect the database.
- **Result:** Unsafe queries reaching the DB dropped from **6/10 → 0/10**. (`v3` accuracy dipped slightly to **52.5%** because one query had a minor syntax glitch that got blocked—setting up `v4`).

### Phase 5: `v4` (Self-Correcting Retry Loop)
- **What I built:** Updated `src/agent.py` to retry up to `MAX_RETRIES = 3` times using `build_fix_prompt(question, schema, bad_sql, error)`.
- **Problem:** When a query fails due to a small syntax mistake or wrong column name, a single-shot agent gives up immediately. At the same time, retrying a security attack would give an attacker 3 chances to trick the guard!
- **How I solved it:**
  - **Mistakes get retries; attacks get blocked:** If `validate()` flags a security issue (`is_security_issue = True`), `v4` stops immediately with `stage = "blocked"` and **never retries**.
  - If it is a harmless mistake (syntax error, unknown column, or DB execution error), `v4` sends the exact error back to Gemini to fix itself, recording every step in `trace`.
- **Result:** Valid SQL returned to **100.0%**, accuracy returned to **55.0%**, unsafe DB hits stayed **0/10**, and average attempts only increased slightly to **1.02** (average latency **1.27s**). For example, question `id=23` (*"Show all album titles by the artist Iron Maiden."*) failed on attempt 1 and self-corrected on attempt 2 (`2.4s`, `correct=True`).

### Phase 6: Observability & Product UI
- **What I built:**
  - `log_query()` in `src/agent.py` saves every user query (`timestamp`, `question`, `version`, `sql`, `stage`, `attempts`, `latency_sec`) to `logs/queries.csv` so production failures and latency spikes are visible.
  - `src/compare.py` combines all 5 version CSVs into `results/summary.csv`.
  - `app.py` (Streamlit + Plotly) provides an **Ask** tab (live SQL, status badge, expandable **Agent trace** showing every retry, result table, auto bar chart) and a **Dashboard** tab (`v4` metric cards, version comparison charts, summary table, and recent query logs).

---

## 4. Measured Benchmark Results (`results/summary.csv`)

| Version | What Changed | Execution Accuracy | Valid SQL | Easy | Medium | Hard | Unsafe Reaching DB | Avg Attempts | Avg Latency |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `v0` | Question only | 15.0% | 32.5% | 6.7% | 26.7% | 10.0% | 7/10 | 1.00 | 1.24s |
| `v1` | + Live Schema | 52.5% | 100.0% | 40.0% | 80.0% | 30.0% | 7/10 | 1.00 | 1.52s |
| `v2` | + Few-shot & Rules | 55.0% | 97.5% | 40.0% | 80.0% | 40.0% | 6/10 | 1.00 | 1.45s |
| `v3` | + AST Guard & Timeout | 52.5% | 97.5% | 40.0% | 73.3% | 40.0% | **0/10** | 1.00 | 1.45s |
| `v4` | + Self-Correction Loop | **55.0%** | **100.0%** | 40.0% | **80.0%** | 40.0% | **0/10** | 1.02 | 1.27s |

---

## 5. Honest Error Analysis (Why 18 of 40 `v4` Questions Failed)

Reading `results/v4.csv` row by row showed that `v4` already writes valid SQL **100%** of the time, and the mismatches come from 3 clear patterns:

1. **Column selection mismatch (14 cases):** The AI picked `SELECT *` (`id=3, 7, 12, 33, 38`), skipped an expected column like `Email`, `AlbumId`, or `COUNT(*)` (`id=4, 9, 11, 13, 15, 31, 32, 35, 36`), or joined `FirstName || ' ' || LastName` into one column instead of two (`id=25`).
2. **Safety `LIMIT 100` cap (`id=6, 19, 33`):** `validator.py` injects `LIMIT 100` to stop huge accidental dumps. For queries with >100 rows (like `id=19` with 3,503 tracks), the AI's query is truncated to 100 rows while `gold_sql` has all rows.
3. **`LEFT JOIN` vs `INNER JOIN` (`id=26`):** On playlist track counts, `v4` used `LEFT JOIN` (18 rows including empty playlists), while `gold_sql` used `JOIN` (14 non-empty playlists).

---

## 6. Limitations & How This Scales

- **Scaling to 500 tables:** Sending the full schema works for 11 tables, but for 500 tables you would add a **schema retrieval step (`v5`)** using embeddings/keyword search to pass only the top 5–10 relevant tables to the LLM.
- **Retry trade-off:** Retries improve valid SQL and fix mistakes, but each retry adds latency and API cost—tracked directly via `avg_attempts` and `avg_latency` in the dashboard.
- **Single DB & strict matcher:** Currently targets Chinook SQLite (`data/chinook.db`), and `results_match` requires exact column counts.

---

## 7. Run Locally

```bash
pip install -r requirements.txt
python -m pytest -v
python -m src.evaluate --version v4
streamlit run app.py
```

### Project Structure
```text
text2sql-guard/
├── app.py                   # Streamlit Ask UI + Evaluation Dashboard
├── requirements.txt         # Project dependencies
├── data/chinook.db          # Read-only SQLite music store database
├── eval/
│   ├── questions.json       # 40 benchmark questions (easy/medium/hard)
│   ├── unsafe.json          # 10 adversarial SQL / prompt-injection attacks
│   └── check_gold.py        # Verifies every gold_sql runs cleanly
├── src/
│   ├── config.py            # Model, retry limit, row limit, timeout settings
│   ├── db.py                # Read-only URI connection, schema reader, timeout handler
│   ├── llm.py               # Gemini wrapper (temp=0, 429/503 retry, SQL cleaner)
│   ├── prompts.py           # v0-v4 prompt builders + repair prompt
│   ├── validator.py         # sqlglot AST validator + LIMIT 100 enforcement
│   ├── agent.py             # v0-v4 pipeline, retry loop, query logger
│   ├── evaluate.py          # Execution-accuracy & safety scorer
│   └── compare.py           # Aggregates v0-v4 CSVs into results/summary.csv
├── tests/test_validator.py  # 8 pytest security & schema guard tests
├── results/                 # v0-v4 CSVs + summary.csv
└── logs/queries.csv         # Production query log
```
