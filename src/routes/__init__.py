from flask import Flask

from src.routes.admin import admin_bp
from src.routes.api import api_bp
from src.routes.pages import pages_bp
from src.routes.shopaccount import shopaccount_bp


def register_blueprints(app: Flask) -> None:
    """Register all application blueprints."""
    app.register_blueprint(pages_bp)
    app.register_blueprint(api_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(shopaccount_bp)
