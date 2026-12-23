from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
INSTANCE_DIR = ROOT_DIR / "instance"


class Config:
    """Base application configuration."""

    HOST = "127.0.0.1"
    PORT = 5000
    DEBUG = True
    USE_RELOADER = False
    SECRET_KEY = "codemarket-vn-dev-secret-key"
    SITE_NAME = "CodeMarket VN"
    DATABASE_PATH = INSTANCE_DIR / "codemarket.db"
    DATABASE_URL = f"sqlite:///{DATABASE_PATH}"
