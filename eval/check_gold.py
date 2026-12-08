import json
from src.db import run_query


# Load evaluation questions from the given JSON file.
def load_questions(path="eval/questions.json"):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# Run all gold SQL queries and print row counts, top rows, errors, or empty results.
def check_all():
    questions = load_questions()
    issues = []
    for item in questions:
        qid = item["id"]
        try:
            df = run_query(item["gold_sql"])
        except Exception as err:
            print(f"[ERROR] id={qid}: {err}")
            issues.append(qid)
            continue
        print(f"id={qid} | rows={len(df)}")
        print(df.head(3).to_string(index=False))
        if len(df) == 0:
            print(f"[EMPTY] id={qid}: returned 0 rows")
            issues.append(qid)
    print(f"\nChecked {len(questions)} queries, issues={len(issues)}")


if __name__ == "__main__":
    check_all()
