from src.data.templates_data import (
    ALL_TEMPLATES,
    CATEGORIES,
    PRODUCT_DETAIL,
    TECH_FILTERS,
)

FEATURES = [
    {
        "num": "01",
        "title": "Code sạch, không mã hóa",
        "desc": "Toàn bộ mã nguồn được bàn giao 100% nguyên bản (Next.js, React, Vue, Flask), chia component rõ ràng để bạn dễ đọc và tự nâng cấp.",
    },
    {
        "num": "02",
        "title": "Tài liệu tiếng Việt từng bước",
        "desc": "Kèm file hướng dẫn cụ thể từ cài đặt thư viện, cấu hình biến môi trường (.env), kết nối database đến deploy lên Vercel hoặc VPS.",
    },
    {
        "num": "03",
        "title": "Bàn giao nhanh qua GitHub / ZIP",
        "desc": "Nhận link tải hoặc quyền truy cập repository riêng tư ngay sau khi xác nhận, có thể kiểm tra chạy thử trực tiếp trước khi dùng.",
    },
    {
        "num": "04",
        "title": "Hỗ trợ kỹ thuật trực tiếp 1-1",
        "desc": "Đội ngũ kỹ thuật hỗ trợ cài đặt qua Zalo hoặc Ultraview nếu bạn gặp vướng mắc về môi trường và cập nhật bản vá lỗi miễn phí.",
    },
]

PRICING_PLANS = [
    {
        "name": "Thuê Theo Tháng",
        "desc": "Phù hợp cửa hàng & doanh nghiệp muốn dùng ngay với chi phí tối ưu hàng tháng.",
        "price": "299.000 ₫",
        "unit": "/ tháng",
        "popular": False,
        "cta": "Thuê gói này",
        "points": [
            "Sử dụng đầy đủ giao diện & tính năng",
            "Bao gồm Hosting tốc độ cao & chứng chỉ SSL",
            "Bảo trì, sao lưu dữ liệu & hỗ trợ 24/7",
        ],
    },
    {
        "name": "Triển Khai Trọn Gói",
        "desc": "Phù hợp chủ cửa hàng & doanh nghiệp muốn lên web ngay.",
        "price": "2.490.000 ₫",
        "unit": "/ trọn gói",
        "popular": True,
        "cta": "Đặt triển khai ngay",
        "points": [
            "Bao gồm toàn bộ mã nguồn gốc",
            "Tùy chỉnh logo, màu thương hiệu & nội dung",
            "Cài đặt lên Hosting/VPS, trỏ tên miền & SSL",
            "Hỗ trợ kỹ thuật 1-1 trong 6 tháng",
        ],
    },
    {
        "name": "Thiết Kế & Code Riêng",
        "desc": "Xây dựng tính năng đặc thù theo yêu cầu riêng của doanh nghiệp.",
        "price": "Liên hệ",
        "unit": "/ báo giá",
        "popular": False,
        "cta": "Nhận tư vấn Zalo",
        "points": [
            "Thiết kế UI/UX độc quyền trên Figma",
            "Tích hợp cổng thanh toán VNPay, Momo, ZaloPay",
            "Bàn giao toàn quyền sở hữu mã nguồn",
        ],
    },
]

FAQS = [
    {
        "q": "Sau khi thanh toán, tôi nhận mã nguồn bằng cách nào?",
        "a": "Ngay sau khi xác nhận qua Zalo, bạn sẽ được mời vào repository GitHub riêng tư hoặc nhận link tải file nén đầy đủ kèm tài liệu hướng dẫn cài đặt chi tiết.",
    },
    {
        "q": "Tôi không rành lập trình thì có cài đặt và sử dụng được không?",
        "a": "Hoàn toàn được. Bạn có thể chọn Gói Triển Khai Trọn Gói, đội ngũ kỹ thuật sẽ hỗ trợ cài đặt lên tên miền, thay đổi logo, thông tin liên hệ và hướng dẫn bạn quản trị qua trang Admin.",
    },
    {
        "q": "Mã nguồn có được dùng cho nhiều dự án hoặc tùy biến thêm tính năng không?",
        "a": "Có. Toàn bộ mã nguồn đều không mã hóa (100% open source cho người mua), bạn có thể tự do chỉnh sửa giao diện, nâng cấp tính năng hoặc nhờ đội ngũ chúng tôi tùy biến thêm.",
    },
    {
        "q": "CodeMarket VN hỗ trợ thanh toán qua những hình thức nào?",
        "a": "Chúng tôi hỗ trợ chuyển khoản ngân hàng (VietQR), ví MoMo và xuất hóa đơn điện tử cho khách hàng doanh nghiệp khi có nhu cầu.",
    },
]

SHARED_CONTEXT = {
    "static_prefix": "/static",
    "featured_templates": ALL_TEMPLATES[:3],
    "all_templates": ALL_TEMPLATES,
    "features": FEATURES,
    "pricing_plans": PRICING_PLANS,
    "faqs": FAQS,
    "categories": CATEGORIES,
    "tech_filters": TECH_FILTERS,
    "product": PRODUCT_DETAIL,
}
