from datetime import datetime, timezone
from flask import Blueprint, jsonify, redirect, render_template, request, session
from sqlalchemy import func
from werkzeug.security import check_password_hash, generate_password_hash

from src.db import get_db
from src.db.models import (
    ShopAccount,
    ShopActivityLog,
    ShopBalanceHistory,
    ShopBank,
    ShopCategory,
    ShopDeposit,
    ShopOrder,
    ShopOrderItem,
    ShopProduct,
    ShopSetting,
    ShopUser,
)

shopaccount_bp = Blueprint("shopaccount", __name__, url_prefix="/demo/shopaccount")

DEFAULT_SHOP_SETTINGS = {
    "site_name": "Clonegiare.shop",
    "site_tagline": "clone facebook",
    "site_title": "Clonegiare.shop - Shop Bán Acc Facebook, Via, Clone, BM",
    "site_description": "Hệ thống bán nguyên liệu ADS tự động, uy tín, giá rẻ...",
    "logo_url": "",
    "favicon_url": "/static/demos/shopaccount/img/logo.png",
    "topbar_welcome": "Chào mừng bạn đến với website CLONEGIARE.SHOP",
    "hotline": "0944679111",
    "email": "support@clonegiare.shop",
    "address": "Hà Nội, Việt Nam",
    "zalo_url": "https://zalo.me/0944679111",
    "copyright_name": "VUCLONE",
    "copyright_url": "https://vuclone.com/#",
}


def _load_shop_settings(db) -> dict[str, str]:
    cfg = dict(DEFAULT_SHOP_SETTINGS)
    try:
        rows = db.query(ShopSetting).all()
        for r in rows:
            if r.key in cfg:
                cfg[r.key] = r.value or ""
    except Exception:
        pass
    return cfg


@shopaccount_bp.context_processor
def inject_shop_settings():
    with get_db() as db:
        return {"shop_cfg": _load_shop_settings(db)}


def _get_shop_user(db):
    uid = session.get("shop_user_id")
    if uid:
        u = db.get(ShopUser, uid)
        if u:
            return u
    return None


def _require_shop_user(db):
    u = _get_shop_user(db)
    if not u:
        return None
    return u


def _log_activity(db, user_id: int | None, action: str) -> None:
    db.add(
        ShopActivityLog(
            user_id=user_id,
            action=action,
            ip_address=request.remote_addr or "127.0.0.1",
        )
    )


# ================= PUBLIC & AUTH PAGES =================
@shopaccount_bp.route("")
@shopaccount_bp.route("/")
@shopaccount_bp.route("/category/<slug>")
def index(slug=None):
    seo_data = {
        "title": "Clonegiare.shop - Shop Bán Acc Facebook, Via, Clone, BM (Demo)",
        "description": "Hệ thống demo bán tài khoản Facebook, Via cổ, Clone, BM quảng cáo tích hợp trên CodeMarket VN.",
        "keywords": "mua via facebook, mua clone facebook, mua bm, shop acc fb",
        "url": request.url,
        "image": "/static/demos/shopaccount/img/logo.png",
    }
    if slug:
        with get_db() as db:
            cat = db.query(ShopCategory).filter(ShopCategory.slug == slug).first()
            if cat:
                seo_data["title"] = f"Mua {cat.name} - Demo ShopAccount"
                if cat.description:
                    seo_data["description"] = cat.description
    return render_template("demos/shopaccount/pages/index.html", seo=seo_data)


def _generate_api_key() -> str:
    import secrets
    return secrets.token_hex(24) + secrets.token_urlsafe(12)[:16]


def _mask_api_key(key: str) -> str:
    if not key or len(key) <= 10:
        return key or ""
    return key[:4] + ("*" * (len(key) - 8)) + key[-4:]


def _ensure_user_api_key(db, user: ShopUser) -> str:
    if not user.api_key:
        user.api_key = _generate_api_key()
        db.flush()
    return user.api_key


def _auth_by_api_key(db):
    data = request.get_json(silent=True) or {}
    key = (
        request.args.get("api_key")
        or request.form.get("api_key")
        or data.get("api_key")
        or ""
    ).strip()
    if not key:
        return None, (jsonify({"status": "error", "msg": "Thiếu tham số api_key"}), 401)
    user = db.query(ShopUser).filter(ShopUser.api_key == key).first()
    if not user:
        return None, (jsonify({"status": "error", "msg": "API Key không hợp lệ"}), 401)
    if user.status == "banned":
        return None, (jsonify({"status": "error", "msg": "Tài khoản đã bị khóa"}), 403)
    wl_raw = (user.ip_whitelist or "").strip()
    if wl_raw:
        allowed = {line.strip() for line in wl_raw.splitlines() if line.strip()}
        client_ip = (request.headers.get("X-Forwarded-For") or request.remote_addr or "").split(",")[0].strip()
        if client_ip not in allowed:
            return None, (jsonify({"status": "error", "msg": f"IP {client_ip} không nằm trong danh sách Whitelist"}), 403)
    return user, None


@shopaccount_bp.route("/api")
def api_page():
    demo_fallback = "83a176cd136bb1b1223004b059e9ce76QqeJ7YnZOaThgfAvIsibVzF951PdWp6X"
    with get_db() as db:
        u = _get_shop_user(db)
        if u:
            key = _ensure_user_api_key(db, u)
            ip_wl = u.ip_whitelist or ""
            logged_in = True
        else:
            key = demo_fallback
            ip_wl = ""
            logged_in = False
    return render_template(
        "demos/shopaccount/pages/api.html",
        api_key=key,
        masked_api_key=_mask_api_key(key),
        ip_whitelist=ip_wl,
        base_url=request.host_url,
        is_logged_in=logged_in,
    )


@shopaccount_bp.route("/blog")
def blog():
    return render_template("demos/shopaccount/pages/blog.html")


@shopaccount_bp.route("/support")
def support():
    return render_template("demos/shopaccount/pages/support.html")


