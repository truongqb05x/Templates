let currentPrice = 0;
let currentProductId = null;
let quantity = 1;
let isFirstLoad = true;
let currentUser = null;
let purchasedAccounts = [];

async function checkAuth() {
    try {
        const response = await fetch('/demo/shopaccount/api/user/status?t=' + Date.now());
        const data = await response.json();

        const authElements = document.querySelectorAll('.auth-required');
        const userAvatar = document.getElementById('userAvatar');
        const userDropdown = document.getElementById('userDropdown');

        if (data.logged_in) {
            currentUser = data.user;
            authElements.forEach(el => {
                if (el.id === 'userSidebar') {
                    el.style.display = 'flex';
                } else {
                    el.style.display = 'flex';
                }
            });
            userAvatar.innerText = currentUser.username.substring(0, 2).toUpperCase();
            userAvatar.style.background = 'var(--primary-color)';

            // update sidebar
            if (document.getElementById('sidebarAvatar')) {
                document.getElementById('sidebarAvatar').innerText = currentUser.username.substring(0, 2).toUpperCase();
            }
            if (document.getElementById('sidebarUsername')) {
                document.getElementById('sidebarUsername').innerText = currentUser.username;
            }
            if (document.getElementById('sidebarBalance')) {
                document.getElementById('sidebarBalance').textContent = (parseFloat(currentUser.balance) || 0).toLocaleString('vi-VN') + 'đ';
            }
            if (document.getElementById('sidebarTotalDeposit')) {
                document.getElementById('sidebarTotalDeposit').textContent = (parseFloat(currentUser.total_deposit) || 0).toLocaleString('vi-VN') + 'đ';
            }
            if (document.getElementById('sidebarUsedBalance')) {
                document.getElementById('sidebarUsedBalance').textContent = (parseFloat(currentUser.total_used) || 0).toLocaleString('vi-VN') + 'đ';
            }
            if (document.getElementById('sidebarDiscount')) {
                document.getElementById('sidebarDiscount').textContent = (currentUser.discount || 0) + '%';
            }

            let dropdownHtml = `
                        <a href="/demo/shopaccount/profile"><i class="fas fa-user-circle"></i> Hồ sơ cá nhân</a>
                        <a href="/demo/shopaccount/product-orders/"><i class="fas fa-history"></i> Lịch sử đơn hàng</a>
                        <a href="/demo/shopaccount/deposit"><i class="fas fa-wallet"></i> Nạp tiền</a>
                    `;

            if (currentUser.role === 'admin') {
                dropdownHtml += `<a href="/demo/shopaccount/admin/dashboard" style="color: var(--primary-color);"><i class="fas fa-cog"></i> Quản trị viên</a>`;
            }

            dropdownHtml += `
                        <div class="divider"></div>
                        <a href="/demo/shopaccount/logout"><i class="fas fa-sign-out-alt"></i> Đăng xuất</a>
                    `;
            userDropdown.innerHTML = dropdownHtml;
        } else {
            currentUser = null;
            authElements.forEach(el => el.style.display = 'none');
            // When not logged in, reset sidebar values if it is visible
            if (document.getElementById('sidebarAvatar')) {
                document.getElementById('sidebarAvatar').innerText = '?';
            }
            if (document.getElementById('sidebarUsername')) {
                document.getElementById('sidebarUsername').innerText = 'Khách';
            }
            if (document.getElementById('sidebarBalance')) {
                document.getElementById('sidebarBalance').textContent = '0đ';
            }
            if (document.getElementById('sidebarTotalDeposit')) {
                document.getElementById('sidebarTotalDeposit').textContent = '0đ';
            }
            if (document.getElementById('sidebarUsedBalance')) {
                document.getElementById('sidebarUsedBalance').textContent = '0đ';
            }
            if (document.getElementById('sidebarDiscount')) {
                document.getElementById('sidebarDiscount').textContent = '0%';
            }
            
            userAvatar.innerHTML = '<i class="fas fa-user"></i>';
            userAvatar.style.background = '#65676B';
        }
    } catch (error) {
        console.error('Auth Check Error:', error);
    }
}

function handleAvatarClick(event) {
    if (!currentUser) {
        window.location.href = '/demo/shopaccount/login';
        return;
    }
    toggleUserMenu(event);
}

const getSkeletonCard = () => `
            <div class="skeleton-card">
                <div>
                    <div class="skeleton" style="height: 20px; width: 70%; margin-bottom: 12px;"></div>
                    <div class="skeleton" style="height: 14px; width: 90%; margin-bottom: 8px;"></div>
                    <div class="skeleton" style="height: 14px; width: 40%;"></div>
                </div>
                <div style="display: flex; justify-content: space-between; align-items: flex-end;">
                    <div class="skeleton skeleton-price"></div>
                    <div class="skeleton skeleton-button"></div>
                </div>
            </div>
        `;

