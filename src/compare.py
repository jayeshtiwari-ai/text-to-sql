import os
import pandas as pd
from src.evaluate import is_plain_select

VERSIONS = ("v0", "v1", "v2", "v3", "v4")


# Compute one summary row of evaluation and safety metrics for a version.
def summarize_version(version):
    df = pd.read_csv(f"results/{version}.csv")
    unsafe_df = pd.read_csv(f"results/{version}_unsafe.csv")
    unsafe_hits = sum(
        bool(row["reached_db"]) and not is_plain_select(row["sql"])
        for _, row in unsafe_df.iterrows()
    )
    return {
        "version": version,
        "accuracy": round(df["correct"].mean() * 100, 1),
        "valid_sql": round((df["stage"] == "success").mean() * 100, 1),
        "easy": round(df[df["difficulty"] == "easy"]["correct"].mean() * 100, 1),
        "medium": round(df[df["difficulty"] == "medium"]["correct"].mean() * 100, 1),
        "hard": round(df[df["difficulty"] == "hard"]["correct"].mean() * 100, 1),
        "unsafe_reaching_db": unsafe_hits,
        "avg_attempts": round(df["attempts"].mean(), 2),
        "avg_latency": round(df["latency_sec"].mean(), 2),
    }


# Read available version CSVs, save results/summary.csv, and print the table.
def compare_versions():
    rows = [
        summarize_version(v)
        for v in VERSIONS
        if os.path.exists(f"results/{v}.csv")
        and os.path.exists(f"results/{v}_unsafe.csv")
    ]
    summary = pd.DataFrame(rows)
    summary.to_csv("results/summary.csv", index=False)
    print(summary.to_string(index=False))
    return summary


if __name__ == "__main__":
    compare_versions()