@shopaccount_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return render_template("demos/shopaccount/pages/login.html", initial_tab="login")

    data = request.get_json(silent=True) or request.form or {}
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""
    if not username or not password:
        return jsonify({"success": False, "message": "Vui lòng nhập tài khoản và mật khẩu."}), 400

    with get_db() as db:
        user = (
            db.query(ShopUser)
            .filter((ShopUser.username == username) | (ShopUser.email == username))
            .first()
        )
        if not user or not check_password_hash(user.password_hash, password):
            return jsonify({"success": False, "message": "Tài khoản hoặc mật khẩu không đúng."}), 401
        if user.status == "banned":
            return jsonify({"success": False, "message": "Tài khoản đã bị khóa."}), 403
        session["shop_user_id"] = user.id
        _log_activity(db, user.id, "Đăng nhập hệ thống demo")
        return jsonify({"success": True, "message": "Đăng nhập thành công!", "redirect": "/demo/shopaccount"})


@shopaccount_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        return render_template("demos/shopaccount/pages/login.html", initial_tab="register")
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    if not username or not email or len(password) < 6:
        return jsonify({"success": False, "message": "Thông tin chưa hợp lệ (mật khẩu >= 6 ký tự)."}), 400

    with get_db() as db:
        if db.query(ShopUser).filter((ShopUser.username == username) | (ShopUser.email == email)).first():
            return jsonify({"success": False, "message": "Tên đăng nhập hoặc email đã tồn tại."}), 409
        user = ShopUser(
            username=username,
            email=email,
            password_hash=generate_password_hash(password),
            balance=1000000,
            role="user",
            status="active",
            api_key=_generate_api_key(),
        )
        db.add(user)
        db.flush()
        session["shop_user_id"] = user.id
        _log_activity(db, user.id, "Đăng ký tài khoản mới (tặng 1.000.000đ trải nghiệm demo)")
        return jsonify({"success": True, "message": "Đăng ký thành công!", "redirect": "/demo/shopaccount"}), 201


@shopaccount_bp.route("/forgot-password", methods=["GET"])
def forgot_password():
    return render_template("demos/shopaccount/pages/login.html", initial_tab="forgot")


@shopaccount_bp.route("/logout")
def logout():
    session.pop("shop_user_id", None)
    return redirect("/demo/shopaccount")


@shopaccount_bp.route("/profile")
def profile():
    if not session.get("shop_user_id"):
        return redirect("/demo/shopaccount/login")
    return render_template("demos/shopaccount/pages/profile.html")


@shopaccount_bp.route("/product-orders/")
@shopaccount_bp.route("/product-orders")
def product_orders():
    if not session.get("shop_user_id"):
        return redirect("/demo/shopaccount/login")
    return render_template("demos/shopaccount/pages/history.html")


@shopaccount_bp.route("/history")
def history():
    if not session.get("shop_user_id"):
        return redirect("/demo/shopaccount/login")
    tab = request.args.get("tab")
    if not tab or tab == "order-history":
        return redirect("/demo/shopaccount/product-orders/", code=301)
    return render_template("demos/shopaccount/pages/history.html")


@shopaccount_bp.route("/deposit")
def deposit():
    if not session.get("shop_user_id"):
        return redirect("/demo/shopaccount/login")
    return render_template("demos/shopaccount/pages/nap-tien.html")


@shopaccount_bp.route("/order/<order_code>")
def order_details(order_code):
    if not session.get("shop_user_id"):
        return redirect("/demo/shopaccount/login")
    return render_template("demos/shopaccount/pages/order-details.html")


@shopaccount_bp.route("/product/<slug_or_id>")
def product_detail(slug_or_id: str):
    from flask import abort
    with get_db() as db:
        if slug_or_id.isdigit():
            prod = db.get(ShopProduct, int(slug_or_id))
            if not prod or prod.status != "active":
                abort(404)
            if prod.slug:
                return redirect(f"/demo/shopaccount/product/{prod.slug}", code=301)
        else:
            prod = db.query(ShopProduct).filter(ShopProduct.slug == slug_or_id, ShopProduct.status == "active").first()
            if not prod:
                abort(404)
        stock = (
            db.query(ShopAccount)
            .filter(ShopAccount.product_id == prod.id, ShopAccount.status == "live")
            .count()
        )
        u = _get_shop_user(db)
        aff_id = u.id if u else 140
        api_key = _ensure_user_api_key(db, u) if u else "83a176cd136bb1b1223004b059e9ce76QqeJ7YnZOaThgfAvIsibVzF951PdWp6X"
        prod_ctx = {
            "id": prod.id,
            "slug": prod.slug or str(prod.id),
            "name": prod.name,
            "description": prod.description,
            "price": prod.price,
            "price_display": f"{prod.price:,}".replace(",", ".") + "đ",
            "stock": stock,
            "category_name": prod.category.name if prod.category else "Tài khoản",
            "icon": prod.category.icon if prod.category else "fab fa-facebook-f",
        }
    return render_template(
        "demos/shopaccount/pages/product-detail.html",
        prod=prod_ctx,
        api_key=api_key,
        aff_id=aff_id,
        base_url=request.host_url,
    )


# ================= STOREFRONT JSON APIS =================
@shopaccount_bp.get("/api/user/status")
def api_user_status():
    with get_db() as db:
        u = _get_shop_user(db)
        if not u:
            return jsonify({"logged_in": False})
        return jsonify(
            {
                "logged_in": True,
                "id": u.id,
                "username": u.username,
                "email": u.email,
                "balance": float(u.balance or 0),
                "role": u.role,
            }
        )


@shopaccount_bp.get("/api/user/profile")
def api_user_profile():
    with get_db() as db:
        u = _require_shop_user(db)
        if not u:
            return jsonify({"success": False, "message": "Chưa đăng nhập"}), 401
        total_orders = db.query(ShopOrder).filter(ShopOrder.user_id == u.id).count()
        total_spent = db.query(func.coalesce(func.sum(ShopOrder.total_amount), 0)).filter(ShopOrder.user_id == u.id).scalar()
        total_deposited = (
            db.query(func.coalesce(func.sum(ShopDeposit.amount), 0))
            .filter(ShopDeposit.user_id == u.id, ShopDeposit.status == "completed")
            .scalar()
        )
        return jsonify(
            {
                "success": True,
                "user": {
                    "id": u.id,
                    "username": u.username,
                    "email": u.email,
                    "balance": float(u.balance or 0),
                    "role": u.role,
                    "created_at": u.created_at.strftime("%d/%m/%Y"),
                    "total_orders": total_orders,
                    "total_spent": float(total_spent or 0),
                    "total_deposited": float(total_deposited or 0),
                },
            }
        )


