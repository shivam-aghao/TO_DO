/**
 * AIRA — Authentication Controller
 * Handles user login, registration, demo mode, and session persistence.
 */

document.addEventListener('DOMContentLoaded', () => {
  const path = window.location.pathname;
  const isLoginPage = path.endsWith('index.html') || path.endsWith('login.html') || path === '/' || path.endsWith('/static/') || path.endsWith('/static') || document.getElementById('login-form') !== null;

  if (isLoginPage) {
    initLoginPage();
  } else {
    initAppUserHeader();
  }
});

/**
 * Initializes Login and Registration page controls
 */
function initLoginPage() {
  const tabLogin = document.getElementById('tab-login');
  const tabSignup = document.getElementById('tab-signup');
  const loginForm = document.getElementById('login-form');
  const signupForm = document.getElementById('signup-form');
  const alertBox = document.getElementById('auth-alert');
  const alertMsg = document.getElementById('auth-alert-msg');
  const alertIcon = document.getElementById('auth-alert-icon');
  const demoBtn = document.getElementById('demo-login-btn');
  const forgotLink = document.getElementById('forgot-password-link');

  // Password toggle buttons
  setupPasswordToggle('toggle-login-pwd', 'login-password');
  setupPasswordToggle('toggle-signup-pwd', 'signup-password');

  // Tab switching
  if (tabLogin && tabSignup) {
    tabLogin.addEventListener('click', () => switchTab('login'));
    tabSignup.addEventListener('click', () => switchTab('signup'));
  }

  function switchTab(mode) {
    clearAlert();
    if (mode === 'login') {
      tabLogin.classList.add('active');
      tabLogin.setAttribute('aria-selected', 'true');
      tabSignup.classList.remove('active');
      tabSignup.setAttribute('aria-selected', 'false');
      loginForm.classList.add('active');
      signupForm.classList.remove('active');
    } else {
      tabSignup.classList.add('active');
      tabSignup.setAttribute('aria-selected', 'true');
      tabLogin.classList.remove('active');
      tabLogin.setAttribute('aria-selected', 'false');
      signupForm.classList.add('active');
      loginForm.classList.remove('active');
    }
  }

  // Alerts helper
  function showAlert(message, type = 'error') {
    if (!alertBox || !alertMsg) return;
    alertMsg.textContent = message;
    alertBox.className = `auth-alert active ${type === 'success' ? 'auth-alert-success' : 'auth-alert-error'}`;
    if (alertIcon) {
      alertIcon.className = type === 'success' ? 'fa-solid fa-circle-check' : 'fa-solid fa-circle-exclamation';
    }
  }

  function clearAlert() {
    if (alertBox) {
      alertBox.className = 'auth-alert';
      alertBox.style.display = 'none';
    }
  }

  // Handle Login submission
  if (loginForm) {
    loginForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      clearAlert();

      const email = document.getElementById('login-email').value.trim();
      const password = document.getElementById('login-password').value;
      const remember = document.getElementById('login-remember')?.checked ?? true;
      const submitBtn = document.getElementById('login-submit-btn');

      if (!email || !password) {
        showAlert('Please enter both your email address and password.', 'error');
        return;
      }

      setButtonLoading(submitBtn, true, 'Signing in...');

      try {
        const response = await fetch('/api/auth/login', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ email, password, remember })
        });

        const data = await response.json();

        if (!response.ok) {
          throw new Error(data.detail || data.message || 'Authentication failed');
        }

        // Store session in localStorage
        if (data.user) {
          localStorage.setItem('aira_user', JSON.stringify(data.user));
          if (data.access_token) {
            localStorage.setItem('aira_token', data.access_token);
          }
        }

        showAlert('Sign in successful! Redirecting to workspace...', 'success');
        setTimeout(() => {
          window.location.href = 'dashboard.html';
        }, 800);

      } catch (err) {
        showAlert(err.message || 'Invalid email or password.', 'error');
        setButtonLoading(submitBtn, false, '<span>Sign In to AIRA</span> <i class="fa-solid fa-arrow-right"></i>');
      }
    });
  }

  // Handle Sign Up submission
  if (signupForm) {
    signupForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      clearAlert();

      const name = document.getElementById('signup-name').value.trim();
      const email = document.getElementById('signup-email').value.trim();
      const password = document.getElementById('signup-password').value;
      const submitBtn = document.getElementById('signup-submit-btn');

      if (!email || !password) {
        showAlert('Please fill in all required fields.', 'error');
        return;
      }

      if (password.length < 6) {
        showAlert('Password must be at least 6 characters.', 'error');
        return;
      }

      setButtonLoading(submitBtn, true, 'Creating Account...');

      try {
        const response = await fetch('/api/auth/signup', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ name, email, password })
        });

        const data = await response.json();

        if (!response.ok) {
          throw new Error(data.detail || data.message || 'Failed to create account');
        }

        showAlert(data.message || 'Account created successfully! Switching to sign in...', 'success');
        
        // Auto-fill login email and switch to login tab
        setTimeout(() => {
          const loginEmailEl = document.getElementById('login-email');
          if (loginEmailEl) loginEmailEl.value = email;
          switchTab('login');
          setButtonLoading(submitBtn, false, '<span>Create Account</span> <i class="fa-solid fa-sparkles"></i>');
        }, 1200);

      } catch (err) {
        showAlert(err.message || 'Registration error. Please try again.', 'error');
        setButtonLoading(submitBtn, false, '<span>Create Account</span> <i class="fa-solid fa-sparkles"></i>');
      }
    });
  }

  // Demo Sign In
  if (demoBtn) {
    demoBtn.addEventListener('click', async () => {
      clearAlert();
      demoBtn.disabled = true;
      demoBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Authenticating Demo...';

      try {
        const response = await fetch('/api/auth/demo-login', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' }
        });
        const data = await response.json();

        if (data.user) {
          localStorage.setItem('aira_user', JSON.stringify(data.user));
          if (data.access_token) {
            localStorage.setItem('aira_token', data.access_token);
          }
        }

        showAlert('Signed in as Shivam! Opening workspace...', 'success');
        setTimeout(() => {
          window.location.href = 'dashboard.html';
        }, 700);

      } catch (err) {
        showAlert('Demo sign in failed. Please try normal login.', 'error');
        demoBtn.disabled = false;
        demoBtn.innerHTML = '<i class="fa-solid fa-bolt" style="color: var(--cyan-400);"></i> <span>Instant Sign-in as Shivam (Demo)</span>';
      }
    });
  }

  // Forgot password helper
  if (forgotLink) {
    forgotLink.addEventListener('click', async (e) => {
      e.preventDefault();
      const defaultEmail = document.getElementById('login-email')?.value?.trim() || '';
      const email = prompt('Enter your account email to receive a password reset link:', defaultEmail);
      if (!email || !email.trim()) return;
      try {
        const res = await fetch('/api/auth/forgot-password', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ email: email.trim() })
        });
        const data = await res.json();
        if (res.ok && data.success) {
          showAlert(data.message || 'Password reset email sent!', 'success');
        } else {
          showAlert(data.detail || 'Could not send reset email.', 'error');
        }
      } catch (err) {
        showAlert('Network error sending reset email.', 'error');
      }
    });
  }
}