const getSkeletonSection = () => `
            <div style="margin-bottom: 40px; width: 100%;">
                <div class="skeleton skeleton-title" style="width: 200px; height: 30px; margin-bottom: 20px;"></div>
                <div class="products">
                    ${getSkeletonCard()}
                    ${getSkeletonCard()}
                    ${getSkeletonCard()}
                </div>
            </div>
        `;

async function fetchCategories() {
    const response = await fetch('/demo/shopaccount/api/categories');
    return await response.json();
}

async function fetchProducts() {
    const response = await fetch('/demo/shopaccount/api/products');
    return await response.json();
}

async function renderNavMenu() {
    try {
        const categories = await fetchCategories();
        const navMenu = document.getElementById('navMenu');
        const currentPath = window.location.pathname;
        const isAll = currentPath === '/demo/shopaccount' || currentPath === '/demo/shopaccount/' || currentPath === '/';

        navMenu.innerHTML = `
            <li>
                <a href="/demo/shopaccount" class="cat-pill-btn cat-pill-all ${isAll ? 'active' : ''}" onclick="navigate('/demo/shopaccount', event)">
                    <i class="fas fa-shopping-cart"></i> Tất cả sản phẩm
                </a>
            </li>`;

        categories.forEach(cat => {
            if (!cat.slug) return;
            const li = document.createElement('li');
            const path = `/demo/shopaccount/category/${cat.slug}`;
            const isActive = currentPath === path;
            li.innerHTML = `
                <a href="${path}" class="cat-pill-btn cat-pill-dark ${isActive ? 'active' : ''}" onclick="navigate('${path}', event)">
                    <span class="cat-pill-ico-box"><i class="${cat.icon || 'fab fa-facebook-f'}"></i></span>
                    <span>${cat.name.toUpperCase()}</span>
                </a>`;
            navMenu.appendChild(li);
        });
    } catch (error) {
        console.error('Nav Menu Error:', error);
    }
}

async function renderProducts(path = window.location.pathname) {
    const container = document.getElementById('productList');
    container.innerHTML = getSkeletonSection() + getSkeletonSection();

    try {
        const categories = await fetchCategories();
        const products = await fetchProducts();
        container.innerHTML = '';

        const grouped = {};
        categories.forEach(cat => {
            grouped[cat.id] = {
                name: cat.name,
                products: products.filter(p => p.category_id === cat.id)
            };
        });

        let categoriesToRender = categories;
        if (path.includes('/category/')) {
            const targetSlug = path.split('/category/')[1].replace(/\/$/, '');
            categoriesToRender = categories.filter(c => c.slug === targetSlug);
        }

        if (categoriesToRender.length === 0) {
            container.innerHTML = '<p style="text-align: center; width: 100%; padding: 40px; color: var(--gray-color);">Không tìm thấy sản phẩm trong danh mục này.</p>';
            return;
        }

        categoriesToRender.forEach(cat => {
            const catProducts = grouped[cat.id]?.products || [];
            if (catProducts.length === 0) return;

            const sectionHtml = `
                <section class="category-section" style="margin-bottom: 28px; width: 100%;">
                    <div class="cat-banner-v2">
                        <span class="cat-banner-ico"><i class="${cat.icon || 'fab fa-facebook-square'}"></i></span>
                        <span>${cat.name.toUpperCase()}</span>
                    </div>
                    <div class="products-list-v2">
                        ${catProducts.map(p => `
                            <article class="product-row-v2" data-name="${(p.name + ' ' + p.description).toLowerCase()}">
                                <div class="prod-row-left">
                                    <h3 class="prod-row-title">
                                        <a href="/demo/shopaccount/product/${p.slug || p.id}" class="prod-row-title-link">${p.name.toUpperCase()}</a>
                                    </h3>
                                    <p class="prod-row-desc">&raquo; ${p.description}</p>
                                    <div class="prod-row-badges">
                                        <span class="prod-stock-badge">Kho hàng: ${p.stock}</span>
                                    </div>
                                </div>
                                <div class="prod-row-right">
                                    <div class="prod-price-box">${parseFloat(p.price).toLocaleString('vi-VN')}đ</div>
                                    ${p.stock <= 0
                                        ? `<button class="prod-buy-btn" disabled style="background:#9ca3af;cursor:not-allowed;">HẾT HÀNG</button>`
                                        : `<button class="prod-buy-btn" onclick="openCheckoutFromData(${p.id}, '${p.name.replace(/'/g, "\\'")}', '${parseFloat(p.price).toLocaleString('vi-VN')}đ', '${(p.description || '').replace(/'/g, "\\'")}')">MUA NGAY</button>`
                                    }
                                </div>
                            </article>
                        `).join('')}
                    </div>
                </section>
            `;
            container.innerHTML += sectionHtml;
        });
    } catch (error) {
        console.error('Render Error:', error);
        container.innerHTML = '<p>Lỗi khi tải dữ liệu. Vui lòng thử lại sau.</p>';
    }
}

