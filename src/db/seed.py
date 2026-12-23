import json
from werkzeug.security import generate_password_hash

from src.data.templates_data import ALL_TEMPLATES
from src.db import get_db
from src.db.models import Notification, Order, OrderItem, Rental, Review, Template, User


def seed_initial_data() -> None:
    """Populate initial templates, demo user, reviews, orders, rentals, and notifications."""
    with get_db() as db:
        if db.query(Template).count() == 0:
            for item in ALL_TEMPLATES:
                db.add(
                    Template(
                        slug=item["slug"],
                        category=item["category"],
                        category_label=item["category_label"],
                        title=item["title"],
                        brand=item["brand"],
                        badge=item["badge"],
                        brand_color=item["brand_color"],
                        title_color=item["title_color"],
                        hero_bg=item["hero_bg"],
                        box_bg=item["box_bg"],
                        theme_class=item["theme_class"],
                        preview_title=item["preview_title"],
                        preview_sub=item["preview_sub"],
                        icons_json=json.dumps(item["icons"], ensure_ascii=False),
                        tech_json=json.dumps(item["tech"], ensure_ascii=False),
                        price_num=item["price_num"],
                        price_display=item["price"],
                        old_price_display=item["old_price"],
                        discount_display=item["discount"],
                        rating=item["rating"],
                        reviews_count=item["reviews"],
                        downloads_count=item["downloads"],
                        version="v2.4.0" if item["slug"].startswith("sweet") else "v1.8.2",
                    )
                )
            db.flush()

        if db.query(User).count() == 0:
            demo_user = User(
                name="Nguyễn Minh Thư",
                email="demo@codemarket.vn",
                password_hash=generate_password_hash("123456"),
                phone="0912 345 678",
                role="member",
            )
            db.add(demo_user)
            db.flush()

            templates_by_slug = {t.slug: t for t in db.query(Template).all()}
            sweet = templates_by_slug.get("sweet-bites-banh-sinh-nhat")
            polished = templates_by_slug.get("polished-tiem-nail-lam-dep")
            edu = templates_by_slug.get("educonnect-gia-su-dat-lich")

            if sweet:
                db.add_all(
                    [
                        Review(
                            template_id=sweet.id,
                            author_name="Nguyễn Minh Thư",
                            rating=5,
                            comment="Giao diện rất đẹp, khách đặt bánh trên điện thoại cực kỳ tiện. Mình thuê gói 12 tháng được hỗ trợ gắn tên miền và chỉnh màu thương hiệu nhanh gọn.",
                            date_label="3 ngày trước",
                            is_verified=True,
                        ),
                        Review(
                            template_id=sweet.id,
                            author_name="Trần Hoàng Nam",
                            rating=5,
                            comment="Code sạch, chia component rõ ràng, tài liệu tiếng Việt chi tiết nên mình tự deploy lên VPS trong 15 phút là chạy ổn định.",
                            date_label="1 tuần trước",
                            is_verified=True,
                        ),
                        Review(
                            template_id=sweet.id,
                            author_name="Lê Lan Anh",
                            rating=4,
                            comment="Trang quản trị đơn hàng dễ dùng, có sẵn phần ghi lời chúc lên bánh kem rất đúng nhu cầu tiệm bánh nhà mình.",
                            date_label="2 tuần trước",
                            is_verified=True,
                        ),
                    ]
                )

            o1 = Order(order_code="#CM-1042", user_id=demo_user.id, total_amount=499000, payment_method="VietQR", status="Thành công", date_label="20/12/2026")
            o2 = Order(order_code="#CM-1018", user_id=demo_user.id, total_amount=645000, payment_method="MoMo", status="Thành công", date_label="15/12/2026")
            o3 = Order(order_code="#CM-0985", user_id=demo_user.id, total_amount=1650000, payment_method="VietQR", status="Thành công", date_label="02/12/2026")
            db.add_all([o1, o2, o3])
            db.flush()

            db.add_all(
                [
                    OrderItem(order_id=o1.id, template_id=sweet.id if sweet else None, title_snapshot="Sweet Bites (Mua vĩnh viễn)", plan_type="lifetime", months=0, qty=1, unit_price=499000),
                    OrderItem(order_id=o2.id, template_id=polished.id if polished else None, title_snapshot="Polished Nail Salon (Thuê 5 tháng)", plan_type="monthly", months=5, qty=1, unit_price=645000),
                    OrderItem(order_id=o3.id, template_id=edu.id if edu else None, title_snapshot="EduConnect (Mua vĩnh viễn)", plan_type="lifetime", months=0, qty=1, unit_price=1650000),
                ]
            )

            db.add(
                Rental(
                    user_id=demo_user.id,
                    template_id=polished.id if polished else None,
                    title_snapshot="Polished — Tiệm Nail & Làm Đẹp (Gói 5 tháng)",
                    domain="polished-demo.codemarket.vn",
                    months_total=5,
                    days_remaining=142,
                    expires_label="15/05/2027",
                    ssl_active=True,
                    status="Đang hoạt động",
                )
            )

            db.add_all(
                [
                    Notification(user_id=demo_user.id, title="Cập nhật Sweet Bites v2.4.0", description="Đã tối ưu tốc độ tải ảnh và bổ sung mẫu giỏ hàng mới.", time_label="2 giờ trước", is_read=False),
                    Notification(user_id=demo_user.id, title="Nhắc gia hạn gói thuê Polished", description="Tên miền polished-demo.codemarket.vn còn lại 142 ngày sử dụng.", time_label="1 ngày trước", is_read=False),
                    Notification(user_id=demo_user.id, title="Thanh toán thành công #CM-1042", description="Đơn hàng Sweet Bites (499.000₫) đã được kích hoạt bản quyền vĩnh viễn.", time_label="4 ngày trước", is_read=True),
                ]
            )

        if not db.query(User).filter(User.email == "admin@gmail.com").first():
            admin_user = User(
                name="Quản trị viên",
                email="admin@gmail.com",
                password_hash=generate_password_hash("123"),
                phone="0900 000 000",
                role="admin",
            )
            db.add(admin_user)
            db.flush()
            db.add(
                Notification(
                    user_id=admin_user.id,
                    title="Tài khoản Admin đã kích hoạt",
                    description="Bạn đang đăng nhập với quyền quản trị viên hệ thống CodeMarket VN.",
                    time_label="Vừa xong",
                    is_read=False,
                )
            )