/**
 * Setup password visibility toggle helper
 */
function setupPasswordToggle(btnId, inputId) {
  const btn = document.getElementById(btnId);
  const input = document.getElementById(inputId);
  if (!btn || !input) return;

  btn.addEventListener('click', () => {
    const isPwd = input.type === 'password';
    input.type = isPwd ? 'text' : 'password';
    btn.innerHTML = isPwd ? '<i class="fa-regular fa-eye-slash"></i>' : '<i class="fa-regular fa-eye"></i>';
  });
}

function setButtonLoading(btn, isLoading, text) {
  if (!btn) return;
  btn.disabled = isLoading;
  if (isLoading) {
    btn.innerHTML = `<i class="fa-solid fa-spinner fa-spin"></i> ${text}`;
  } else {
    btn.innerHTML = text;
  }
}

/**
 * Updates sidebar user badge on dashboard pages & binds logout
 */
function initAppUserHeader() {
  const token = localStorage.getItem('aira_token');
  if (!token) {
    window.location.href = 'index.html';
    return;
  }

  const user = getStoredUser();
  
  // Try to find user profile elements in sidebar
  const userNameEls = document.querySelectorAll('.user-name, #sidebar-user-name');
  const userEmailEls = document.querySelectorAll('.user-email, #sidebar-user-email');

  if (user) {
    userNameEls.forEach(el => el.textContent = user.name || 'Shivam');
    userEmailEls.forEach(el => el.textContent = user.email || 'shivamaghao0426@gmail.com');
  }

  // Bind logout button if present
  const logoutBtns = document.querySelectorAll('.btn-logout, #logout-btn, [data-action="logout"]');
  logoutBtns.forEach(btn => {
    btn.addEventListener('click', (e) => {
      e.preventDefault();
      logoutUser();
    });
  });
}

function getStoredUser() {
  try {
    const raw = localStorage.getItem('aira_user');
    return raw ? JSON.parse(raw) : { name: 'Shivam', email: 'shivamaghao0426@gmail.com' };
  } catch (e) {
    return { name: 'Shivam', email: 'shivamaghao0426@gmail.com' };
  }
}

function logoutUser() {
  if (window.airaRealtime && typeof window.airaRealtime.cleanup === 'function') {
    window.airaRealtime.cleanup();
  }
  ['aira_user', 'aira_token', 'aira_appearance', 'aira_read_notifs', 'taskflow_user_name'].forEach(k => {
    try { localStorage.removeItem(k); } catch (e) {}
  });
  try { sessionStorage.clear(); } catch (e) {}
  window.dispatchEvent(new CustomEvent('aira:auth-changed', { detail: { loggedOut: true } }));
  fetch('/api/auth/logout', { method: 'POST' }).catch(() => {});
  window.location.href = 'index.html';
}

window.getCurrentUser = getStoredUser;
window.airaAuth = {
  getStoredUser,
  logoutUser
};

