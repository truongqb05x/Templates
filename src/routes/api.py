import json
import re
from datetime import datetime, timedelta
from uuid import uuid4
from flask import Blueprint, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from src.db import get_db
from src.db.models import (
    CartItem,
    Notification,
    Order,
    OrderItem,
    Rental,
    Review,
    Template,
    TopupTransaction,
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


def _format_vnd(amount: int) -> str:
    return f"{amount:,}₫".replace(",", ".")


def _calculate_plan_price(tpl: Template, plan_type: str, months: int) -> tuple[int, str, int]:
    if plan_type == "lifetime":
        return tpl.price_num, f"{tpl.title} (Mua vĩnh viễn)", 0
    valid_months = months if months in (1, 5, 9, 12) else 1
    monthly_base = max(99000, round(tpl.price_num * 0.12 / 1000) * 1000)
    disc_map = {1: 0, 5: 10, 9: 15, 12: 20}
    disc_pct = disc_map[valid_months]
    total = round((monthly_base * valid_months) * (100 - disc_pct) / 100 / 1000) * 1000
    return total, f"{tpl.title} (Thuê {valid_months} tháng)", valid_months


def _get_cart_owner() -> tuple[int | None, str | None]:
    user_id = session.get("user_id")
    if user_id:
        return int(user_id), None
    guest_token = session.get("guest_token")
    if not guest_token:
        guest_token = uuid4().hex
        session["guest_token"] = guest_token
    return None, guest_token


def _merge_guest_cart(db, user_id: int) -> None:
    guest_token = session.get("guest_token")
    if not guest_token:
        return
    guest_items = db.query(CartItem).filter(CartItem.guest_token == guest_token).all()
    for gi in guest_items:
        existing = (
            db.query(CartItem)
            .filter(
                CartItem.user_id == user_id,
                CartItem.title_snapshot == gi.title_snapshot,
                CartItem.plan_type == gi.plan_type,
                CartItem.months == gi.months,
            )
            .first()
        )
        if existing:
            existing.qty += gi.qty
            db.delete(gi)
        else:
            gi.user_id = user_id
            gi.guest_token = None


def _serialize_cart(db, user_id: int | None, guest_token: str | None) -> dict:
    q = db.query(CartItem)
    if user_id:
        q = q.filter(CartItem.user_id == user_id)
    else:
        q = q.filter(CartItem.guest_token == guest_token)
    rows = q.order_by(CartItem.id.asc()).all()
    items = []
    total_qty = 0
    total_amount = 0
    for r in rows:
        total_qty += r.qty
        total_amount += r.unit_price * r.qty
        icon = "💎"
        if r.template and r.template.icons_json:
            try:
                icons = json.loads(r.template.icons_json)
                if icons:
                    icon = icons[0]
            except Exception:
                pass
        items.append(
            {
                "id": r.id,
                "template_id": r.template_id,
                "title": r.title_snapshot,
                "plan_type": r.plan_type,
                "months": r.months,
                "unit_price": r.unit_price,
                "price": _format_vnd(r.unit_price),
                "qty": r.qty,
                "icon": icon,
            }
        )
    return {
        "ok": True,
        "items": items,
        "total_qty": total_qty,
        "total_amount": total_amount,
        "total_display": _format_vnd(total_amount),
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
        if not user or not check_password_hash(user.password_hash, password):
            return jsonify({"ok": False, "error": "Email hoặc mật khẩu không chính xác."}), 401

        _merge_guest_cart(db, user.id)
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
        _merge_guest_cart(db, user.id)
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


@api_bp.get("/cart")
def api_get_cart():
    user_id, guest_token = _get_cart_owner()
    with get_db() as db:
        return jsonify(_serialize_cart(db, user_id, guest_token))


@api_bp.post("/cart/add")
def api_add_to_cart():
    data = request.get_json(silent=True) or {}
    slug = (data.get("slug") or "").strip()
    plan_type = "lifetime" if data.get("plan_type") == "lifetime" else "monthly"
    months = int(data.get("months") or 1)
    user_id, guest_token = _get_cart_owner()

    with get_db() as db:
        tpl = db.query(Template).filter(Template.slug == slug).first()
        if not tpl:
            return jsonify({"ok": False, "error": "Không tìm thấy mẫu giao diện."}), 404

        unit_price, title_snapshot, valid_months = _calculate_plan_price(tpl, plan_type, months)
        q = db.query(CartItem).filter(
            CartItem.template_id == tpl.id,
            CartItem.plan_type == plan_type,
            CartItem.months == valid_months,
        )
        q = q.filter(CartItem.user_id == user_id) if user_id else q.filter(CartItem.guest_token == guest_token)
        existing = q.first()
        if existing:
            existing.qty += 1
        else:
            db.add(
                CartItem(
                    user_id=user_id,
                    guest_token=guest_token,
                    template_id=tpl.id,
                    title_snapshot=title_snapshot,
                    plan_type=plan_type,
                    months=valid_months,
                    unit_price=unit_price,
                    qty=1,
                )
            )
        db.flush()
        return jsonify(_serialize_cart(db, user_id, guest_token)), 201


@api_bp.post("/cart/update")
def api_update_cart_item():
    data = request.get_json(silent=True) or {}
    item_id = int(data.get("id") or 0)
    delta = int(data.get("delta") or 0)
    user_id, guest_token = _get_cart_owner()

    with get_db() as db:
        q = db.query(CartItem).filter(CartItem.id == item_id)
        q = q.filter(CartItem.user_id == user_id) if user_id else q.filter(CartItem.guest_token == guest_token)
        item = q.first()
        if not item:
            return jsonify({"ok": False, "error": "Không tìm thấy sản phẩm trong giỏ."}), 404
        next_qty = item.qty + delta
        if next_qty <= 0:
            db.delete(item)
        else:
            item.qty = next_qty
        db.flush()
        return jsonify(_serialize_cart(db, user_id, guest_token))


@api_bp.delete("/cart/item/<int:item_id>")
def api_delete_cart_item(item_id: int):
    user_id, guest_token = _get_cart_owner()
    with get_db() as db:
        q = db.query(CartItem).filter(CartItem.id == item_id)
        q = q.filter(CartItem.user_id == user_id) if user_id else q.filter(CartItem.guest_token == guest_token)
        item = q.first()
        if item:
            db.delete(item)
            db.flush()
        return jsonify(_serialize_cart(db, user_id, guest_token))


@api_bp.delete("/cart")
def api_clear_cart():
    user_id, guest_token = _get_cart_owner()
    with get_db() as db:
        q = db.query(CartItem)
        q = q.filter(CartItem.user_id == user_id) if user_id else q.filter(CartItem.guest_token == guest_token)
        q.delete()
        db.flush()
        return jsonify(_serialize_cart(db, user_id, guest_token))


@api_bp.post("/orders/checkout")
def api_checkout():
    data = request.get_json(silent=True) or {}
    with get_db() as db:
        user_id = session.get("user_id")
        user = db.get(User, user_id) if user_id else None
        if not user:
            return jsonify(
                {
                    "ok": False,
                    "require_auth": True,
                    "error": "Vui lòng đăng nhập để tiến hành thanh toán.",
                }
            ), 401

        _merge_guest_cart(db, user.id)
        cart_rows = db.query(CartItem).filter(CartItem.user_id == user.id).all()

        parsed_items = []
        if cart_rows:
            for cr in cart_rows:
                parsed_items.append(
                    (
                        cr.template_id,
                        cr.title_snapshot,
                        cr.plan_type,
                        cr.months,
                        cr.qty,
                        cr.unit_price,
                    )
                )
        else:
            for it in (data.get("items") or []):
                qty = max(1, int(it.get("qty") or 1))
                digits = "".join(ch for ch in str(it.get("price") or "") if ch.isdigit())
                unit_price = int(digits) if digits else 0
                title_str = it.get("title") or "Mã nguồn"
                is_monthly = "Thuê" in title_str
                parsed_items.append(
                    (None, title_str, "monthly" if is_monthly else "lifetime", 1 if is_monthly else 0, qty, unit_price)
                )

        if not parsed_items:
            return jsonify({"ok": False, "error": "Giỏ hàng trống."}), 400

        total_amount = sum(unit_price * qty for _, _, _, _, qty, unit_price in parsed_items)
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

        for tpl_id, title_str, plan_type, months, qty, unit_price in parsed_items:
            db.add(
                OrderItem(
                    order_id=order.id,
                    template_id=tpl_id,
                    title_snapshot=title_str,
                    plan_type=plan_type,
                    months=months,
                    qty=qty,
                    unit_price=unit_price,
                )
            )
            if tpl_id:
                tpl_obj = db.get(Template, tpl_id)
                if tpl_obj:
                    tpl_obj.downloads_count += qty
            if plan_type == "monthly":
                months_total = max(1, months)
                days_rem = months_total * 30
                expires_dt = datetime.now() + timedelta(days=days_rem)
                slug_part = f"site-{order.id}"
                if tpl_id:
                    tpl_obj = db.get(Template, tpl_id)
                    if tpl_obj:
                        slug_part = tpl_obj.slug.split("-")[0]
                db.add(
                    Rental(
                        user_id=user.id,
                        template_id=tpl_id,
                        title_snapshot=title_str,
                        domain=f"{slug_part}-{order.id}.codemarket.vn",
                        months_total=months_total,
                        days_remaining=days_rem,
                        expires_label=expires_dt.strftime("%d/%m/%Y"),
                        ssl_active=True,
                        status="Đang hoạt động",
                    )
                )

        for cr in cart_rows:
            db.delete(cr)

        db.add(
            Notification(
                user_id=user.id,
                title=f"Đơn hàng {code} thành công",
                description=f"Đã kích hoạt {len(parsed_items)} sản phẩm với tổng {_format_vnd(total_amount)}.",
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
    if not user_id:
        return jsonify({"ok": False, "error": "Chưa đăng nhập."}), 401

    with get_db() as db:
        user = db.get(User, user_id)
        if not user:
            return jsonify({"ok": False, "error": "Chưa đăng nhập."}), 401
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
        user = db.get(User, user_id) if user_id else None
        if not user:
            return jsonify({"ok": False, "error": "Chưa đăng nhập."}), 401
        user.name = name
        user.email = email
        user.phone = phone
        return jsonify({"ok": True, "user": _serialize_user(user)})


@api_bp.post("/topup")
def api_topup():
    data = request.get_json(silent=True) or {}
    try:
        amount = int(data.get("amount") or 0)
    except (TypeError, ValueError):
        amount = 0
    method = (data.get("method") or "VietQR").strip()
    if method not in ("VietQR", "MoMo", "ZaloPay"):
        method = "VietQR"
    if amount < 50000 or amount > 50000000:
        return jsonify({"ok": False, "error": "Số tiền nạp phải từ 50.000₫ đến 50.000.000₫."}), 400

    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"ok": False, "error": "Vui lòng đăng nhập để nạp tiền."}), 401

    with get_db() as db:
        user = db.get(User, user_id)
        if not user:
            return jsonify({"ok": False, "error": "Không tìm thấy tài khoản."}), 401

        code = f"#TOP-{int(datetime.now().timestamp()) % 100000:05d}"
        date_label = datetime.now().strftime("%d/%m/%Y")
        user.balance = (user.balance or 0) + amount
        tx = TopupTransaction(
            user_id=user.id,
            tx_code=code,
            amount=amount,
            method=method,
            status="Thành công",
            date_label=date_label,
        )
        db.add(tx)
        db.add(
            Notification(
                user_id=user.id,
                title=f"Nạp tiền thành công +{ _format_vnd(amount) }",
                description=f"Giao dịch {code} qua {method}. Số dư hiện tại: {_format_vnd(user.balance)}.",
                time_label="Vừa xong",
                is_read=False,
            )
        )
        db.flush()
        return jsonify(
            {
                "ok": True,
                "balance": user.balance,
                "balance_display": _format_vnd(user.balance),
                "transaction": {
                    "code": code,
                    "date": date_label,
                    "method": method,
                    "amount": _format_vnd(amount),
                    "status": "Thành công",
                },
            }
        ), 201


@api_bp.post("/topup/create")
def api_topup_create():
    data = request.get_json(silent=True) or {}
    try:
        amount = int(data.get("amount") or 0)
    except (TypeError, ValueError):
        amount = 0
    if amount < 50000 or amount > 50000000:
        return jsonify({"ok": False, "error": "Số tiền nạp phải từ 50.000₫ đến 50.000.000₫."}), 400

    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"ok": False, "error": "Vui lòng đăng nhập để nạp tiền."}), 401

    with get_db() as db:
        user = db.get(User, user_id)
        if not user:
            return jsonify({"ok": False, "error": "Không tìm thấy tài khoản."}), 401

        now = datetime.now()
        due = now + timedelta(days=2)
        code = f"INV{int(now.timestamp()) % 1000000:06d}"
        date_label = now.strftime("%d/%m/%Y")
        tx = TopupTransaction(
            user_id=user.id,
            tx_code=code,
            amount=amount,
            method="Chuyển khoản ngân hàng",
            status="Chưa thanh toán",
            date_label=date_label,
        )
        db.add(tx)
        db.flush()
        return jsonify(
            {
                "ok": True,
                "invoice": {
                    "code": code,
                    "amount": amount,
                    "amount_display": _format_vnd(amount),
                    "created_at": now.strftime("%H:%M:%S %d/%m/%Y"),
                    "due_at": due.strftime("%H:%M:%S %d/%m/%Y"),
                    "status": "Chưa thanh toán",
                },
            }
        ), 201


