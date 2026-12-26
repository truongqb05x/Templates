let currentOrderPage = 1;
let currentBalancePage = 1;
let cachedOrders = [];

function switchTab(tabId) {
  document.querySelectorAll('.history-main-card').forEach(card => card.classList.remove('active'));
  const target = document.getElementById(tabId) || document.getElementById('order-history');
  if (target) target.classList.add('active');
}

function formatDateTime(isoStr) {
  if (!isoStr) return '';
  const d = new Date(isoStr);
  if (Number.isNaN(d.getTime())) return isoStr;
  const pad = n => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;
}

async function loadUserInfo() {
  try {
    const response = await fetch('/demo/shopaccount/api/user/status?t=' + Date.now());
    const data = await response.json();
    if (!data || !data.logged_in) {
      window.location.href = '/demo/shopaccount/login';
    }
  } catch (error) {
    console.error('Error loading user info:', error);
  }
}

async function loadOrders(filters = {}) {
  try {
    const limit = document.getElementById('order-limit-select')?.value || '10';
    const params = new URLSearchParams(filters);
    if (!params.has('limit')) params.append('limit', limit);
    if (!params.has('page')) params.append('page', currentOrderPage);

    const response = await fetch(`/demo/shopaccount/api/orders?${params.toString()}`);
    const data = await response.json();

    if (data.success) {
      cachedOrders = data.orders || [];
      renderOrdersTable(cachedOrders, Number(limit), data.total_orders ?? cachedOrders.length);
      renderPagination('order-pagination', data.current_page, data.total_pages, 'goToOrderPage');
    }
  } catch (error) {
    console.error('Error loading orders:', error);
  }
}

function renderOrdersTable(orders, limit = 10, totalCount = null) {
  const tbody = document.getElementById('ordersTableBody');
  const totalQtyEl = document.getElementById('orderTotalQty');
  const totalMoneyEl = document.getElementById('orderTotalMoney');
  const infoEl = document.getElementById('orderResultsInfo');

  const accountQuery = (document.getElementById('order-account-filter')?.value || '').trim().toLowerCase();
  const sortRange = document.getElementById('order-sort-select')?.value || 'all';
  const now = new Date();

  const visibleOrders = orders.filter(order => {
    if (accountQuery) {
      const hay = `${order.order_code || ''} ${order.product_name || ''} ${order.note || ''}`.toLowerCase();
      if (!hay.includes(accountQuery)) return false;
    }
    if (sortRange !== 'all' && order.created_at) {
      const created = new Date(order.created_at);
      const diffMs = now - created;
      if (sortRange === 'today' && created.toDateString() !== now.toDateString()) return false;
      if (sortRange === 'week' && diffMs > 7 * 86400000) return false;
      if (sortRange === 'month' && diffMs > 30 * 86400000) return false;
    }
    return true;
  });

  if (visibleOrders.length === 0) {
    tbody.innerHTML = `
      <tr>
        <td colspan="8" class="history-empty-cell">Không tìm thấy đơn hàng nào</td>
      </tr>
    `;
    if (totalQtyEl) totalQtyEl.textContent = '0';
    if (totalMoneyEl) totalMoneyEl.textContent = '0đ';
    if (infoEl) infoEl.textContent = `Showing ${limit} of 0 Results`;
    return;
  }

  let sumQty = 0;
  let sumMoney = 0;

  tbody.innerHTML = visibleOrders.map(order => {
    const qty = Number(order.quantity || 0);
    const amount = Number(order.total_amount || 0);
    sumQty += qty;
    sumMoney += amount;

    const noteVal = order.note && order.note !== 'No note' ? order.note : '';
    return `
      <tr>
        <td class="col-check">
          <input type="checkbox" class="order-row-check" value="${order.order_code}" />
        </td>
        <td>
          <div class="order-action-btns">
            <a href="/demo/shopaccount/order/${order.order_code}" class="order-act-btn order-act-view" title="Xem chi tiết">
              <i class="fas fa-eye"></i>
            </a>
            <button type="button" onclick="downloadOrder('${order.order_code}')" class="order-act-btn order-act-dl" title="Tải về .txt">
              <i class="fas fa-download"></i>
            </button>
          </div>
        </td>
        <td class="order-code-text">${order.order_code}</td>
        <td class="order-prod-name">${order.product_name || ''}</td>
        <td class="col-center"><span class="qty-pill-badge">${qty}</span></td>
        <td class="col-center"><span class="price-pill-badge">${amount.toLocaleString('vi-VN')}đ</span></td>
        <td>
          <textarea class="order-note-box" rows="1" placeholder="">${noteVal}</textarea>
        </td>
        <td>${formatDateTime(order.created_at)}</td>
      </tr>
    `;
  }).join('');

  if (totalQtyEl) totalQtyEl.textContent = String(sumQty);
  if (totalMoneyEl) totalMoneyEl.textContent = `${sumMoney.toLocaleString('vi-VN')}đ`;
  const count = totalCount !== null ? totalCount : visibleOrders.length;
  if (infoEl) infoEl.textContent = `Showing ${limit} of ${count} Results`;
}

