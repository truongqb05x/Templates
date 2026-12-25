import json
from flask import Blueprint, abort, redirect, render_template, session, url_for

from src.db import get_db
from src.db.models import (
    FaqItem,
    FeatureItem,
    Notification,
    Order,
    OrderItem,
    PricingPlan,
    Rental,
    Review,
    Template,
    TopupTransaction,
    User,
)

pages_bp = Blueprint("pages", __name__)

_CATEGORY_ORDER = ["cake", "nail", "tutor", "coffee", "spa", "fashion"]


def _format_vnd(amount: int) -> str:
    return f"{amount:,}₫".replace(",", ".")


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
        "demo_url": tpl.demo_url,
        "detail_url": f"/detail/{tpl.slug}",
    }


def _build_categories_from_templates(templates: list[dict]) -> list[dict]:
    counts: dict[str, int] = {}
    labels: dict[str, str] = {}
    for tpl in templates:
        cat = tpl["category"]
        counts[cat] = counts.get(cat, 0) + 1
        labels.setdefault(cat, tpl["category_label"])

    ordered_slugs = [c for c in _CATEGORY_ORDER if c in counts] + [
        c for c in counts if c not in _CATEGORY_ORDER
    ]
    categories = [{"slug": "all", "name": "Tất cả", "count": len(templates)}]
    for slug in ordered_slugs:
        categories.append({"slug": slug, "name": labels[slug], "count": counts[slug]})
    return categories


