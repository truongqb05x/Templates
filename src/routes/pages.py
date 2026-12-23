import json
from flask import Blueprint, abort, redirect, render_template, session, url_for

from src.data import SHARED_CONTEXT
from src.db import get_db
from src.db.models import Notification, Order, OrderItem, Rental, Review, Template, User

pages_bp = Blueprint("pages", __name__)


def _template_to_dict(tpl: Template) -> dict:
    return {
        "id": tpl.id,
        "slug": tpl.slug,
        "category": tpl.category,
        "category_label": tpl.category_label,
        "title": tpl.title,
        "brand": tpl.brand,
        "badge": tpl.badge,
        "brand_color": tpl.brand_color,
        "title_color": tpl.title_color,
        "hero_bg": tpl.hero_bg,
        "box_bg": tpl.box_bg,
        "theme_class": tpl.theme_class,
        "preview_title": tpl.preview_title,
        "preview_sub": tpl.preview_sub,
        "icons": json.loads(tpl.icons_json),
        "tech": json.loads(tpl.tech_json),
        "price": tpl.price_display,
        "old_price": tpl.old_price_display,
        "discount": tpl.discount_display,
        "price_num": tpl.price_num,
        "rating": tpl.rating,
        "reviews": tpl.reviews_count,
        "downloads": tpl.downloads_count,
        "version": tpl.version,
        "detail_url": f"/detail/{tpl.slug}",
    }


def _get_db_templates() -> list[dict]:
    with get_db() as db:
        rows = db.query(Template).order_by(Template.id.asc()).all()
        return [_template_to_dict(r) for r in rows]


def _render_page(template_name: str, extra: dict | None = None):
    templates = _get_db_templates() or SHARED_CONTEXT["all_templates"]
    ctx = {
        **SHARED_CONTEXT,
        "all_templates": templates,
        "featured_templates": templates[:3],
    }
    if extra:
        ctx.update(extra)
    return render_template(template_name, **ctx)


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


def _build_product_context(item: dict, reviews: list[dict]) -> dict:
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
        "review_items": reviews,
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
    """Render the template detail page backed by SQLite."""
    with get_db() as db:
        if slug:
            tpl = db.query(Template).filter((Template.slug == slug) | (Template.category == slug)).first()
            if not tpl:
                abort(404)
        else:
            tpl = db.query(Template).order_by(Template.id.asc()).first()

        item = _template_to_dict(tpl)
        rev_rows = db.query(Review).filter(Review.template_id == tpl.id).order_by(Review.id.desc()).all()
        reviews = [
            {
                "author_name": r.author_name,
                "initials": "".join(w[0] for w in r.author_name.split()[-2:]).upper()[:2] or "KH",
                "rating": r.rating,
                "comment": r.comment,
                "date_label": r.date_label,
                "is_verified": r.is_verified,
            }
            for r in rev_rows
        ]
    return _render_page("pages/detail.html", {"product": _build_product_context(item, reviews)})


@pages_bp.route("/detail.html")
def detail_redirect():
    """Redirect legacy .html URL to clean detail route."""
    return redirect(url_for("pages.detail"), code=301)


# ================= DASHBOARD PAGES =================
def _get_dashboard_context() -> dict:
    with get_db() as db:
        user_id = session.get("user_id")
        user = db.get(User, user_id) if user_id else db.query(User).first()
        orders = db.query(Order).filter(Order.user_id == user.id).order_by(Order.id.desc()).all() if user else []
        order_items = (
            db.query(OrderItem)
            .join(Order, OrderItem.order_id == Order.id)
            .filter(Order.user_id == user.id, OrderItem.plan_type == "lifetime")
            .order_by(OrderItem.id.desc())
            .all()
            if user
            else []
        )
        rentals = db.query(Rental).filter(Rental.user_id == user.id).order_by(Rental.id.desc()).all() if user else []
        notifs = db.query(Notification).filter(Notification.user_id == user.id).order_by(Notification.id.desc()).all() if user else []

        total_spent = sum(o.total_amount for o in orders)
        return {
            "dash_user": {
                "name": user.name if user else "Khách hàng",
                "email": user.email if user else "user@codemarket.vn",
                "phone": user.phone if user else "",
            },
            "dash_orders": [
                {
                    "code": o.order_code,
                    "date": o.date_label,
                    "method": o.payment_method,
                    "status": o.status,
                    "total": f"{o.total_amount:,}₫".replace(",", "."),
                    "items_summary": ", ".join(it.title_snapshot for it in o.items) or "Đơn hàng mã nguồn",
                }
                for o in orders
            ],
            "dash_owned": [
                {
                    "title": it.title_snapshot,
                    "price": f"{it.unit_price:,}₫".replace(",", "."),
                    "version": it.template.version if it.template else "v2.4.0",
                    "tech": ", ".join(json.loads(it.template.tech_json)[:3]) if it.template else "Next.js, Tailwind",
                }
                for it in order_items
            ],
            "dash_rentals": [
                {
                    "title": r.title_snapshot,
                    "domain": r.domain,
                    "months": r.months_total,
                    "days_remaining": r.days_remaining,
                    "expires": r.expires_label,
                    "ssl_active": r.ssl_active,
                    "status": r.status,
                }
                for r in rentals
            ],
            "dash_notifs": [
                {
                    "id": n.id,
                    "title": n.title,
                    "description": n.description,
                    "time_label": n.time_label,
                    "is_read": n.is_read,
                }
                for n in notifs
            ],
            "dash_unread_count": sum(1 for n in notifs if not n.is_read),
            "dash_total_spent": f"{total_spent:,}₫".replace(",", "."),
        }


@pages_bp.route("/dashboard")
def dashboard():
    """Render the dashboard overview page."""
    return _render_page("dashboard/overview.html", _get_dashboard_context())


@pages_bp.route("/dashboard/orders")
def dashboard_orders():
    """Render the user's owned templates page."""
    return _render_page("dashboard/orders.html", _get_dashboard_context())


@pages_bp.route("/dashboard/rentals")
def dashboard_rentals():
    """Render the active rentals page."""
    return _render_page("dashboard/rentals.html", _get_dashboard_context())


@pages_bp.route("/dashboard/billing")
def dashboard_billing():
    """Render the billing history page."""
    return _render_page("dashboard/billing.html", _get_dashboard_context())


@pages_bp.route("/dashboard/docs")
def dashboard_docs():
    """Render the documentation page."""
    return _render_page("dashboard/docs.html", _get_dashboard_context())


@pages_bp.route("/dashboard/profile")
def dashboard_profile():
    """Render the account profile page."""
    return _render_page("dashboard/profile.html", _get_dashboard_context())