@api_bp.post("/topup/confirm")
def api_topup_confirm():
    data = request.get_json(silent=True) or {}
    code = (data.get("code") or "").strip()
    method = (data.get("method") or "Chuyển khoản ngân hàng").strip()
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"ok": False, "error": "Chưa đăng nhập."}), 401

    with get_db() as db:
        user = db.get(User, user_id)
        if not user:
            return jsonify({"ok": False, "error": "Không tìm thấy tài khoản."}), 401

        tx = (
            db.query(TopupTransaction)
            .filter(TopupTransaction.tx_code == code, TopupTransaction.user_id == user.id)
            .first()
        )
        if not tx:
            return jsonify({"ok": False, "error": "Không tìm thấy hóa đơn."}), 404

        if tx.status != "Thành công":
            tx.status = "Thành công"
            tx.method = method
            user.balance = (user.balance or 0) + tx.amount
            db.add(
                Notification(
                    user_id=user.id,
                    title=f"Nạp tiền thành công +{_format_vnd(tx.amount)}",
                    description=f"Hóa đơn {tx.tx_code} qua {method}. Số dư hiện tại: {_format_vnd(user.balance)}.",
                    time_label="Vừa xong",
                    is_read=False,
                )
            )
            db.flush()

        return jsonify(
            {
                "ok": True,
                "balance": user.balance,
                "balance_display": _format_vnd(user.balance),
                "transaction": {
                    "code": tx.tx_code,
                    "date": tx.date_label,
                    "method": tx.method,
                    "amount": _format_vnd(tx.amount),
                    "status": tx.status,
                },
            }
        )


