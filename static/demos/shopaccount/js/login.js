function showForm(formId) {
  const forms = document.querySelectorAll('.auth-form');
  forms.forEach(form => form.classList.remove('active'));

  const targetForm = document.getElementById(formId);
  if (targetForm) {
    targetForm.classList.add('active');
  }

  const bottomCard = document.getElementById('authBottomCard');
  if (bottomCard) {
    if (formId === 'forgot-form') {
      bottomCard.innerHTML = '<span>Bạn đã có tài khoản?</span> <a href="javascript:void(0)" onclick="showForm(\'login-form\')" class="auth-link">Đăng Nhập</a>';
    } else {
      bottomCard.innerHTML = '<span>Bạn chưa có tài khoản?</span> <a href="javascript:void(0)" onclick="showForm(\'register-form\')" class="auth-link">Đăng Ký Ngay</a>';
    }
  }
}

document.getElementById('shopLoginForm')?.addEventListener('submit', async (e) => {
  e.preventDefault();
  const username = e.target.querySelector('input[name="username"]').value.trim();
  const password = e.target.querySelector('input[name="password"]').value;

  try {
    const response = await fetch('/demo/shopaccount/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password })
    });
    const result = await response.json();

    if (result.success) {
      await showNotify('success', 'Success!', 'Đăng nhập thành công, đang chuyển hướng...', 1500);
      window.location.href = result.redirect;
    } else {
      showNotify('error', 'Failure!', result.message);
    }
  } catch (error) {
    console.error('Error:', error);
    showNotify('error', 'Failure!', 'Có lỗi xảy ra, vui lòng thử lại sau.');
  }
});

document.getElementById('shopRegisterForm')?.addEventListener('submit', async (e) => {
  e.preventDefault();
  const username = e.target.querySelector('input[name="username"]').value.trim();
  const email = e.target.querySelector('input[name="email"]').value.trim();
  const password = e.target.querySelector('input[name="password"]').value;
  const confirmPassword = e.target.querySelector('input[name="confirm_password"]').value;

  if (password !== confirmPassword) {
    showNotify('error', 'Failure!', 'Mật khẩu nhập lại không khớp.');
    return;
  }

  try {
    const response = await fetch('/demo/shopaccount/register', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, email, password, confirm_password: confirmPassword })
    });
    const result = await response.json();

    if (result.success) {
      await showNotify('success', 'Success!', result.message, 1800);
      window.location.href = result.redirect || '/demo/shopaccount';
    } else {
      showNotify('error', 'Failure!', result.message);
    }
  } catch (error) {
    console.error('Error:', error);
    showNotify('error', 'Failure!', 'Có lỗi xảy ra, vui lòng thử lại sau.');
  }
});

document.getElementById('shopForgotForm')?.addEventListener('submit', async (e) => {
  e.preventDefault();
  const email = e.target.querySelector('input[name="email"]').value.trim();
  if (!email) return;
  await showNotify('success', 'Success!', 'Nếu email tồn tại trong hệ thống, hướng dẫn khôi phục đã được gửi (demo).', 1800);
  showForm('login-form');
});

document.addEventListener('DOMContentLoaded', () => {
  const params = new URLSearchParams(window.location.search);
  if (params.get('tab') === 'register') {
    showForm('register-form');
  } else if (params.get('tab') === 'forgot') {
    showForm('forgot-form');
  }
});
