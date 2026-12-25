from pathlib import Path
from flask import Flask

from src.config import Config
from src.db import init_db
from src.routes import register_blueprints

ROOT_DIR = Path(__file__).resolve().parent.parent


def create_app(config_class=Config) -> Flask:
    """Create and configure the Flask application."""
    app = Flask(
        __name__,
        template_folder=str(ROOT_DIR / "templates"),
        static_folder=str(ROOT_DIR / "static"),
    )
    app.config.from_object(config_class)
    init_db()
    register_blueprints(app)
    return app