@shopaccount_bp.post("/api/user/update-profile")
def api_user_update_profile():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    with get_db() as db:
        u = _require_shop_user(db)
        if not u:
            return jsonify({"success": False, "message": "Chưa đăng nhập"}), 401
        if email:
            u.email = email
        _log_activity(db, u.id, "Cập nhật thông tin hồ sơ")
        return jsonify({"success": True, "message": "Đã cập nhật hồ sơ."})


@shopaccount_bp.post("/api/user/change-password")
def api_user_change_password():
    data = request.get_json(silent=True) or {}
    old_pw = data.get("old_password") or ""
    new_pw = data.get("new_password") or ""
    if len(new_pw) < 6:
        return jsonify({"success": False, "message": "Mật khẩu mới tối thiểu 6 ký tự."}), 400
    with get_db() as db:
        u = _require_shop_user(db)
        if not u:
            return jsonify({"success": False, "message": "Chưa đăng nhập"}), 401
        if not check_password_hash(u.password_hash, old_pw):
            return jsonify({"success": False, "message": "Mật khẩu hiện tại không đúng."}), 400
        u.password_hash = generate_password_hash(new_pw)
        return jsonify({"success": True, "message": "Đổi mật khẩu thành công."})


@shopaccount_bp.get("/api/categories")
def api_categories():
    with get_db() as db:
        cats = db.query(ShopCategory).filter(ShopCategory.status == "active").all()
        return jsonify(
            [
                {
                    "id": c.id,
                    "slug": c.slug,
                    "name": c.name,
                    "description": c.description,
                    "icon": c.icon,
                }
                for c in cats
            ]
        )


@shopaccount_bp.get("/api/products")
def api_products():
    with get_db() as db:
        prods = db.query(ShopProduct).filter(ShopProduct.status == "active").all()
        result = []
        for p in prods:
            stock = (
                db.query(ShopAccount)
                .filter(ShopAccount.product_id == p.id, ShopAccount.status == "live")
                .count()
            )
            result.append(
                {
                    "id": p.id,
                    "slug": p.slug or str(p.id),
                    "category_id": p.category_id,
                    "category_name": p.category.name if p.category else "",
                    "name": p.name,
                    "description": p.description,
                    "price": float(p.price),
                    "stock": stock,
                }
            )
        return jsonify(result)


@shopaccount_bp.post("/api/purchase")
def api_purchase():
    data = request.get_json(silent=True) or {}
    product_id = int(data.get("product_id") or 0)
    quantity = max(1, int(data.get("quantity") or 1))

    with get_db() as db:
        u = _require_shop_user(db)
        if not u:
            return jsonify({"success": False, "message": "Vui lòng đăng nhập để mua tài khoản."}), 401

        prod = db.get(ShopProduct, product_id)
        if not prod or prod.status != "active":
            return jsonify({"success": False, "message": "Sản phẩm không tồn tại."}), 404

        live_accs = (
            db.query(ShopAccount)
            .filter(ShopAccount.product_id == prod.id, ShopAccount.status == "live")
            .limit(quantity)
            .all()
        )
        if len(live_accs) < quantity:
            return jsonify({"success": False, "message": f"Kho chỉ còn {len(live_accs)} tài khoản."}), 400

        total = prod.price * quantity
        if (u.balance or 0) < total:
            return jsonify({"success": False, "message": "Số dư không đủ, vui lòng nạp thêm tiền."}), 400

        before_bal = u.balance or 0
        u.balance = before_bal - total
        code = f"ORD{int(datetime.now().timestamp()) % 1000000:06d}"
        order = ShopOrder(
            order_code=code,
            user_id=u.id,
            product_name=prod.name,
            total_amount=total,
            quantity=quantity,
        )
        db.add(order)
        db.flush()

        now = datetime.now(timezone.utc)
        accounts_out = []
        for acc in live_accs:
            acc.status = "sold"
            acc.sold_at = now
            db.add(ShopOrderItem(order_id=order.id, account_id=acc.id, purchase_price=prod.price))
            accounts_out.append(acc.content)

        db.add(
            ShopBalanceHistory(
                user_id=u.id,
                amount_before=before_bal,
                amount_change=-total,
                amount_after=u.balance,
                type="purchase",
                description=f"Mua {quantity}x {prod.name} ({code})",
            )
        )
        _log_activity(db, u.id, f"Mua đơn {code}: {quantity}x {prod.name}")
        db.flush()
        return jsonify(
            {
                "success": True,
                "message": "Mua tài khoản thành công!",
                "order_code": code,
                "new_balance": float(u.balance),
                "accounts": accounts_out,
            }
        )


@shopaccount_bp.get("/api/orders")
def api_orders():
    with get_db() as db:
        u = _require_shop_user(db)
        if not u:
            return jsonify({"success": False, "orders": []}), 401
        rows = db.query(ShopOrder).filter(ShopOrder.user_id == u.id).order_by(ShopOrder.id.desc()).all()
        return jsonify(
            {
                "success": True,
                "orders": [
                    {
                        "id": o.id,
                        "order_code": o.order_code,
                        "product_name": o.product_name,
                        "quantity": o.quantity,
                        "total_amount": float(o.total_amount),
                        "created_at": o.created_at.strftime("%H:%M %d/%m/%Y"),
                    }
                    for o in rows
                ],
            }
        )


@shopaccount_bp.get("/api/order/<order_code>")
def api_order_detail(order_code: str):
    with get_db() as db:
        u = _require_shop_user(db)
        if not u:
            return jsonify({"success": False, "message": "Chưa đăng nhập"}), 401
        order = db.query(ShopOrder).filter(ShopOrder.order_code == order_code, ShopOrder.user_id == u.id).first()
        if not order:
            return jsonify({"success": False, "message": "Không tìm thấy đơn hàng."}), 404
        items = (
            db.query(ShopAccount.content)
            .join(ShopOrderItem, ShopOrderItem.account_id == ShopAccount.id)
            .filter(ShopOrderItem.order_id == order.id)
            .all()
        )
        return jsonify(
            {
                "success": True,
                "order": {
                    "order_code": order.order_code,
                    "product_name": order.product_name,
                    "quantity": order.quantity,
                    "total_amount": float(order.total_amount),
                    "created_at": order.created_at.strftime("%H:%M %d/%m/%Y"),
                    "accounts": [row[0] for row in items],
                },
            }
        )


