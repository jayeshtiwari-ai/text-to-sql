# Guarded Text-to-SQL Agent

An explainable, read-only Text-to-SQL agent for SQLite (Chinook) that enforces AST validation, query timeouts, and bounded self-correction before executing LLM-generated SQL.

## Architecture

```mermaid
flowchart LR
    Q["Question"] --> P["Prompt builder"]
    P --> L["LLM"]
    L --> V["Validator"]
    V -- "Valid SQL + LIMIT" --> D["Read-only DB"]
    V -- "Security issue" --> B["Blocked"]
    V -- "Fix with error" --> L
    D -- "Success" --> R["Result"]
    D -- "Fix with error" --> L
```

## How to Run

```bash
pip install -r requirements.txt
python -m pytest -v
python -m src.evaluate --version v4
streamlit run app.py
```

## Results (`results/summary.csv`)

> Note: `results/summary.csv` is currently empty. Run `python -m src.evaluate --version <v0..v4>` followed by `python -m src.compare` to populate these rows.

| version | accuracy | valid_sql | easy | medium | hard | unsafe_reaching_db | avg_attempts | avg_latency |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| v0 | TBD | TBD | TBD | TBD | TBD | TBD | TBD | TBD |
| v1 | TBD | TBD | TBD | TBD | TBD | TBD | TBD | TBD |
| v2 | TBD | TBD | TBD | TBD | TBD | TBD | TBD | TBD |
| v3 | TBD | TBD | TBD | TBD | TBD | TBD | TBD | TBD |
| v4 | TBD | TBD | TBD | TBD | TBD | TBD | TBD | TBD |

## Version Progression

- **v0 (Question only):** Sends only the user question with no schema or examples so we have a raw baseline showing how often the model guesses non-existent table or column names.
- **v1 (+ Schema):** Adds the live SQLite schema summary (`Table(Col TYPE, ...)`) to the prompt so the model grounds table and column names in the actual Chinook database.
- **v2 (+ Few-shot & rules):** Adds 5 Chinook examples (filter, `GROUP BY`, 2-table `JOIN`, 3-table `JOIN`, `ORDER BY ... LIMIT`) plus explicit SQLite-only `SELECT` rules to improve multi-table query structure.
- **v3 (+ AST validator & timeout):** Parses generated SQL with `sqlglot` before execution—blocking multi-statement, write/PRAGMA queries, and unknown tables/columns, while injecting `LIMIT`—backed by a read-only URI connection and a `QUERY_TIMEOUT_SEC` progress handler.
- **v4 (+ Self-correcting retry loop):** Loops up to `MAX_RETRIES` times, feeding non-security validation errors or database errors back via `build_fix_prompt`, while immediately halting on security violations without retrying.

## Top 3 Failure Types

Populate these from `results/v4.csv` (`correct == False`) after running the `v4` evaluation; typical failure categories to review are:
1. **Wrong join path:** Omitting intermediate bridge tables (e.g., `Album` between `Artist` and `Track`, or `InvoiceLine` between `Invoice` and `Track`).
2. **Wrong aggregation or grouping:** Grouping at the wrong granularity or misusing `HAVING` vs `WHERE` on multi-table totals.
3. **Misunderstood question or literal filter:** Returning extra/missing columns, wrong sort direction, or mismatched case/string values.

## Limitations

- Single-database design targeting SQLite (`data/chinook.db`) without schema pruning for very large databases.
- Validation enforces syntactic/schema safety and `SELECT`-only execution, not semantic correctness against user intent.
- `results_match` compares exact sorted result tuples, so an extra column causes a mismatch even if the answer is semantically close.
- Relies on an external Gemini API call per attempt, subject to rate limits and transient `503` availability errors.

## Future Work

- Add semantic/unit checks for column count and unit conversions before scoring.
- Support schema retrieval (RAG over table descriptions) for databases with dozens of tables.
- Add retry backoff or model fallback in `src/llm.py` for transient API `503` responses.
- Export evaluation failure diffs directly into the Streamlit Dashboard tab.
