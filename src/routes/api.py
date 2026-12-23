import json
import re
from datetime import datetime
from flask import Blueprint, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from src.db import get_db
from src.db.models import (
    Notification,
    Order,
    OrderItem,
    Rental,
    Review,
    Template,
    User,
)

api_bp = Blueprint("api", __name__, url_prefix="/api")


def _serialize_user(user: User) -> dict:
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "phone": user.phone,
        "role": user.role,
    }


@api_bp.post("/auth/login")
def api_login():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    if not email or not password:
        return jsonify({"ok": False, "error": "Vui lòng nhập đầy đủ email và mật khẩu."}), 400

    with get_db() as db:
        user = db.query(User).filter(User.email == email).first()
        if not user:
            # Auto-create demo account on first login for frictionless testing if not found
            user = User(
                name=email.split("@")[0],
                email=email,
                password_hash=generate_password_hash(password),
            )
            db.add(user)
            db.flush()
        elif not check_password_hash(user.password_hash, password):
            return jsonify({"ok": False, "error": "Mật khẩu không chính xác."}), 401

        session["user_id"] = user.id
        return jsonify({"ok": True, "user": _serialize_user(user)})


@api_bp.post("/auth/register")
def api_register():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    if not name or not email or len(password) < 6:
        return jsonify({"ok": False, "error": "Thông tin đăng ký chưa hợp lệ (mật khẩu >= 6 ký tự)."}), 400

    with get_db() as db:
        if db.query(User).filter(User.email == email).first():
            return jsonify({"ok": False, "error": "Email này đã được đăng ký."}), 409

        user = User(
            name=name,
            email=email,
            password_hash=generate_password_hash(password),
        )
        db.add(user)
        db.flush()
        db.add(
            Notification(
                user_id=user.id,
                title="Chào mừng đến CodeMarket VN",
                description="Tài khoản của bạn đã sẵn sàng để tải và quản lý mã nguồn.",
                time_label="Vừa xong",
                is_read=False,
            )
        )
        session["user_id"] = user.id
        return jsonify({"ok": True, "user": _serialize_user(user)}), 201


@api_bp.post("/auth/logout")
def api_logout():
    session.pop("user_id", None)
    return jsonify({"ok": True})


@api_bp.post("/auth/forgot")
def api_forgot():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    if not email:
        return jsonify({"ok": False, "error": "Vui lòng nhập email."}), 400
    return jsonify({"ok": True, "message": f"Đã gửi liên kết khôi phục mật khẩu tới {email}."})


@api_bp.post("/reviews")
def api_create_review():
    data = request.get_json(silent=True) or {}
    slug = (data.get("slug") or "").strip()
    comment = (data.get("comment") or "").strip()
    rating = max(1, min(5, int(data.get("rating") or 5)))
    if not slug or not comment:
        return jsonify({"ok": False, "error": "Thiếu nội dung đánh giá."}), 400

    with get_db() as db:
        tpl = db.query(Template).filter(Template.slug == slug).first()
        if not tpl:
            return jsonify({"ok": False, "error": "Không tìm thấy mẫu."}), 404

        user_id = session.get("user_id")
        user = db.get(User, user_id) if user_id else None
        author_name = user.name if user else "Khách hàng"

        rev = Review(
            template_id=tpl.id,
            author_name=author_name,
            rating=rating,
            comment=comment,
            date_label="Vừa xong",
            is_verified=bool(user),
        )
        db.add(rev)
        tpl.reviews_count += 1
        db.flush()
        return jsonify(
            {
                "ok": True,
                "review": {
                    "author_name": rev.author_name,
                    "rating": rev.rating,
                    "comment": rev.comment,
                    "date_label": rev.date_label,
                    "is_verified": rev.is_verified,
                },
                "reviews_count": tpl.reviews_count,
            }
        ), 201


@api_bp.post("/orders/checkout")
def api_checkout():
    data = request.get_json(silent=True) or {}
    items = data.get("items") or []
    if not items:
        return jsonify({"ok": False, "error": "Giỏ hàng trống."}), 400

    with get_db() as db:
        user_id = session.get("user_id")
        user = db.get(User, user_id) if user_id else db.query(User).first()
        if not user:
            return jsonify({"ok": False, "error": "Không tìm thấy tài khoản."}), 400

        total_amount = 0
        parsed_items = []
        for it in items:
            qty = max(1, int(it.get("qty") or 1))
            digits = "".join(ch for ch in str(it.get("price") or "") if ch.isdigit())
            unit_price = int(digits) if digits else 0
            total_amount += unit_price * qty
            parsed_items.append((it.get("title") or "Mã nguồn", qty, unit_price))

        code = f"#CM-{int(datetime.now().timestamp()) % 10000:04d}"
        order = Order(
            order_code=code,
            user_id=user.id,
            total_amount=total_amount,
            payment_method="VietQR",
            status="Thành công",
            date_label=datetime.now().strftime("%d/%m/%Y"),
        )
        db.add(order)
        db.flush()

        for title_str, qty, unit_price in parsed_items:
            is_monthly = "Thuê" in title_str
            db.add(
                OrderItem(
                    order_id=order.id,
                    title_snapshot=title_str,
                    plan_type="monthly" if is_monthly else "lifetime",
                    qty=qty,
                    unit_price=unit_price,
                )
            )
            if is_monthly:
                db.add(
                    Rental(
                        user_id=user.id,
                        title_snapshot=title_str,
                        domain="client-site.codemarket.vn",
                        months_total=1,
                        days_remaining=30,
                        expires_label="24/01/2027",
                        ssl_active=True,
                        status="Đang hoạt động",
                    )
                )

        db.add(
            Notification(
                user_id=user.id,
                title=f"Đơn hàng {code} thành công",
                description=f"Đã kích hoạt {len(parsed_items)} sản phẩm với tổng {total_amount:,}₫.".replace(",", "."),
                time_label="Vừa xong",
                is_read=False,
            )
        )
        return jsonify({"ok": True, "order_code": code, "total_amount": total_amount}), 201