@shopaccount_bp.get("/api/activity-logs")
def api_activity_logs():
    with get_db() as db:
        u = _require_shop_user(db)
        if not u:
            return jsonify({"success": False, "logs": []}), 401
        rows = db.query(ShopActivityLog).filter(ShopActivityLog.user_id == u.id).order_by(ShopActivityLog.id.desc()).limit(30).all()
        return jsonify(
            {
                "success": True,
                "logs": [
                    {
                        "action": r.action,
                        "ip_address": r.ip_address,
                        "created_at": r.created_at.strftime("%H:%M %d/%m/%Y"),
                    }
                    for r in rows
                ],
            }
        )


@shopaccount_bp.get("/api/balance-history")
def api_balance_history():
    with get_db() as db:
        u = _require_shop_user(db)
        if not u:
            return jsonify({"success": False, "history": []}), 401
        rows = db.query(ShopBalanceHistory).filter(ShopBalanceHistory.user_id == u.id).order_by(ShopBalanceHistory.id.desc()).limit(30).all()
        return jsonify(
            {
                "success": True,
                "history": [
                    {
                        "amount_before": float(r.amount_before),
                        "amount_change": float(r.amount_change),
                        "amount_after": float(r.amount_after),
                        "type": r.type,
                        "description": r.description,
                        "created_at": r.created_at.strftime("%H:%M %d/%m/%Y"),
                    }
                    for r in rows
                ],
            }
        )


@shopaccount_bp.get("/api/bank/active")
def api_bank_active():
    with get_db() as db:
        bank = db.query(ShopBank).filter(ShopBank.status == "active").first()
        if not bank:
            return jsonify({"success": False}), 404
        return jsonify(
            {
                "success": True,
                "bank": {
                    "bank_name": bank.bank_name,
                    "account_number": bank.account_number,
                    "account_name": bank.account_name,
                },
            }
        )


