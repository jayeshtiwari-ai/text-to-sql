import os
from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
DB_PATH = "data/chinook.db"
MODEL_NAME = "gemini-3.5-flash-lite"
MAX_RETRIES = 3
ROW_LIMIT = 100
QUERY_TIMEOUT_SEC = 5