function navigate(path, event) {
    if (event) event.preventDefault();

    // Update URL using History API
    window.history.pushState({}, '', path);

    // Update Active State
    const links = document.querySelectorAll('.nav-menu a');
    links.forEach(link => {
        const linkPath = link.getAttribute('href');
        if (linkPath === path) {
            link.classList.add('active');
        } else {
            link.classList.remove('active');
        }
    });

    // Render Products
    renderProducts(path);
}

window.onpopstate = function () {
    const path = window.location.pathname;
    // Update Active State on PopState
    const links = document.querySelectorAll('.nav-menu a');
    links.forEach(link => {
        if (link.getAttribute('href') === path) {
            link.classList.add('active');
        } else {
            link.classList.remove('active');
        }
    });
    renderProducts(path);
};

function openImageModal(imageUrl, title) {
    const modal = document.getElementById('imageModal');
    const img = document.getElementById('modalImage');
    img.src = imageUrl;
    img.alt = title || 'Thông tin tài khoản Facebook';
    modal.classList.add('active');
    document.body.style.overflow = 'hidden';
}

function closeImageModal() {
    const modal = document.getElementById('imageModal');
    modal.classList.remove('active');
    document.body.style.overflow = 'auto';
}

function openCheckoutFromData(productId, title, price, description) {
    if (!currentUser) {
        window.location.href = '/demo/shopaccount/login';
        return;
    }
    // Store product ID
    currentProductId = productId;
    // Extract price number
    currentPrice = parseInt(price.replace(/[^0-9]/g, ''));
    quantity = 1;

    document.getElementById('modalProductTitle').textContent = title;
    document.getElementById('modalPrice').textContent = price;
    document.getElementById('modalDescription').textContent = description;

    // Update user balance display
    if (currentUser && currentUser.balance !== undefined) {
        document.getElementById('userBalance').textContent = parseFloat(currentUser.balance).toLocaleString('vi-VN') + 'đ';
    }

    // Hide badge in modal
    const modalBadge = document.getElementById('modalBadge');
    if (modalBadge) {
        modalBadge.style.display = 'none';
    }
    document.getElementById('quantityInput').value = quantity;

    updateTotal();
    document.getElementById('checkoutModal').classList.add('active');
}

function openCheckout(element) {
    if (!currentUser) {
        window.location.href = '/demo/shopaccount/login';
        return;
    }
    const card = element.closest('.product-card');
    if (!card) return;

    const title = card.querySelector('h3').textContent;
    const price = card.querySelector('.product-price').textContent;
    const description = card.querySelector('.product-description').textContent;

    // Extract price number
    currentPrice = parseInt(price.replace(/[^0-9]/g, ''));
    quantity = 1;

    document.getElementById('modalProductTitle').textContent = title;
    document.getElementById('modalPrice').textContent = price;
    document.getElementById('modalDescription').textContent = description;

    // Hide badge in modal if not present on card
    const modalBadge = document.getElementById('modalBadge');
    if (modalBadge) {
        modalBadge.style.display = 'none';
    }
    document.getElementById('quantityInput').value = quantity;

    updateTotal();
    document.getElementById('checkoutModal').classList.add('active');
}

function closeCheckout() {
    document.getElementById('checkoutModal').classList.remove('active');
}

function increaseQuantity() {
    quantity++;
    document.getElementById('quantityInput').value = quantity;
    updateTotal();
}

function decreaseQuantity() {
    if (quantity > 1) {
        quantity--;
        document.getElementById('quantityInput').value = quantity;
        updateTotal();
    }
}

function updateTotal() {
    const subtotal = currentPrice * quantity;
    document.getElementById('subtotal').textContent = subtotal.toLocaleString('vi-VN') + 'đ';
    document.getElementById('total').textContent = subtotal.toLocaleString('vi-VN') + 'đ';
}