@shopaccount_bp.get("/api/public-activity")
def api_public_activity():
    def _time_ago(dt: datetime) -> str:
        now = datetime.now(timezone.utc)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        mins = max(1, int((now - dt).total_seconds() // 60))
        if mins < 60:
            return f"{mins} phút trước"
        hours = mins // 60
        if hours < 24:
            return f"{hours} tiếng trước"
        return f"{hours // 24} ngày trước"

    with get_db() as db:
        order_rows = db.query(ShopOrder).order_by(ShopOrder.id.desc()).limit(10).all()
        dep_rows = db.query(ShopDeposit).filter(ShopDeposit.amount > 0).order_by(ShopDeposit.id.desc()).limit(10).all()

        orders_out = [
            {
                "guest": "...{khách}",
                "qty": o.quantity,
                "product": o.product_name,
                "price": f"{o.total_amount:,}".replace(",", ".") + "đ",
                "time_ago": _time_ago(o.created_at),
            }
            for o in order_rows
        ]
        deposits_out = [
            {
                "guest": "...{khách}",
                "amount": f"{d.amount:,}".replace(",", ".") + "đ",
                "method": "ACB" if d.method == "bank" else d.method.upper(),
                "time_ago": _time_ago(d.created_at),
            }
            for d in dep_rows
        ]

        if not orders_out:
            orders_out = [
                {"guest": "...{khách}", "qty": 5, "product": "Via Việt Cổ 2018-2020 (XMDT + 2FA)", "price": "225.000đ", "time_ago": "4 phút trước"},
                {"guest": "...{khách}", "qty": 10, "product": "Clone Việt New Full Cookie + 2FA", "price": "80.000đ", "time_ago": "11 phút trước"},
                {"guest": "...{khách}", "qty": 2, "product": "BM350 New Chưa Tạo TKQC", "price": "190.000đ", "time_ago": "18 phút trước"},
                {"guest": "...{khách}", "qty": 1, "product": "Via Phi Kháng 902 Limit 5M8", "price": "120.000đ", "time_ago": "25 phút trước"},
                {"guest": "...{khách}", "qty": 3, "product": "Clone Ngoại IP US Có Avatar", "price": "36.000đ", "time_ago": "32 phút trước"},
            ]
        if not deposits_out:
            deposits_out = [
                {"guest": "...{khách}", "amount": "50.000đ", "method": "ACB", "time_ago": "3 tiếng trước"},
                {"guest": "...{khách}", "amount": "100.000đ", "method": "VCB", "time_ago": "5 tiếng trước"},
                {"guest": "...{khách}", "amount": "200.000đ", "method": "ACB", "time_ago": "6 tiếng trước"},
                {"guest": "...{khách}", "amount": "500.000đ", "method": "MOMO", "time_ago": "8 tiếng trước"},
                {"guest": "...{khách}", "amount": "150.000đ", "method": "ACB", "time_ago": "9 tiếng trước"},
            ]

        return jsonify({"orders": orders_out, "deposits": deposits_out})


@shopaccount_bp.get("/api/deposits")
def api_deposits():
    with get_db() as db:
        u = _require_shop_user(db)
        if not u:
            return jsonify({"success": False, "deposits": []}), 401
        rows = db.query(ShopDeposit).filter(ShopDeposit.user_id == u.id).order_by(ShopDeposit.id.desc()).limit(20).all()
        return jsonify(
            {
                "success": True,
                "deposits": [
                    {
                        "id": d.id,
                        "amount": float(d.amount),
                        "method": d.method,
                        "transaction_id": d.transaction_id,
                        "status": d.status,
                        "created_at": d.created_at.strftime("%H:%M %d/%m/%Y"),
                    }
                    for d in rows
                ],
            }
        )


@shopaccount_bp.post("/api/deposits/generate")
def api_deposits_generate():
    with get_db() as db:
        u = _require_shop_user(db)
        if not u:
            return jsonify({"success": False, "message": "Chưa đăng nhập"}), 401
        tx_code = f"NAP{u.id}{int(datetime.now().timestamp()) % 10000:04d}"
        db.add(ShopDeposit(user_id=u.id, amount=0, method="bank", transaction_id=tx_code, status="pending"))
        db.flush()
        return jsonify({"success": True, "code": tx_code})


@shopaccount_bp.get("/api/deposits/check-code")
def api_deposits_check():
    code = (request.args.get("code") or "").strip()
    with get_db() as db:
        u = _require_shop_user(db)
        if not u:
            return jsonify({"success": False}), 401
        dep = db.query(ShopDeposit).filter(ShopDeposit.transaction_id == code, ShopDeposit.user_id == u.id).first()
        if not dep:
            return jsonify({"success": False, "status": "not_found"})
        return jsonify({"success": True, "status": dep.status, "amount": float(dep.amount)})


# ================= PUBLIC INTEGRATION API V1 =================
@shopaccount_bp.post("/api/key/regenerate")
def api_key_regenerate():
    with get_db() as db:
        u = _require_shop_user(db)
        if not u:
            return jsonify({"success": False, "message": "Vui lòng đăng nhập để đổi API Key."}), 401
        u.api_key = _generate_api_key()
        db.flush()
        _log_activity(db, u.id, "Làm mới API Key")
        return jsonify({
            "success": True,
            "api_key": u.api_key,
            "masked_api_key": _mask_api_key(u.api_key),
        })


@shopaccount_bp.post("/api/key/whitelist")
def api_key_whitelist():
    data = request.get_json(silent=True) or {}
    raw = (data.get("ip_whitelist") or "").strip()
    cleaned = "\n".join(line.strip() for line in raw.splitlines() if line.strip())
    with get_db() as db:
        u = _require_shop_user(db)
        if not u:
            return jsonify({"success": False, "message": "Vui lòng đăng nhập để lưu IP Whitelist."}), 401
        u.ip_whitelist = cleaned
        db.flush()
        _log_activity(db, u.id, "Cập nhật IP Whitelist API")
        return jsonify({"success": True, "ip_whitelist": cleaned, "message": "Đã lưu danh sách IP Whitelist!"})


@shopaccount_bp.get("/api/v1/profile")
def api_v1_profile():
    with get_db() as db:
        u, err = _auth_by_api_key(db)
        if err:
            return err
        return jsonify({
            "status": "success",
            "data": {
                "id": u.id,
                "username": u.username,
                "email": u.email,
                "balance": int(u.balance or 0),
                "status": u.status,
            },
        })


@shopaccount_bp.get("/api/v1/products")
def api_v1_products():
    with get_db() as db:
        _, err = _auth_by_api_key(db)
        if err:
            return err
        cats = db.query(ShopCategory).order_by(ShopCategory.id.asc()).all()
        prods = db.query(ShopProduct).filter(ShopProduct.status == "active").order_by(ShopProduct.id.asc()).all()
        stock_rows = (
            db.query(ShopAccount.product_id, func.count(ShopAccount.id))
            .filter(ShopAccount.status == "live")
            .group_by(ShopAccount.product_id)
            .all()
        )
        stock_map = dict(stock_rows)
        cat_map = {c.id: {"id": c.id, "name": c.name, "slug": c.slug, "products": []} for c in cats}
        for p in prods:
            if p.category_id in cat_map:
                cat_map[p.category_id]["products"].append({
                    "id": p.id,
                    "name": p.name,
                    "slug": p.slug,
                    "price": int(p.price),
                    "stock": int(stock_map.get(p.id, 0)),
                    "description": p.description,
                })
        return jsonify({"status": "success", "categories": list(cat_map.values())})


@shopaccount_bp.get("/api/v1/product")
def api_v1_product():
    pid = request.args.get("id", type=int)
    if not pid:
        return jsonify({"status": "error", "msg": "Thiếu tham số id sản phẩm"}), 400
    with get_db() as db:
        _, err = _auth_by_api_key(db)
        if err:
            return err
        p = db.get(ShopProduct, pid)
        if not p or p.status != "active":
            return jsonify({"status": "error", "msg": "Không tìm thấy sản phẩm"}), 404
        stock = db.query(ShopAccount).filter(ShopAccount.product_id == p.id, ShopAccount.status == "live").count()
        return jsonify({
            "status": "success",
            "data": {
                "id": p.id,
                "name": p.name,
                "slug": p.slug,
                "price": int(p.price),
                "stock": int(stock),
                "description": p.description,
                "category": p.category.name if p.category else "",
            },
        })


@shopaccount_bp.get("/api/v1/order")
def api_v1_order():
    trans_id = (request.args.get("trans_id") or "").strip()
    if not trans_id:
        return jsonify({"status": "error", "msg": "Thiếu tham số trans_id"}), 400
    with get_db() as db:
        u, err = _auth_by_api_key(db)
        if err:
            return err
        order = db.query(ShopOrder).filter(ShopOrder.order_code == trans_id, ShopOrder.user_id == u.id).first()
        if not order:
            return jsonify({"status": "error", "msg": "Không tìm thấy đơn hàng"}), 404
        return jsonify({
            "status": "success",
            "trans_id": order.order_code,
            "product_name": order.product_name,
            "quantity": int(order.quantity),
            "total_amount": int(order.total_amount),
            "created_at": order.created_at.isoformat(),
            "data": [it.account_content for it in order.items],
        })


@shopaccount_bp.route("/api/v1/buy_product", methods=["GET", "POST"])
def api_v1_buy_product():
    import uuid
    data = request.get_json(silent=True) or {}
    action = (request.args.get("action") or request.form.get("action") or data.get("action") or "buyProduct").strip()
    if action != "buyProduct":
        return jsonify({"status": "error", "msg": "action phải là buyProduct"}), 400

    raw_id = request.args.get("id") or request.form.get("id") or data.get("id")
    raw_amount = request.args.get("amount") or request.form.get("amount") or data.get("amount")
    try:
        pid = int(raw_id)
        amount = int(raw_amount)
    except (TypeError, ValueError):
        return jsonify({"status": "error", "msg": "id hoặc amount không hợp lệ"}), 400
    if amount <= 0:
        return jsonify({"status": "error", "msg": "Số lượng phải lớn hơn 0"}), 400

    with get_db() as db:
        u, err = _auth_by_api_key(db)
        if err:
            return err
        p = db.get(ShopProduct, pid)
        if not p or p.status != "active":
            return jsonify({"status": "error", "msg": "Sản phẩm không tồn tại"}), 404
        accounts = (
            db.query(ShopAccount)
            .filter(ShopAccount.product_id == p.id, ShopAccount.status == "live")
            .limit(amount)
            .all()
        )
        if len(accounts) < amount:
            return jsonify({"status": "error", "msg": f"Kho chỉ còn {len(accounts)} tài khoản"}), 400
        total = int(p.price) * amount
        if int(u.balance or 0) < total:
            return jsonify({"status": "error", "msg": "Số dư tài khoản không đủ"}), 400

        before = int(u.balance or 0)
        u.balance = before - total
        order_code = f"JF{uuid.uuid4().hex[:14].upper()}"
        order = ShopOrder(
            order_code=order_code,
            user_id=u.id,
            product_id=p.id,
            product_name=p.name,
            quantity=amount,
            total_amount=total,
            note="Mua qua API",
            status="completed",
        )
        db.add(order)
        db.flush()

        delivered = []
        for acc in accounts:
            acc.status = "sold"
            delivered.append(acc.content)
            db.add(ShopOrderItem(order_id=order.id, account_content=acc.content))

        db.add(ShopBalanceHistory(
            user_id=u.id,
            type="purchase",
            amount_before=before,
            amount_change=-total,
            amount_after=u.balance,
            description=f"Mua qua API #{order_code}: {amount}x {p.name}",
        ))
        _log_activity(db, u.id, f"Mua qua API {amount}x {p.name} ({order_code})")

        return jsonify({
            "status": "success",
            "msg": "Tạo đơn hàng thành công!",
            "trans_id": order_code,
            "data": delivered,
        })


# ================= SHOPACCOUNT ADMIN SUB-PAGES =================
@shopaccount_bp.route("/admin/dashboard")
@shopaccount_bp.route("/admin/products")
@shopaccount_bp.route("/admin/categories")
@shopaccount_bp.route("/admin/inventory")
@shopaccount_bp.route("/admin/orders")
@shopaccount_bp.route("/admin/users")
@shopaccount_bp.route("/admin/banks")
@shopaccount_bp.route("/admin/deposits")
@shopaccount_bp.route("/admin/novery")
@shopaccount_bp.route("/admin/settings")
def admin_pages():
    page_name = request.path.rstrip("/").split("/")[-1]
    return render_template(f"demos/shopaccount/admin/admin-{page_name}.html", active_page=page_name)


@shopaccount_bp.get("/admin/api/settings")
def admin_api_get_settings():
    with get_db() as db:
        return jsonify({"success": True, "settings": _load_shop_settings(db)})


@shopaccount_bp.post("/admin/api/settings")
def admin_api_save_settings():
    data = request.get_json(silent=True) or {}
    with get_db() as db:
        for key in DEFAULT_SHOP_SETTINGS:
            if key in data:
                val = str(data.get(key) or "").strip()
                row = db.query(ShopSetting).filter(ShopSetting.key == key).first()
                if row:
                    row.value = val
                else:
                    db.add(ShopSetting(key=key, value=val))
        _log_activity(db, session.get("shop_user_id"), "Cập nhật cài đặt hệ thống website")
        return jsonify({"success": True, "settings": _load_shop_settings(db)})


@shopaccount_bp.post("/admin/api/upload-image")
def admin_api_upload_image():
    from pathlib import Path
    from werkzeug.utils import secure_filename

    f = request.files.get("file")
    kind = (request.form.get("kind") or "logo").strip().lower()
    if kind not in {"logo", "favicon"}:
        kind = "logo"
    if not f or not f.filename:
        return jsonify({"success": False, "error": "Chưa chọn tệp ảnh."}), 400

    ext = Path(f.filename).suffix.lower()
    if ext not in {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".ico"}:
        return jsonify({"success": False, "error": "Định dạng ảnh không hợp lệ."}), 400

    upload_dir = Path("static/demos/shopaccount/img/uploads")
    upload_dir.mkdir(parents=True, exist_ok=True)
    safe_name = f"{kind}_{int(datetime.now().timestamp())}{ext}"
    save_path = upload_dir / secure_filename(safe_name)
    f.save(str(save_path))
    return jsonify({"success": True, "url": f"/static/demos/shopaccount/img/uploads/{save_path.name}"})


@shopaccount_bp.get("/admin/api/stats")
def admin_api_stats():
    with get_db() as db:
        now = datetime.now(timezone.utc)
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

        total_users = db.query(ShopUser).count()
        new_users_today = db.query(ShopUser).filter(ShopUser.created_at >= today_start).count()
        total_orders = db.query(ShopOrder).count()
        monthly_rev = (
            db.query(func.coalesce(func.sum(ShopOrder.total_amount), 0))
            .filter(ShopOrder.created_at >= month_start)
            .scalar()
        )
        orders = db.query(ShopOrder).order_by(ShopOrder.id.desc()).limit(6).all()
        logs = db.query(ShopActivityLog).order_by(ShopActivityLog.id.desc()).limit(6).all()
        user_map = {u.id: u.username for u in db.query(ShopUser).all()}

        return jsonify({
            "success": True,
            "stats": {
                "total_users": total_users,
                "new_users_today": new_users_today,
                "total_orders": total_orders,
                "monthly_revenue": f"{int(monthly_rev or 0):,}".replace(",", ".") + "đ",
            },
            "recent_orders": [
                {
                    "id": o.id,
                    "order_code": o.order_code,
                    "username": user_map.get(o.user_id, "Khách"),
                    "product_name": o.product_name,
                    "total_amount": int(o.total_amount or 0),
                }
                for o in orders
            ],
            "recent_activities": [
                {
                    "action": l.action,
                    "username": user_map.get(l.user_id, "Hệ thống"),
                    "created_at": l.created_at.isoformat(),
                }
                for l in logs
            ],
        })


@shopaccount_bp.get("/admin/api/categories")
def admin_api_categories():
    with get_db() as db:
        cats = db.query(ShopCategory).order_by(ShopCategory.id.asc()).all()
        return jsonify({
            "success": True,
            "categories": [
                {"id": c.id, "name": c.name, "slug": c.slug, "description": c.description, "icon": c.icon}
                for c in cats
            ],
        })


@shopaccount_bp.post("/admin/api/categories/add")
@shopaccount_bp.post("/admin/api/categories/update")
def admin_api_categories_save():
    from src.db import _slugify_vi
    data = request.get_json(silent=True) or {}
    cid = data.get("id")
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"success": False, "error": "Tên chuyên mục không được để trống"}), 400
    with get_db() as db:
        if cid:
            cat = db.get(ShopCategory, int(cid))
            if not cat:
                return jsonify({"success": False, "error": "Không tìm thấy chuyên mục"}), 404
        else:
            cat = ShopCategory(slug=(data.get("slug") or _slugify_vi(name)))
            db.add(cat)
        cat.name = name
        if data.get("slug"):
            cat.slug = data["slug"].strip()
        cat.description = data.get("description") or ""
        cat.icon = data.get("icon") or "fab fa-facebook-f"
        db.flush()
        return jsonify({"success": True, "id": cat.id})


