import json
from flask import Blueprint, redirect, render_template, session, url_for

from src.db import get_db
from src.db.models import Notification, Order, Rental, Template, User

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def _get_admin_user(db) -> User | None:
    user_id = session.get("user_id")
    if not user_id:
        return None
    user = db.get(User, user_id)
    if not user or user.role != "admin":
        return None
    return user


@admin_bp.before_request
def require_admin():
    """Ensure only authenticated admin users can access /admin routes."""
    with get_db() as db:
        if not _get_admin_user(db):
            return redirect(url_for("pages.home"))


def _admin_context(extra: dict | None = None) -> dict:
    with get_db() as db:
        admin_user = _get_admin_user(db)
        templates = db.query(Template).order_by(Template.id.desc()).all()
        orders = db.query(Order).order_by(Order.id.desc()).all()
        users = db.query(User).order_by(User.id.asc()).all()
        rentals = db.query(Rental).order_by(Rental.id.desc()).all()
        notifs = (
            db.query(Notification)
            .filter(Notification.user_id == admin_user.id)
            .order_by(Notification.id.desc())
            .all()
            if admin_user
            else []
        )

        total_revenue = sum(o.total_amount for o in orders)
        ctx = {
            "static_prefix": "/static",
            "dash_user": {
                "name": admin_user.name if admin_user else "Admin",
                "email": admin_user.email if admin_user else "admin@gmail.com",
                "role": "admin",
                "balance": f"{(admin_user.balance or 0):,}₫".replace(",", ".") if admin_user else "0₫",
            },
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
            "admin_stats": {
                "revenue": f"{total_revenue:,}₫".replace(",", "."),
                "orders_count": len(orders),
                "templates_count": len(templates),
                "users_count": len(users),
                "rentals_count": len(rentals),
            },
            "admin_templates": [
                {
                    "id": t.id,
                    "slug": t.slug,
                    "title": t.title,
                    "brand": t.brand,
                    "category_label": t.category_label,
                    "price": t.price_display,
                    "version": t.version,
                    "tech": ", ".join(json.loads(t.tech_json)[:3]),
                    "reviews": t.reviews_count,
                }
                for t in templates
            ],
            "admin_orders": [
                {
                    "id": o.id,
                    "code": o.order_code,
                    "customer": o.user.name if o.user else "Khách",
                    "email": o.user.email if o.user else "",
                    "items": ", ".join(it.title_snapshot for it in o.items) or "Đơn hàng",
                    "method": o.payment_method,
                    "total": f"{o.total_amount:,}₫".replace(",", "."),
                    "date": o.date_label,
                    "status": o.status,
                }
                for o in orders
            ],
            "admin_users": [
                {
                    "id": u.id,
                    "name": u.name,
                    "email": u.email,
                    "phone": u.phone or "—",
                    "role": u.role,
                    "orders_count": len(u.orders),
                }
                for u in users
            ],
            "admin_rentals": [
                {
                    "id": r.id,
                    "title": r.title_snapshot,
                    "customer": r.user.name if r.user else "Khách",
                    "domain": r.domain,
                    "months": r.months_total,
                    "days_remaining": r.days_remaining,
                    "expires": r.expires_label,
                    "status": r.status,
                }
                for r in rentals
            ],
        }
        if extra:
            ctx.update(extra)
        return ctx


@admin_bp.route("/")
@admin_bp.route("")
def overview():
    """Render Admin Overview page."""
    return render_template("admin/overview.html", **_admin_context())


@admin_bp.route("/templates")
def templates():
    """Render Admin Templates Management page."""
    return render_template("admin/templates.html", **_admin_context())


@admin_bp.route("/orders")
def orders():
    """Render Admin Orders Management page."""
    return render_template("admin/orders.html", **_admin_context())


@admin_bp.route("/users")
def users():
    """Render Admin Users Management page."""
    return render_template("admin/users.html", **_admin_context())


@admin_bp.route("/rentals")
def rentals():
    """Render Admin Rentals Management page."""
    return render_template("admin/rentals.html", **_admin_context())