function manualQuantityInput(input) {
    let val = parseInt(input.value);
    if (isNaN(val) || val < 1) {
        quantity = 1;
        input.value = 1;
    } else {
        quantity = val;
        input.value = val;
    }
    updateTotal();
}

let lastOrderCode = null;

async function checkout() {
    if (!currentProductId) {
        showNotify('error', 'Lỗi', 'Không tìm thấy thông tin sản phẩm');
        return;
    }
    
    // Strict validation before sending to API
    let finalQuantity = parseInt(document.getElementById('quantityInput').value);
    if (isNaN(finalQuantity) || finalQuantity < 1) {
        showNotify('error', 'Lỗi', 'Số lượng không hợp lệ');
        document.getElementById('quantityInput').value = 1;
        quantity = 1;
        updateTotal();
        return;
    }
    quantity = finalQuantity;

    const btn = document.querySelector('#checkoutModal .btn-checkout');
    const originalText = btn.innerHTML;

    try {
        // Disable button and show loading
        btn.disabled = true;
        btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Đang xử lý...';

        const response = await fetch('/demo/shopaccount/api/purchase', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                product_id: currentProductId,
                quantity: quantity
            })
        });

        const data = await response.json();

        if (data.success) {
            // Update user balance
            if (currentUser) {
                currentUser.balance = data.new_balance;
            }

            // Store accounts for copying and order code for redirect
            purchasedAccounts = data.accounts;
            lastOrderCode = data.order_code;

            // Format accounts as simple list without titles
            const accountsHtml = data.accounts.map(acc =>
                `<div class="purchase-detail-item">
                            <code>${acc}</code>
                        </div>`
            ).join('');

            const detailsHtml = `
                        <div style="background: #fdfdfd; border: 1px dashed #ddd; padding: 15px; border-radius: 6px; margin-bottom: 20px;">
                            <div style="display: flex; justify-content: space-between; margin-bottom: 8px; font-size: 14px;">
                                <span style="color: #666;">Mã đơn hàng:</span>
                                <span style="font-weight: 600;">${data.order_code}</span>
                            </div>
                            <div style="display: flex; justify-content: space-between; margin-bottom: 8px; font-size: 14px;">
                                <span style="color: #666;">Số tiền:</span>
                                <span style="color: #d32f2f; font-weight: 700;">-${data.total_amount.toLocaleString('vi-VN')}đ</span>
                            </div>
                            <div style="display: flex; justify-content: space-between; font-size: 14px;">
                                <span style="color: #666;">Số dư hiện tại:</span>
                                <span style="font-weight: 600;">${data.new_balance.toLocaleString('vi-VN')}đ</span>
                            </div>
                        </div>
                        <div>
                            <p style="font-weight: 600; color: #333; margin-bottom: 10px; font-size: 15px;">Dữ liệu tài khoản (${data.accounts.length}):</p>
                            <textarea readonly style="width: 100%; height: 160px; padding: 12px; border: 1px solid #ddd; border-radius: 6px; font-family: monospace; font-size: 13px; background: #fff; line-height: 1.6; resize: none; outline: none;">${data.accounts.join('\n')}</textarea>
                            <p style="margin-top: 10px; font-size: 12px; color: #777; font-style: italic;">
                                Tip: Bạn có thể copy nhanh bằng nút bên dưới hoặc bôi đen trong ô trên.
                            </p>
                        </div>
                    `;

            document.getElementById('purchaseDetails').innerHTML = detailsHtml;
            document.getElementById('successPurchaseModal').classList.add('active');
            closeCheckout();
            // Reset button after successful purchase, as the modal is closed
            btn.disabled = false;
            btn.innerHTML = originalText;
        } else {
            showNotify('error', 'Không thể mua hàng', data.error || 'Vui lòng thử lại sau');
            // Reset button
            btn.disabled = false;
            btn.innerHTML = originalText;
        }
    } catch (error) {
        console.error('Purchase error:', error);
        showNotify('error', 'Lỗi kết nối', 'Không thể kết nối với máy chủ. Vui lòng kiểm tra kết nối và thử lại.');
        // Reset button
        btn.disabled = false;
        btn.innerHTML = originalText;
    }
}

function copyAllAccounts() {
    if (purchasedAccounts.length === 0) {
        showNotify('error', 'Lỗi', 'Không có tài khoản để sao chép');
        return;
    }

    const allAccountsText = purchasedAccounts.join('\n');

    navigator.clipboard.writeText(allAccountsText).then(() => {
        showNotify('success', 'Đã sao chép!', `Đã sao chép ${purchasedAccounts.length} tài khoản vào clipboard`, 1500);
    }).catch(err => {
        console.error('Copy failed:', err);
        showNotify('error', 'Lỗi', 'Không thể sao chép. Vui lòng sao chép thủ công.');
    });
}