function toggleSelectAllOrders(masterCheckbox) {
  document.querySelectorAll('.order-row-check').forEach(cb => {
    cb.checked = masterCheckbox.checked;
  });
}

function deleteSelectedOrders() {
  const checked = Array.from(document.querySelectorAll('.order-row-check:checked')).map(cb => cb.value);
  if (checked.length === 0) {
    if (typeof showNotify === 'function') {
      showNotify('error', 'Failure!', 'Vui lòng chọn ít nhất 1 đơn hàng để xóa.');
    }
    return;
  }
  cachedOrders = cachedOrders.filter(o => !checked.includes(o.order_code));
  const limit = Number(document.getElementById('order-limit-select')?.value || 10);
  renderOrdersTable(cachedOrders, limit, cachedOrders.length);
  const selectAll = document.getElementById('selectAllOrders');
  if (selectAll) selectAll.checked = false;
  if (typeof showNotify === 'function') {
    showNotify('success', 'Success!', `Đã xóa ${checked.length} đơn hàng khỏi danh sách hiển thị (demo).`, 1500);
  }
}

async function loadActivityLogs(filters = {}) {
  try {
    const params = new URLSearchParams(filters);
    if (!params.has('limit')) params.append('limit', '20');

    const response = await fetch(`/demo/shopaccount/api/activity-logs?${params.toString()}`);
    const data = await response.json();

    if (data.success) {
      renderActivityTable(data.logs || []);
    }
  } catch (error) {
    console.error('Error loading activity logs:', error);
  }
}

function renderActivityTable(logs) {
  const tbody = document.getElementById('logsTableBody');
  if (logs.length === 0) {
    tbody.innerHTML = '<tr><td colspan="3" class="history-empty-cell">Không tìm thấy hoạt động nào</td></tr>';
    return;
  }

  tbody.innerHTML = logs.map(log => `
    <tr>
      <td>${formatDateTime(log.created_at)}</td>
      <td>${log.action}</td>
      <td>${log.ip_address || 'N/A'}</td>
    </tr>
  `).join('');
}

async function loadBalanceHistory(filters = {}) {
  try {
    const params = new URLSearchParams(filters);
    if (!params.has('limit')) params.append('limit', '10');
    if (!params.has('page')) params.append('page', currentBalancePage);

    const response = await fetch(`/demo/shopaccount/api/balance-history?${params.toString()}`);
    const data = await response.json();

    if (data.success) {
      renderBalanceTable(data.history || []);
      renderPagination('balance-pagination', data.current_page, data.total_pages, 'goToBalancePage');
    }
  } catch (error) {
    console.error('Error loading balance history:', error);
  }
}

function renderBalanceTable(history) {
  const tbody = document.getElementById('balanceTableBody');
  if (history.length === 0) {
    tbody.innerHTML = '<tr><td colspan="6" class="history-empty-cell">Không tìm thấy giao dịch nào</td></tr>';
    return;
  }

  tbody.innerHTML = history.map(item => {
    const isPositive = parseFloat(item.amount_change) > 0;
    const changeClass = isPositive ? 'txt-amount-pos' : 'txt-amount-neg';
    const changeSign = isPositive ? '+' : '';
    return `
      <tr>
        <td>${formatDateTime(item.created_at)}</td>
        <td>${item.type || ''}</td>
        <td>${parseFloat(item.amount_before).toLocaleString('vi-VN')}đ</td>
        <td class="${changeClass}">${changeSign}${parseFloat(item.amount_change).toLocaleString('vi-VN')}đ</td>
        <td><strong>${parseFloat(item.amount_after).toLocaleString('vi-VN')}đ</strong></td>
        <td>${item.description || ''}</td>
      </tr>
    `;
  }).join('');
}