@api_bp.post("/rentals/<int:rental_id>/renew")
def api_renew_rental(rental_id: int):
    data = request.get_json(silent=True) or {}
    try:
        months = int(data.get("months") or 1)
    except (TypeError, ValueError):
        months = 1
    if months not in (1, 5, 9, 12):
        months = 1

    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"ok": False, "error": "Vui lòng đăng nhập để gia hạn."}), 401

    with get_db() as db:
        user = db.get(User, user_id)
        if not user:
            return jsonify({"ok": False, "error": "Không tìm thấy tài khoản."}), 401

        rental = (
            db.query(Rental)
            .filter(Rental.id == rental_id, Rental.user_id == user.id)
            .first()
        )
        if not rental:
            return jsonify({"ok": False, "error": "Không tìm thấy gói thuê."}), 404

        if rental.template:
            renew_cost, _, valid_months = _calculate_plan_price(rental.template, "monthly", months)
        else:
            valid_months = months
            disc_map = {1: 0, 5: 10, 9: 15, 12: 20}
            renew_cost = round((149000 * valid_months) * (100 - disc_map[valid_months]) / 100 / 1000) * 1000

        if (user.balance or 0) < renew_cost:
            return jsonify(
                {
                    "ok": False,
                    "insufficient_balance": True,
                    "required": renew_cost,
                    "balance": user.balance or 0,
                    "error": f"Số dư ví không đủ (cần {_format_vnd(renew_cost)}, hiện có {_format_vnd(user.balance or 0)}).",
                }
            ), 400

        user.balance = (user.balance or 0) - renew_cost
        rental.months_total = (rental.months_total or 0) + valid_months
        rental.days_remaining = (rental.days_remaining or 0) + valid_months * 30
        try:
            base_dt = datetime.strptime(rental.expires_label, "%d/%m/%Y")
        except Exception:
            base_dt = datetime.now()
        new_exp_dt = base_dt + timedelta(days=valid_months * 30)
        rental.expires_label = new_exp_dt.strftime("%d/%m/%Y")
        rental.status = "Đang hoạt động"

        code = f"#RN-{int(datetime.now().timestamp()) % 100000:05d}"
        date_label = datetime.now().strftime("%d/%m/%Y")
        order = Order(
            order_code=code,
            user_id=user.id,
            total_amount=renew_cost,
            payment_method="Ví CodeMarket",
            status="Thành công",
            date_label=date_label,
        )
        db.add(order)
        db.flush()
        db.add(
            OrderItem(
                order_id=order.id,
                template_id=rental.template_id,
                title_snapshot=f"Gia hạn {rental.title_snapshot} (+{valid_months} tháng)",
                plan_type="monthly",
                months=valid_months,
                qty=1,
                unit_price=renew_cost,
            )
        )
        db.add(
            Notification(
                user_id=user.id,
                title=f"Gia hạn thành công +{valid_months} tháng",
                description=f"Dịch vụ {rental.domain} đã được gia hạn tới {rental.expires_label} ({_format_vnd(renew_cost)}).",
                time_label="Vừa xong",
                is_read=False,
            )
        )
        db.flush()

        return jsonify(
            {
                "ok": True,
                "order_code": code,
                "balance_display": _format_vnd(user.balance),
                "rental": {
                    "id": rental.id,
                    "months": rental.months_total,
                    "days_remaining": rental.days_remaining,
                    "expires": rental.expires_label,
                    "status": rental.status,
                },
            }
        )


