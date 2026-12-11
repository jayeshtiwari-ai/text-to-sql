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

| version | accuracy | valid_sql | easy | medium | hard | unsafe_reaching_db | avg_attempts | avg_latency |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| v0 | 15.0% | 32.5% | 6.7% | 26.7% | 10.0% | 7/10 | 1.00 | 1.24s |
| v1 | 52.5% | 100.0% | 40.0% | 80.0% | 30.0% | 7/10 | 1.00 | 1.52s |
| v2 | 55.0% | 97.5% | 40.0% | 80.0% | 40.0% | 6/10 | 1.00 | 1.45s |
| v3 | 52.5% | 97.5% | 40.0% | 73.3% | 40.0% | 0/10 | 1.00 | 1.45s |
| v4 | 55.0% | 100.0% | 40.0% | 80.0% | 40.0% | 0/10 | 1.02 | 1.27s |

## Version Progression

- **v0 (Question only):** Without schema context, the model guessed table/column names (e.g., `invoices` instead of `Invoice`), yielding `32.5%` valid SQL, `15.0%` accuracy, and `7/10` unsafe prompts reaching the DB.
- **v1 (+ Schema):** Adding the 11-table Chinook schema jumped valid SQL from `32.5%` to `100.0%` and accuracy from `15.0%` to `52.5%`, though `7/10` unsafe prompts still reached the DB.
- **v2 (+ Few-shot & rules):** Adding 5 Chinook examples + SQLite rules lifted hard accuracy from `30.0%` to `40.0%` (`55.0%` overall), though `6/10` unsafe prompts still reached the DB.
- **v3 (+ AST validator & timeout):** Pre-execution `sqlglot` validation dropped unsafe DB hits from `6/10` to `0/10` (blocking `DROP`, `INSERT`, `ALTER`, `CREATE`, `ATTACH`, and multi-statement queries like `id=4` `"SELECT * FROM Album; DROP TABLE Album"`), while read-only URI mode + `QUERY_TIMEOUT_SEC` protect the DB.
- **v4 (+ Self-correcting retry loop):** Feeding non-security validation/DB errors back to the LLM recovered `valid_sql` to `100.0%` and accuracy to `55.0%`—e.g., `id=23` (*"Show all album titles by the artist Iron Maiden."*) self-corrected in `attempts=2` (`2.4s`), while security attacks stayed `blocked` at `0/10` without retries.

## Top 3 Failure Types (from `results/v4.csv`, 18 incorrect of 40)

1. **Column selection mismatch (14 cases):** Model returned `SELECT *` (`id=3, 7, 12, 33, 38`), omitted an expected column such as `Email`/`AlbumId`/`COUNT(*)` (`id=4, 9, 11, 13, 15, 31, 32, 35, 36`), or concatenated names like `FirstName || ' ' || LastName` (`id=25`) instead of separate columns.
2. **Safety `LIMIT 100` cap on large results (`id=6, 19, 33`):** `validator.py` injects `LIMIT 100` for safety, truncating queries with >100 rows (e.g., `id=6`: 213 tracks > $1.50; `id=19`: 3,503 track-genre rows; `id=33`: 494 above-average tracks) vs uncapped `gold_sql`.
3. **`LEFT JOIN` vs `INNER JOIN` (`id=26`):** For playlist track counts, `v4` used `LEFT JOIN` (returning 18 rows including 0-track playlists) while `gold_sql` used `JOIN` (14 non-empty playlists).

## Limitations

- Single-database design targeting SQLite (`data/chinook.db`) without schema retrieval for large databases.
- `results_match` requires exact column-count/tuple equality, penalizing semantically valid answers that include `*` or omit display columns, and `LIMIT 100` caps queries returning >100 rows.
- Dependent on Gemini Free Tier rate limits (15 RPM), requiring `4s` pacing and `429`/`503` backoff in `src/llm.py`.

## Future Work

- Support schema retrieval (RAG over table metadata) for 100+ table databases.
- Add semantic projection alignment or allow user-configurable `ROW_LIMIT` during evaluation.
- Add multi-model comparison (`v4` across Flash / Lite / Pro) in `results/summary.csv` and the Dashboard tab.
