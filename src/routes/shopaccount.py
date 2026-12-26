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
    ShopUser,
)

shopaccount_bp = Blueprint("shopaccount", __name__, url_prefix="/demo/shopaccount")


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


@shopaccount_bp.route("/api")
def api_page():
    return render_template("demos/shopaccount/pages/api.html")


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


@shopaccount_bp.route("/history")
def history():
    if not session.get("shop_user_id"):
        return redirect("/demo/shopaccount/login")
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
        api_key = "83a176cd136bb1b1223004b059e9ce76QqeJ7YnZOaThgfAvIsibVzF951PdWp6X"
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
                },
            }
        )


@shopaccount_bp.post("/api/user/update-profile")
def api_user_update_profile():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    if not email:
        return jsonify({"success": False, "message": "Email không hợp lệ."}), 400
    with get_db() as db:
        u = _require_shop_user(db)
        if not u:
            return jsonify({"success": False, "message": "Chưa đăng nhập"}), 401
        u.email = email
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


# ================= SHOPACCOUNT ADMIN SUB-PAGES =================
@shopaccount_bp.route("/admin/dashboard")
@shopaccount_bp.route("/admin/products")
@shopaccount_bp.route("/admin/categories")
@shopaccount_bp.route("/admin/inventory")
@shopaccount_bp.route("/admin/orders")
@shopaccount_bp.route("/admin/users")
@shopaccount_bp.route("/admin/banks")
@shopaccount_bp.route("/admin/deposits")
def admin_pages():
    page_name = request.path.rstrip("/").split("/")[-1]
    return render_template(f"demos/shopaccount/admin/admin-{page_name}.html")
