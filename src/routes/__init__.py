from flask import Flask

from src.routes.pages import pages_bp


def register_blueprints(app: Flask) -> None:
    """Register all application blueprints."""
    app.register_blueprint(pages_bp)