function handleSearch(type, resetPage = true) {
  if (type === 'orders') {
    if (resetPage) currentOrderPage = 1;
    const filters = {
      order_code: document.getElementById('order-code-filter').value,
      date_from: document.getElementById('order-date-filter').value
    };
    if (filters.date_from) filters.date_to = filters.date_from;
    loadOrders(filters);
  } else if (type === 'logs') {
    const filters = {
      action: document.getElementById('log-action-filter').value,
      ip_address: document.getElementById('log-ip-filter').value,
      date: document.getElementById('log-date-filter').value
    };
    loadActivityLogs(filters);
  } else if (type === 'balance') {
    if (resetPage) currentBalancePage = 1;
    const filters = {
      description: document.getElementById('balance-desc-filter').value,
      date: document.getElementById('balance-date-filter').value
    };
    loadBalanceHistory(filters);
  }
}

function clearFilter(type) {
  if (type === 'orders') {
    document.getElementById('order-code-filter').value = '';
    document.getElementById('order-account-filter').value = '';
    document.getElementById('order-date-filter').value = '';
    document.getElementById('order-sort-select').value = 'all';
    currentOrderPage = 1;
    loadOrders();
  } else if (type === 'logs') {
    document.getElementById('log-action-filter').value = '';
    document.getElementById('log-ip-filter').value = '';
    document.getElementById('log-date-filter').value = '';
    loadActivityLogs();
  } else if (type === 'balance') {
    document.getElementById('balance-desc-filter').value = '';
    document.getElementById('balance-date-filter').value = '';
    currentBalancePage = 1;
    loadBalanceHistory();
  }
}

function downloadOrder(orderCode) {
  fetch(`/demo/shopaccount/api/order/${orderCode}`)
    .then(res => res.json())
    .then(data => {
      if (data.success) {
        const content = data.items.map(item => item.account_content).join('\n');
        const blob = new Blob([content], { type: 'text/plain' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `${orderCode}.txt`;
        a.click();
        URL.revokeObjectURL(url);
      }
    })
    .catch(error => console.error('Download error:', error));
  return false;
}

function goToOrderPage(page) {
  currentOrderPage = page;
  handleSearch('orders', false);
}

function goToBalancePage(page) {
  currentBalancePage = page;
  handleSearch('balance', false);
}

function renderPagination(containerId, currentPage, totalPages, functionName) {
  const container = document.getElementById(containerId);
  if (!container) return;
  if (totalPages <= 1) {
    container.innerHTML = '';
    return;
  }

  let html = '';
  if (currentPage > 1) {
    html += `<a href="javascript:void(0)" class="page-link" onclick="${functionName}(${currentPage - 1})"><i class="fas fa-chevron-left"></i></a>`;
  } else {
    html += '<span class="page-link disabled"><i class="fas fa-chevron-left"></i></span>';
  }

  const startPage = Math.max(1, currentPage - 2);
  const endPage = Math.min(totalPages, currentPage + 2);
  for (let i = startPage; i <= endPage; i++) {
    if (i === currentPage) {
      html += `<span class="page-link active">${i}</span>`;
    } else {
      html += `<a href="javascript:void(0)" class="page-link" onclick="${functionName}(${i})">${i}</a>`;
    }
  }

  if (currentPage < totalPages) {
    html += `<a href="javascript:void(0)" class="page-link" onclick="${functionName}(${currentPage + 1})"><i class="fas fa-chevron-right"></i></a>`;
  } else {
    html += '<span class="page-link disabled"><i class="fas fa-chevron-right"></i></span>';
  }
  container.innerHTML = html;
}

document.addEventListener('DOMContentLoaded', async () => {
  const params = new URLSearchParams(window.location.search);
  const tab = params.get('tab') || 'order-history';
  switchTab(tab);

  await loadUserInfo();
  await Promise.all([loadOrders(), loadActivityLogs(), loadBalanceHistory()]);
});