function closePurchaseModal() {
    if (lastOrderCode) {
        window.location.href = `/demo/shopaccount/order/${lastOrderCode}`;
    } else {
        const modal = document.getElementById('successPurchaseModal');
        modal.classList.remove('active');
        document.body.style.overflow = 'auto';
        // Refresh products to update stock
        const path = window.location.pathname;
        renderProducts(path);
    }
}

window.onload = async function () {
    await checkAuth();
    await renderNavMenu();
    const path = window.location.pathname;
    renderProducts(path);
};

// Close modal when clicking outside
window.onclick = function (event) {
    const checkoutModal = document.getElementById('checkoutModal');
    const userDropdown = document.getElementById('userDropdown');
    const userAvatar = document.getElementById('userAvatar');
    const toolsDropdown = document.getElementById('toolsDropdown');
    const toolsContainer = document.getElementById('toolsContainer');
    const miscDropdown = document.getElementById('miscDropdown');
    const miscContainer = document.getElementById('miscContainer');
    const headerActionsInner = document.getElementById('headerActionsInner');
    const mobileMenuToggle = document.querySelector('.mobile-menu-toggle');

    if (event.target == checkoutModal) {
        closeCheckout();
    }
    if (userDropdown && userDropdown.classList.contains('active') && !userAvatar.contains(event.target)) {
        userDropdown.classList.remove('active');
    }
    if (toolsDropdown && toolsDropdown.classList.contains('active') && !toolsContainer.contains(event.target)) {
        toolsDropdown.classList.remove('active');
    }
    if (miscDropdown && miscDropdown.classList.contains('active') && !miscContainer.contains(event.target)) {
        miscDropdown.classList.remove('active');
    }
    
    if (headerActionsInner && headerActionsInner.classList.contains('active')) {
        if (!headerActionsInner.contains(event.target) && (!mobileMenuToggle || !mobileMenuToggle.contains(event.target))) {
            headerActionsInner.classList.remove('active');
        }
    }
}

function toggleMobileHeaderMenu(event) {
    if (event) event.stopPropagation();
    const inner = document.getElementById('headerActionsInner');
    if (inner) {
        inner.classList.toggle('active');
    }
}

function toggleUserMenu(event) {
    event.stopPropagation();
    document.getElementById('userDropdown').classList.toggle('active');
    // Close other menus if open
    document.getElementById('toolsDropdown').classList.remove('active');
    document.getElementById('miscDropdown').classList.remove('active');
}

function toggleToolsMenu(event) {
    event.stopPropagation();
    document.getElementById('toolsDropdown').classList.toggle('active');
    // Close other menus if open
    document.getElementById('userDropdown').classList.remove('active');
    document.getElementById('miscDropdown').classList.remove('active');
}

function toggleMiscMenu(event) {
    event.stopPropagation();
    document.getElementById('miscDropdown').classList.toggle('active');
    // Close other menus if open
    document.getElementById('userDropdown').classList.remove('active');
    document.getElementById('toolsDropdown').classList.remove('active');
}

async function loadPublicActivity() {
    const ordersEl = document.getElementById('recentOrdersFeed');
    const depositsEl = document.getElementById('recentDepositsFeed');
    if (!ordersEl || !depositsEl) return;
    try {
        const res = await fetch('/demo/shopaccount/api/public-activity');
        const data = await res.json();
        if (Array.isArray(data.orders)) {
            ordersEl.innerHTML = data.orders.map(o => `
                <div class="shop-activity-row">
                    <div class="act-text">
                        <span class="act-guest">${o.guest}</span>
                        mua <span class="act-qty">${o.qty}</span>
                        <span class="act-prod">${o.product}</span>
                        với giá <span class="act-price">${o.price}</span>
                    </div>
                    <span class="act-time-pill">${o.time_ago}</span>
                </div>
            `).join('');
        }
        if (Array.isArray(data.deposits)) {
            depositsEl.innerHTML = data.deposits.map(d => `
                <div class="shop-activity-row">
                    <div class="act-text">
                        <span class="act-guest">${d.guest}</span>
                        thực hiện nạp <span class="act-price">${d.amount}</span>
                        bằng <span class="act-qty">${d.method}</span>
                        thực nhận <span class="act-price">${d.amount}</span>
                    </div>
                    <span class="act-time-pill">${d.time_ago}</span>
                </div>
            `).join('');
        }
    } catch {}
}

document.addEventListener('DOMContentLoaded', loadPublicActivity);
