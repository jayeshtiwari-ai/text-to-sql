import re
import time
from google import genai
from google.genai import errors, types
from src.config import GEMINI_API_KEY, MODEL_NAME


# Send a prompt to Gemini at temperature 0, retrying on 429 or 503 API errors.
def ask_llm(prompt):
    client = genai.Client(api_key=GEMINI_API_KEY)
    for attempt in range(5):
        try:
            response = client.models.generate_content(
                model=MODEL_NAME,
                contents=prompt,
                config=types.GenerateContentConfig(temperature=0),
            )
            return response.text
        except errors.APIError as err:
            if err.code not in (429, 503) or attempt == 4:
                raise
            match = re.search(r"retry in (\d+)", str(err))
            wait = int(match.group(1)) + 2 if match else (40 if err.code == 429 else 10)
            print(f"API {err.code}, waiting {wait}s...")
            time.sleep(wait)


# Remove markdown SQL fences, extra whitespace, and trailing semicolons.
def clean_sql(text):
    sql = text.strip()
    if sql.lower().startswith("```sql"):
        sql = sql[6:]
    elif sql.startswith("```"):
        sql = sql[3:]
    if sql.endswith("```"):
        sql = sql[:-3]
    return sql.strip().rstrip(";").strip()


if __name__ == "__main__":
    answer = ask_llm("Write a SQLite query to count rows in a table called Artist")
    print(clean_sql(answer))
