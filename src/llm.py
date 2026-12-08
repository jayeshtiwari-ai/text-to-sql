from google import genai
from google.genai import types
from src.config import GEMINI_API_KEY, MODEL_NAME


# Send a prompt to Gemini at temperature 0 and return only the response text.
def ask_llm(prompt):
    client = genai.Client(api_key=GEMINI_API_KEY)
    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt,
        config=types.GenerateContentConfig(temperature=0),
    )
    return response.text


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
