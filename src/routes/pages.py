from flask import Blueprint, abort, redirect, render_template, url_for

from src.data import SHARED_CONTEXT

pages_bp = Blueprint("pages", __name__)


def _render_page(template_name: str):
    """Render a template with shared site context."""
    return render_template(template_name, **SHARED_CONTEXT)


# ================= LANDING PAGES =================
@pages_bp.route("/")
@pages_bp.route("/index")
def home():
    """Render the homepage."""
    return _render_page("pages/index.html")


@pages_bp.route("/index.html")
def home_redirect():
    """Redirect legacy .html URL to clean home route."""
    return redirect(url_for("pages.home"), code=301)


@pages_bp.route("/catalog")
def catalog():
    """Render the templates catalog page."""
    return _render_page("pages/catalog.html")


@pages_bp.route("/catalog.html")
def catalog_redirect():
    """Redirect legacy .html URL to clean catalog route."""
    return redirect(url_for("pages.catalog"), code=301)


@pages_bp.route("/services")
def services():
    """Render the custom services page."""
    return _render_page("pages/services.html")


def _build_product_context(item: dict) -> dict:
    """Build detail page context dynamically from a template item."""
    slug = item["slug"]
    return {
        **SHARED_CONTEXT["product"],
        "slug": slug,
        "kicker": f"MÃ NGUỒN WEBSITE • {item['category_label'].upper()}",
        "short_title": item["title"],
        "title": f"{item['title']} - {item['brand']}",
        "desc": f"{item['preview_sub']}. Giao diện hiện đại, chuẩn SEO và đầy đủ tài liệu hướng dẫn cài đặt.",
        "rating": item["rating"],
        "reviews": item["reviews"],
        "downloads": item.get("downloads", 90),
        "price": item["price"],
        "old_price": item.get("old_price", "1.800.000 ₫"),
        "discount": item.get("discount", "-30%"),
        "tech": item["tech"],
        "brand": item["brand"],
        "badge": item["badge"],
        "icons": item["icons"],
        "hero_bg": item["hero_bg"],
        "box_bg": item["box_bg"],
        "brand_color": item["brand_color"],
        "title_color": item["title_color"],
        "preview_title": item["preview_title"],
        "preview_sub": item["preview_sub"],
        "preview_tabs": [
            {"label": "Trang chủ", "url": f"codemarket.vn/{slug}"},
            {"label": "Sản phẩm", "url": f"codemarket.vn/{slug}/san-pham"},
            {"label": "Giỏ hàng", "url": f"codemarket.vn/{slug}/gio-hang"},
            {"label": "Thanh toán", "url": f"codemarket.vn/{slug}/thanh-toan"},
            {"label": "Admin", "url": f"codemarket.vn/{slug}/admin"},
        ],
    }


@pages_bp.route("/detail")
@pages_bp.route("/detail/<slug>")
def detail(slug: str | None = None):
    """Render the template detail page."""
    templates = SHARED_CONTEXT["all_templates"]
    if slug:
        matched = next(
            (item for item in templates if item["slug"] == slug or item["category"] == slug),
            None,
        )
        if matched is None:
            abort(404)
    else:
        matched = templates[0]
    context = {**SHARED_CONTEXT, "product": _build_product_context(matched)}
    return render_template("pages/detail.html", **context)


@pages_bp.route("/detail.html")
def detail_redirect():
    """Redirect legacy .html URL to clean detail route."""
    return redirect(url_for("pages.detail"), code=301)


# ================= DASHBOARD PAGES =================
@pages_bp.route("/dashboard")
def dashboard():
    """Render the dashboard overview page."""
    return _render_page("dashboard/overview.html")


@pages_bp.route("/dashboard/orders")
def dashboard_orders():
    """Render the user's owned templates page."""
    return _render_page("dashboard/orders.html")


@pages_bp.route("/dashboard/rentals")
def dashboard_rentals():
    """Render the active rentals page."""
    return _render_page("dashboard/rentals.html")


@pages_bp.route("/dashboard/billing")
def dashboard_billing():
    """Render the billing history page."""
    return _render_page("dashboard/billing.html")


@pages_bp.route("/dashboard/docs")
def dashboard_docs():
    """Render the documentation page."""
    return _render_page("dashboard/docs.html")


@pages_bp.route("/dashboard/profile")
def dashboard_profile():
    """Render the account profile page."""
    return _render_page("dashboard/profile.html")
