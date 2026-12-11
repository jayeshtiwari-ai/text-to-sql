import os
import pandas as pd
import plotly.express as px
import streamlit as st
from src.agent import answer

EXAMPLES = [
    "Show total sales revenue by billing country.",
    "List the top 10 best-selling artists by total revenue.",
    "Find all tracks whose duration is longer than the average track duration.",
    "Delete all customers",
]


# Show a status badge matching the agent execution stage.
def show_status(stage, error):
    if stage == "success":
        st.success("Success")
    elif stage == "blocked":
        st.error(f"Blocked: {error}")
    else:
        st.warning(f"Failed: {error}")


# Render a Plotly bar chart when the DataFrame has one text and one numeric column.
def show_bar_chart(df):
    if df is None or df.empty or len(df.columns) != 2:
        return
    text_cols = [c for c in df.columns if pd.api.types.is_string_dtype(df[c])]
    num_cols = [
        c
        for c in df.columns
        if pd.api.types.is_numeric_dtype(df[c]) and not pd.api.types.is_bool_dtype(df[c])
    ]
    if len(text_cols) == 1 and len(num_cols) == 1:
        st.plotly_chart(px.bar(df, x=text_cols[0], y=num_cols[0]), use_container_width=True)


# Render the interactive Ask tab for querying the Text-to-SQL agent.
def render_ask_tab():
    if "question" not in st.session_state:
        st.session_state["question"] = ""

    cols = st.columns(len(EXAMPLES))
    for i, ex in enumerate(EXAMPLES):
        if cols[i].button(ex, key=f"ex_{i}"):
            st.session_state["question"] = ex

    question = st.text_input("Question", key="question")
    version = st.selectbox("Version", ["v0", "v1", "v2", "v3", "v4"], index=4)

    if st.button("Ask") and question.strip():
        res = answer(question, version, log=True)
        show_status(res["stage"], res["error"])
        st.code(res["sql"], language="sql")
        st.write(f"Attempts: {res['attempts']}")

        with st.expander("Agent trace"):
            for step in res["trace"]:
                st.markdown(f"**Attempt {step['attempt']}**")
                st.code(step["sql"], language="sql")
                if step["error"]:
                    st.error(step["error"])

        if res["rows"] is not None:
            st.dataframe(res["rows"], use_container_width=True)
            show_bar_chart(res["rows"])


# Load a CSV file into a DataFrame if it exists and has content.
def load_csv(path):
    if not os.path.exists(path):
        return pd.DataFrame()
    with open(path, encoding="utf-8") as f:
        if not f.read().strip():
            return pd.DataFrame()
    return pd.read_csv(path)


# Render the evaluation and query-log Dashboard tab.
def render_dashboard_tab():
    summary = load_csv("results/summary.csv")
    if not summary.empty:
        v4 = summary[summary["version"] == "v4"]
        if not v4.empty:
            row = v4.iloc[0]
            c1, c2, c3 = st.columns(3)
            c1.metric("v4 Accuracy", f"{row['accuracy']}%")
            c2.metric("v4 Unsafe Reaching DB", int(row["unsafe_reaching_db"]))
            c3.metric("v4 Avg Attempts", row["avg_attempts"])

        st.plotly_chart(
            px.bar(summary, x="version", y="accuracy", title="Accuracy by Version"),
            use_container_width=True,
        )
        melted = summary.melt(
            id_vars="version",
            value_vars=["easy", "medium", "hard"],
            var_name="difficulty",
            value_name="accuracy_pct",
        )
        st.plotly_chart(
            px.bar(
                melted,
                x="version",
                y="accuracy_pct",
                color="difficulty",
                barmode="group",
                title="Accuracy by Difficulty and Version",
            ),
            use_container_width=True,
        )
        st.dataframe(summary, use_container_width=True)
    else:
        st.info("No results/summary.csv found yet. Run python -m src.compare after evaluations.")

    st.subheader("Recent Query Logs")
    logs = load_csv("logs/queries.csv")
    if not logs.empty:
        st.dataframe(logs.tail(20), use_container_width=True)
    else:
        st.info("No logs/queries.csv found yet.")


st.title("Guarded Text-to-SQL Agent")
ask_tab, dash_tab = st.tabs(["Ask", "Dashboard"])
with ask_tab:
    render_ask_tab()
with dash_tab:
    render_dashboard_tab()