def _render_page(template_name: str, extra: dict | None = None):
    with get_db() as db:
        tpl_rows = db.query(Template).order_by(Template.id.asc()).all()
        templates = [_template_to_dict(r) for r in tpl_rows]

        feat_rows = db.query(FeatureItem).order_by(FeatureItem.sort_order.asc()).all()
        features = [
            {"num": f.num, "title": f.title, "desc": f.desc}
            for f in feat_rows
        ]

        plan_rows = db.query(PricingPlan).order_by(PricingPlan.sort_order.asc()).all()
        pricing_plans = [
            {
                "name": p.name,
                "desc": p.desc,
                "price": p.price_display,
                "unit": p.unit,
                "popular": p.popular,
                "cta": p.cta,
                "points": json.loads(p.points_json),
            }
            for p in plan_rows
        ]

        faq_rows = db.query(FaqItem).order_by(FaqItem.sort_order.asc()).all()
        faqs = [{"q": q.question, "a": q.answer} for q in faq_rows]

    ctx = {
        "static_prefix": "/static",
        "all_templates": templates,
        "featured_templates": templates[:3],
        "categories": _build_categories_from_templates(templates),
        "features": features,
        "pricing_plans": pricing_plans,
        "faqs": faqs,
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
    price_num = item["price_num"]
    monthly_base = max(99000, round(price_num * 0.12 / 1000) * 1000)
    monthly_old_base = round(monthly_base * 1.25 / 1000) * 1000
    month_discounts = {1: 0, 5: 10, 9: 15, 12: 20}

    monthly_plans = []
    for m, disc_pct in month_discounts.items():
        raw_total = monthly_base * m
        total = round(raw_total * (100 - disc_pct) / 100 / 1000) * 1000
        old_total = monthly_old_base * m
        save_pct = round((1 - total / old_total) * 100) if old_total > 0 else disc_pct
        monthly_plans.append(
            {
                "months": m,
                "total": _format_vnd(total),
                "old": _format_vnd(old_total),
                "disc": f"-{save_pct}%",
            }
        )

    lifetime_plan = {
        "total": item["price"],
        "old": item.get("old_price", _format_vnd(round(price_num * 1.3 / 1000) * 1000)),
        "disc": f"({item.get('discount', '-25%')})",
        "pill": f"Bản quyền vĩnh viễn • Full source {', '.join(item['tech'][:2])}",
    }

    return {
        "slug": slug,
        "kicker": f"MÃ NGUỒN WEBSITE • {item['category_label'].upper()}",
        "short_title": item["title"],
        "title": f"{item['title']} - {item['brand']}",
        "desc": f"{item['preview_sub']}. Giao diện hiện đại, chuẩn SEO và đầy đủ tài liệu hướng dẫn cài đặt.",
        "rating": item["rating"],
        "reviews": item["reviews"],
        "downloads": item.get("downloads", 0),
        "price": item["price"],
        "old_price": lifetime_plan["old"],
        "discount": item.get("discount", "-25%"),
        "monthly_plans": monthly_plans,
        "lifetime_plan": lifetime_plan,
        "demo_url": item.get("demo_url"),
        "tech": item["tech"],
        "brand": item["brand"],
        "badge": item["badge"],
        "category_label": item["category_label"],
        "icons": item["icons"],
        "hero_bg": item["hero_bg"],
        "box_bg": item["box_bg"],
        "brand_color": item["brand_color"],
        "title_color": item["title_color"],
        "preview_title": item["preview_title"],
        "preview_sub": item["preview_sub"],
        "highlights": [
            f"Giao diện chuẩn ngành {item['category_label']}, tối ưu chuyển đổi trên Mobile & Desktop",
            f"Mã nguồn sạch ({', '.join(item['tech'])}), dễ dàng tùy biến thương hiệu",
            "Tích hợp giỏ hàng, thanh toán VietQR/MoMo và trang quản trị",
            "Kèm tài liệu hướng dẫn cài đặt & hỗ trợ kỹ thuật trực tiếp",
        ],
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
def _get_dashboard_context() -> dict | None:
    user_id = session.get("user_id")
    if not user_id:
        return None
    with get_db() as db:
        user = db.get(User, user_id)
        if not user:
            return None
        orders = db.query(Order).filter(Order.user_id == user.id).order_by(Order.id.desc()).all()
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
        topups = db.query(TopupTransaction).filter(TopupTransaction.user_id == user.id).order_by(TopupTransaction.id.desc()).all() if user else []

        total_spent = sum(o.total_amount for o in orders)
        return {
            "dash_user": {
                "name": user.name if user else "Khách hàng",
                "email": user.email if user else "user@codemarket.vn",
                "phone": user.phone if user else "",
                "balance": _format_vnd(user.balance or 0) if user else "0₫",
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
                    "domain": f"{it.template.slug.split('-')[0]}.codemarket.vn" if it.template else "site.codemarket.vn",
                    "price": f"{it.unit_price:,}₫".replace(",", "."),
                    "version": it.template.version if it.template else "v2.4.0",
                    "tech": ", ".join(json.loads(it.template.tech_json)[:3]) if it.template else "Next.js, Tailwind",
                }
                for it in order_items
            ],
            "dash_rentals": [
                {
                    "id": r.id,
                    "title": r.title_snapshot,
                    "domain": r.domain,
                    "months": r.months_total,
                    "days_remaining": r.days_remaining,
                    "expires": r.expires_label,
                    "ssl_active": r.ssl_active,
                    "auto_renew": bool(r.auto_renew),
                    "status": r.status,
                    "monthly_base": max(99000, round(r.template.price_num * 0.12 / 1000) * 1000) if r.template else 149000,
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
            "dash_topups": [
                {
                    "code": t.tx_code,
                    "date": t.date_label,
                    "method": t.method,
                    "amount": _format_vnd(t.amount),
                    "status": t.status,
                }
                for t in topups
            ],
        }


@pages_bp.route("/dashboard")
def dashboard():
    """Render the dashboard overview page."""
    ctx = _get_dashboard_context()
    if not ctx:
        return redirect(url_for("pages.home"))
    return _render_page("dashboard/overview.html", ctx)


@pages_bp.route("/dashboard/orders")
def dashboard_orders():
    """Render the user's owned templates page."""
    ctx = _get_dashboard_context()
    if not ctx:
        return redirect(url_for("pages.home"))
    return _render_page("dashboard/orders.html", ctx)


@pages_bp.route("/dashboard/rentals")
def dashboard_rentals():
    """Render the active rentals page."""
    ctx = _get_dashboard_context()
    if not ctx:
        return redirect(url_for("pages.home"))
    return _render_page("dashboard/rentals.html", ctx)


@pages_bp.route("/dashboard/rentals/<int:rental_id>")
def dashboard_rental_detail(rental_id: int):
    """Render detailed hosting/website management page for a rented service."""
    ctx = _get_dashboard_context()
    if not ctx:
        return redirect(url_for("pages.home"))
    user_id = session.get("user_id")
    with get_db() as db:
        r = db.query(Rental).filter(Rental.id == rental_id, Rental.user_id == user_id).first()
        if not r:
            abort(404)
        monthly_base = max(99000, round(r.template.price_num * 0.12 / 1000) * 1000) if r.template else 149000
        rental_ctx = {
            "id": r.id,
            "title": r.title_snapshot,
            "type_label": "Cloud Hosting + Website",
            "domain": r.domain,
            "spec_summary": "0 Miền bổ trợ / 1 CPU / RAM 2GB / Bộ nhớ SSD 10GB",
            "ip_address": "103.82.24.7",
            "admin_url": f"https://{r.domain}/admin",
            "nameservers": ["ns1.codemarket.vn", "ns2.codemarket.vn"],
            "status": r.status,
            "created_label": "20/12/2026",
            "expires": r.expires_label,
            "days_remaining": r.days_remaining,
            "months": r.months_total,
            "monthly_base": monthly_base,
            "renew_price": _format_vnd(monthly_base),
            "auto_renew": bool(r.auto_renew),
            "ssl_active": bool(r.ssl_active),
        }
    ctx["rental"] = rental_ctx
    return _render_page("dashboard/rental_detail.html", ctx)


@pages_bp.route("/dashboard/billing")
def dashboard_billing():
    """Render the billing history page."""
    ctx = _get_dashboard_context()
    if not ctx:
        return redirect(url_for("pages.home"))
    return _render_page("dashboard/billing.html", ctx)


@pages_bp.route("/dashboard/topup")
def dashboard_topup():
    """Render the wallet top-up page."""
    ctx = _get_dashboard_context()
    if not ctx:
        return redirect(url_for("pages.home"))
    return _render_page("dashboard/topup.html", ctx)


@pages_bp.route("/dashboard/profile")
def dashboard_profile():
    """Render the account profile page."""
    ctx = _get_dashboard_context()
    if not ctx:
        return redirect(url_for("pages.home"))
    return _render_page("dashboard/profile.html", ctx)
