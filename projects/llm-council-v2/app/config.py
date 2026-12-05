from dotenv import load_dotenv
import os
from pathlib import Path
load_dotenv()
ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
DATA_DIR.mkdir(exist_ok=True)
DB_PATH = DATA_DIR / "council.db"
BASE_URL = os.getenv("OMNIROUTE_BASE_URL", "http://127.0.0.1:20128/v1")
API_KEY = os.getenv("OMNIROUTE_API_KEY", "omniroute")
MODELS = {
    "fast": os.getenv("MODEL_FAST", "combo-gpt-fast"),
    "gpt": os.getenv("MODEL_GPT", "combo-gpt"),
    "claude": os.getenv("MODEL_CLAUDE", "combo-claude"),
    "gemini": os.getenv("MODEL_GEMINI", "combo-gemini"),
}
TAVILY_KEY = os.getenv("TAVILY_API_KEY", "")
PRICES = {k: float(os.getenv(k, "0") or 0) for k in [
    "PRICE_INPUT_FAST","PRICE_OUTPUT_FAST","PRICE_INPUT_GPT","PRICE_OUTPUT_GPT",
    "PRICE_INPUT_CLAUDE","PRICE_OUTPUT_CLAUDE","PRICE_INPUT_GEMINI","PRICE_OUTPUT_GEMINI"]}
