from contextlib import contextmanager
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from src.config import Config

Config.DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)

engine = create_engine(
    Config.DATABASE_URL,
    connect_args={"check_same_thread": False},
    echo=False,
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""


@contextmanager
def get_db():
    """Yield a database session and ensure it closes cleanly."""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def init_db() -> None:
    """Create all database tables and apply lightweight column migrations."""
    from sqlalchemy import text
    from src.db import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    with engine.begin() as conn:
        cols = [row[1] for row in conn.execute(text("PRAGMA table_info(users)")).fetchall()]
        if "balance" not in cols:
            conn.execute(text("ALTER TABLE users ADD COLUMN balance INTEGER NOT NULL DEFAULT 0"))
            conn.execute(text("UPDATE users SET balance = 2500000 WHERE email = 'demo@codemarket.vn'"))
        rental_cols = [row[1] for row in conn.execute(text("PRAGMA table_info(rentals)")).fetchall()]
        if "auto_renew" not in rental_cols:
            conn.execute(text("ALTER TABLE rentals ADD COLUMN auto_renew BOOLEAN NOT NULL DEFAULT 1"))
        tpl_cols = [row[1] for row in conn.execute(text("PRAGMA table_info(templates)")).fetchall()]
        if "demo_url" not in tpl_cols:
            conn.execute(text("ALTER TABLE templates ADD COLUMN demo_url VARCHAR(255)"))
        sp_cols = [row[1] for row in conn.execute(text("PRAGMA table_info(shop_products)")).fetchall()]
        if "slug" not in sp_cols:
            conn.execute(text("ALTER TABLE shop_products ADD COLUMN slug VARCHAR(220)"))
            conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ix_shop_products_slug ON shop_products (slug)"))
        su_cols = [row[1] for row in conn.execute(text("PRAGMA table_info(shop_users)")).fetchall()]
        if "api_key" not in su_cols:
            conn.execute(text("ALTER TABLE shop_users ADD COLUMN api_key VARCHAR(80)"))
            conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ix_shop_users_api_key ON shop_users (api_key)"))
        if "ip_whitelist" not in su_cols:
            conn.execute(text("ALTER TABLE shop_users ADD COLUMN ip_whitelist TEXT NOT NULL DEFAULT ''"))

    _ensure_shopaccount_seed()


def _slugify_vi(text_val: str) -> str:
    import re
    import unicodedata

    s = (text_val or "").replace("đ", "d").replace("Đ", "D")
    s = unicodedata.normalize("NFD", s)
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    s = re.sub(r"[^a-zA-Z0-9]+", "-", s.lower()).strip("-")
    return s or "san-pham"


def _ensure_shopaccount_seed() -> None:
    """Seed Shopaccount sub-demo tables and marketplace link once if empty."""
    import json
    from werkzeug.security import generate_password_hash
    from src.db.models import (
        ShopAccount,
        ShopBank,
        ShopCategory,
        ShopProduct,
        ShopUser,
        Template,
    )

    with get_db() as db:
        if not db.query(Template).filter(Template.slug == "shopaccount-ban-tai-khoan-mmo").first():
            db.add(
                Template(
                    slug="shopaccount-ban-tai-khoan-mmo",
                    category="fashion",
                    category_label="Shop MMO & Tài khoản",
                    title="Website Shop Bán Tài Khoản MMO",
                    brand="Clonegiare",
                    badge="Live Demo",
                    brand_color="#2563EB",
                    title_color="#0F172A",
                    hero_bg="linear-gradient(135deg, #EFF6FF 0%, #DBEAFE 100%)",
                    box_bg="#F8FAFC",
                    theme_class="theme-tutor",
                    preview_title="Hệ Thống Bán Via, Clone & BM Tự Động",
                    preview_sub="Tích hợp kho tài khoản, nạp tiền VietQR tự động & trang Admin đầy đủ",
                    icons_json=json.dumps(["🛒", "🔐", "💳", "⚡"], ensure_ascii=False),
                    tech_json=json.dumps(["Flask", "SQLite", "HTML5/CSS3", "Vanilla JS"], ensure_ascii=False),
                    price_num=1990000,
                    price_display="1.990.000₫",
                    old_price_display="2.800.000₫",
                    discount_display="-29%",
                    rating="4.9",
                    reviews_count=18,
                    downloads_count=64,
                    version="v3.1.0",
                    demo_url="/demo/shopaccount",
                )
            )

        if db.query(ShopCategory).count() == 0:
            c1 = ShopCategory(slug="via-facebook", name="Via Facebook Cổ", description="Tài khoản Via Việt, Via Ngoại tương tác thật, bảo hành 1 đổi 1.", icon="fas fa-user-check", status="active")
            c2 = ShopCategory(slug="clone-facebook", name="Clone Facebook Giá Rẻ", description="Clone reg sạch, đầy đủ 2FA, phù hợp chạy seeding & nuôi nick.", icon="fas fa-users", status="active")
            c3 = ShopCategory(slug="business-manager", name="BM Quảng Cáo (Business Manager)", description="BM350, BM5, BM Kháng limit cao sẵn sàng lên camp.", icon="fas fa-briefcase", status="active")
            db.add_all([c1, c2, c3])
            db.flush()

            products = [
                ShopProduct(category_id=c1.id, name="Via Việt Cổ 2018-2020 (XMDT + 2FA)", description="Via Việt tương tác cao, đã bật 2FA, bao checkpoint.", price=45000, status="active"),
                ShopProduct(category_id=c1.id, name="Via Phi Kháng 902 Limit 5M8", description="Via Ngoại chuyên chạy Ads ngân sách lớn, tỷ lệ die thấp.", price=120000, status="active"),
                ShopProduct(category_id=c2.id, name="Clone Việt New Full Cookie + 2FA", description="Clone reg tay, hỗ trợ seeding, buff follow ổn định.", price=8000, status="active"),
                ShopProduct(category_id=c2.id, name="Clone Ngoại IP US Có Avatar", description="Tài khoản kèm mail khôi phục, dễ đăng nhập.", price=12000, status="active"),
                ShopProduct(category_id=c3.id, name="BM350 New Chưa Tạo TKQC", description="Link BM sạch, hỗ trợ add thẻ nhanh chóng.", price=95000, status="active"),
                ShopProduct(category_id=c3.id, name="BM5 Kháng Limit 250$/ngày", description="BM doanh nghiệp đã xác minh, chạy ổn định.", price=650000, status="active"),
            ]
            db.add_all(products)
            db.flush()

            for p in products:
                for idx in range(1, 6):
                    db.add(
                        ShopAccount(
                            product_id=p.id,
                            content=f"1000{p.id}00{idx}|PassDemo@{p.id}{idx}|2FAKEY{p.id}XYZ{idx}|c_user=1000{p.id}00{idx};xs=demo_token_{idx}",
                            status="live",
                        )
                    )

        if db.query(ShopUser).count() == 0:
            db.add_all(
                [
                    ShopUser(username="demo_mmo", email="demo@shopaccount.vn", password_hash=generate_password_hash("123456"), balance=5000000, role="user", status="active"),
                    ShopUser(username="admin_mmo", email="admin@shopaccount.vn", password_hash=generate_password_hash("123456"), balance=10000000, role="admin", status="active"),
                ]
            )

        if db.query(ShopBank).count() == 0:
            db.add(
                ShopBank(
                    bank_name="Vietcombank",
                    account_number="1029384756",
                    account_name="CODEMARKET VN DEMO",
                    status="active",
                )
            )

        # Backfill SEO slugs for any ShopProduct missing one
        used_slugs = {
            r[0] for r in db.query(ShopProduct.slug).filter(ShopProduct.slug.isnot(None)).all()
        }
        for prod in db.query(ShopProduct).filter(ShopProduct.slug.is_(None)).order_by(ShopProduct.id.asc()).all():
            base = _slugify_vi(prod.name)
            candidate = base
            idx = 2
            while candidate in used_slugs:
                candidate = f"{base}-{idx}"
                idx += 1
            prod.slug = candidate
            used_slugs.add(candidate)