@api_bp.post("/rentals/<int:rental_id>/domain")
def api_update_rental_domain(rental_id: int):
    data = request.get_json(silent=True) or {}
    domain = (data.get("domain") or "").strip().lower()
    if not domain or "." not in domain or " " in domain:
        return jsonify({"ok": False, "error": "Tên miền không hợp lệ."}), 400
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"ok": False, "error": "Chưa đăng nhập."}), 401

    with get_db() as db:
        rental = db.query(Rental).filter(Rental.id == rental_id, Rental.user_id == user_id).first()
        if not rental:
            return jsonify({"ok": False, "error": "Không tìm thấy dịch vụ."}), 404
        rental.domain = domain
        return jsonify({"ok": True, "domain": rental.domain, "admin_url": f"https://{rental.domain}/admin"})


@api_bp.post("/rentals/<int:rental_id>/auto-renew")
def api_toggle_rental_auto_renew(rental_id: int):
    user_id = session.get("user_id")
    if not user_id:
        return jsonify({"ok": False, "error": "Chưa đăng nhập."}), 401

    with get_db() as db:
        rental = db.query(Rental).filter(Rental.id == rental_id, Rental.user_id == user_id).first()
        if not rental:
            return jsonify({"ok": False, "error": "Không tìm thấy dịch vụ."}), 404
        rental.auto_renew = not bool(rental.auto_renew)
        return jsonify({"ok": True, "auto_renew": rental.auto_renew})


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
