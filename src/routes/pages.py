from flask import Blueprint, abort, redirect, render_template, url_for

from src.data import SHARED_CONTEXT

pages_bp = Blueprint("pages", __name__)


def _render_page(template_name: str):
    """Render a template with shared site context."""
    return render_template(template_name, **SHARED_CONTEXT)


@pages_bp.route("/")
@pages_bp.route("/index")
def home():
    """Render the homepage."""
    return _render_page("index.html")


@pages_bp.route("/index.html")
def home_redirect():
    """Redirect legacy .html URL to clean home route."""
    return redirect(url_for("pages.home"), code=301)


@pages_bp.route("/catalog")
def catalog():
    """Render the templates catalog page."""
    return _render_page("catalog.html")


@pages_bp.route("/catalog.html")
def catalog_redirect():
    """Redirect legacy .html URL to clean catalog route."""
    return redirect(url_for("pages.catalog"), code=301)


@pages_bp.route("/detail")
@pages_bp.route("/detail/<slug>")
def detail(slug: str | None = None):
    """Render the template detail page."""
    if slug:
        matched = next(
            (item for item in SHARED_CONTEXT["all_templates"] if item.get("category") == slug),
            None,
        )
        if matched is None:
            abort(404)
    return _render_page("detail.html")


@pages_bp.route("/detail.html")
def detail_redirect():
    """Redirect legacy .html URL to clean detail route."""
    return redirect(url_for("pages.detail"), code=301)
