"""
config.py — Lightweight Configuration Wrapper for LOOTBOX JR
"""
import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    """Application defaults hydrated from environment / .env."""
    APP_NAME = os.getenv("PROJECT_NAME", os.getenv("APP_NAME", "LOOTBOX JR"))
    DEBUG = os.getenv("DEBUG", "False").lower() in ("true", "1", "t")
    HOST = os.getenv("HOST", "0.0.0.0")
    PORT = int(os.getenv("PORT", 8080))
    DISCORD_TOKEN = os.getenv("DISCORD_TOKEN", "")
    API_VERSION = "v2"


config = Config()