@api_bp.post("/notifications/read")
def api_mark_notifs_read():
    data = request.get_json(silent=True) or {}
    notif_id = data.get("id")
    user_id = session.get("user_id")

    with get_db() as db:
        user = db.get(User, user_id) if user_id else db.query(User).first()
        if not user:
            return jsonify({"ok": True})
        q = db.query(Notification).filter(Notification.user_id == user.id)
        if notif_id:
            q = q.filter(Notification.id == int(notif_id))
        q.update({"is_read": True})
        return jsonify({"ok": True})


@api_bp.post("/profile")
def api_update_profile():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    phone = (data.get("phone") or "").strip()
    if not name or not email:
        return jsonify({"ok": False, "error": "Họ tên và email không được để trống."}), 400

    with get_db() as db:
        user_id = session.get("user_id")
        user = db.get(User, user_id) if user_id else db.query(User).first()
        if not user:
            return jsonify({"ok": False, "error": "Chưa đăng nhập."}), 401
        user.name = name
        user.email = email
        user.phone = phone
        return jsonify({"ok": True, "user": _serialize_user(user)})


_ADMIN_CATEGORY_LABELS = {
    "cake": "Bánh sinh nhật",
    "nail": "Nail & Làm đẹp",
    "tutor": "Gia sư",
    "coffee": "Quán Cà phê",
    "spa": "Spa & Thẩm mỹ",
    "fashion": "Thời trang",
}


def _get_admin_from_session(db):
    user_id = session.get("user_id")
    if not user_id:
        return None
    user = db.get(User, user_id)
    if not user or user.role != "admin":
        return None
    return user


def _make_slug(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug or f"template-{int(datetime.utcnow().timestamp())}"


@api_bp.post("/admin/templates")
def api_admin_create_template():
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    brand = (data.get("brand") or "").strip()
    category = (data.get("category") or "cake").strip()
    price_num = int(data.get("price") or 1200000)
    if not title or not brand:
        return jsonify({"ok": False, "error": "Thiếu tên mẫu hoặc thương hiệu."}), 400

    with get_db() as db:
        if not _get_admin_from_session(db):
            return jsonify({"ok": False, "error": "Không có quyền truy cập."}), 403

        base_slug = _make_slug(title)
        slug = base_slug
        idx = 2
        while db.query(Template).filter(Template.slug == slug).first():
            slug = f"{base_slug}-{idx}"
            idx += 1

        price_display = f"{price_num:,}".replace(",", ".") + "₫"
        old_price_display = f"{int(price_num * 1.25):,}".replace(",", ".") + "₫"

        tpl = Template(
            slug=slug,
            category=category,
            category_label=_ADMIN_CATEGORY_LABELS.get(category, "Website"),
            title=title,
            brand=brand,
            badge="Mới",
            brand_color="#4F46E5",
            title_color="#111827",
            hero_bg="linear-gradient(135deg, #EEF2FF 0%, #E0E7FF 100%)",
            box_bg="#F8FAFC",
            theme_class=f"theme-{category}",
            preview_title=title,
            preview_sub=f"Giải pháp website chuyên nghiệp cho {brand}",
            icons_json=json.dumps(["🚀", "✨", "💎", "📱"]),
            tech_json=json.dumps(["HTML5/CSS3", "Tailwind CSS", "Responsive"]),
            price_num=price_num,
            price_display=price_display,
            old_price_display=old_price_display,
            discount_display="-20%",
        )
        db.add(tpl)
        db.flush()
        return jsonify({"ok": True, "template": {"id": tpl.id, "slug": tpl.slug, "title": tpl.title}}), 201


@api_bp.delete("/admin/templates/<int:tpl_id>")
def api_admin_delete_template(tpl_id: int):
    with get_db() as db:
        if not _get_admin_from_session(db):
            return jsonify({"ok": False, "error": "Không có quyền truy cập."}), 403
        tpl = db.get(Template, tpl_id)
        if not tpl:
            return jsonify({"ok": False, "error": "Không tìm thấy mẫu."}), 404
        db.delete(tpl)
        return jsonify({"ok": True})


@api_bp.post("/admin/orders/<int:order_id>/status")
def api_admin_toggle_order_status(order_id: int):
    with get_db() as db:
        if not _get_admin_from_session(db):
            return jsonify({"ok": False, "error": "Không có quyền truy cập."}), 403
        order = db.get(Order, order_id)
        if not order:
            return jsonify({"ok": False, "error": "Không tìm thấy đơn hàng."}), 404
        order.status = "Đang xử lý" if order.status == "Thành công" else "Thành công"
        return jsonify({"ok": True, "status": order.status})


@api_bp.post("/admin/users/<int:user_id>/role")
def api_admin_toggle_user_role(user_id: int):
    with get_db() as db:
        admin = _get_admin_from_session(db)
        if not admin:
            return jsonify({"ok": False, "error": "Không có quyền truy cập."}), 403
        user = db.get(User, user_id)
        if not user:
            return jsonify({"ok": False, "error": "Không tìm thấy người dùng."}), 404
        if user.id == admin.id:
            return jsonify({"ok": False, "error": "Không thể tự thay đổi quyền của chính mình."}), 400
        user.role = "admin" if user.role != "admin" else "member"
        return jsonify({"ok": True, "role": user.role})