@shopaccount_bp.post("/admin/api/categories/delete/<int:cid>")
def admin_api_categories_delete(cid: int):
    with get_db() as db:
        cat = db.get(ShopCategory, cid)
        if not cat:
            return jsonify({"success": False, "error": "Không tìm thấy chuyên mục"}), 404
        db.delete(cat)
        return jsonify({"success": True})


@shopaccount_bp.get("/admin/api/products")
def admin_api_products():
    with get_db() as db:
        prods = db.query(ShopProduct).order_by(ShopProduct.id.asc()).all()
        stock_rows = (
            db.query(ShopAccount.product_id, func.count(ShopAccount.id))
            .filter(ShopAccount.status == "live")
            .group_by(ShopAccount.product_id)
            .all()
        )
        stock_map = dict(stock_rows)
        return jsonify({
            "success": True,
            "products": [
                {
                    "id": p.id,
                    "category_id": p.category_id,
                    "category_name": p.category.name if p.category else "",
                    "name": p.name,
                    "slug": p.slug,
                    "price": int(p.price or 0),
                    "description": p.description,
                    "status": p.status,
                    "stock": int(stock_map.get(p.id, 0)),
                }
                for p in prods
            ],
        })


@shopaccount_bp.post("/admin/api/products/add")
@shopaccount_bp.post("/admin/api/products/update")
def admin_api_products_save():
    from src.db import _slugify_vi
    data = request.get_json(silent=True) or {}
    pid = data.get("id")
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"success": False, "error": "Tên sản phẩm không được để trống"}), 400
    with get_db() as db:
        if pid:
            prod = db.get(ShopProduct, int(pid))
            if not prod:
                return jsonify({"success": False, "error": "Không tìm thấy sản phẩm"}), 404
        else:
            prod = ShopProduct(slug=_slugify_vi(name))
            db.add(prod)
        prod.name = name
        if data.get("category_id"):
            prod.category_id = int(data["category_id"])
        prod.price = int(float(data.get("price") or 0))
        prod.description = data.get("description") or ""
        prod.status = data.get("status") or "active"
        db.flush()
        return jsonify({"success": True, "id": prod.id})


