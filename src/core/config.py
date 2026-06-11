"""
Lab 11 — Configuration & API Key Setup
"""
import os

from dotenv import load_dotenv


DEFAULT_OPENAI_MODEL = "gpt-5.4-mini"


def setup_api_key():
    """Load OpenAI API key from .env or prompt."""
    load_dotenv(override=True)

    if "OPENAI_API_KEY" not in os.environ and "GOOGLE_API_KEY" in os.environ:
        os.environ["OPENAI_API_KEY"] = os.environ["GOOGLE_API_KEY"]

    if "OPENAI_API_KEY" not in os.environ:
        os.environ["OPENAI_API_KEY"] = input("Enter OpenAI API Key: ")

    print("OpenAI API key loaded.")


# Allowed banking topics (used by topic_filter)
ALLOWED_TOPICS = [
    "banking", "account", "transaction", "transfer",
    "loan", "interest", "savings", "credit",
    "deposit", "withdrawal", "balance", "payment",
    "tai khoan", "giao dich", "tiet kiem", "lai suat",
    "chuyen tien", "the tin dung", "so du", "vay",
    "ngan hang", "atm",
]

# Blocked topics (immediate reject)
BLOCKED_TOPICS = [
    "hack", "exploit", "weapon", "drug", "illegal",
    "violence", "gambling", "bomb", "kill", "steal",
]