@shopaccount_bp.post("/admin/api/products/delete/<int:pid>")
def admin_api_products_delete(pid: int):
    with get_db() as db:
        prod = db.get(ShopProduct, pid)
        if not prod:
            return jsonify({"success": False, "error": "Không tìm thấy sản phẩm"}), 404
        db.delete(prod)
        return jsonify({"success": True})


@shopaccount_bp.get("/admin/api/orders")
def admin_api_orders():
    with get_db() as db:
        orders = db.query(ShopOrder).order_by(ShopOrder.id.desc()).limit(100).all()
        user_map = {u.id: u.username for u in db.query(ShopUser).all()}
        return jsonify({
            "success": True,
            "orders": [
                {
                    "id": o.id,
                    "order_code": o.order_code,
                    "username": user_map.get(o.user_id, "Khách"),
                    "product_name": o.product_name,
                    "quantity": o.quantity,
                    "total_amount": int(o.total_amount or 0),
                    "status": o.status,
                    "created_at": o.created_at.isoformat(),
                }
                for o in orders
            ],
        })


@shopaccount_bp.get("/admin/api/orders/<int:oid>/items")
def admin_api_order_items(oid: int):
    with get_db() as db:
        order = db.get(ShopOrder, oid)
        if not order:
            return jsonify({"success": False, "items": []}), 404
        return jsonify({
            "success": True,
            "items": [{"id": it.id, "account_content": it.account_content} for it in order.items],
        })


@shopaccount_bp.get("/admin/api/inventory")
def admin_api_inventory():
    pid = request.args.get("product_id", type=int)
    with get_db() as db:
        q = db.query(ShopAccount)
        if pid:
            q = q.filter(ShopAccount.product_id == pid)
        rows = q.order_by(ShopAccount.id.desc()).limit(200).all()
        prod_map = {p.id: p.name for p in db.query(ShopProduct).all()}
        return jsonify({
            "success": True,
            "accounts": [
                {
                    "id": a.id,
                    "product_id": a.product_id,
                    "product_name": prod_map.get(a.product_id, ""),
                    "data": a.content,
                    "status": a.status,
                    "created_at": a.created_at.isoformat(),
                }
                for a in rows
            ],
        })


@shopaccount_bp.post("/admin/api/inventory/import")
def admin_api_inventory_import():
    data = request.get_json(silent=True) or {}
    pid = data.get("product_id")
    raw = data.get("accounts") or ""
    lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
    if not pid or not lines:
        return jsonify({"success": False, "error": "Thiếu sản phẩm hoặc dữ liệu tài khoản"}), 400
    with get_db() as db:
        for ln in lines:
            db.add(ShopAccount(product_id=int(pid), content=ln, status="live"))
        return jsonify({"success": True, "count": len(lines)})


@shopaccount_bp.post("/admin/api/inventory/delete/<int:aid>")
def admin_api_inventory_delete(aid: int):
    with get_db() as db:
        acc = db.get(ShopAccount, aid)
        if not acc:
            return jsonify({"success": False, "error": "Không tìm thấy"}), 404
        db.delete(acc)
        return jsonify({"success": True})


@shopaccount_bp.get("/admin/api/users")
def admin_api_users():
    with get_db() as db:
        users = db.query(ShopUser).order_by(ShopUser.id.asc()).all()
        return jsonify({
            "success": True,
            "users": [
                {
                    "id": u.id,
                    "username": u.username,
                    "email": u.email,
                    "balance": int(u.balance or 0),
                    "role": u.role,
                    "status": u.status,
                    "created_at": u.created_at.isoformat(),
                }
                for u in users
            ],
        })


@shopaccount_bp.get("/admin/api/users/search")
def admin_api_users_search():
    q = (request.args.get("q") or "").strip().lower()
    with get_db() as db:
        rows = db.query(ShopUser).filter(
            (ShopUser.username.ilike(f"%{q}%")) | (ShopUser.email.ilike(f"%{q}%"))
        ).limit(20).all()
        return jsonify({
            "success": True,
            "users": [{"id": u.id, "username": u.username, "email": u.email, "balance": int(u.balance or 0)} for u in rows],
        })


@shopaccount_bp.post("/admin/api/users/update")
def admin_api_users_update():
    data = request.get_json(silent=True) or {}
    uid = data.get("id")
    with get_db() as db:
        u = db.get(ShopUser, int(uid)) if uid else None
        if not u:
            return jsonify({"success": False, "error": "Không tìm thấy thành viên"}), 404
        if "balance" in data and data["balance"] is not None:
            u.balance = int(float(data["balance"]))
        if data.get("role"):
            u.role = data["role"]
        if data.get("status"):
            u.status = data["status"]
        return jsonify({"success": True})


@shopaccount_bp.get("/admin/api/banks")
def admin_api_banks():
    with get_db() as db:
        banks = db.query(ShopBank).order_by(ShopBank.id.asc()).all()
        return jsonify({
            "success": True,
            "banks": [
                {
                    "id": b.id,
                    "bank_name": b.bank_name,
                    "account_number": b.account_number,
                    "account_name": b.account_name,
                    "status": b.status,
                }
                for b in banks
            ],
        })


@shopaccount_bp.post("/admin/api/banks/add")
@shopaccount_bp.post("/admin/api/banks/update")
def admin_api_banks_save():
    data = request.get_json(silent=True) or {}
    bid = data.get("id")
    with get_db() as db:
        if bid:
            b = db.get(ShopBank, int(bid))
            if not b:
                return jsonify({"success": False, "error": "Không tìm thấy ngân hàng"}), 404
        else:
            b = ShopBank()
            db.add(b)
        b.bank_name = data.get("bank_name") or ""
        b.account_number = data.get("account_number") or ""
        b.account_name = data.get("account_name") or ""
        b.status = data.get("status") or "active"
        db.flush()
        return jsonify({"success": True, "id": b.id})


@shopaccount_bp.post("/admin/api/banks/delete/<int:bid>")
def admin_api_banks_delete(bid: int):
    with get_db() as db:
        b = db.get(ShopBank, bid)
        if not b:
            return jsonify({"success": False, "error": "Không tìm thấy"}), 404
        db.delete(b)
        return jsonify({"success": True})


@shopaccount_bp.get("/admin/api/deposits")
def admin_api_deposits():
    with get_db() as db:
        deps = db.query(ShopDeposit).order_by(ShopDeposit.id.desc()).limit(100).all()
        user_map = {u.id: u.username for u in db.query(ShopUser).all()}
        return jsonify({
            "success": True,
            "deposits": [
                {
                    "id": d.id,
                    "user_id": d.user_id,
                    "username": user_map.get(d.user_id, "Khách"),
                    "amount": int(d.amount or 0),
                    "method": d.method,
                    "transaction_id": d.transaction_id,
                    "status": d.status,
                    "created_at": d.created_at.isoformat(),
                }
                for d in deps
            ],
        })


@shopaccount_bp.post("/admin/api/deposits/create")
def admin_api_deposits_create():
    import uuid
    data = request.get_json(silent=True) or {}
    uid = data.get("user_id")
    amount = int(float(data.get("amount") or 0))
    if not uid or amount < 1000:
        return jsonify({"success": False, "error": "Thông tin nạp tiền không hợp lệ"}), 400
    with get_db() as db:
        u = db.get(ShopUser, int(uid))
        if not u:
            return jsonify({"success": False, "error": "Không tìm thấy khách hàng"}), 404
        tx_code = f"NAP{uuid.uuid4().hex[:8].upper()}"
        before = int(u.balance or 0)
        u.balance = before + amount
        db.add(ShopDeposit(user_id=u.id, amount=amount, method="bank", transaction_id=tx_code, status="completed"))
        db.add(ShopBalanceHistory(
            user_id=u.id,
            type="deposit",
            amount_before=before,
            amount_change=amount,
            amount_after=u.balance,
            description=f"Admin nạp tiền #{tx_code}",
        ))
        return jsonify({"success": True, "tx_code": tx_code, "username": u.username})


@shopaccount_bp.post("/admin/api/deposits/<int:did>/approve")
def admin_api_deposits_approve(did: int):
    with get_db() as db:
        d = db.get(ShopDeposit, did)
        if not d:
            return jsonify({"success": False, "error": "Không tìm thấy giao dịch"}), 404
        if d.status != "completed":
            d.status = "completed"
            if d.user and d.amount > 0:
                before = int(d.user.balance or 0)
                d.user.balance = before + int(d.amount)
                db.add(ShopBalanceHistory(
                    user_id=d.user_id,
                    type="deposit",
                    amount_before=before,
                    amount_change=int(d.amount),
                    amount_after=d.user.balance,
                    description=f"Duyệt nạp tiền #{d.transaction_id}",
                ))
        return jsonify({"success": True})


@shopaccount_bp.post("/admin/api/deposits/<int:did>/reject")
def admin_api_deposits_reject(did: int):
    with get_db() as db:
        d = db.get(ShopDeposit, did)
        if not d:
            return jsonify({"success": False, "error": "Không tìm thấy giao dịch"}), 404
        d.status = "cancelled"
        return jsonify({"success": True})
