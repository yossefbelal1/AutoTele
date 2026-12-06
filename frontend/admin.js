// ==========================================
// JAVASCRIPT: Isolated Admin Dashboard Controller
// ==========================================

const API_BASE_URL = window.location.origin + "/api";

function escapeHtml(str) {
  if (typeof str !== 'string') return str;
  return str
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}

// Global Admin State
let tempEmail = null;
let tempPassword = null;
let currentChallengeToken = null;
let logEventSource = null;
let healthInterval = null;
let subscriptionsInterval = null;

// ==========================================
// 1. TOAST NOTIFICATION SYSTEM
// ==========================================
function showToast(message, type = "info", duration = 5000) {
  const container = document.getElementById("toast-container");
  if (!container) return;

  // Prevent duplicate toast spam if the exact same message is already visible
  const activeToasts = container.querySelectorAll(".toast-alert.show");
  for (const t of activeToasts) {
    if (t.textContent === message) {
      return;
    }
  }

  const toast = document.createElement("div");
  toast.className = `toast-alert ${type}`;
  toast.textContent = message;

  container.appendChild(toast);

  // Force reflow to trigger animation
  toast.offsetHeight;
  toast.classList.add("show");

  setTimeout(() => {
    toast.classList.remove("show");
    toast.addEventListener("transitionend", () => {
      toast.remove();
    });
  }, duration);
}

// ==========================================
// 2. ADMIN API FETCH MIDDLEWARE (SECURE)
// ==========================================
async function adminApiRequest(endpoint, options = {}) {
  const token = localStorage.getItem("admin_token");
  
  let url = `${API_BASE_URL}${endpoint}`;

  if (!options.headers) {
    options.headers = {};
  }
  if (token) {
    options.headers["Authorization"] = `Bearer ${token}`;
  }
  if (options.body instanceof FormData) {
    delete options.headers["Content-Type"];
  } else if (!options.headers["Content-Type"]) {
    options.headers["Content-Type"] = "application/json";
  }

  try {
    const response = await fetch(url, options);
    
    // Unauthorized check
    if (response.status === 401 || response.status === 403) {
      const hadToken = localStorage.getItem("admin_token") !== null;
      localStorage.removeItem("admin_token");
      if (hadToken) {
        showToast("انتهت الجلسة أو غير مسموح بالوصول. يرجى تسجيل الدخول الثنائي مجدداً.", "error");
      }
      showAuthScreen();
      throw new Error("Unauthorized - redirecting to login");
    }

    if (!response.ok) {
      let errorMessage = "حدث خطأ غير متوقع في خادم الإدارة.";
      try {
        const errorData = await response.json();
        if (errorData.detail) {
          if (typeof errorData.detail === "string") {
            errorMessage = errorData.detail;
          } else if (Array.isArray(errorData.detail)) {
            // Format FastAPI Pydantic validation error lists
            errorMessage = errorData.detail.map(err => {
              const field = err.loc ? err.loc[err.loc.length - 1] : "field";
              return `${field}: ${err.msg}`;
            }).join(" | ");
          } else {
            errorMessage = JSON.stringify(errorData.detail);
          }
        }
      } catch (e) {}
      showToast(errorMessage, "error");
      throw new Error(errorMessage);
    }

    return await response.json();
  } catch (error) {
    if (error.message && error.message.includes("Failed to fetch")) {
      showToast("فشل الاتصال بالخادم. يرجى التحقق من تشغيل FastAPI.", "error");
    }
    throw error;
  }
}

// ==========================================
// 3. ROUTER / VIEW CONTROLLER
// ==========================================
window.resetAdminLoginForm = function() {
  const otpGroup = document.getElementById("group-otp");
  if (otpGroup) otpGroup.classList.add("hidden");
  const btnText = document.getElementById("btn-login")?.querySelector(".btn-text");
  if (btnText) btnText.textContent = "تأكيد ومتابعة";
  const otpInput = document.getElementById("login-otp");
  if (otpInput) {
    otpInput.removeAttribute("required");
    otpInput.value = "";
  }
  const resetBtn = document.getElementById("btn-back-to-credentials");
  if (resetBtn) resetBtn.classList.add("hidden");
  currentChallengeToken = null;
  sessionStorage.removeItem("admin_challenge_token");
};

function showAuthScreen() {
  stopLogStream();
  const dash = document.getElementById("dashboard-view");
  if (dash) {
    dash.classList.add("hidden");
    dash.style.setProperty("display", "none", "important");
  }
  const auth = document.getElementById("auth-view");
  if (auth) {
    auth.classList.remove("hidden");
    auth.style.removeProperty("display");
  }
  
  // Reset fields
  document.getElementById("admin-login-form").reset();
  resetAdminLoginForm();
  tempEmail = null;
  tempPassword = null;
}

const ADMIN_ROUTE_MAP = {
  "/admin": "tab-stats",
  "/admin/": "tab-stats",
  "/admin/payments": "tab-payments",
  "/admin/campaigns": "tab-campaigns",
  "/admin/users": "tab-users",
  "/admin/broadcast": "tab-broadcast",
  "/admin/logs": "tab-logs",
  "/admin/health": "tab-health",
  "/admin/subscriptions": "tab-subscriptions"
};

const TAB_TO_ADMIN_ROUTE = {
  "tab-stats": "/admin",
  "tab-payments": "/admin/payments",
  "tab-campaigns": "/admin/campaigns",
  "tab-users": "/admin/users",
  "tab-broadcast": "/admin/broadcast",
  "tab-logs": "/admin/logs",
  "tab-health": "/admin/health",
  "tab-subscriptions": "/admin/subscriptions"
};

function navigateAdmin(route, pushState = true) {
  const token = localStorage.getItem("admin_token");
  if (!token) {
    showAuthScreen();
    return;
  }
  const cleanRoute = (route || "/admin").split("?")[0].replace(/\/$/, "") || "/admin";
  const targetTab = ADMIN_ROUTE_MAP[cleanRoute] || "tab-stats";
  const canonicalRoute = TAB_TO_ADMIN_ROUTE[targetTab] || "/admin";

  if (pushState && window.location.pathname !== canonicalRoute) {
    window.history.pushState(null, "", canonicalRoute);
  }

  showDashboardScreen(targetTab);
}

const TAB_TITLES = {
  "tab-stats": "الإحصائيات الحية",
  "tab-payments": "إيصالات الكريبتو",
  "tab-campaigns": "مراقبة المهام والحملات الحية",
  "tab-users": "إدارة المشتركين",
  "tab-broadcast": "بث إشعار عام",
  "tab-logs": "السجلات الحية",
  "tab-health": "صحة النظام وحل المشاكل",
  "tab-subscriptions": "دورة الاشتراكات"
};

function openAdminMobileDrawer() {
  const drawer = document.getElementById("admin-mobile-drawer");
  const backdrop = document.getElementById("admin-drawer-backdrop");
  if (drawer) drawer.classList.add("open");
  if (backdrop) {
    backdrop.classList.remove("hidden");
    backdrop.classList.add("active");
  }
  document.body.style.overflow = "hidden";
}

function closeAdminMobileDrawer() {
  const drawer = document.getElementById("admin-mobile-drawer");
  const backdrop = document.getElementById("admin-drawer-backdrop");
  if (drawer) drawer.classList.remove("open");
  if (backdrop) {
    backdrop.classList.remove("active");
    backdrop.classList.add("hidden");
  }
  document.body.style.overflow = "";
}
window.openAdminMobileDrawer = openAdminMobileDrawer;
window.closeAdminMobileDrawer = closeAdminMobileDrawer;

window.refreshCurrentAdminTab = function() {
  const currentPath = window.location.pathname.replace(/\/$/, "") || "/admin";
  const activeTab = ADMIN_ROUTE_MAP[currentPath] || "tab-stats";
  switchTab(activeTab);
  showToast("تم تحديث البيانات بنجاح!", "info");
};

function showDashboardScreen(preferredTab = null) {
  const auth = document.getElementById("auth-view");
  if (auth) {
    auth.classList.add("hidden");
    auth.style.setProperty("display", "none", "important");
  }
  const dash = document.getElementById("dashboard-view");
  if (dash) {
    dash.classList.remove("hidden");
    dash.style.removeProperty("display");
  }
  
  // Set display email if available
  const emailDisplay = document.getElementById("admin-email-display");
  if (emailDisplay) emailDisplay.textContent = "المشرف الرئيسي";
  const drawerEmailDisplay = document.getElementById("admin-drawer-email");
  if (drawerEmailDisplay) drawerEmailDisplay.textContent = "المشرف الرئيسي";
  
  const currentPath = window.location.pathname.replace(/\/$/, "") || "/admin";
  const activeTab = preferredTab || ADMIN_ROUTE_MAP[currentPath] || "tab-stats";
  switchTab(activeTab);
}

function switchTab(tabId) {
  // Hide all panels
  const panels = document.querySelectorAll(".tab-panel");
  panels.forEach(panel => panel.classList.add("hidden"));

  // Deactivate all nav buttons across desktop sidebar, mobile drawer, and bottom nav
  document.querySelectorAll(".nav-tab").forEach(tab => tab.classList.remove("active"));
  document.querySelectorAll(".drawer-nav-item").forEach(tab => tab.classList.remove("active"));
  document.querySelectorAll(".bottom-nav-item").forEach(tab => tab.classList.remove("active"));

  // Show active panel
  const activePanel = document.getElementById(tabId);
  if (activePanel) {
    activePanel.classList.remove("hidden");
  }

  // Activate matching elements across all navigation bars
  const activeNav = document.querySelector(`.nav-tab[data-tab="${tabId}"]`);
  if (activeNav) activeNav.classList.add("active");

  const activeDrawerNav = document.querySelector(`.drawer-nav-item[data-tab="${tabId}"]`);
  if (activeDrawerNav) activeDrawerNav.classList.add("active");

  const activeBottomNav = document.querySelector(`.bottom-nav-item[data-tab="${tabId}"]`);
  if (activeBottomNav) activeBottomNav.classList.add("active");

  // Update mobile and desktop page title
  const mobilePageTitle = document.getElementById("admin-mobile-page-title");
  if (mobilePageTitle) {
    mobilePageTitle.textContent = TAB_TITLES[tabId] || "لوحة المشرف";
  }
  const desktopPageTitle = document.getElementById("desktop-admin-page-title");
  if (desktopPageTitle) {
    desktopPageTitle.textContent = TAB_TITLES[tabId] || "لوحة التحكم والإحصائيات";
  }

  // Close mobile drawer upon switching
  closeAdminMobileDrawer();

  // Close log stream if navigating away from tab-logs
  if (tabId !== "tab-logs") {
    stopLogStream();
  }

  // Clear health stats polling if navigating away from tab-health
  if (tabId !== "tab-health") {
    stopHealthPolling();
  }

  // Clear subscription lifecycle polling if navigating away from tab-subscriptions
  if (tabId !== "tab-subscriptions") {
    stopSubscriptionsPolling();
  }

  // Clear campaigns polling if navigating away from tab-campaigns
  if (tabId !== "tab-campaigns") {
    stopCampaignsPolling();
  }
  
  // Load relevant tab data
  if (tabId === "tab-stats") {
    loadAdminStats();
  } else if (tabId === "tab-payments") {
    loadAdminPayments();
  } else if (tabId === "tab-campaigns") {
    loadAdminActiveCampaigns();
    startCampaignsPolling();
  } else if (tabId === "tab-users") {
    loadAdminUsers();
  } else if (tabId === "tab-broadcast") {
    document.getElementById("broadcast-message").value = "";
    if (typeof removeBroadcastMedia === "function") removeBroadcastMedia();
    if (typeof loadBroadcastAudience === "function") loadBroadcastAudience();
    if (typeof loadBroadcastHistory === "function") loadBroadcastHistory();
  } else if (tabId === "tab-logs") {
    loadLogTenants().then(() => startLogStream());
  } else if (tabId === "tab-health") {
    loadAdminHealth();
    startHealthPolling();
  } else if (tabId === "tab-subscriptions") {
    loadSubscriptionsLifecycle();
    startSubscriptionsPolling();
  }
}

function setButtonLoading(buttonId, isLoading) {
  const button = document.getElementById(buttonId);
  if (!button) return;

  const textNode = button.querySelector(".btn-text");
  const spinnerNode = button.querySelector(".spinner");

  if (isLoading) {
    button.disabled = true;
    if (textNode) textNode.style.opacity = "0.5";
    if (spinnerNode) spinnerNode.classList.remove("hidden");
  } else {
    button.disabled = false;
    if (textNode) textNode.style.opacity = "1";
    if (spinnerNode) spinnerNode.classList.add("hidden");
  }
}

// ==========================================
// 4. SECURE AUTHENTICATION FLOW
// ==========================================
async function handleAdminLogin(e) {
  e.preventDefault();

  const email = document.getElementById("login-email").value.trim();
  const password = document.getElementById("login-password").value;
  const otpGroup = document.getElementById("group-otp");
  const isOtpStep = otpGroup && !otpGroup.classList.contains("hidden");
  const otpCode = document.getElementById("login-otp")?.value.trim() || null;

  setButtonLoading("btn-login", true);

  try {
    if (!isOtpStep) {
      // Step 1: Submit email & password
      const response = await fetch(`${API_BASE_URL}/admin/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password })
      });

      const data = await response.json();

      if (!response.ok) {
        showToast(data.detail || "فشل تسجيل الدخول.", "error");
        return;
      }

      if (data.status === "otp_required" || data.status === "prompt_2fa") {
        // Store challenge token for verification step
        if (data.challenge_token) {
          sessionStorage.setItem("admin_challenge_token", data.challenge_token);
          currentChallengeToken = data.challenge_token;
        }
        otpGroup.classList.remove("hidden");
        const btnText = document.getElementById("btn-login").querySelector(".btn-text");
        if (btnText) btnText.textContent = "تأكيد كود 2FA وتسجيل الدخول 🚀";
        const otpInput = document.getElementById("login-otp");
        if (otpInput) {
          otpInput.setAttribute("required", "required");
          otpInput.value = "";
          setTimeout(() => otpInput.focus(), 150);
        }
        const backBtn = document.getElementById("btn-back-to-credentials");
        if (backBtn) backBtn.classList.remove("hidden");
        showToast(data.message || "تم إرسال كود التحقق 2FA عبر تليجرام!", "info");
        return;
      } else if (data.status === "success") {
        // Direct success (if 2FA was disabled or not required)
        localStorage.setItem("admin_token", data.access_token);
        showToast("تم تسجيل الدخول بنجاح!", "success");
        navigateAdmin(window.location.pathname.startsWith("/admin/") ? window.location.pathname : "/admin");
      }
    } else {
      // Step 2: Submit OTP with challenge token
      if (!otpCode || otpCode.length < 4) {
        showToast("يرجى إدخال كود التحقق 2FA المرسل إليك.", "warning");
        return;
      }

      const challengeToken = sessionStorage.getItem("admin_challenge_token") || currentChallengeToken;
      let response;
      if (challengeToken) {
        response = await fetch(`${API_BASE_URL}/admin/auth/verify-otp`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ challenge_token: challengeToken, otp_code: otpCode })
        });
      } else {
        response = await fetch(`${API_BASE_URL}/admin/auth/login`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ email, password, otp_code: otpCode })
        });
      }

      const data = await response.json();

      if (!response.ok) {
        showToast(data.detail || "كود التحقق غير صحيح أو منتهي الصلاحية.", "error");
        return;
      }

      if (data.status === "success" && data.access_token) {
        sessionStorage.removeItem("admin_challenge_token");
        currentChallengeToken = null;
        localStorage.setItem("admin_token", data.access_token);
        showToast("تم التحقق الثنائي وتسجيل الدخول بنجاح!", "success");
        navigateAdmin(window.location.pathname.startsWith("/admin/") ? window.location.pathname : "/admin");
      }
    }
  } catch (error) {
    console.error("Admin Login Error:", error);
    showToast("خطأ في الاتصال بالخادم.", "error");
  } finally {
    setButtonLoading("btn-login", false);
  }
}

// ==========================================
// 5. EXECUTIVE ANALYTICS & LIVE STATS ENGINE
// ==========================================
const ADMIN_PLAN_CATALOG = {
  trial:     { price: 0,   label: "تجريبية ($0)" },
  biweekly:  { price: 20,  label: "أسبوعين ($20)" },
  weekly:    { price: 20,  label: "أسبوعين ($20)" },
  monthly:   { price: 40,  label: "شهرية ($40)" },
  half_year: { price: 500, label: "6 شهور ($500)" },
  yearly:    { price: 999, label: "سنوية ($999)" }
};

let adminAutoRefreshEnabled = true;
let adminPlanChartMode = "count";
const adminChartInstances = {};
let execDashboardState = {
  stats: null,
  users: [],
  payments: [],
  campaigns: [],
  broadcasts: [],
  systemStats: null,
  expiring: null,
  lastSyncedAt: null
};

function updateAdminLastSyncLabel() {
  const el = document.getElementById("admin-last-sync-label");
  if (!el) return;
  try {
    const nowStr = new Date().toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
    el.textContent = `مزامنة ${nowStr}`;
  } catch (_) {
    el.textContent = "محدّث الآن";
  }
}

window.toggleAdminAutoRefresh = function() {
  adminAutoRefreshEnabled = !adminAutoRefreshEnabled;
  const btn = document.getElementById("btn-toggle-auto-refresh");
  const label = document.getElementById("auto-refresh-state-label");
  if (btn) btn.classList.toggle("is-active", adminAutoRefreshEnabled);
  if (label) label.textContent = adminAutoRefreshEnabled ? "تحديث تلقائي: 30s" : "التحديث التلقائي متوقف";
  showToast(adminAutoRefreshEnabled ? "تم تفعيل التحديث التلقائي كل 30 ثانية." : "تم إيقاف التحديث التلقائي مؤقتاً.", "info", 2200);
};

function setNavBadgeCount(id, count, isAlert = false) {
  const el = document.getElementById(id);
  if (!el) return;
  const num = Number(count) || 0;
  el.textContent = num;
  el.classList.toggle("hidden", num <= 0);
  el.classList.toggle("has-alert", Boolean(isAlert && num > 0));
}

function updateSidebarNavBadges() {
  const pendingPay = execDashboardState.stats?.pending_payments ?? execDashboardState.payments.filter(p => p.status === "pending").length;
  const pendingUsers = execDashboardState.users.filter(u => !u.is_archived && (u.is_pending_approval || u.operational_status === "pending_approval" || u.subscription_status === "pending_approval")).length;
  const activeCamps = execDashboardState.stats?.active_campaigns_now ?? execDashboardState.campaigns.filter(c => ["pending", "processing", "active", "running"].includes((c.status || "").toLowerCase())).length;
  const expCount = execDashboardState.expiring ? ((execDashboardState.expiring.expiring_24h?.length || 0) + (execDashboardState.expiring.expiring_2d?.length || 0)) : 0;

  setNavBadgeCount("nav-badge-payments", pendingPay, true);
  setNavBadgeCount("nav-badge-users", pendingUsers, true);
  setNavBadgeCount("nav-badge-campaigns", activeCamps, false);
  setNavBadgeCount("nav-badge-subs", expCount, expCount > 0);
}

function parseTimestampSafe(value) {
  if (!value) return null;
  const normalized = String(value).includes("T") ? String(value) : String(value).replace(" ", "T");
  const d = new Date(normalized);
  return Number.isNaN(d.getTime()) ? null : d;
}

function isWithinTimeframe(dateVal, timeframe) {
  if (!timeframe || timeframe === "all") return true;
  const d = parseTimestampSafe(dateVal);
  if (!d) return false;
  const now = new Date();
  if (timeframe === "today") {
    return d.getFullYear() === now.getFullYear() && d.getMonth() === now.getMonth() && d.getDate() === now.getDate();
  }
  const days = timeframe === "7d" ? 7 : 30;
  return (now.getTime() - d.getTime()) <= days * 86400000;
}

function upsertExecutiveChart(canvasId, emptyId, hasData, config) {
  const canvas = document.getElementById(canvasId);
  const emptyEl = document.getElementById(emptyId);
  if (!canvas) return;
  if (emptyEl) emptyEl.classList.toggle("visible", !hasData);

  if (typeof window.Chart === "undefined") return;

  if (!hasData) {
    if (adminChartInstances[canvasId]) {
      adminChartInstances[canvasId].destroy();
      delete adminChartInstances[canvasId];
    }
    return;
  }

  const existing = adminChartInstances[canvasId];
  if (existing && existing.config.type === config.type) {
    existing.data = config.data;
    existing.options = config.options;
    existing.update("none");
    return;
  }
  if (existing) {
    existing.destroy();
  }
  adminChartInstances[canvasId] = new window.Chart(canvas.getContext("2d"), config);
}

window.setPlanChartMode = function(mode) {
  adminPlanChartMode = mode === "value" ? "value" : "count";
  const btnCount = document.getElementById("btn-plan-mode-count");
  const btnValue = document.getElementById("btn-plan-mode-value");
  if (btnCount) btnCount.classList.toggle("active", adminPlanChartMode === "count");
  if (btnValue) btnValue.classList.toggle("active", adminPlanChartMode === "value");
  renderExecutiveAnalytics();
};

window.applyExecutiveDashboardFilters = function() {
  renderExecutiveAnalytics();
};

window.resetExecutiveDashboardFilters = function() {
  const tf = document.getElementById("stats-filter-timeframe");
  const pl = document.getElementById("stats-filter-plan");
  const st = document.getElementById("stats-filter-status");
  if (tf) tf.value = "all";
  if (pl) pl.value = "all";
  if (st) st.value = "all";
  renderExecutiveAnalytics();
};

function renderExecutiveAnalytics() {
  const tf = document.getElementById("stats-filter-timeframe")?.value || "30d";
  const planFilter = document.getElementById("stats-filter-plan")?.value || "all";
  const statusFilter = document.getElementById("stats-filter-status")?.value || "all";

  const stats = execDashboardState.stats || {};
  const allUsers = Array.isArray(execDashboardState.users) ? execDashboardState.users : [];
  const allPayments = Array.isArray(execDashboardState.payments) ? execDashboardState.payments : [];
  const allCampaigns = Array.isArray(execDashboardState.campaigns) ? execDashboardState.campaigns : [];
  const allBroadcasts = Array.isArray(execDashboardState.broadcasts) ? execDashboardState.broadcasts : [];
  const sys = execDashboardState.systemStats;
  const expiring = execDashboardState.expiring;

  // Filtered users matching bar controls
  const filteredUsers = allUsers.filter(u => {
    if (u.is_archived) return false;
    const uPlan = u.subscription_plan === "weekly" ? "biweekly" : (u.subscription_plan || "trial");
    if (planFilter !== "all" && uPlan !== planFilter) return false;
    if (statusFilter !== "all") {
      const isPending = u.is_pending_approval || u.subscription_status === "pending_approval";
      const isExpired = u.subscription_status === "expired" || u.is_sub_expired;
      if (statusFilter === "pending_approval" && !isPending) return false;
      if (statusFilter === "expired" && !isExpired) return false;
      if (statusFilter === "active" && (isPending || isExpired || u.subscription_status !== "active")) return false;
    }
    if (tf !== "all" && u.created_at && !isWithinTimeframe(u.created_at, tf)) return false;
    return true;
  });

  // Filtered payments matching timeframe + plan
  const filteredPayments = allPayments.filter(p => {
    const pPlan = p.plan_selected === "weekly" ? "biweekly" : (p.plan_selected || "trial");
    if (planFilter !== "all" && pPlan !== planFilter) return false;
    if (!isWithinTimeframe(p.created_at, tf)) return false;
    return true;
  });

  // 1. Tier-1 KPI Scorecards (strictly real backend values)
  const activePaidUsers = filteredUsers.filter(u => u.subscription_status === "active" && !u.is_sub_expired);
  let activePlanValueUsd = 0;
  let paidSubsCount = 0;
  activePaidUsers.forEach(u => {
    const info = ADMIN_PLAN_CATALOG[u.subscription_plan] || { price: 0 };
    activePlanValueUsd += info.price;
    if (info.price > 0) paidSubsCount++;
  });

  const elMrr = document.getElementById("exec-kpi-active-mrr");
  const elMrrSub = document.getElementById("exec-kpi-active-mrr-sub");
  const elMrrBadge = document.getElementById("exec-kpi-active-mrr-badge");
  if (elMrr) elMrr.textContent = allUsers.length > 0 ? `$${activePlanValueUsd.toLocaleString("en-US")}` : "--";
  if (elMrrSub) elMrrSub.textContent = `${paidSubsCount} باقة مدفوعة / ${activePaidUsers.length} نشط مطابق`;
  if (elMrrBadge) elMrrBadge.textContent = tf === "all" ? "كامل السجل" : tf;

  const approvedCount = filteredPayments.filter(p => p.status === "approved").length;
  const pendingPayCount = filteredPayments.filter(p => p.status === "pending").length;
  const totalPayCount = filteredPayments.length;
  const payConvPct = totalPayCount > 0 ? Math.round((approvedCount / totalPayCount) * 100) : 0;

  const elConv = document.getElementById("exec-kpi-conversion");
  const elConvSub = document.getElementById("exec-kpi-conversion-sub");
  const elConvBadge = document.getElementById("exec-kpi-conversion-badge");
  if (elConv) elConv.textContent = totalPayCount > 0 ? `${payConvPct}%` : (stats.approved_payments !== undefined ? `${Math.round(((stats.approved_payments || 0) / Math.max(1, stats.total_payments || 0)) * 100)}%` : "0%");
  if (elConvSub) elConvSub.textContent = `${approvedCount} مقبول من ${totalPayCount} معاملة`;
  if (elConvBadge) {
    elConvBadge.textContent = pendingPayCount > 0 ? `${pendingPayCount} معلق` : "مستقر";
    elConvBadge.className = `exec-delta-badge ${pendingPayCount > 0 ? "warn" : "up"}`;
  }

  const totalTg = stats.total_telegram_accounts || 0;
  const activeTg = stats.active_telegram_accounts || 0;
  const bannedTg = stats.banned_telegram_accounts || 0;
  const fleetPct = totalTg > 0 ? Math.round((activeTg / totalTg) * 100) : 0;

  const elFleet = document.getElementById("exec-kpi-fleet-uptime");
  const elFleetSub = document.getElementById("exec-kpi-fleet-uptime-sub");
  const elFleetBadge = document.getElementById("exec-kpi-fleet-uptime-badge");
  if (elFleet) elFleet.textContent = totalTg > 0 ? `${fleetPct}%` : "0%";
  if (elFleetSub) elFleetSub.textContent = `${activeTg} شغال من ${totalTg} محرك مربوط`;
  if (elFleetBadge) {
    elFleetBadge.textContent = bannedTg > 0 ? `${bannedTg} محظور` : "صحي";
    elFleetBadge.className = `exec-delta-badge ${bannedTg > 0 ? "down" : "up"}`;
  }

  const pendingRegCount = allUsers.filter(u => !u.is_archived && (u.is_pending_approval || u.subscription_status === "pending_approval")).length;
  const expiring48Count = expiring ? ((expiring.expiring_24h?.length || 0) + (expiring.expiring_2d?.length || 0)) : 0;
  const riskTotal = pendingRegCount + expiring48Count + (stats.pending_payments || 0);

  const elRisk = document.getElementById("exec-kpi-expiring-risk");
  const elRiskSub = document.getElementById("exec-kpi-expiring-risk-sub");
  const elRiskBadge = document.getElementById("exec-kpi-expiring-risk-badge");
  if (elRisk) elRisk.textContent = riskTotal;
  if (elRiskSub) elRiskSub.textContent = `${expiring48Count} ينتهي قريباً • ${pendingRegCount} تسجيل • ${stats.pending_payments || 0} دفع`;
  if (elRiskBadge) {
    elRiskBadge.textContent = riskTotal > 0 ? "يتطلب إجراء" : "آمن";
    elRiskBadge.className = `exec-delta-badge ${riskTotal > 0 ? "warn" : "up"}`;
  }

  // 2. Charts (Chart.js v4.5.1)
  const commonTooltip = {
    backgroundColor: "#0b111e",
    titleColor: "#f8fafc",
    bodyColor: "#cbd5e1",
    borderColor: "rgba(148, 163, 184, 0.28)",
    borderWidth: 1,
    padding: 10,
    rtl: true
  };

  // Chart 1: Plans Mix (Doughnut)
  const planBuckets = [
    { key: "trial", label: "تجريبية", color: "#64748b", count: 0, value: 0 },
    { key: "biweekly", label: "أسبوعين ($20)", color: "#38bdf8", count: 0, value: 0 },
    { key: "monthly", label: "شهرية ($40)", color: "#10b981", count: 0, value: 0 },
    { key: "half_year", label: "6 شهور ($500)", color: "#a78bfa", count: 0, value: 0 },
    { key: "yearly", label: "سنوية ($999)", color: "#e11d48", count: 0, value: 0 }
  ];
  filteredUsers.forEach(u => {
    const key = u.subscription_plan === "weekly" ? "biweekly" : (u.subscription_plan || "trial");
    const bucket = planBuckets.find(b => b.key === key) || planBuckets[0];
    bucket.count += 1;
    bucket.value += (ADMIN_PLAN_CATALOG[u.subscription_plan]?.price || 0);
  });
  const planDataVals = planBuckets.map(b => adminPlanChartMode === "value" ? b.value : b.count);
  const hasPlanData = planDataVals.some(v => v > 0);
  upsertExecutiveChart("chart-plans-mix", "empty-chart-plans-mix", hasPlanData, {
    type: "doughnut",
    data: {
      labels: planBuckets.map(b => b.label),
      datasets: [{
        data: planDataVals,
        backgroundColor: planBuckets.map(b => b.color),
        borderColor: "#101726",
        borderWidth: 2,
        hoverOffset: 6
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: { duration: 200 },
      cutout: "62%",
      plugins: {
        legend: {
          position: "bottom",
          rtl: true,
          labels: { color: "#cbd5e1", font: { family: "Cairo", size: 11, weight: "600" }, boxWidth: 11, padding: 12 }
        },
        tooltip: commonTooltip
      }
    }
  });

  // Chart 2: Tenant & Fleet Operational Status (Horizontal Bar)
  const fleetCounts = {
    active: 0,
    unlinked: 0,
    pending: 0,
    expired: 0,
    problem: 0,
    archived: 0
  };
  allUsers.forEach(u => {
    if (u.is_archived) { fleetCounts.archived += 1; return; }
    const isPending = u.is_pending_approval || u.operational_status === "pending_approval" || u.subscription_status === "pending_approval";
    const isProb = u.has_banned_bot || u.has_error || u.operational_status === "banned" || u.operational_status === "error";
    if (isPending) fleetCounts.pending += 1;
    else if (isProb) fleetCounts.problem += 1;
    else if (u.subscription_status === "expired" || u.is_sub_expired) fleetCounts.expired += 1;
    else if (u.operational_status === "unlinked" || u.telegram_accounts_count === 0) fleetCounts.unlinked += 1;
    else fleetCounts.active += 1;
  });
  const fleetSeries = [fleetCounts.active, fleetCounts.unlinked, fleetCounts.pending, fleetCounts.expired, fleetCounts.problem, fleetCounts.archived];
  upsertExecutiveChart("chart-fleet-status", "empty-chart-fleet-status", fleetSeries.some(v => v > 0), {
    type: "bar",
    data: {
      labels: ["نشط وشغال", "غير مربوط", "بانتظار التفعيل", "منتهي الصلاحية", "مشاكل/محظور", "الأرشيف"],
      datasets: [{
        label: "الحسابات",
        data: fleetSeries,
        backgroundColor: ["#10b981", "#38bdf8", "#f59e0b", "#94a3b8", "#e11d48", "#475569"],
        borderRadius: 6,
        maxBarThickness: 22
      }]
    },
    options: {
      indexAxis: "y",
      responsive: true,
      maintainAspectRatio: false,
      animation: { duration: 200 },
      layout: { padding: { right: 12, left: 10, top: 4, bottom: 4 } },
      plugins: { legend: { display: false }, tooltip: commonTooltip },
      scales: {
        x: { beginAtZero: true, ticks: { precision: 0, color: "#94a3b8" }, grid: { color: "rgba(148,163,184,0.08)" } },
        y: { ticks: { autoSkip: false, padding: 6, color: "#e2e8f0", font: { family: "Cairo", size: 11 } }, grid: { display: false } }
      }
    }
  });

  // Chart 3: Real Payments & Broadcasts Date Timeline
  const dateMap = {};
  filteredPayments.forEach(p => {
    const day = (p.created_at || "").split(" ")[0].split("T")[0];
    if (!day) return;
    if (!dateMap[day]) dateMap[day] = { approved: 0, pending: 0, broadcasts: 0 };
    if (p.status === "approved") dateMap[day].approved += 1;
    else dateMap[day].pending += 1;
  });
  allBroadcasts.forEach(b => {
    if (!isWithinTimeframe(b.created_at, tf)) return;
    const day = (b.created_at || "").split(" ")[0].split("T")[0];
    if (!day) return;
    if (!dateMap[day]) dateMap[day] = { approved: 0, pending: 0, broadcasts: 0 };
    dateMap[day].broadcasts += 1;
  });
  const sortedDays = Object.keys(dateMap).sort().slice(-14);
  upsertExecutiveChart("chart-activity-timeline", "empty-chart-activity-timeline", sortedDays.length > 0, {
    type: "bar",
    data: {
      labels: sortedDays.map(d => d.slice(5)),
      datasets: [
        { label: "دفعات مقبولة", data: sortedDays.map(d => dateMap[d].approved), backgroundColor: "#10b981", borderRadius: 4 },
        { label: "دفعات معلقة/مرفوضة", data: sortedDays.map(d => dateMap[d].pending), backgroundColor: "#f59e0b", borderRadius: 4 },
        { label: "حملات بث", data: sortedDays.map(d => dateMap[d].broadcasts), backgroundColor: "#38bdf8", borderRadius: 4 }
      ]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: { duration: 200 },
      plugins: {
        legend: { position: "bottom", rtl: true, labels: { color: "#cbd5e1", font: { family: "Cairo", size: 11 }, boxWidth: 10 } },
        tooltip: commonTooltip
      },
      scales: {
        x: { ticks: { color: "#94a3b8" }, grid: { display: false } },
        y: { beginAtZero: true, ticks: { precision: 0, color: "#94a3b8" }, grid: { color: "rgba(148,163,184,0.08)" } }
      }
    }
  });

  // Chart 4: Campaign Pipeline Health (Real tasks from /admin/campaigns/active)
  const campCounts = { running: 0, pending: 0, completed: 0, failed: 0 };
  allCampaigns.forEach(c => {
    const s = (c.status || "").toLowerCase();
    if (s === "running" || s === "processing" || s === "active") campCounts.running += 1;
    else if (s === "pending") campCounts.pending += 1;
    else if (s === "completed") campCounts.completed += 1;
    else if (s === "failed" || s === "stopped" || s === "cancelled") campCounts.failed += 1;
  });
  const campData = [campCounts.completed, campCounts.running, campCounts.pending, campCounts.failed];
  upsertExecutiveChart("chart-campaigns-health", "empty-chart-campaigns-health", campData.some(v => v > 0), {
    type: "bar",
    data: {
      labels: ["مكتملة", "جارية الآن", "في الانتظار", "متعثرة/متوقفة"],
      datasets: [{
        label: "المهام",
        data: campData,
        backgroundColor: ["#38bdf8", "#10b981", "#f59e0b", "#e11d48"],
        borderRadius: 6,
        maxBarThickness: 36
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: { duration: 200 },
      plugins: { legend: { display: false }, tooltip: commonTooltip },
      scales: {
        x: { ticks: { color: "#cbd5e1", font: { family: "Cairo", size: 11 } }, grid: { display: false } },
        y: { beginAtZero: true, ticks: { precision: 0, color: "#94a3b8" }, grid: { color: "rgba(148,163,184,0.08)" } }
      }
    }
  });

  // 3. Executive Attention Queue
  const attentionContainer = document.getElementById("exec-attention-list");
  if (attentionContainer) {
    const items = [];
    if (pendingRegCount > 0) {
      items.push({
        sev: "sev-warning",
        title: `${pendingRegCount} طلب تسجيل جديد بانتظار المراجعة والتفعيل`,
        desc: "حسابات جديدة تحتاج قرار القبول أو الرفض من تبويب إدارة المشتركين.",
        route: "/admin/users",
        filter: "pending",
        cta: "مراجعة الطلبات"
      });
    }
    if ((stats.pending_payments || 0) > 0) {
      items.push({
        sev: "sev-critical",
        title: `${stats.pending_payments} إيصال دفع USDT بانتظار التأكيد`,
        desc: "راجع معرف المعاملة TxID وعيّن البروكسي المخصص لتفعيل الاشتراك فوراً.",
        route: "/admin/payments",
        cta: "فحص الإيصالات"
      });
    }
    if (expiring48Count > 0) {
      items.push({
        sev: "sev-warning",
        title: `${expiring48Count} اشتراك يقترب من الانتهاء خلال 48 ساعة`,
        desc: "تابع حالة تنبيهات التجديد التلقائي قبل توقف المحركات السحابية.",
        route: "/admin/subscriptions",
        cta: "عرض الاشتراكات"
      });
    }
    if (fleetCounts.problem > 0 || bannedTg > 0) {
      items.push({
        sev: "sev-critical",
        title: `${Math.max(fleetCounts.problem, bannedTg)} حسابات أو محركات بحالة خطأ / حظر`,
        desc: "يوصى بفتح نافذة التشخيص الفردي وفحص البروكسي أو إعادة المزامنة.",
        route: "/admin/users",
        filter: "problem",
        cta: "تصفية المشاكل"
      });
    }
    if (items.length === 0) {
      items.push({
        sev: "sev-ok",
        title: "العمليات مستقرة بالكامل — لا توجد مهام عاجلة",
        desc: "جميع الإيصالات والموافقات وحسابات التليجرام المربوطة في حالة طبيعية.",
        route: "/admin/health",
        cta: "عرض صحة الخادم"
      });
    }
    attentionContainer.innerHTML = items.map(item => `
      <div class="adm-attention-item ${item.sev}">
        <div class="adm-attention-meta">
          <span class="adm-attention-title">${escapeHtml(item.title)}</span>
          <span class="adm-attention-desc">${escapeHtml(item.desc)}</span>
        </div>
        <button type="button" class="adm-btn-ghost" onclick="${item.filter ? `navigateAdmin('${item.route}'); setTimeout(() => setAdminUserFilter('${item.filter}'), 180);` : `navigateAdmin('${item.route}')`}">
          <span>${escapeHtml(item.cta)}</span>
        </button>
      </div>
    `).join("");
  }

  // 4. Live Server Telemetry Snapshot
  if (sys) {
    const cpu = Math.round(sys.cpu_percent || 0);
    const ramPct = Math.round(sys.ram?.percent || 0);
    const diskPct = Math.round(sys.disk?.percent || 0);
    const elCpu = document.getElementById("exec-snap-cpu-val");
    const elCpuBar = document.getElementById("exec-snap-cpu-bar");
    const elRam = document.getElementById("exec-snap-ram-val");
    const elRamBar = document.getElementById("exec-snap-ram-bar");
    const elDisk = document.getElementById("exec-snap-disk-val");
    const elDiskBar = document.getElementById("exec-snap-disk-bar");
    const elDb = document.getElementById("exec-snap-db-pill");
    const elRedis = document.getElementById("exec-snap-redis-pill");
    if (elCpu) elCpu.textContent = `${cpu}%`;
    if (elCpuBar) elCpuBar.style.width = `${cpu}%`;
    if (elRam) elRam.textContent = `${ramPct}%`;
    if (elRamBar) elRamBar.style.width = `${ramPct}%`;
    if (elDisk) elDisk.textContent = `${diskPct}%`;
    if (elDiskBar) elDiskBar.style.width = `${diskPct}%`;
    if (elDb) {
      elDb.textContent = sys.db_healthy ? "PostgreSQL: متصل" : "PostgreSQL: خطأ";
      elDb.className = `exec-delta-badge ${sys.db_healthy ? "up" : "down"}`;
    }
    if (elRedis) {
      elRedis.textContent = sys.redis_healthy ? "Redis: متصل" : "Redis: خطأ";
      elRedis.className = `exec-delta-badge ${sys.redis_healthy ? "up" : "down"}`;
    }
  }
}

window.exportExecutiveSnapshotCSV = function() {
  const s = execDashboardState.stats || {};
  const rows = [
    ["Metric", "Value"],
    ["Total Users", s.total_users ?? 0],
    ["Active Subscriptions / Bots", s.users_with_active_bot ?? s.active_subscriptions ?? 0],
    ["Unlinked Users", s.users_unlinked ?? 0],
    ["Expired Subscriptions", s.expired_subscriptions ?? 0],
    ["Active Telegram Accounts", s.active_telegram_accounts ?? 0],
    ["Banned Telegram Accounts", s.banned_telegram_accounts ?? 0],
    ["Pending Crypto Payments", s.pending_payments ?? 0],
    ["Approved Crypto Payments", s.approved_payments ?? 0],
    ["Published Today", s.total_published_today ?? 0],
    ["Published This Month", s.total_published_month ?? 0],
    ["Campaign Success Rate (%)", s.success_rate ?? 0],
    ["Active Campaigns Now", s.active_campaigns_now ?? 0]
  ];
  downloadCSVFile(`autotele-executive-snapshot-${new Date().toISOString().slice(0, 10)}.csv`, rows);
};

function downloadCSVFile(filename, rows) {
  const csv = "\uFEFF" + rows.map(r => r.map(v => `"${String(v ?? "").replace(/"/g, '""')}"`).join(",")).join("\n");
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
  showToast(`تم تصدير الملف: ${filename}`, "success", 2500);
}

async function loadAdminStats() {
  try {
    const [statsRes, usersRes, paymentsRes, campsRes, broadcastsRes, sysRes, expRes] = await Promise.allSettled([
      adminApiRequest("/admin/stats"),
      adminApiRequest("/admin/users"),
      adminApiRequest("/admin/payments"),
      adminApiRequest("/admin/campaigns/active"),
      adminApiRequest("/admin/broadcast/history"),
      adminApiRequest("/admin/system-stats"),
      adminApiRequest("/admin/subscriptions/expiring")
    ]);

    if (statsRes.status === "fulfilled" && statsRes.value) {
      const stats = statsRes.value;
      execDashboardState.stats = stats;

      const elTotal = document.getElementById("admin-stat-total-users");
      if (elTotal) elTotal.textContent = stats.total_users;

      const elActive = document.getElementById("admin-stat-active-subs");
      if (elActive) elActive.textContent = stats.users_with_active_bot !== undefined ? stats.users_with_active_bot : stats.active_subscriptions;

      const elUnlinked = document.getElementById("admin-stat-unlinked-users");
      if (elUnlinked) elUnlinked.textContent = stats.users_unlinked !== undefined ? stats.users_unlinked : 0;

      const elExpired = document.getElementById("admin-stat-expired-subs");
      if (elExpired) elExpired.textContent = stats.expired_subscriptions;

      const elTg = document.getElementById("admin-stat-total-tg");
      if (elTg) {
        if (stats.banned_telegram_accounts) {
          elTg.innerHTML = `<span style="color: #4ade80;">${stats.active_telegram_accounts} شغال</span> <span style="font-size: 13px; color: #f87171;">/ ${stats.banned_telegram_accounts} محظور</span>`;
        } else {
          elTg.textContent = `${stats.active_telegram_accounts || 0} شغال`;
        }
      }

      const elPay = document.getElementById("admin-stat-pending-payments");
      if (elPay) elPay.textContent = stats.pending_payments;

      const elPubToday = document.getElementById("admin-stat-published-today");
      if (elPubToday) elPubToday.textContent = (stats.total_published_today || 0).toLocaleString("en-US");

      const elPubMonth = document.getElementById("admin-stat-published-month");
      if (elPubMonth) elPubMonth.textContent = (stats.total_published_month || 0).toLocaleString("en-US");

      const elSuccessRate = document.getElementById("admin-stat-success-rate");
      if (elSuccessRate) elSuccessRate.textContent = `${stats.success_rate !== undefined ? stats.success_rate : 100}%`;

      const elActiveCamp = document.getElementById("admin-stat-active-campaigns");
      if (elActiveCamp) elActiveCamp.textContent = stats.active_campaigns_now !== undefined ? stats.active_campaigns_now : 0;
    }

    if (usersRes.status === "fulfilled" && Array.isArray(usersRes.value)) {
      execDashboardState.users = usersRes.value;
      currentAdminUsers = usersRes.value;
      adminUsersData = usersRes.value;
      window.currentAdminUsers = currentAdminUsers;
      window.adminUsersData = currentAdminUsers;
    }
    if (paymentsRes.status === "fulfilled" && Array.isArray(paymentsRes.value)) {
      execDashboardState.payments = paymentsRes.value;
      currentAdminPayments = paymentsRes.value;
    }
    if (campsRes.status === "fulfilled" && campsRes.value?.tasks) {
      execDashboardState.campaigns = campsRes.value.tasks;
    }
    if (broadcastsRes.status === "fulfilled" && broadcastsRes.value?.campaigns) {
      execDashboardState.broadcasts = broadcastsRes.value.campaigns;
    }
    if (sysRes.status === "fulfilled" && sysRes.value) {
      execDashboardState.systemStats = sysRes.value;
    }
    if (expRes.status === "fulfilled" && expRes.value) {
      execDashboardState.expiring = expRes.value;
    }

    execDashboardState.lastSyncedAt = Date.now();
    updateAdminLastSyncLabel();
    updateSidebarNavBadges();
    renderExecutiveAnalytics();
  } catch (error) {
    console.error("Failed to load admin stats:", error);
  }
}

// ==========================================
// 6. CRYPTO PAYMENTS ENGINE (WITH FILTER, SORT & CSV)
// ==========================================
let currentAdminPayments = [];
let currentPaymentStatusFilter = "all";
let currentPaymentsSort = { key: "created_at", dir: "desc" };

window.setPaymentStatusFilter = function(status, btn) {
  currentPaymentStatusFilter = status || "all";
  document.querySelectorAll("[data-pay-filter]").forEach(el => {
    el.classList.toggle("active", el.getAttribute("data-pay-filter") === currentPaymentStatusFilter);
  });
  if (btn) btn.classList.add("active");
  renderAdminPaymentsView();
};

window.togglePaymentsSort = function(key) {
  if (currentPaymentsSort.key === key) {
    currentPaymentsSort.dir = currentPaymentsSort.dir === "asc" ? "desc" : "asc";
  } else {
    currentPaymentsSort = { key, dir: key === "id" || key === "created_at" ? "desc" : "asc" };
  }
  renderAdminPaymentsView();
};

window.exportPaymentsCSV = function() {
  const rows = [["ID", "Email", "Plan", "TxID", "Status", "Created At"]];
  getFilteredSortedPayments().forEach(p => {
    rows.push([p.id, p.email, p.plan_selected, p.txid, p.status, p.created_at]);
  });
  downloadCSVFile(`autotele-payments-${new Date().toISOString().slice(0, 10)}.csv`, rows);
};

function getFilteredSortedPayments() {
  const query = (document.getElementById("admin-payments-search")?.value || "").toLowerCase().trim();
  const list = currentAdminPayments.filter(p => {
    if (currentPaymentStatusFilter !== "all" && p.status !== currentPaymentStatusFilter) return false;
    if (query) {
      const hay = `${p.id} ${p.email || ""} ${p.txid || ""} ${p.plan_selected || ""} ${p.status || ""}`.toLowerCase();
      if (!hay.includes(query)) return false;
    }
    return true;
  });

  const { key, dir } = currentPaymentsSort;
  const mult = dir === "asc" ? 1 : -1;
  return list.sort((a, b) => {
    if (key === "id") return ((a.id || 0) - (b.id || 0)) * mult;
    return String(a[key] || "").localeCompare(String(b[key] || "")) * mult;
  });
}

async function loadAdminPayments() {
  const tbody = document.getElementById("admin-payments-table-body");
  const mobileContainer = document.getElementById("admin-payments-mobile-cards");
  const countBadge = document.getElementById("payments-count-badge");
  
  if (tbody) tbody.innerHTML = `<tr><td colspan="7" class="text-center">جاري تحميل البيانات...</td></tr>`;
  if (mobileContainer) mobileContainer.innerHTML = `<div style="text-align: center; padding: 24px; color: #708499;">جاري تحميل البيانات...</div>`;

  try {
    const payments = await adminApiRequest("/admin/payments");
    currentAdminPayments = Array.isArray(payments) ? payments : [];
    execDashboardState.payments = currentAdminPayments;
    updateAdminLastSyncLabel();
    updateSidebarNavBadges();
    if (countBadge) countBadge.textContent = `${currentAdminPayments.length} معاملة`;
    renderAdminPaymentsView();
  } catch (error) {
    console.error("Failed to load admin payments:", error);
    if (tbody) tbody.innerHTML = `<tr><td colspan="7" class="text-center red-text">فشل تحميل إيصالات الدفع.</td></tr>`;
    if (mobileContainer) mobileContainer.innerHTML = `<div style="text-align: center; padding: 24px; color: #f87171;">فشل تحميل إيصالات الدفع.</div>`;
  }
}

window.renderAdminPaymentsView = function() {
  const tbody = document.getElementById("admin-payments-table-body");
  const mobileContainer = document.getElementById("admin-payments-mobile-cards");
  const countBadge = document.getElementById("payments-count-badge");
  const payments = getFilteredSortedPayments();

  if (countBadge) {
    countBadge.textContent = payments.length === currentAdminPayments.length
      ? `${payments.length} معاملة`
      : `${payments.length} / ${currentAdminPayments.length} معاملة`;
  }

  if (payments.length === 0) {
    if (tbody) tbody.innerHTML = `<tr><td colspan="7" class="text-center" style="padding: 28px; color: #94a3b8;">لا توجد إيصالات دفع مطابقة للتصفية الحالية.</td></tr>`;
    if (mobileContainer) mobileContainer.innerHTML = `<div style="text-align: center; padding: 24px; color: #708499;">لا توجد إيصالات دفع مطابقة.</div>`;
    return;
  }

  if (tbody) tbody.innerHTML = "";
  if (mobileContainer) mobileContainer.innerHTML = "";

  payments.forEach(payment => {
    let statusLabel = payment.status;
    let statusClass = "";
    let statusBadge = "";
    if (payment.status === "pending") {
      statusLabel = "قيد المراجعة";
      statusClass = "gold-text";
      statusBadge = `<span style="background: rgba(234, 179, 8, 0.15); color: #eab308; border: 1px solid rgba(234, 179, 8, 0.3); padding: 3px 8px; border-radius: 6px; font-size: 11px; font-weight: 700;">🟡 قيد المراجعة</span>`;
    } else if (payment.status === "approved") {
      statusLabel = "مقبول ومفعل";
      statusClass = "green-text";
      statusBadge = `<span style="background: rgba(34, 197, 94, 0.15); color: #4ade80; border: 1px solid rgba(34, 197, 94, 0.3); padding: 3px 8px; border-radius: 6px; font-size: 11px; font-weight: 700;">🟢 مقبول ومفعل</span>`;
    } else if (payment.status === "rejected") {
      statusLabel = "مرفوض";
      statusClass = "red-text";
      statusBadge = `<span style="background: rgba(239, 68, 68, 0.15); color: #f87171; border: 1px solid rgba(239, 68, 68, 0.3); padding: 3px 8px; border-radius: 6px; font-size: 11px; font-weight: 700;">🔴 مرفوض</span>`;
    }

    const planInfo = ADMIN_PLAN_CATALOG[payment.plan_selected];
    const planName = planInfo ? planInfo.label : escapeHtml(payment.plan_selected);

    let actionButtons = "";
    if (payment.status === "pending") {
      actionButtons = `
        <div class="action-btn-group">
          <button type="button" class="btn-table btn-approve" onclick="approveCryptoPayment(${payment.id})">قبول وتفعيل</button>
          <button type="button" class="btn-table btn-reject" onclick="rejectCryptoPayment(${payment.id})">رفض</button>
        </div>
      `;
    } else {
      actionButtons = `<span style="font-size: 11px; color: #708499;">لا توجد إجراءات</span>`;
    }

    if (tbody) {
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td class="tnum">#${payment.id}</td>
        <td>${escapeHtml(payment.email)}</td>
        <td style="white-space: nowrap;">${planName}</td>
        <td class="mono-code" style="font-size: 11px; max-width: 175px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;" title="${escapeHtml(payment.txid)}">${escapeHtml(payment.txid)}</td>
        <td class="tnum" style="white-space: nowrap; direction: ltr;">${escapeHtml(payment.created_at)}</td>
        <td class="${statusClass}">${statusBadge || statusLabel}</td>
        <td style="text-align: center;">${actionButtons}</td>
      `;
      tbody.appendChild(tr);

      if (payment.status === "pending") {
        const proxyTr = document.createElement("tr");
        proxyTr.className = "proxy-form-row";
        proxyTr.innerHTML = `
          <td colspan="7" style="background: rgba(255, 255, 255, 0.015); border-top: none; padding: 12px 24px;">
            <div class="proxy-fields" style="display: flex; gap: 15px; align-items: center; justify-content: flex-start; flex-wrap: wrap;">
              <span style="font-size: 12px; font-weight: 600; color: #a5b4fc;">بيانات البروكسي المخصص (SOCKS5):</span>
              <input type="text" id="proxy-host-${payment.id}" placeholder="Host (الخادم)" style="background-color: #17212b; border: 1px solid rgba(255, 255, 255, 0.08); border-radius: 6px; padding: 6px 12px; color: #fff; font-size: 13px; outline: none; width: 160px;" />
              <input type="number" id="proxy-port-${payment.id}" placeholder="Port (المنفذ)" style="background-color: #17212b; border: 1px solid rgba(255, 255, 255, 0.08); border-radius: 6px; padding: 6px 12px; color: #fff; font-size: 13px; outline: none; width: 90px;" />
              <input type="text" id="proxy-user-${payment.id}" placeholder="User (اسم المستخدم)" style="background-color: #17212b; border: 1px solid rgba(255, 255, 255, 0.08); border-radius: 6px; padding: 6px 12px; color: #fff; font-size: 13px; outline: none; width: 130px;" />
              <input type="password" id="proxy-pass-${payment.id}" placeholder="Pass (كلمة المرور)" style="background-color: #17212b; border: 1px solid rgba(255, 255, 255, 0.08); border-radius: 6px; padding: 6px 12px; color: #fff; font-size: 13px; outline: none; width: 130px;" />
            </div>
          </td>
        `;
        tbody.appendChild(proxyTr);
      }
    }

    if (mobileContainer) {
      let mobilePending = "";
      if (payment.status === "pending") {
        mobilePending = `
          <div class="apc-proxy-box" style="background: rgba(15, 23, 42, 0.7); border: 1px solid rgba(165, 180, 252, 0.2); border-radius: 10px; padding: 10px; margin-top: 8px;">
            <div style="font-size: 11.5px; font-weight: 700; color: #a5b4fc; margin-bottom: 6px;">بيانات البروكسي (SOCKS5):</div>
            <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 6px;">
              <input type="text" id="m-proxy-host-${payment.id}" placeholder="Host (الخادم)" style="background: #17212b; border: 1px solid rgba(255,255,255,0.1); border-radius: 6px; padding: 6px 8px; color: #fff; font-size: 12px; width: 100%; box-sizing: border-box;" />
              <input type="number" id="m-proxy-port-${payment.id}" placeholder="Port" style="background: #17212b; border: 1px solid rgba(255,255,255,0.1); border-radius: 6px; padding: 6px 8px; color: #fff; font-size: 12px; width: 100%; box-sizing: border-box;" />
              <input type="text" id="m-proxy-user-${payment.id}" placeholder="User" style="background: #17212b; border: 1px solid rgba(255,255,255,0.1); border-radius: 6px; padding: 6px 8px; color: #fff; font-size: 12px; width: 100%; box-sizing: border-box;" />
              <input type="password" id="m-proxy-pass-${payment.id}" placeholder="Pass" style="background: #17212b; border: 1px solid rgba(255,255,255,0.1); border-radius: 6px; padding: 6px 8px; color: #fff; font-size: 12px; width: 100%; box-sizing: border-box;" />
            </div>
          </div>
          <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-top: 10px;">
            <button type="button" class="btn-card-action btn-card-approve" onclick="approveCryptoPayment(${payment.id}, true)" style="background: rgba(34, 197, 94, 0.2); color: #4ade80; border: 1px solid rgba(34, 197, 94, 0.4); padding: 8px; border-radius: 8px; font-weight: 700; cursor: pointer;">
              <span>✅ قبول وتفعيل</span>
            </button>
            <button type="button" class="btn-card-action btn-card-reject" onclick="rejectCryptoPayment(${payment.id})" style="background: rgba(239, 68, 68, 0.15); color: #f87171; border: 1px solid rgba(239, 68, 68, 0.3); padding: 8px; border-radius: 8px; font-weight: 700; cursor: pointer;">
              <span>❌ رفض</span>
            </button>
          </div>
        `;
      }

      const mCard = document.createElement("div");
      mCard.className = "admin-payment-card";
      mCard.innerHTML = `
        <div style="display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 8px;">
          <div>
            <span style="font-family: monospace; font-weight: 800; font-size: 13px; color: #38bdf8;">معاملة #${payment.id}</span>
            <div style="font-size: 13px; font-weight: 700; color: #fff; margin-top: 2px;">${escapeHtml(payment.email)}</div>
          </div>
          ${statusBadge}
        </div>
        <div style="display: flex; justify-content: space-between; align-items: center; background: rgba(15, 23, 42, 0.5); border-radius: 8px; padding: 8px 10px; margin-bottom: 6px; font-size: 12px;">
          <div><span style="color: #94a3b8;">الباقة: </span><strong style="color: #38bdf8;">${planName}</strong></div>
          <div style="color: #64748b; font-size: 11px;">${escapeHtml(payment.created_at)}</div>
        </div>
        <div style="background: rgba(15, 23, 42, 0.7); border-radius: 6px; padding: 6px 8px; margin-bottom: 6px;">
          <span style="font-size: 10.5px; color: #94a3b8; display: block;">معرف التحويل (TxID):</span>
          <code style="font-family: monospace; font-size: 11px; color: #e2e8f0; word-break: break-all; direction: ltr; display: block;">${escapeHtml(payment.txid)}</code>
        </div>
        ${mobilePending}
      `;
      mobileContainer.appendChild(mCard);
    }
  });
};

window.approveCryptoPayment = async function(paymentId, isMobile = false) {
  if (!confirm("هل أنت متأكد من قبول هذا الإيصال وتفعيل الاشتراك للمستخدم؟")) return;
  try {
    const hostPrefix = isMobile ? `m-proxy-host-${paymentId}` : `proxy-host-${paymentId}`;
    const portPrefix = isMobile ? `m-proxy-port-${paymentId}` : `proxy-port-${paymentId}`;
    const userPrefix = isMobile ? `m-proxy-user-${paymentId}` : `proxy-user-${paymentId}`;
    const passPrefix = isMobile ? `m-proxy-pass-${paymentId}` : `proxy-pass-${paymentId}`;

    const hostVal = (document.getElementById(hostPrefix)?.value || document.getElementById(`proxy-host-${paymentId}`)?.value || "").trim();
    const portVal = (document.getElementById(portPrefix)?.value || document.getElementById(`proxy-port-${paymentId}`)?.value || "").trim();
    const userVal = (document.getElementById(userPrefix)?.value || document.getElementById(`proxy-user-${paymentId}`)?.value || "").trim();
    const passVal = (document.getElementById(passPrefix)?.value || document.getElementById(`proxy-pass-${paymentId}`)?.value || "").trim();

    const payload = {
      payment_id: paymentId,
      action: "approve"
    };

    if (hostVal) {
      payload.proxy_host = hostVal;
      payload.proxy_port = portVal ? parseInt(portVal, 10) : null;
      payload.proxy_username = userVal || null;
      payload.proxy_password = passVal || null;
    }

    const res = await adminApiRequest("/admin/verify-payment", {
      method: "POST",
      body: JSON.stringify(payload)
    });
    showToast(res.message || "تم قبول إيصال الدفع وتفعيل الاشتراك بنجاح!", "success");
    loadAdminPayments();
  } catch (error) {
    console.error(error);
  }
};

window.rejectCryptoPayment = async function(paymentId) {
  if (!confirm("هل أنت متأكد من رفض هذا الإيصال؟")) return;
  try {
    const payload = {
      payment_id: paymentId,
      action: "reject"
    };
    const res = await adminApiRequest("/admin/verify-payment", {
      method: "POST",
      body: JSON.stringify(payload)
    });
    showToast(res.message || "تم رفض إيصال الدفع بنجاح.", "success");
    loadAdminPayments();
  } catch (error) {
    console.error(error);
  }
};

// ==========================================
// 7. USER MANAGEMENT & SMART TRIAGE ENGINE
// ==========================================
let currentAdminUsers = [];
let adminUsersData = [];
window.currentAdminUsers = currentAdminUsers;
window.adminUsersData = currentAdminUsers;
let currentAdminUserFilter = 'all';
let adminUsersViewMode = localStorage.getItem("admin_users_view_mode") || "cards";

window.setAdminUsersViewMode = function(mode) {
  adminUsersViewMode = mode === "rows" ? "rows" : "cards";
  localStorage.setItem("admin_users_view_mode", adminUsersViewMode);
  const btnCards = document.getElementById("btn-users-view-cards");
  const btnRows = document.getElementById("btn-users-view-rows");
  if (btnCards) btnCards.classList.toggle("active", adminUsersViewMode === "cards");
  if (btnRows) btnRows.classList.toggle("active", adminUsersViewMode === "rows");
  const cardsGrid = document.getElementById("admin-users-cards-grid");
  const tableWrap = document.getElementById("admin-users-table-wrapper");
  if (cardsGrid) cardsGrid.classList.toggle("hidden", adminUsersViewMode !== "cards");
  if (tableWrap) tableWrap.classList.toggle("hidden", adminUsersViewMode !== "rows");
  if (typeof renderFilteredAdminUsers === "function" && Array.isArray(currentAdminUsers) && currentAdminUsers.length > 0) {
    renderFilteredAdminUsers();
  }
};

function updateTriageChipCounts(users) {
  const cAll = users.length;
  let cLive = 0;
  let cPending = 0;
  let cArchive = 0;
  let cSecurity = 0;
  let cProblem = 0;
  let cExpiring = 0;
  let cRunning = 0;
  let cUnlinked = 0;

  const now = new Date();

  users.forEach(u => {
    if (!u.is_archived) cLive++;
    if (u.is_archived && u.archive_type !== 'security_blocked') cArchive++;
    if (u.archive_type === 'security_blocked' || u.subscription_status === 'banned') cSecurity++;

    // Pending Approval check (جديد بانتظار تفعيل التجربة)
    const isPending = u.is_pending_approval || u.operational_status === 'pending_approval' || u.subscription_status === 'pending_approval';
    if (isPending) cPending++;

    // Problem check: banned/error userbot, or active bot with expired subscription
    const isProblem = !u.is_archived && (u.has_banned_bot || u.has_error || 
      (u.banned_engines_count && u.banned_engines_count > 0) ||
      (u.bot_status && (u.bot_status.includes('error') || u.bot_status.includes('banned'))) ||
      (u.operational_status === 'banned' || u.operational_status === 'error') ||
      (u.has_active_bot && u.subscription_status === 'expired'));
    if (isProblem) cProblem++;

    // Expiring check: valid within next 3 days
    if (!u.is_archived && u.subscription_end && u.subscription_status !== 'expired' && !u.is_sub_expired && !isPending) {
      const expDate = new Date(u.subscription_end.split(' ')[0]);
      const diffDays = (expDate - now) / (1000 * 3600 * 24);
      if (diffDays >= 0 && diffDays <= 3) cExpiring++;
    }

    // Running check
    const isRunning = !u.is_archived && (u.is_publishing || (u.active_campaigns && u.active_campaigns > 0) || u.operational_status === 'active');
    if (isRunning) cRunning++;

    // Unlinked check
    const isUnlinked = !u.is_archived && (u.operational_status === 'unlinked' || u.telegram_accounts_count === 0) && !isPending;
    if (isUnlinked) cUnlinked++;
  });

  const elAll = document.getElementById("triage-count-all");
  const elLive = document.getElementById("triage-count-live");
  const elPending = document.getElementById("triage-count-pending");
  const elArchive = document.getElementById("triage-count-archive");
  const elSecurity = document.getElementById("triage-count-security");
  const elProb = document.getElementById("triage-count-problem");
  const elExp = document.getElementById("triage-count-expiring");
  const elRun = document.getElementById("triage-count-running");
  const elUnlink = document.getElementById("triage-count-unlinked");

  if (elAll) elAll.textContent = cAll;
  if (elLive) elLive.textContent = cLive;
  if (elPending) elPending.textContent = cPending;
  if (elArchive) elArchive.textContent = cArchive;
  if (elSecurity) elSecurity.textContent = cSecurity;
  if (elProb) elProb.textContent = cProblem;
  if (elExp) elExp.textContent = cExpiring;
  if (elRun) elRun.textContent = cRunning;
  if (elUnlink) elUnlink.textContent = cUnlinked;
}

window.setAdminUserFilter = function(filterKey) {
  currentAdminUserFilter = filterKey;
  document.querySelectorAll(".triage-chip").forEach(chip => {
    if (chip.getAttribute("data-filter") === filterKey) {
      chip.classList.add("active");
    } else {
      chip.classList.remove("active");
    }
  });
  renderFilteredAdminUsers();
};

async function loadAdminUsers() {
  const tbody = document.getElementById("admin-users-table-body");
  const mobileContainer = document.getElementById("admin-users-mobile-cards");
  const countBadge = document.getElementById("users-count-badge");
  
  if (tbody) tbody.innerHTML = `<tr><td colspan="7" class="text-center" style="padding: 24px; color: #708499;">جاري تحميل بيانات المشتركين...</td></tr>`;
  if (mobileContainer) mobileContainer.innerHTML = `<div style="text-align: center; padding: 24px; color: #708499;">جاري تحميل بيانات المشتركين...</div>`;

  try {
    const users = await adminApiRequest("/admin/users");
    currentAdminUsers = users || [];
    adminUsersData = currentAdminUsers;
    window.currentAdminUsers = currentAdminUsers;
    window.adminUsersData = currentAdminUsers;
    if (countBadge) countBadge.textContent = `${currentAdminUsers.length} مشترك`;

    if (currentAdminUsers.length === 0) {
      if (tbody) tbody.innerHTML = `<tr><td colspan="7" class="text-center" style="padding: 24px; color: #708499;">لا يوجد مستخدمون مسجلون حالياً.</td></tr>`;
      if (mobileContainer) mobileContainer.innerHTML = `<div style="text-align: center; padding: 24px; color: #708499;">لا يوجد مستخدمون مسجلون حالياً.</div>`;
      return;
    }

    // Update broadcast audience selectors
    if (typeof populateBroadcastTargets === "function") {
      populateBroadcastTargets(currentAdminUsers);
    }

    updateTriageChipCounts(currentAdminUsers);
    renderFilteredAdminUsers();

    // Wire instant search filter
    const searchInput = document.getElementById("admin-users-search");
    if (searchInput) {
      searchInput.oninput = function() {
        renderFilteredAdminUsers();
      };
    }
  } catch (error) {
    console.error("Failed to load admin users:", error);
    if (tbody) tbody.innerHTML = `<tr><td colspan="7" class="text-center red-text" style="padding: 24px;">فشل تحميل قائمة المستخدمين.</td></tr>`;
    if (mobileContainer) mobileContainer.innerHTML = `<div style="text-align: center; padding: 24px; color: #f87171;">فشل تحميل قائمة المستخدمين.</div>`;
  }
}

function renderFilteredAdminUsers() {
  const tbody = document.getElementById("admin-users-table-body");
  const mobileContainer = document.getElementById("admin-users-mobile-cards");
  const query = (document.getElementById("admin-users-search")?.value || "").toLowerCase().trim();
  const now = new Date();

  // 1. Populate Dedicated Pending Registrations Card (if pending users exist)
  const pendingUsers = currentAdminUsers.filter(u => u.is_pending_approval || u.operational_status === 'pending_approval' || u.subscription_status === 'pending_approval');
  const pendingContainer = document.getElementById("pending-registrations-container");
  const pendingTbody = document.getElementById("admin-pending-users-table-body");
  const pendingCountBadge = document.getElementById("pending-users-count-badge");

  if (pendingContainer) {
    if (pendingUsers.length > 0) {
      pendingContainer.style.display = "block";
      if (pendingCountBadge) pendingCountBadge.textContent = `${pendingUsers.length} طلب جديد`;
      if (pendingTbody) {
        pendingTbody.innerHTML = "";
        pendingUsers.forEach(u => {
          const rawName = u.full_name || u.email.split('@')[0];
          const initials = rawName.substring(0, 2).toUpperCase();
          const tr = document.createElement("tr");
          tr.style.borderBottom = "1px solid rgba(255,255,255,0.06)";
          tr.innerHTML = `
            <td><span style="font-family: monospace; font-weight: 700; color: #fbbf24; background: rgba(245, 158, 11, 0.12); padding: 4px 8px; border-radius: 6px; border: 1px solid rgba(245, 158, 11, 0.3);">#${u.id}</span></td>
            <td>
              <div style="display: flex; align-items: center; gap: 10px;">
                <div style="width: 36px; height: 36px; border-radius: 50%; background: linear-gradient(135deg, #78350f, #451a03); border: 1px solid rgba(245, 158, 11, 0.4); display: flex; align-items: center; justify-content: center; font-weight: 800; font-size: 13px; color: #fef08a; flex-shrink: 0;">
                  ${escapeHtml(initials)}
                </div>
                <div>
                  <div style="color: #fff; font-size: 13.5px; font-weight: 700;">${escapeHtml(rawName)}</div>
                  <div style="color: #94a3b8; font-size: 12px; font-family: monospace;">${escapeHtml(u.email)}</div>
                </div>
              </div>
            </td>
            <td style="color: #94a3b8; font-size: 12px; font-family: monospace;">${u.created_at || 'الآن'}</td>
            <td>
              <span style="display: inline-flex; align-items: center; gap: 5px; background: rgba(245, 158, 11, 0.15); color: #fbbf24; border: 1px solid rgba(245, 158, 11, 0.3); padding: 3px 8px; border-radius: 6px; font-size: 11px; font-weight: 700;">
                ⏳ بانتظار الموافقة
              </span>
            </td>
            <td style="text-align: center;">
              <div style="display: flex; align-items: center; justify-content: center; gap: 8px;">
                <button type="button" class="btn-approve-trial" onclick="event.stopPropagation(); approveUserTrial(${u.id})" title="تفعيل 3 أيام تجريبية مجانية">
                  <span>⚡ تفعيل 3 أيام</span>
                </button>
                <button type="button" class="btn-reject-trial" onclick="event.stopPropagation(); rejectUserRegistration(${u.id})" title="رفض وحظر الحساب">
                  <span>🚫 رفض</span>
                </button>
              </div>
            </td>
          `;
          pendingTbody.appendChild(tr);
        });
      }
    } else {
      pendingContainer.style.display = "none";
    }
  }

  let filtered = currentAdminUsers.filter(user => {
    const isPending = user.is_pending_approval || user.operational_status === 'pending_approval' || user.subscription_status === 'pending_approval';

    // 1. Triage Filter
    if (currentAdminUserFilter === 'live') {
      if (user.is_archived) return false;
    } else if (currentAdminUserFilter === 'archive') {
      if (!user.is_archived || user.archive_type === 'security_blocked') return false;
    } else if (currentAdminUserFilter === 'security') {
      if (user.archive_type !== 'security_blocked' && user.subscription_status !== 'banned') return false;
    } else if (currentAdminUserFilter === 'pending') {
      if (!isPending) return false;
    } else if (currentAdminUserFilter === 'problem') {
      if (user.is_archived) return false;
      const isProblem = user.has_banned_bot || user.has_error || 
        (user.banned_engines_count && user.banned_engines_count > 0) ||
        (user.bot_status && (user.bot_status.includes('error') || user.bot_status.includes('banned'))) ||
        (user.operational_status === 'banned' || user.operational_status === 'error') ||
        (user.has_active_bot && user.subscription_status === 'expired');
      if (!isProblem) return false;
    } else if (currentAdminUserFilter === 'expiring') {
      if (user.is_archived || isPending) return false;
      if (!user.subscription_end || user.subscription_status === 'expired' || user.is_sub_expired) return false;
      const expDate = new Date(user.subscription_end.split(' ')[0]);
      const diffDays = (expDate - now) / (1000 * 3600 * 24);
      if (diffDays < 0 || diffDays > 3) return false;
    } else if (currentAdminUserFilter === 'running') {
      if (user.is_archived) return false;
      const isRunning = user.is_publishing || (user.active_campaigns && user.active_campaigns > 0) || user.operational_status === 'active';
      if (!isRunning) return false;
    } else if (currentAdminUserFilter === 'unlinked') {
      if (user.is_archived || isPending) return false;
      const isUnlinked = user.operational_status === 'unlinked' || user.telegram_accounts_count === 0;
      if (!isUnlinked) return false;
    }

    // 2. Plan & Search Filters
    const planSelectVal = document.getElementById("admin-users-plan-filter")?.value || "all";
    if (planSelectVal !== "all") {
      const normalizedPlan = user.subscription_plan === "weekly" ? "biweekly" : (user.subscription_plan || "trial");
      if (normalizedPlan !== planSelectVal) return false;
    }

    if (query) {
      const rawName = user.full_name || user.email.split('@')[0];
      const searchKeywords = `${rawName} ${user.email} ${(user.phones || []).join(' ')} #${user.id} ${user.operational_label || ''} ${user.last_login_ip || ''} ${(user.ip_addresses || []).join(' ')} ${user.notes || ''}`.toLowerCase();
      if (!searchKeywords.includes(query)) return false;
    }

    return true;
  });

  // Sort Users cleanly
  const sortMode = document.getElementById("admin-users-sort")?.value || "id_desc";
  filtered.sort((a, b) => {
    if (sortMode === "id_asc") return (a.id || 0) - (b.id || 0);
    if (sortMode === "expiry_asc") {
      const da = a.subscription_end ? new Date(a.subscription_end.replace(" ", "T")).getTime() : Number.MAX_SAFE_INTEGER;
      const db = b.subscription_end ? new Date(b.subscription_end.replace(" ", "T")).getTime() : Number.MAX_SAFE_INTEGER;
      return da - db;
    }
    if (sortMode === "engines_desc") {
      return (b.telegram_accounts_count || 0) - (a.telegram_accounts_count || 0);
    }
    return (b.id || 0) - (a.id || 0);
  });

  window.lastFilteredAdminUsers = filtered;

  const cardsGrid = document.getElementById("admin-users-cards-grid");
  const tableWrap = document.getElementById("admin-users-table-wrapper");
  const btnCards = document.getElementById("btn-users-view-cards");
  const btnRows = document.getElementById("btn-users-view-rows");
  const isCardsMode = adminUsersViewMode !== "rows";
  if (btnCards) btnCards.classList.toggle("active", isCardsMode);
  if (btnRows) btnRows.classList.toggle("active", !isCardsMode);
  if (cardsGrid) cardsGrid.classList.toggle("hidden", !isCardsMode);
  if (tableWrap) tableWrap.classList.toggle("hidden", isCardsMode);

  if (tbody) tbody.innerHTML = "";
  if (cardsGrid) cardsGrid.innerHTML = "";
  if (mobileContainer) mobileContainer.innerHTML = "";

  if (filtered.length === 0) {
    if (tbody) tbody.innerHTML = `<tr><td colspan="7" class="text-center" style="padding: 32px; color: #708499;">لا توجد حسابات مطابقة للفلتر المحدد.</td></tr>`;
    if (cardsGrid) cardsGrid.innerHTML = `<div style="grid-column: 1 / -1; text-align: center; padding: 36px; color: #94a3b8; border: 1px dashed rgba(148,163,184,0.2); border-radius: 14px;">لا توجد حسابات مطابقة للفلتر المحدد.</div>`;
    if (mobileContainer) mobileContainer.innerHTML = `<div style="text-align: center; padding: 32px; color: #708499;">لا توجد حسابات مطابقة للفلتر المحدد.</div>`;
    return;
  }

  filtered.forEach(user => {
    const isPending = user.is_pending_approval || user.operational_status === 'pending_approval' || user.subscription_status === 'pending_approval';

    // 1. User Identity & Initials
    const idBadge = `<span style="font-family: monospace; font-weight: 700; color: #38bdf8; background: rgba(56, 189, 248, 0.12); padding: 4px 8px; border-radius: 6px; border: 1px solid rgba(56, 189, 248, 0.25);">#${user.id}</span>`;
    const rawName = user.full_name || user.email.split('@')[0];
    const initials = rawName.substring(0, 2).toUpperCase();
    const roleTag = user.is_admin ? `<span class="badge" style="background: rgba(225, 29, 72, 0.15); color: #f43f5e; border: 1px solid rgba(225, 29, 72, 0.3); font-size: 10px; padding: 2px 6px; border-radius: 4px; font-weight: 700; margin-right: 6px;">مدير</span>` : '';

    // 2. Subscription Plan Badge
    let planBadge = '';
    if (user.is_archived) {
      if (user.archive_type === 'security_blocked') {
        planBadge = `<span style="background: rgba(239, 68, 68, 0.15); color: #f87171; border: 1px solid rgba(239, 68, 68, 0.3); padding: 3px 8px; border-radius: 6px; font-size: 11px; font-weight: 700;">🚫 مطرود ومحظور</span>`;
      } else {
        planBadge = `<span style="background: rgba(148, 163, 184, 0.15); color: #94a3b8; border: 1px solid rgba(148, 163, 184, 0.3); padding: 3px 8px; border-radius: 6px; font-size: 11px; font-weight: 700;">🗄️ مؤرشف (${escapeHtml(user.subscription_plan || 'تجريبي')})</span>`;
      }
    } else if (isPending) {
      planBadge = `<span style="background: rgba(245, 158, 11, 0.15); color: #fbbf24; border: 1px solid rgba(245, 158, 11, 0.3); padding: 3px 8px; border-radius: 6px; font-size: 11px; font-weight: 700;">⏳ بانتظار الموافقة</span>`;
    } else if (user.subscription_plan === "yearly") {
      planBadge = `<span style="background: rgba(234, 179, 8, 0.15); color: #eab308; border: 1px solid rgba(234, 179, 8, 0.3); padding: 3px 8px; border-radius: 6px; font-size: 11px; font-weight: 700;">👑 سنوي</span>`;
    } else if (user.subscription_plan === "monthly") {
      planBadge = `<span style="background: rgba(59, 130, 246, 0.15); color: #60a5fa; border: 1px solid rgba(59, 130, 246, 0.3); padding: 3px 8px; border-radius: 6px; font-size: 11px; font-weight: 700;">💎 شهري ($40)</span>`;
    } else if (user.subscription_plan === "biweekly") {
      planBadge = `<span style="background: rgba(16, 185, 129, 0.15); color: #34d399; border: 1px solid rgba(16, 185, 129, 0.3); padding: 3px 8px; border-radius: 6px; font-size: 11px; font-weight: 700;">⚡ أسبوعين ($20)</span>`;
    } else if (user.subscription_plan === "weekly") {
      planBadge = `<span style="background: rgba(16, 185, 129, 0.15); color: #34d399; border: 1px solid rgba(16, 185, 129, 0.3); padding: 3px 8px; border-radius: 6px; font-size: 11px; font-weight: 700;">⚡ أسبوعين ($20)</span>`;
    } else {
      planBadge = `<span style="background: rgba(148, 163, 184, 0.15); color: #94a3b8; border: 1px solid rgba(148, 163, 184, 0.3); padding: 3px 8px; border-radius: 6px; font-size: 11px; font-weight: 700;">⏳ تجريبي</span>`;
    }

    // 3. Real Live Operational Status Badge (حالة التشغيل الفعلية الحية)
    let operationalBadge = '';
    if (user.is_archived) {
      if (user.archive_type === 'security_blocked') {
        operationalBadge = `<span style="display: inline-flex; align-items: center; gap: 5px; background: rgba(239, 68, 68, 0.2); color: #f87171; border: 1px solid rgba(239, 68, 68, 0.4); padding: 4px 9px; border-radius: 6px; font-size: 11px; font-weight: 700;">🛡️ محظور أمنياً / محاولة مشبوهة</span>`;
      } else if (user.archive_type === 'historical_deleted') {
        operationalBadge = `<span style="display: inline-flex; align-items: center; gap: 5px; background: rgba(148, 163, 184, 0.15); color: #94a3b8; border: 1px solid rgba(148, 163, 184, 0.3); padding: 4px 9px; border-radius: 6px; font-size: 11px; font-weight: 700;">⚪ محذوف سابقاً (أرشيف)</span>`;
      } else {
        operationalBadge = `<span style="display: inline-flex; align-items: center; gap: 5px; background: rgba(148, 163, 184, 0.15); color: #94a3b8; border: 1px solid rgba(148, 163, 184, 0.3); padding: 4px 9px; border-radius: 6px; font-size: 11px; font-weight: 700;">🗄️ حساب مؤرشف</span>`;
      }
    } else if (isPending) {
      operationalBadge = `<span style="display: inline-flex; align-items: center; gap: 5px; background: rgba(245, 158, 11, 0.15); color: #fbbf24; border: 1px solid rgba(245, 158, 11, 0.35); padding: 4px 9px; border-radius: 6px; font-size: 11px; font-weight: 700;">⏳ طلب جديد (معلق)</span>`;
    } else if (user.operational_status === "unlinked") {
      operationalBadge = `<span style="display: inline-flex; align-items: center; gap: 5px; background: rgba(148, 163, 184, 0.12); color: #94a3b8; border: 1px solid rgba(148, 163, 184, 0.25); padding: 4px 9px; border-radius: 6px; font-size: 11px; font-weight: 700;">⚪ غير مربوط (بانتظار الإعداد)</span>`;
    } else if (user.operational_status === "active") {
      operationalBadge = `<span style="display: inline-flex; align-items: center; gap: 5px; background: rgba(34, 197, 94, 0.15); color: #4ade80; border: 1px solid rgba(34, 197, 94, 0.35); padding: 4px 9px; border-radius: 6px; font-size: 11px; font-weight: 700;">🟢 متصل ونشط</span>`;
    } else if (user.operational_status === "partially_active") {
      operationalBadge = `<span style="display: inline-flex; align-items: center; gap: 5px; background: rgba(234, 179, 8, 0.15); color: #facc15; border: 1px solid rgba(234, 179, 8, 0.35); padding: 4px 9px; border-radius: 6px; font-size: 11px; font-weight: 700;">🟡 نشط جزئياً (${user.active_engines_count || 1}/${user.telegram_accounts_count})</span>`;
    } else if (user.operational_status === "banned") {
      operationalBadge = `<span style="display: inline-flex; align-items: center; gap: 5px; background: rgba(239, 68, 68, 0.15); color: #f87171; border: 1px solid rgba(239, 68, 68, 0.35); padding: 4px 9px; border-radius: 6px; font-size: 11px; font-weight: 700;">🚫 محظور من تليجرام</span>`;
    } else if (user.operational_status === "expired") {
      operationalBadge = `<span style="display: inline-flex; align-items: center; gap: 5px; background: rgba(225, 29, 72, 0.15); color: #f43f5e; border: 1px solid rgba(225, 29, 72, 0.35); padding: 4px 9px; border-radius: 6px; font-size: 11px; font-weight: 700;">🔴 اشتراك منتهي</span>`;
    } else if (user.operational_status === "paused") {
      operationalBadge = `<span style="display: inline-flex; align-items: center; gap: 5px; background: rgba(249, 115, 22, 0.15); color: #fb923c; border: 1px solid rgba(249, 115, 22, 0.35); padding: 4px 9px; border-radius: 6px; font-size: 11px; font-weight: 700;">⏸️ متوقف مؤقتاً</span>`;
    } else {
      operationalBadge = `<span style="display: inline-flex; align-items: center; gap: 5px; background: rgba(148, 163, 184, 0.15); color: #94a3b8; border: 1px solid rgba(148, 163, 184, 0.3); padding: 4px 9px; border-radius: 6px; font-size: 11px; font-weight: 700;">⚪ ${escapeHtml(user.operational_label || "غير نشط")}</span>`;
    }

    // 4. Subscription Expiry String
    let expiryShort = '--';
    if (isPending) {
      expiryShort = `<span style="color: #fbbf24; font-weight: 700;">غير مفعل (0 يوم)</span>`;
    } else if (user.subscription_end) {
      const dateStr = user.subscription_end.split(" ")[0];
      const remDays = user.remaining_days !== undefined ? user.remaining_days : 0;
      if (user.is_sub_expired || user.subscription_status === "expired") {
        expiryShort = `<span style="color: #f43f5e; font-weight: 700;">منتهي (${dateStr})</span>`;
      } else {
        expiryShort = `<span style="color: #fff; font-family: monospace;">${dateStr}</span> <span style="color: #38bdf8; font-weight: 700;">(باقي ${remDays} يوم)</span>`;
      }
    }

    // 5. Telegram Phone Numbers with Real Live Status per account
    let phoneCell = '';
    let phoneMobile = '';
    const tgAccs = user.telegram_accounts || [];
    if (tgAccs.length > 0) {
      phoneCell = tgAccs.map(acc => {
        let statusTag = '';
        if (acc.status === 'active') {
          statusTag = `<span style="color: #4ade80; font-size: 10.5px; font-weight: 700; background: rgba(34, 197, 94, 0.12); padding: 2px 6px; border-radius: 4px; border: 1px solid rgba(34, 197, 94, 0.25);">🟢 شغال</span>`;
        } else if (acc.status === 'banned') {
          statusTag = `<span style="color: #f87171; font-size: 10.5px; font-weight: 700; background: rgba(239, 68, 68, 0.12); padding: 2px 6px; border-radius: 4px; border: 1px solid rgba(239, 68, 68, 0.25);">🚫 محظور</span>`;
        } else if (acc.status === 'paused' || acc.status === 'stopped') {
          statusTag = `<span style="color: #fb923c; font-size: 10.5px; font-weight: 700; background: rgba(249, 115, 22, 0.12); padding: 2px 6px; border-radius: 4px; border: 1px solid rgba(249, 115, 22, 0.25);">⏸️ متوقف</span>`;
        } else {
          statusTag = `<span style="color: #facc15; font-size: 10.5px; font-weight: 700; background: rgba(234, 179, 8, 0.12); padding: 2px 6px; border-radius: 4px; border: 1px solid rgba(234, 179, 8, 0.25);">⚠️ ${escapeHtml(acc.status)}</span>`;
        }
        return `
          <div style="display: flex; align-items: center; gap: 6px; margin: 3px 0;">
            <span style="font-family: monospace; font-size: 12px; direction: ltr; font-weight: 700; color: #fff; background: rgba(15, 23, 42, 0.7); padding: 3px 8px; border-radius: 6px; border: 1px solid rgba(255,255,255,0.08);">
              📞 ${escapeHtml(acc.phone)}
            </span>
            ${statusTag}
          </div>
        `;
      }).join('');

      phoneMobile = tgAccs.map(acc => {
        const color = acc.status === 'active' ? '#4ade80' : (acc.status === 'banned' ? '#f87171' : '#facc15');
        const icon = acc.status === 'active' ? '🟢 شغال' : (acc.status === 'banned' ? '🚫 محظور' : '⚠️ متوقف');
        return `<span style="display: inline-flex; align-items: center; gap: 4px; direction: ltr; font-family: monospace; font-size: 11.5px; color: #fff; background: rgba(15, 23, 42, 0.7); border: 1px solid ${color}40; padding: 3px 7px; border-radius: 6px; margin: 2px 0;">📞 ${escapeHtml(acc.phone)} <b style="color: ${color}; font-size: 10px;">(${icon})</b></span>`;
      }).join(' ');
    } else {
      phoneCell = `<span style="color: #64748b; font-size: 11.5px; font-style: italic; background: rgba(255,255,255,0.03); padding: 4px 8px; border-radius: 4px;">⚠️ لم يربط بعد</span>`;
      phoneMobile = `<span style="color: #64748b; font-size: 11.5px; font-style: italic;">⚠️ لم يربط بعد</span>`;
    }

    // 6. Bot Engines Detailed Breakdown
    let tgEnginesCell = '';
    let tgEnginesMobile = '';
    if (user.telegram_accounts_count > 0) {
      let chips = [];
      if (user.active_engines_count > 0) {
        chips.push(`<span style="display: inline-flex; align-items: center; gap: 4px; background: rgba(34, 197, 94, 0.12); color: #4ade80; border: 1px solid rgba(34, 197, 94, 0.3); padding: 2px 7px; border-radius: 5px; font-size: 11px; font-weight: 700;">🤖 ${user.active_engines_count} شغال</span>`);
      }
      if (user.banned_engines_count > 0) {
        chips.push(`<span style="display: inline-flex; align-items: center; gap: 4px; background: rgba(239, 68, 68, 0.12); color: #f87171; border: 1px solid rgba(239, 68, 68, 0.3); padding: 2px 7px; border-radius: 5px; font-size: 11px; font-weight: 700;">🚫 ${user.banned_engines_count} محظور</span>`);
      }
      if (user.paused_engines_count > 0) {
        chips.push(`<span style="display: inline-flex; align-items: center; gap: 4px; background: rgba(249, 115, 22, 0.12); color: #fb923c; border: 1px solid rgba(249, 115, 22, 0.3); padding: 2px 7px; border-radius: 5px; font-size: 11px; font-weight: 700;">⏸️ ${user.paused_engines_count} متوقف</span>`);
      }
      if (chips.length === 0) {
        chips.push(`<span style="color: #94a3b8; font-size: 11px;">${user.telegram_accounts_count} محرك</span>`);
      }
      tgEnginesCell = `<div style="display: flex; flex-direction: column; gap: 4px;">${chips.join('')}</div>`;
      tgEnginesMobile = chips.join(' ');
    } else {
      tgEnginesCell = `<span style="color: #64748b; font-size: 11.5px; font-style: italic;">⚪ لا توجد محركات</span>`;
      tgEnginesMobile = `<span style="color: #64748b; font-size: 11.5px; font-style: italic;">⚪ غير مربوط</span>`;
    }

    const userJson = JSON.stringify(user)
      .replace(/&/g, '&amp;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#039;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;');

    // 7. Action buttons construction
    const isUnlinked = user.telegram_accounts_count === 0;
    const rebootBtnStyle = isUnlinked
      ? `opacity: 0.45; cursor: not-allowed;`
      : `cursor: pointer;`;
    const rebootAction = isUnlinked
      ? `showToast('المستخدم غير مربوط بأي حساب تليجرام، لا توجد محركات لإعادة تشغيلها.', 'warning')`
      : `rebootUserService(${user.id})`;

    // Modern Luxury Actions: Sleek Primary Button + Elegant '•••' Dropdown
    let desktopActionCell = '';
    if (user.is_archived) {
      desktopActionCell = `
        <div class="user-action-cell">
          <button type="button" class="btn-impersonate-sleek" style="background: rgba(56, 189, 248, 0.15); color: #38bdf8; border: 1px solid rgba(56, 189, 248, 0.3);" title="فحص ملف المشترك، الـ IP والبيانات" onclick="event.stopPropagation(); openUserDiagnosticsModal(${user.id})">
            <span>🔍 فحص الملف والـ IP</span>
          </button>
          <div class="user-dropdown-wrapper">
            <button type="button" class="btn-more-options" id="btn-dropdown-${user.id}" onclick="event.stopPropagation(); toggleUserDropdown(event, ${user.id})" title="خيارات إضافية">
              •••
            </button>
            <div class="user-dropdown-menu" id="user-dropdown-${user.id}">
              <button type="button" class="dropdown-item" onclick="event.stopPropagation(); openUserDiagnosticsModal(${user.id}); closeAllUserDropdowns();">
                🌐 فحص الـ IP والبصمة الرقمية
              </button>
            </div>
          </div>
        </div>
      `;
    } else if (isPending) {
      desktopActionCell = `
        <div style="display: flex; align-items: center; justify-content: center; gap: 6px;">
          <button type="button" class="btn-approve-trial" onclick="event.stopPropagation(); approveUserTrial(${user.id})" title="قبول وتفعيل 3 أيام تجريبية">
            <span>⚡ تفعيل 3 أيام</span>
          </button>
          <button type="button" class="btn-reject-trial" onclick="event.stopPropagation(); rejectUserRegistration(${user.id})" title="رفض وحظر طلب المشترك">
            <span>🚫 رفض</span>
          </button>
        </div>
      `;
    } else {
      desktopActionCell = `
        <div class="user-action-cell">
          <button type="button" class="btn-impersonate-sleek" title="دخول مباشر إلى لوحة المشترك" onclick="event.stopPropagation(); impersonateUser(${user.id})">
            <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>
            <span>دخول</span>
          </button>
          <div class="user-dropdown-wrapper">
            <button type="button" class="btn-more-options" id="btn-dropdown-${user.id}" onclick="event.stopPropagation(); toggleUserDropdown(event, ${user.id})" title="خيارات إضافية">
              •••
            </button>
            <div class="user-dropdown-menu" id="user-dropdown-${user.id}">
              <button type="button" class="dropdown-item" onclick="event.stopPropagation(); openUserDiagnosticsModal(${user.id}); closeAllUserDropdowns();">
                🔍 تشخيص وفحص الـ IP والبيانات
              </button>
              <button type="button" class="dropdown-item" onclick="event.stopPropagation(); openAdminChangePasswordModal(${user.id}); closeAllUserDropdowns();">
                🔑 تعيين كلمة المرور
              </button>
              <button type="button" class="dropdown-item" onclick="event.stopPropagation(); openAdminEditModal(${user.id}); closeAllUserDropdowns();">
                ✏️ تعديل الباقة والبيانات
              </button>
              <button type="button" class="dropdown-item" style="${rebootBtnStyle}" onclick="event.stopPropagation(); ${rebootAction}; closeAllUserDropdowns();">
                🔄 إعادة تشغيل المحركات
              </button>
              <div class="dropdown-divider"></div>
              <button type="button" class="dropdown-item item-danger" onclick="event.stopPropagation(); deleteUserAccount(${user.id}); closeAllUserDropdowns();">
                🗑️ حذف المشترك
              </button>
            </div>
          </div>
        </div>
      `;
    }

    // 8. Populate Active Desktop Mode (Grid Block Cards OR Separated Table Rows — prevents duplicate dropdown IDs)
    if (cardsGrid && isCardsMode) {
      let cardTone = "tone-muted";
      if (user.is_archived) {
        cardTone = user.archive_type === "security_blocked" ? "tone-danger" : "tone-muted";
      } else if (isPending) {
        cardTone = "tone-warning";
      } else if (user.operational_status === "banned" || user.operational_status === "error" || user.has_banned_bot || user.is_sub_expired || user.subscription_status === "expired") {
        cardTone = "tone-danger";
      } else if (user.operational_status === "active" || user.operational_status === "partially_active") {
        cardTone = "tone-active";
      }

      const bCard = document.createElement("article");
      bCard.className = `adm-user-block-card ${cardTone}`;
      bCard.title = "اضغط لعرض كافة بيانات المشترك، الـ IP، البصمة الرقمية والتشخيص";
      bCard.onclick = function(e) {
        if (e.target.closest(".user-action-cell") || e.target.closest(".user-dropdown-wrapper") || e.target.closest("button")) return;
        openUserDiagnosticsModal(user.id);
      };

      const quickToolsHtml = user.is_archived
        ? `<button type="button" class="adm-u-pill-btn" onclick="event.stopPropagation(); openUserDiagnosticsModal(${user.id})">ملف الأرشيف</button>`
        : isPending
          ? `<button type="button" class="adm-u-pill-btn" onclick="event.stopPropagation(); openUserDiagnosticsModal(${user.id})">فحص الطلب</button>`
          : `
            <button type="button" class="adm-u-pill-btn" onclick="event.stopPropagation(); openUserDiagnosticsModal(${user.id})">تشخيص</button>
            <button type="button" class="adm-u-pill-btn" onclick="event.stopPropagation(); openAdminEditModal(${user.id})">تعديل الباقة</button>
          `;

      bCard.innerHTML = `
        <div class="adm-u-card-head">
          <div class="adm-u-ident">
            <div class="adm-u-avatar">${escapeHtml(initials)}</div>
            <div class="adm-u-name-block">
              <div class="adm-u-name-line">
                <strong class="adm-u-name">${escapeHtml(rawName)}</strong>
                ${roleTag}
              </div>
              <div class="adm-u-email">${escapeHtml(user.email)}</div>
            </div>
          </div>
          <div class="adm-u-head-right">
            ${idBadge}
            ${operationalBadge}
          </div>
        </div>

        <div class="adm-u-subgrid">
          <div class="adm-u-cell">
            <span class="adm-u-cell-label">نوع الباقة والصلاحية</span>
            <div class="adm-u-cell-body">
              ${planBadge}
              <div style="font-size: 11px;">${expiryShort}</div>
            </div>
          </div>
          <div class="adm-u-cell">
            <span class="adm-u-cell-label">أرقام الهواتف (تليجرام)</span>
            <div class="adm-u-cell-body">${phoneCell}</div>
          </div>
          <div class="adm-u-cell">
            <span class="adm-u-cell-label">محركات البوت السحابية</span>
            <div class="adm-u-cell-body">${tgEnginesCell}</div>
          </div>
          <div class="adm-u-cell">
            <span class="adm-u-cell-label">البروكسي / آخر IP</span>
            <div class="adm-u-cell-body mono-code" style="font-size: 11px; color: #94a3b8;">
              <span>${escapeHtml(user.proxy_host ? `${user.proxy_host}:${user.proxy_port || ""}` : (user.last_login_ip || "غير محدد"))}</span>
            </div>
          </div>
        </div>

        <div class="adm-u-card-foot">
          <div class="adm-u-quick-links">${quickToolsHtml}</div>
          ${desktopActionCell}
        </div>
      `;
      cardsGrid.appendChild(bCard);
    } else if (tbody) {
      const tr = document.createElement("tr");
      tr.style.cursor = "pointer";
      tr.title = "اضغط لعرض كافة بيانات المشترك، الـ IP، البصمة الرقمية والتشخيص 🔍";
      tr.onclick = function(e) {
        if (e.target.closest('.user-action-cell') || e.target.closest('.user-dropdown-wrapper') || e.target.closest('button')) return;
        openUserDiagnosticsModal(user.id);
      };
      const clientCell = `
        <div style="display: flex; align-items: center; gap: 10px;">
          <div style="width: 38px; height: 38px; border-radius: 50%; background: linear-gradient(135deg, #1e293b, #0f172a); border: 1px solid rgba(255,255,255,0.1); display: flex; align-items: center; justify-content: center; font-weight: 700; font-size: 13px; color: #38bdf8; flex-shrink: 0; box-shadow: 0 2px 6px rgba(0,0,0,0.3);">
            ${escapeHtml(initials)}
          </div>
          <div>
            <div style="display: flex; align-items: center;">
              <strong style="color: #ffffff; font-size: 14px; font-weight: 700;">${escapeHtml(rawName)}</strong>
              ${roleTag}
            </div>
            <div style="color: #708499; font-size: 12px; margin-top: 2px; font-family: monospace;">${escapeHtml(user.email)}</div>
          </div>
        </div>
      `;
      const planAndValidityCell = `
        <div style="display: flex; flex-direction: column; gap: 4px; align-items: flex-start;">
          ${planBadge}
          <div style="font-size: 11px; margin-top: 2px;">${expiryShort}</div>
        </div>
      `;
      tr.innerHTML = `
        <td>${idBadge}</td>
        <td>${clientCell}</td>
        <td>${phoneCell}</td>
        <td>${planAndValidityCell}</td>
        <td>${operationalBadge}</td>
        <td>${tgEnginesCell}</td>
        <td style="text-align: center;">${desktopActionCell}</td>
      `;
      tbody.appendChild(tr);
    }

    // 9. Populate Mobile Card
    if (mobileContainer) {
      const card = document.createElement("div");
      card.className = "admin-user-card";
      card.style.cursor = "pointer";
      card.title = "اضغط لعرض كافة بيانات المشترك، الـ IP، البصمة الرقمية والتشخيص 🔍";
      card.onclick = function(e) {
        if (e.target.closest('.auc-actions') || e.target.closest('button')) return;
        openUserDiagnosticsModal(user.id);
      };
      const searchKeywords = `${rawName} ${user.email} ${(user.phones || []).join(' ')} #${user.id} ${user.operational_label || ''}`.toLowerCase();
      card.setAttribute("data-user-search", searchKeywords);

      let mobileActionsHtml = '';
      if (user.is_archived) {
        mobileActionsHtml = `
          <button type="button" class="btn-card-action" style="flex: 1; padding: 8px 12px; border-radius: 8px; background: rgba(56, 189, 248, 0.15); color: #38bdf8; border: 1px solid rgba(56, 189, 248, 0.3);" onclick="event.stopPropagation(); openUserDiagnosticsModal(${user.id})">🔍 فحص الملف والـ IP</button>
        `;
      } else if (isPending) {
        mobileActionsHtml = `
          <button type="button" class="btn-approve-trial" style="flex: 1;" onclick="event.stopPropagation(); approveUserTrial(${user.id})">⚡ قبول وتفعيل 3 أيام</button>
          <button type="button" class="btn-reject-trial" onclick="event.stopPropagation(); rejectUserRegistration(${user.id})">🚫 رفض</button>
        `;
      } else {
        mobileActionsHtml = `
          <button type="button" class="btn-impersonate-sleek" style="flex: 1;" onclick="event.stopPropagation(); impersonateUser(${user.id})">
            <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>
            <span>دخول الحساب</span>
          </button>
          <button type="button" class="btn-card-action" style="padding: 6px 10px; border-radius: 8px; background: rgba(168, 85, 247, 0.15); color: #c084fc; border: 1px solid rgba(168, 85, 247, 0.3);" onclick="event.stopPropagation(); openUserDiagnosticsModal(${user.id})">🔍 تشخيص</button>
          <button type="button" class="btn-card-action" style="padding: 6px 10px; border-radius: 8px; background: rgba(59, 130, 246, 0.15); color: #60a5fa; border: 1px solid rgba(59, 130, 246, 0.3);" onclick="event.stopPropagation(); openAdminEditModal(${user.id})">✏️ تعديل</button>
          <button type="button" class="btn-card-action" style="padding: 6px 10px; border-radius: 8px; background: rgba(239, 68, 68, 0.15); color: #f87171; border: 1px solid rgba(239, 68, 68, 0.3);" onclick="event.stopPropagation(); deleteUserAccount(${user.id})">🗑️</button>
        `;
      }

      card.innerHTML = `
        <div class="auc-top">
          <div class="auc-avatar">${escapeHtml(initials)}</div>
          <div class="auc-info">
            <div class="auc-name-row">
              <strong class="auc-name">${escapeHtml(rawName)}</strong>
              ${roleTag}
            </div>
            <div class="auc-email">${escapeHtml(user.email)}</div>
          </div>
          <div class="auc-id">#${user.id}</div>
        </div>

        <div class="auc-pills-row" style="display: flex; flex-direction: column; gap: 6px; align-items: flex-start; padding: 10px 12px;">
          <div style="display: flex; justify-content: space-between; width: 100%; align-items: center;">
            <div class="auc-pill-group">
              <span class="auc-pill-label">الباقة:</span>
              ${planBadge}
            </div>
            <div style="font-size: 11px;">${expiryShort}</div>
          </div>
          <div style="display: flex; justify-content: space-between; width: 100%; align-items: center; border-top: 1px solid rgba(255,255,255,0.05); padding-top: 6px; margin-top: 4px;">
            <span class="auc-pill-label">حالة التشغيل:</span>
            ${operationalBadge}
          </div>
        </div>

        <div class="auc-meta" style="padding: 10px 12px; border-top: 1px solid rgba(255,255,255,0.04);">
          <div class="auc-meta-row">
            <span class="auc-meta-label">📱 أرقام الهواتف:</span>
            <div style="display: flex; flex-direction: column; gap: 4px; align-items: flex-end;">${phoneMobile}</div>
          </div>
          <div class="auc-meta-row" style="margin-top: 6px;">
            <span class="auc-meta-label">🤖 محركات البوت:</span>
            <div style="display: flex; gap: 4px; flex-wrap: wrap;">${tgEnginesMobile}</div>
          </div>
        </div>

        <div class="auc-actions" style="padding: 10px 12px; gap: 8px; border-top: 1px solid rgba(255,255,255,0.04); display: flex; align-items: center; justify-content: space-between;">
          ${mobileActionsHtml}
        </div>
      `;
      mobileContainer.appendChild(card);
    }
  });
}

function ensureSelectOption(selectEl, value, fallbackLabel) {
  if (!selectEl || !value) return;
  const exists = Array.from(selectEl.options).some(o => o.value === value);
  if (!exists) {
    const opt = document.createElement("option");
    opt.value = value;
    opt.textContent = fallbackLabel || value;
    selectEl.appendChild(opt);
  }
}

function syncEditModalStatusWithEndDate(showNotice = false) {
  const dateInput = document.getElementById("edit-user-end-date");
  const statusSelect = document.getElementById("edit-user-status");
  if (!dateInput || !statusSelect || !dateInput.value) return;
  const parts = dateInput.value.split("-").map(Number);
  if (parts.length !== 3 || parts.some(isNaN)) return;
  const pickedEnd = new Date(parts[0], parts[1] - 1, parts[2], 23, 59, 59);
  const now = new Date();
  if (pickedEnd > now && (statusSelect.value === "expired" || statusSelect.value === "pending_approval")) {
    statusSelect.value = "active";
    if (showNotice) {
      showToast("✅ تم تحويل حالة الاشتراك تلقائياً إلى (نشط - active) لأن التاريخ المختار مستقبلي.", "info", 2800);
    }
  }
}

function openAdminEditModal(userOrId) {
  let user = userOrId;
  if (typeof userOrId === "number" || typeof userOrId === "string") {
    const list = window.currentAdminUsers || currentAdminUsers || [];
    user = list.find(u => u.id === Number(userOrId));
  }
  if (!user) return;
  document.getElementById("edit-user-id").value = user.id;
  document.getElementById("edit-user-email").value = user.email;
  const nameInput = document.getElementById("edit-user-fullname");
  if (nameInput) nameInput.value = user.full_name || '';
  const phoneInput = document.getElementById("edit-user-phone");
  if (phoneInput) phoneInput.value = (user.phones && user.phones.length > 0) ? user.phones.join(', ') : 'لا يوجد رقم مربوط';

  const planSelect = document.getElementById("edit-user-plan");
  ensureSelectOption(planSelect, user.subscription_plan);
  planSelect.value = user.subscription_plan || "trial";

  const statusSelect = document.getElementById("edit-user-status");
  ensureSelectOption(statusSelect, user.subscription_status);
  statusSelect.value = user.subscription_status || "expired";

  const endDateEl = document.getElementById("edit-user-end-date");
  if (endDateEl) {
    endDateEl.value = user.subscription_end ? user.subscription_end.split(" ")[0] : "";
    if (!endDateEl.dataset.boundAutoStatus) {
      endDateEl.dataset.boundAutoStatus = "1";
      endDateEl.addEventListener("change", () => syncEditModalStatusWithEndDate(true));
    }
  }
  const modalEl = document.getElementById("admin-edit-modal");
  if (modalEl) {
    modalEl.dataset.origStatus = user.subscription_status || "";
    modalEl.dataset.origEndDate = endDateEl ? endDateEl.value : "";
  }
  
  document.getElementById("edit-user-is-admin").checked = user.is_admin || false;
  
  // Populate SOCKS5 proxy details
  document.getElementById("edit-user-proxy-host").value = user.proxy_host || "";
  document.getElementById("edit-user-proxy-port").value = user.proxy_port || "";
  document.getElementById("edit-user-proxy-user").value = user.proxy_username || "";
  document.getElementById("edit-user-proxy-pass").value = user.proxy_password || "";
  
  const proxyResEl = document.getElementById("user-proxy-test-result");
  if (proxyResEl) {
    proxyResEl.classList.add("hidden");
    proxyResEl.innerHTML = "";
  }

  // Reset new password input in edit modal
  const newPassEl = document.getElementById("edit-user-new-password");
  if (newPassEl) newPassEl.value = "";

  document.getElementById("admin-edit-modal").classList.remove("hidden");
}
window.openAdminEditModal = openAdminEditModal;

function closeAdminEditModal() {
  document.getElementById("admin-edit-modal").classList.add("hidden");
}
window.closeAdminEditModal = closeAdminEditModal;

window.testCurrentUserProxy = async function() {
  const userId = document.getElementById("edit-user-id")?.value;
  if (!userId) {
    showToast("يرجى اختيار مستخدم أولاً", "warning");
    return;
  }
  const btn = document.getElementById("btn-test-user-proxy");
  const resEl = document.getElementById("user-proxy-test-result");
  const origBtnText = btn ? btn.innerHTML : "";
  if (btn) {
    btn.disabled = true;
    btn.innerHTML = `<span>⏳ جاري الفحص...</span>`;
  }
  if (resEl) {
    resEl.classList.remove("hidden");
    resEl.style.display = "block";
    resEl.style.background = "rgba(56, 189, 248, 0.1)";
    resEl.style.color = "#38bdf8";
    resEl.style.border = "1px solid rgba(56, 189, 248, 0.25)";
    resEl.innerHTML = `<span>⏳ جاري فحص الاتصال بمصادقة SOCKS5 وقياس زمن الاستجابة...</span>`;
  }
  try {
    const res = await adminApiRequest(`/admin/users/${userId}/test-proxy`, { method: "POST" });
    if (res.status === "success") {
      if (resEl) {
        resEl.style.background = "rgba(16, 185, 129, 0.12)";
        resEl.style.color = "#34d399";
        resEl.style.border = "1px solid rgba(16, 185, 129, 0.3)";
        resEl.innerHTML = `<b>✅ البروكسي متصل ونشط!</b> زمن الاستجابة: <b>${res.latency_ms} ms</b> | عنوان IP: <code>${escapeHtml(res.external_ip || 'SOCKS5 OK')}</code>`;
      }
      showToast("تم التحقق من البروكسي بنجاح ✅", "success");
    } else {
      if (resEl) {
        resEl.style.background = "rgba(239, 68, 68, 0.12)";
        resEl.style.color = "#f87171";
        resEl.style.border = "1px solid rgba(239, 68, 68, 0.3)";
        resEl.innerHTML = `<b>❌ فشل فحص البروكسي:</b> ${escapeHtml(res.detail || res.message || "تعذر الاتصال بخادم البروكسي")}`;
      }
      showToast("فشل الاتصال بالبروكسي", "error");
    }
  } catch (err) {
    console.error("Proxy test error:", err);
    if (resEl) {
      resEl.style.background = "rgba(239, 68, 68, 0.12)";
      resEl.style.color = "#f87171";
      resEl.style.border = "1px solid rgba(239, 68, 68, 0.3)";
      resEl.innerHTML = `<b>❌ خطأ:</b> ${escapeHtml(err.message || "فشل الاتصال")}`;
    }
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = origBtnText;
    }
  }
};

async function handleAdminEditSave(e) {
  e.preventDefault();

  const userId = document.getElementById("edit-user-id").value;
  const nameInput = document.getElementById("edit-user-fullname");
  const fullName = nameInput ? nameInput.value.trim() : null;
  const plan = document.getElementById("edit-user-plan").value;
  const endDateEl = document.getElementById("edit-user-end-date");
  const endDate = endDateEl ? endDateEl.value : "";
  const statusSelect = document.getElementById("edit-user-status");
  const modalEl = document.getElementById("admin-edit-modal");
  const origStatus = modalEl?.dataset?.origStatus || "";
  const origEndDate = modalEl?.dataset?.origEndDate || "";

  if (endDate && statusSelect && (statusSelect.value === "expired" || statusSelect.value === "pending_approval")) {
    const parts = endDate.split("-").map(Number);
    if (parts.length === 3 && !parts.some(isNaN)) {
      const pickedEnd = new Date(parts[0], parts[1] - 1, parts[2], 23, 59, 59);
      if (pickedEnd > new Date() && (origStatus !== "active" || endDate !== origEndDate)) {
        statusSelect.value = "active";
      }
    }
  }
  const status = statusSelect ? statusSelect.value : "active";
  if (status === "active" && endDate) {
    const parts = endDate.split("-").map(Number);
    if (parts.length === 3 && !parts.some(isNaN)) {
      const pickedEnd = new Date(parts[0], parts[1] - 1, parts[2], 23, 59, 59);
      if (pickedEnd <= new Date()) {
        showToast("تاريخ الانتهاء في الماضي! اضغط (+ أسبوعين) أو (+ شهر كامل) لتجديد الاشتراك أولاً.", "warning", 4000);
        return;
      }
    }
  }
  const isAdmin = document.getElementById("edit-user-is-admin").checked;

  const proxyHost = document.getElementById("edit-user-proxy-host").value.trim();
  const proxyPort = document.getElementById("edit-user-proxy-port").value.trim();
  const proxyUser = document.getElementById("edit-user-proxy-user").value.trim();
  const proxyPass = document.getElementById("edit-user-proxy-pass").value.trim();
  const newPass = document.getElementById("edit-user-new-password") ? document.getElementById("edit-user-new-password").value.trim() : "";

  if (newPass && newPass.length < 6) {
    showToast("يجب أن تتكون كلمة المرور الجديدة من 6 أحرف على الأقل", "warning");
    return;
  }

  setButtonLoading("btn-save-admin-edit", true);

  try {
    const res = await adminApiRequest(`/admin/users/${userId}/modify-subscription`, {
      method: "POST",
      body: JSON.stringify({
        full_name: fullName,
        subscription_plan: plan,
        subscription_status: status,
        subscription_end: endDate,
        is_admin: isAdmin,
        proxy_host: proxyHost || null,
        proxy_port: proxyPort ? parseInt(proxyPort, 10) : null,
        proxy_username: proxyUser || null,
        proxy_password: proxyPass || null,
        new_password: newPass || null
      })
    });

    if (res.status === "success") {
      showToast(res.message || "تم تعديل بيانات المستخدم بنجاح!", "success");
      closeAdminEditModal();
      loadAdminUsers();
      if (typeof loadAdminStats === "function") loadAdminStats();
    }
  } catch (error) {
    console.error("Failed to save user admin changes:", error);
  } finally {
    setButtonLoading("btn-save-admin-edit", false);
  }
}

window.rebootUserService = async function(userId) {
  if (!confirm("هل أنت متأكد من رغبتك في إعادة تشغيل محركات هذا العميل؟ سيؤدي هذا لمسح كاش تليجرام وإعادة تشغيل الخدمة بالكامل.")) return;
  try {
    const res = await adminApiRequest(`/admin/users/${userId}/reboot`, { method: "POST" });
    showToast(res.message || "تم إرسال أمر إعادة التشغيل بنجاح!", "success");
    loadAdminUsers();
  } catch (error) {
    console.error(error);
  }
};

window.deleteUserAccount = async function(userId) {
  if (!confirm("تحذير: هل أنت متأكد من حذف حساب هذا العميل بالكامل؟ سيتم مسح حسابه وجميع المحركات والبيانات التابعة له نهائياً من النظام!")) return;
  try {
    const res = await adminApiRequest(`/admin/users/${userId}`, { method: "DELETE" });
    showToast(res.message || "تم حذف الحساب بنجاح.", "success");
    loadAdminUsers();
  } catch (error) {
    console.error(error);
  }
};

// ==============================================================================
// 7.35 ADMIN CLIENT PASSWORD & CREDENTIALS CONTROLLERS
// ==========================================================

function generateSecureRandomPassword() {
  const chars = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789";
  let randomPart = "";
  for (let i = 0; i < 6; i++) {
    randomPart += chars.charAt(Math.floor(Math.random() * chars.length));
  }
  return `Tele#${randomPart}`;
}

function copyTextToClipboard(text, successToastMsg) {
  if (!text) return;
  if (navigator.clipboard && window.isSecureContext) {
    navigator.clipboard.writeText(text).then(() => {
      showToast(successToastMsg || "تم النسخ بنجاح!", "success");
    }).catch(() => {
      fallbackCopyText(text, successToastMsg);
    });
  } else {
    fallbackCopyText(text, successToastMsg);
  }
}
window.copyTextToClipboard = copyTextToClipboard;

function fallbackCopyText(text, successToastMsg) {
  const ta = document.createElement("textarea");
  ta.value = text;
  ta.style.position = "fixed";
  ta.style.left = "-9999px";
  document.body.appendChild(ta);
  ta.focus();
  ta.select();
  try {
    document.execCommand('copy');
    showToast(successToastMsg || "تم النسخ بنجاح!", "success");
  } catch (err) {
    console.error("Fallback copy error:", err);
    showToast("تعذر النسخ التلقائي، يرجى النسخ يدوياً", "error");
  }
  document.body.removeChild(ta);
}

window.copyClientEmailFromEdit = function() {
  const email = document.getElementById("edit-user-email")?.value;
  if (email) {
    copyTextToClipboard(email, `تم نسخ البريد الإلكتروني للعميل (${email})`);
  }
};

window.generateRandomPasswordForEdit = function() {
  const pwdInput = document.getElementById("edit-user-new-password");
  if (pwdInput) {
    const pwd = generateSecureRandomPassword();
    pwdInput.value = pwd;
    showToast(`تم توليد كلمة مرور جديدة: ${pwd}`, "info");
  }
};

let currentChangePasswordUser = null;

window.openAdminChangePasswordModal = function(userOrId) {
  let user = userOrId;
  if (typeof userOrId === "number" || typeof userOrId === "string") {
    const list = window.currentAdminUsers || currentAdminUsers || [];
    user = list.find(u => u.id === Number(userOrId));
  }
  if (!user) return;
  currentChangePasswordUser = user;
  const userIdEl = document.getElementById("pwd-modal-user-id");
  if (userIdEl) userIdEl.value = user.id;

  const nameEl = document.getElementById("pwd-modal-user-name");
  if (nameEl) nameEl.textContent = `${user.full_name || user.email.split('@')[0]} (#${user.id})`;

  const emailEl = document.getElementById("pwd-modal-user-email");
  if (emailEl) emailEl.textContent = user.email;

  const phoneEl = document.getElementById("pwd-modal-user-phone");
  if (phoneEl) {
    phoneEl.textContent = (user.phones && user.phones.length > 0) ? user.phones.join(', ') : 'لا يوجد هاتف مربوط';
  }

  // Generate random password by default to save admin time
  const passInput = document.getElementById("pwd-modal-new-pass");
  if (passInput) {
    passInput.value = generateSecureRandomPassword();
  }

  document.getElementById("modal-admin-change-password")?.classList.remove("hidden");
};

window.closeAdminChangePasswordModal = function() {
  document.getElementById("modal-admin-change-password")?.classList.add("hidden");
  currentChangePasswordUser = null;
};

window.copyClientEmailOnly = function() {
  if (currentChangePasswordUser && currentChangePasswordUser.email) {
    copyTextToClipboard(currentChangePasswordUser.email, `تم نسخ البريد (${currentChangePasswordUser.email})`);
  }
};

window.generateRandomPasswordForModal = function() {
  const passInput = document.getElementById("pwd-modal-new-pass");
  if (passInput) {
    const pwd = generateSecureRandomPassword();
    passInput.value = pwd;
    showToast(`تم توليد كلمة مرور جديدة: ${pwd}`, "info");
  }
};

window.copyFullCredentialsMessage = function() {
  if (!currentChangePasswordUser) {
    showToast("يرجى اختيار عميل أولاً", "warning");
    return;
  }
  const email = currentChangePasswordUser.email;
  const pass = document.getElementById("pwd-modal-new-pass")?.value || "";
  if (!pass) {
    showToast("يرجى إدخال أو توليد كلمة مرور أولاً", "warning");
    return;
  }
  const siteUrl = window.location.origin || "https://autotele.online";
  const msg = `مرحباً بك، هذه بيانات تسجيل دخولك إلى منصة أوتو-تيلي:\n\n📧 البريد الإلكتروني: ${email}\n🔑 كلمة المرور: ${pass}\n🌐 رابط المنصة:\n${siteUrl}/login.html\n\n💡 نصيحة: يرجى حفظ هذه البيانات، ويمكنك تغيير كلمة المرور في أي وقت من إعدادات حسابك بعد الدخول.`;

  copyTextToClipboard(msg, "تم نسخ رسالة بيانات الدخول كاملة! يمكنك لصقها وإرسالها للعميل فوراً.");
};

window.handleAdminChangePasswordSubmit = async function(e) {
  if (e && e.preventDefault) e.preventDefault();
  const userId = document.getElementById("pwd-modal-user-id")?.value;
  const newPass = document.getElementById("pwd-modal-new-pass")?.value?.trim();

  if (!userId) {
    showToast("خطأ: لم يتم تحديد العميل", "error");
    return;
  }
  if (!newPass || newPass.length < 6) {
    showToast("يجب أن تتكون كلمة المرور من 6 أحرف على الأقل", "error");
    return;
  }

  setButtonLoading("btn-submit-change-pwd", true);
  try {
    const res = await adminApiRequest(`/admin/users/${userId}/change-password`, {
      method: "POST",
      body: JSON.stringify({ new_password: newPass })
    });

    if (res.status === "success") {
      showToast(res.message || "تم تغيير كلمة مرور العميل بنجاح!", "success");
      closeAdminChangePasswordModal();
    }
  } catch (err) {
    console.error("Failed to change user password:", err);
  } finally {
    setButtonLoading("btn-submit-change-pwd", false);
  }
};

// ==============================================================================
// 7.4 CLIENT IMPERSONATION & DEEP DIAGNOSTICS SUITE
// ==============================================================================

let currentDiagUserId = null;
let currentDiagUserEmail = null;

window.impersonateUser = async function(userId, rawName, userEmail) {
  let displayName = rawName || userEmail;
  let targetEmail = userEmail;
  if (!displayName || !targetEmail) {
    const list = window.currentAdminUsers || currentAdminUsers || [];
    const u = list.find(x => x.id === Number(userId));
    if (u) {
      displayName = displayName || u.full_name || u.email;
      targetEmail = targetEmail || u.email;
    }
  }
  if (!displayName) displayName = `User #${userId}`;
  if (!confirm(`هل تريد الدخول إلى لوحة العميل (${displayName}) كأنك هو؟\nستتمكن من ضبط إعلاناته وقنواته وتجربة النشر بيدك.`)) return;
  try {
    const res = await adminApiRequest(`/admin/users/${userId}/impersonate`, { method: "POST" });
    if (res.access_token) {
      // Mark return mode for banner in /app
      localStorage.setItem("admin_return_mode", "true");
      localStorage.setItem("impersonated_user_email", targetEmail || displayName);
      localStorage.setItem("impersonated_user_id", userId);
      // Set client session for /app
      localStorage.setItem("access_token", res.access_token);
      localStorage.setItem("user_email", targetEmail || "");
      showToast(`جاري تسجيل الدخول كـ ${displayName}...`, "success");
      setTimeout(() => {
        window.location.href = "/app";
      }, 400);
    }
  } catch (err) {
    showToast(err.message || "فشل الدخول كعميل", "error");
  }
};

window.triggerImpersonateFromDiag = function() {
  if (currentDiagUserId) {
    impersonateUser(currentDiagUserId, currentDiagUserEmail, currentDiagUserEmail);
  }
};

window.openUserDiagnosticsModal = async function(userId) {
  currentDiagUserId = userId;
  const modal = document.getElementById("modal-client-diagnostics");
  if (!modal) return;
  
  modal.classList.remove("hidden");
  const loading = document.getElementById("diag-loading");
  const content = document.getElementById("diag-content");
  const subhead = document.getElementById("diag-user-subhead");
  const giftPanel = document.getElementById("diag-gift-panel");
  if (giftPanel) giftPanel.classList.add("hidden");

  if (loading) loading.classList.remove("hidden");
  if (content) content.classList.add("hidden");
  if (subhead) subhead.textContent = `جاري استدعاء السجلات الحية للمستخدم #${userId}...`;

  try {
    const data = await adminApiRequest(`/admin/users/${userId}/diagnostics`);
    currentDiagUserEmail = data.user.email;
    if (subhead) {
      subhead.innerHTML = `المشترك: <strong style="color: #fff;">${escapeHtml(data.user.full_name)}</strong> (<span style="font-family: monospace;">${escapeHtml(data.user.email)}</span>) | المعرف: <span style="color: #38bdf8;">#${data.user.id}</span>`;
    }

    // 0. Digital Footprint & Security Section
    const badgeFootprint = document.getElementById("diag-footprint-type-badge");
    if (badgeFootprint) {
      if (data.user.archive_type === "security_blocked") {
        badgeFootprint.textContent = "محظور أمنياً ومطرود 🛡️";
        badgeFootprint.style.background = "rgba(239, 68, 68, 0.15)";
        badgeFootprint.style.color = "#f87171";
        badgeFootprint.style.border = "1px solid rgba(239, 68, 68, 0.35)";
      } else if (data.user.is_archived) {
        badgeFootprint.textContent = "أرشيف تاريخي موثق 🗄️";
        badgeFootprint.style.background = "rgba(148, 163, 184, 0.15)";
        badgeFootprint.style.color = "#cbd5e1";
        badgeFootprint.style.border = "1px solid rgba(148, 163, 184, 0.35)";
      } else {
        badgeFootprint.textContent = "مشترك حي نشط 🟢";
        badgeFootprint.style.background = "rgba(34, 197, 94, 0.15)";
        badgeFootprint.style.color = "#4ade80";
        badgeFootprint.style.border = "1px solid rgba(34, 197, 94, 0.35)";
      }
    }

    const ipVal = document.getElementById("diag-val-ip");
    if (ipVal) {
      const clientIp = data.user.last_login_ip || (data.user.ip_addresses && data.user.ip_addresses.length ? data.user.ip_addresses.join(", ") : "--");
      ipVal.textContent = clientIp;
    }

    const proxyVal = document.getElementById("diag-val-proxy");
    if (proxyVal) {
      proxyVal.textContent = data.user.proxy || "الشبكة المباشرة (Direct Egress)";
    }

    const devFpVal = document.getElementById("diag-val-device-fp");
    if (devFpVal) {
      devFpVal.textContent = data.user.device_fingerprint || "--";
    }

    const uaVal = document.getElementById("diag-val-ua");
    if (uaVal) {
      uaVal.textContent = data.user.last_login_ua || "--";
    }

    const auditBox = document.getElementById("diag-audit-notes-box");
    const auditText = document.getElementById("diag-audit-notes-text");
    if (auditBox && auditText) {
      if (data.user.notes) {
        auditText.textContent = data.user.notes;
        auditBox.classList.remove("hidden");
      } else {
        auditBox.classList.add("hidden");
      }
    }

    // Toggle live action panels if archived
    const liveActionsBox = document.getElementById("diag-live-actions-box");
    const liveNoticeBox = document.getElementById("diag-live-notice-box");
    const archivedNoticeBox = document.getElementById("diag-archived-notice-box");
    if (data.user.is_archived) {
      if (liveActionsBox) liveActionsBox.classList.add("hidden");
      if (liveNoticeBox) liveNoticeBox.classList.add("hidden");
      if (archivedNoticeBox) archivedNoticeBox.classList.remove("hidden");
    } else {
      if (liveActionsBox) liveActionsBox.classList.remove("hidden");
      if (liveNoticeBox) liveNoticeBox.classList.remove("hidden");
      if (archivedNoticeBox) archivedNoticeBox.classList.add("hidden");
    }

    // 1. Populate Metrics
    const statusVal = document.getElementById("diag-val-engine-status");
    if (statusVal) {
      const isUnlinked = data.stats.engines_count === 0;
      statusVal.innerHTML = isUnlinked
        ? `<span style="color: #94a3b8;">⚪ غير مربوط</span>`
        : `<span style="color: #4ade80;">🟢 ${data.stats.engines_count} محرك</span>`;
    }

    const planVal = document.getElementById("diag-val-plan");
    if (planVal) {
      planVal.textContent = `${data.user.subscription_plan} (${data.user.remaining_days} يوم)`;
    }

    const stuckAdsVal = document.getElementById("diag-val-stuck-ads");
    if (stuckAdsVal) {
      stuckAdsVal.textContent = data.stats.stuck_ads_count;
      stuckAdsVal.style.color = data.stats.stuck_ads_count > 0 ? "#f87171" : "#4ade80";
    }

    const channelsVal = document.getElementById("diag-val-cached-channels");
    if (channelsVal) {
      channelsVal.textContent = `${data.stats.total_cached_channels} قناة`;
    }

    const creditsVal = document.getElementById("diag-val-credits");
    if (creditsVal) {
      creditsVal.textContent = `${data.user.credits} رسالة`;
    }

    // 2. Populate Smart Problem Detector
    const probContainer = document.getElementById("diag-problems-container");
    if (probContainer) {
      probContainer.innerHTML = "";
      (data.detected_issues || []).forEach(issue => {
        let borderCol = "rgba(56, 189, 248, 0.3)";
        let bgCol = "rgba(56, 189, 248, 0.08)";
        let icon = "ℹ️";
        let titleCol = "#38bdf8";

        if (issue.severity === "danger") {
          borderCol = "rgba(239, 68, 68, 0.35)";
          bgCol = "rgba(239, 68, 68, 0.1)";
          icon = "🚫";
          titleCol = "#f87171";
        } else if (issue.severity === "warning") {
          borderCol = "rgba(234, 179, 8, 0.35)";
          bgCol = "rgba(234, 179, 8, 0.1)";
          icon = "⚠️";
          titleCol = "#facc15";
        } else if (issue.severity === "success") {
          borderCol = "rgba(34, 197, 94, 0.35)";
          bgCol = "rgba(34, 197, 94, 0.1)";
          icon = "✅";
          titleCol = "#4ade80";
        }

        let actionBtn = "";
        if (issue.fix_action === "purge_stuck_ads") {
          actionBtn = `<button type="button" class="btn-problem-solve" onclick="triggerHealingAction('purge-stuck-ads')">حل فوري ⚡</button>`;
        } else if (issue.fix_action === "resync_channels") {
          actionBtn = `<button type="button" class="btn-problem-solve" onclick="triggerHealingAction('resync-channels')">مزامنة الآن 🔄</button>`;
        } else if (issue.fix_action === "reset_limits") {
          actionBtn = `<button type="button" class="btn-problem-solve" onclick="triggerHealingAction('reset-limits')">فك الحظر 🔓</button>`;
        } else if (issue.fix_action === "reboot") {
          actionBtn = `<button type="button" class="btn-problem-solve" onclick="triggerHealingAction('reboot')">إعادة التشغيل 🔄</button>`;
        } else if (issue.fix_action === "emergency_stop") {
          actionBtn = `<button type="button" class="btn-problem-solve" onclick="triggerHealingAction('emergency-stop')">تنظيف وإيقاف 🛑</button>`;
        } else if (issue.fix_action === "gift_days") {
          actionBtn = `<button type="button" class="btn-problem-solve" onclick="toggleQuickGiftPanel()">تمديد الاشتراك 🎁</button>`;
        } else if (issue.fix_action === "impersonate") {
          actionBtn = `<button type="button" class="btn-problem-solve" onclick="triggerImpersonateFromDiag()">دخول للربط 📲</button>`;
        }

        const box = document.createElement("div");
        box.style.cssText = `display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 10px 14px; border-radius: 8px; border: 1px solid ${borderCol}; background: ${bgCol};`;
        box.innerHTML = `
          <div style="display: flex; align-items: center; gap: 8px;">
            <span style="font-size: 16px;">${icon}</span>
            <div>
              <strong style="color: ${titleCol}; font-size: 13px;">${escapeHtml(issue.title)}</strong>
              <div style="color: #94a3b8; font-size: 11.5px; margin-top: 2px;">${escapeHtml(issue.desc)}</div>
            </div>
          </div>
          ${actionBtn}
        `;
        probContainer.appendChild(box);
      });
    }

    // 3. Populate Engines List
    const enginesContainer = document.getElementById("diag-engines-list");
    if (enginesContainer) {
      enginesContainer.innerHTML = "";
      if (data.engines.length === 0) {
        enginesContainer.innerHTML = `<div style="color: #64748b; font-size: 12px; font-style: italic; padding: 8px;">لا توجد حسابات تليجرام مربوطة بهذا المستخدم حالياً.</div>`;
      } else {
        data.engines.forEach(eng => {
          const engDiv = document.createElement("div");
          engDiv.className = "diag-engine-item";
          const statusCol = eng.status === "active" ? "#4ade80" : (eng.status === "banned" ? "#f87171" : "#facc15");
          const sessionTag = eng.has_valid_session
            ? `<span style="color: #4ade80; font-size: 11px;">🔒 الجلسة مشفرة وسارية</span>`
            : `<span style="color: #f87171; font-size: 11px;">⚠️ الجلسة مفقودة أو غير صالحة</span>`;
          const proxyTag = eng.proxy
            ? `<span style="color: #94a3b8; font-family: monospace; font-size: 11px;">🌐 ${escapeHtml(eng.proxy)}</span>`
            : `<span style="color: #64748b; font-size: 11px;">🌐 بدون بروكسي</span>`;

          engDiv.innerHTML = `
            <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 6px;">
              <div style="display: flex; align-items: center; gap: 8px;">
                <span style="font-family: monospace; font-weight: 700; color: #fff; font-size: 13px;">📞 ${escapeHtml(eng.phone)}</span>
                <span style="color: ${statusCol}; font-size: 11px; font-weight: 700; background: ${statusCol}20; padding: 2px 6px; border-radius: 4px;">${escapeHtml(eng.status)}</span>
              </div>
              <div style="display: flex; align-items: center; gap: 10px;">
                ${sessionTag}
                <span style="color: #64748b;">•</span>
                <span style="color: #38bdf8; font-size: 11.5px;">📂 ${eng.cached_channels_count} قناة بالكاش</span>
              </div>
            </div>
            <div style="margin-top: 4px; font-size: 11px;">
              ${proxyTag}
            </div>
          `;
          enginesContainer.appendChild(engDiv);
        });
      }
    }

    if (loading) loading.classList.add("hidden");
    if (content) content.classList.remove("hidden");

  } catch (err) {
    if (loading) loading.classList.add("hidden");
    showToast(err.message || "فشل جلب تشخيص المشترك", "error");
    closeUserDiagnosticsModal();
  }
};

window.closeUserDiagnosticsModal = function() {
  const modal = document.getElementById("modal-client-diagnostics");
  if (modal) modal.classList.add("hidden");
  currentDiagUserId = null;
  currentDiagUserEmail = null;
};

window.triggerHealingAction = async function(actionName) {
  if (!currentDiagUserId) return;
  try {
    const res = await adminApiRequest(`/admin/users/${currentDiagUserId}/actions/${actionName}`, { method: "POST" });
    showToast(res.message || "تم تنفيذ الإجراء بنجاح", "success");
    // Reload diagnostics to show updated state
    openUserDiagnosticsModal(currentDiagUserId);
    loadAdminUsers();
  } catch (err) {
    showToast(err.message || "فشل تنفيذ الإجراء", "error");
  }
};

window.toggleQuickGiftPanel = function() {
  const panel = document.getElementById("diag-gift-panel");
  if (panel) panel.classList.toggle("hidden");
};

window.sendQuickGift = async function(giftType) {
  if (!currentDiagUserId) return;
  try {
    const res = await adminApiRequest(`/admin/users/${currentDiagUserId}/actions/quick-gift`, {
      method: "POST",
      body: JSON.stringify({ gift_type: giftType })
    });
    showToast(res.message || "تم إهداء الرصيد/الأيام بنجاح 🎁", "success");
    openUserDiagnosticsModal(currentDiagUserId);
    loadAdminUsers();
  } catch (err) {
    showToast(err.message || "فشل إرسال الهدية", "error");
  }
};

window.sendClientDirectNotice = async function() {
  if (!currentDiagUserId) return;
  const input = document.getElementById("diag-notice-input");
  const msg = input ? input.value.trim() : "";
  if (!msg) {
    showToast("يرجى كتابة نص التنبيه أولاً", "warning");
    return;
  }

  try {
    const res = await adminApiRequest(`/admin/users/${currentDiagUserId}/actions/send-notice`, {
      method: "POST",
      body: JSON.stringify({
        title: "🔔 تنبيه من الإدارة والدعم الفني",
        message: msg,
        notice_type: "system_alert"
      })
    });
    showToast(res.message || "تم إرسال التنبيه للعميل بنجاح", "success");
    if (input) input.value = "";
  } catch (err) {
    showToast(err.message || "فشل إرسال التنبيه", "error");
  }
};

// ==========================================
// 7.5 LIVE LOGS STREAM MONITOR ENGINE
// ==========================================

// Load active tenants and populate the tenant dropdown
async function loadLogTenants() {
  const select = document.getElementById("log-filter-tenant");
  if (!select) return;

  try {
    const users = await adminApiRequest("/admin/users");
    // Clear all options except the first "All" option
    select.innerHTML = '<option value="ALL">👥 كل المشتركين</option>';

    users.forEach(user => {
      if (user.telegram_accounts_count > 0) {
        // Build a label: email + account count
        const label = `${user.email} (${user.telegram_accounts_count} حساب)`;
        const opt = document.createElement("option");
        opt.value = user.id;
        opt.textContent = `👤 ${label}`;
        select.appendChild(opt);
      }
    });
  } catch (err) {
    console.error("Failed to load tenants for log filter:", err);
  }
}

function getSelectedTenantId() {
  const select = document.getElementById("log-filter-tenant");
  if (!select || select.value === "ALL") return null;
  return parseInt(select.value, 10);
}

function startLogStream() {
  if (logEventSource) return;

  const token = localStorage.getItem("admin_token");
  if (!token) return;

  const tenantId = getSelectedTenantId();
  let streamUrl = `${API_BASE_URL}/admin/logs/stream?token=${token}`;
  if (tenantId !== null) {
    streamUrl += `&tenant_id=${tenantId}`;
  }

  // Set UI to streaming state
  updateLogStreamUIState(true);

  logEventSource = new EventSource(streamUrl);

  logEventSource.onmessage = function(event) {
    try {
      const logData = JSON.parse(event.data);
      appendLogToConsole(logData);
    } catch (e) {
      appendLogToConsole({ message: event.data });
    }
  };

  logEventSource.onerror = function(err) {
    console.error("Log EventSource Error:", err);
    appendLogToConsole({
      level: "ERROR",
      module: "SYSTEM",
      message: "فشل الاتصال بمسار السجلات الحية. سيتم إعادة المحاولة تلقائياً..."
    });
  };
}

function stopLogStream() {
  if (logEventSource) {
    logEventSource.close();
    logEventSource = null;
  }
  updateLogStreamUIState(false);
}

function reconnectLogStream() {
  // Reconnect with the new filter selection
  const wasStreaming = logEventSource !== null;
  stopLogStream();
  clearLogConsole();
  if (wasStreaming) {
    startLogStream();
  }
}

function toggleLogStream() {
  if (logEventSource) {
    stopLogStream();
    appendLogToConsole({
      level: "SYSTEM",
      module: "SYSTEM",
      message: "تم إيقاف استقبال السجلات مؤقتاً."
    });
  } else {
    startLogStream();
    appendLogToConsole({
      level: "SYSTEM",
      module: "SYSTEM",
      message: "تم استئناف استقبال السجلات."
    });
  }
}

function updateLogStreamUIState(isStreaming) {
  const dot = document.getElementById("log-stream-status-dot");
  const text = document.getElementById("btn-toggle-log-stream-text");

  if (!dot || !text) return;

  if (isStreaming) {
    dot.style.backgroundColor = "#27c93f";
    text.textContent = "إيقاف مؤقت";
  } else {
    dot.style.backgroundColor = "#ff5f56";
    text.textContent = "اتصال البث";
  }
}

function appendLogToConsole(log) {
  const terminal = document.getElementById("terminal-output");
  if (!terminal) return;

  const filterLevel = document.getElementById("log-filter-level").value;
  const logLevel = (log.level || "INFO").toUpperCase();

  if (filterLevel !== "ALL" && logLevel !== filterLevel) {
    return;
  }

  const row = document.createElement("div");
  row.className = "log-row";

  let color = "#a9b7c6"; // default grey
  if (logLevel === "WARNING" || logLevel === "WARN") {
    color = "#ffbd2e"; // yellow
  } else if (logLevel === "ERROR" || logLevel === "CRITICAL") {
    color = "#ff5f56"; // red
  } else if (logLevel === "SYSTEM") {
    color = "#27c93f"; // green
  } else if (logLevel === "DEBUG") {
    color = "#808080"; // dark grey
  }

  row.style.color = color;
  row.style.marginBottom = "4px";

  const timestamp = log.timestamp || new Date().toISOString().replace('T', ' ').substring(0, 19);
  const moduleStr = log.module ? `[${log.module}] ` : "";
  const sourceStr = log.source ? `{${log.source}} ` : "";
  const tenantStr = (log.tenant_id !== undefined && log.tenant_id !== null) ? `[T${log.tenant_id}] ` : "";
  const message = log.message || "";

  row.textContent = `${timestamp} [${logLevel}] ${tenantStr}${sourceStr}${moduleStr}${message}`;
  terminal.appendChild(row);

  // Auto-scroll
  terminal.scrollTop = terminal.scrollHeight;

  // Keep max 1000 lines
  while (terminal.childElementCount > 1000) {
    terminal.removeChild(terminal.firstChild);
  }
}

function clearLogConsole() {
  const terminal = document.getElementById("terminal-output");
  if (terminal) {
    terminal.innerHTML = '<div class="log-row" style="color: #27c93f; margin-bottom: 4px;">[SYSTEM] Terminal cleared. Waiting for log stream...</div>';
  }
}


// ==========================================
// 7.5 BROADCAST SUITE (GLOBAL MODULE)
// ==========================================
let broadcastSelectedFile = null;
let broadcastMediaThumbUrl = null;
let currentBroadcastMode = "all"; // all, group_active, group_expired, custom_select
window.broadcastSelectedFile = null;

function triggerBroadcastFileInput() {
  const fileInput = document.getElementById("broadcast-media-file");
  if (fileInput) {
    fileInput.click();
  }
}
window.triggerBroadcastFileInput = triggerBroadcastFileInput;

function handleBroadcastFileInputChange(input) {
  if (input && input.files && input.files.length > 0) {
    handleBroadcastFileSelect(input.files[0]);
  }
}
window.handleBroadcastFileInputChange = handleBroadcastFileInputChange;

function selectBroadcastMode(mode) {
  currentBroadcastMode = mode;
  const select = document.getElementById("broadcast-target");
  if (select) select.value = mode;

  // Update card visual styles
  document.querySelectorAll(".broadcast-mode-card").forEach(c => {
    c.style.borderColor = "rgba(255, 255, 255, 0.08)";
    c.style.background = "rgba(255, 255, 255, 0.03)";
    c.classList.remove("active");
  });

  const activeCard = document.getElementById(`card-mode-${mode.replace("group_", "")}`);
  if (activeCard) {
    activeCard.classList.add("active");
    if (mode === "all") {
      activeCard.style.borderColor = "#38bdf8";
      activeCard.style.background = "rgba(56, 189, 248, 0.15)";
    } else if (mode === "group_active") {
      activeCard.style.borderColor = "#10b981";
      activeCard.style.background = "rgba(16, 185, 129, 0.15)";
    } else if (mode === "group_expired") {
      activeCard.style.borderColor = "#ef4444";
      activeCard.style.background = "rgba(239, 68, 68, 0.15)";
    } else if (mode === "custom_select") {
      activeCard.style.borderColor = "#a855f7";
      activeCard.style.background = "rgba(168, 85, 247, 0.15)";
    }
  }

  const customPanel = document.getElementById("broadcast-custom-users-panel");
  if (customPanel) {
    if (mode === "custom_select") {
      customPanel.classList.remove("hidden");
      loadBroadcastAudience();
    } else {
      customPanel.classList.add("hidden");
    }
  }
}
window.selectBroadcastMode = selectBroadcastMode;

function removeBroadcastMedia(e) {
  if (e) e.stopPropagation();
  broadcastSelectedFile = null;
  window.broadcastSelectedFile = null;
  const fileInput = document.getElementById("broadcast-media-file");
  if (fileInput) fileInput.value = "";
  
  if (broadcastMediaThumbUrl) {
    try { URL.revokeObjectURL(broadcastMediaThumbUrl); } catch (_) {}
    broadcastMediaThumbUrl = null;
  }
  
  const previewContainer = document.getElementById("broadcast-media-preview-container");
  const uploadBox = document.getElementById("broadcast-upload-box");
  const thumbDiv = document.getElementById("broadcast-media-thumb");
  const uploadPrompt = document.getElementById("broadcast-upload-prompt");

  if (previewContainer) previewContainer.classList.add("hidden");
  if (uploadBox) {
    uploadBox.classList.remove("hidden");
    uploadBox.style.borderColor = "rgba(56, 189, 248, 0.35)";
  }
  if (thumbDiv) thumbDiv.innerHTML = "";
  if (uploadPrompt) {
    uploadPrompt.textContent = "اضغط هنا لاختيار صورة أو فيديو أو اسحبه إلى هنا";
    uploadPrompt.style.color = "#38bdf8";
  }
}
window.removeBroadcastMedia = removeBroadcastMedia;

function handleBroadcastFileSelect(file) {
  if (!file) return;
  
  const MAX_SIZE = 250 * 1024 * 1024; // 250 MB
  if (file.size > MAX_SIZE) {
    showToast("⚠️ حجم الملف كبير جداً! الحد الأقصى المسموح به هو 250 ميجابايت.", "error");
    removeBroadcastMedia();
    return;
  }
  
  const isImage = file.type.startsWith("image/") || /\.(jpe?g|png|webp|gif)$/i.test(file.name);
  const isVideo = file.type.startsWith("video/") || /\.(mp4|mov|avi|mkv|webm)$/i.test(file.name);
  
  if (!isImage && !isVideo) {
    showToast("⚠️ نوع الملف غير مدعوم. يرجى اختيار ملف صورة أو فيديو صالح.", "error");
    removeBroadcastMedia();
    return;
  }
  
  broadcastSelectedFile = file;
  window.broadcastSelectedFile = file;
  
  if (broadcastMediaThumbUrl) {
    try { URL.revokeObjectURL(broadcastMediaThumbUrl); } catch (_) {}
  }
  try {
    broadcastMediaThumbUrl = URL.createObjectURL(file);
  } catch (_) {
    broadcastMediaThumbUrl = null;
  }
  
  const previewContainer = document.getElementById("broadcast-media-preview-container");
  const thumbDiv = document.getElementById("broadcast-media-thumb");
  const filenameDiv = document.getElementById("broadcast-media-filename");
  const filesizeDiv = document.getElementById("broadcast-media-filesize");
  const uploadPrompt = document.getElementById("broadcast-upload-prompt");
  
  if (thumbDiv) {
    if (isImage && broadcastMediaThumbUrl) {
      thumbDiv.innerHTML = `<img src="${broadcastMediaThumbUrl}" alt="Preview" style="width: 100%; height: 100%; object-fit: cover;">`;
    } else if (isVideo) {
      thumbDiv.innerHTML = `<div style="font-size: 28px;">🎬</div>`;
    } else {
      thumbDiv.innerHTML = `<div style="font-size: 28px;">📷</div>`;
    }
  }
  
  const sizeMb = (file.size / (1024 * 1024)).toFixed(2);
  const sizeKb = (file.size / 1024).toFixed(0);
  const formattedSize = file.size >= 1024 * 1024 ? `${sizeMb} MB` : `${sizeKb} KB`;

  if (filenameDiv) filenameDiv.textContent = file.name;
  if (filesizeDiv) {
    filesizeDiv.textContent = `${formattedSize} | ${isImage ? "صورة 📷" : "فيديو 🎥"}`;
  }
  if (uploadPrompt) {
    uploadPrompt.textContent = `✅ تم اختيار: ${file.name} (${formattedSize})`;
    uploadPrompt.style.color = "#10b981";
  }
  
  if (previewContainer) previewContainer.classList.remove("hidden");
  showToast(`📁 تم تجهيز ${isImage ? 'الصورة' : 'الفيديو'}: ${file.name} (${formattedSize})`, "info");
}
window.handleBroadcastFileSelect = handleBroadcastFileSelect;

function populateBroadcastTargets(users) {
  if (!users || !Array.isArray(users)) return;

  const checklist = document.getElementById("broadcast-users-checklist");
  if (!checklist) return;

  checklist.innerHTML = "";
  if (users.length === 0) {
    checklist.innerHTML = `<div style="text-align: center; padding: 20px; color: #94a3b8; font-size: 13px;">لا يوجد مشتركون مسجلون حالياً.</div>`;
    return;
  }

  users.forEach(u => {
    const uName = u.full_name || u.email.split('@')[0];
    const uPhone = u.phone ? ` • 📞 ${escapeHtml(u.phone)}` : '';
    const isActive = u.subscription_status === 'active' && !u.is_sub_expired;
    const statusBadge = isActive 
      ? '<span style="background: rgba(16, 185, 129, 0.2); color: #10b981; padding: 2px 6px; border-radius: 4px; font-size: 11px; font-weight: 600;">نشط 🟢</span>' 
      : '<span style="background: rgba(239, 68, 68, 0.2); color: #ef4444; padding: 2px 6px; border-radius: 4px; font-size: 11px; font-weight: 600;">منتهي 🔴</span>';
    
    const botBadge = u.status_bot_linked 
      ? '<span style="background: rgba(56, 189, 248, 0.15); color: #38bdf8; padding: 2px 6px; border-radius: 4px; font-size: 11px;">🤖 البوت متصل</span>'
      : '<span style="background: rgba(245, 158, 11, 0.15); color: #fbbf24; padding: 2px 6px; border-radius: 4px; font-size: 11px;">⚠️ البوت غير متصل</span>';

    const row = document.createElement("div");
    row.className = "broadcast-user-row";
    row.id = `user-row-${u.id}`;
    row.setAttribute("data-search", `${uName} ${u.email} ${u.phone || ''} ${u.id}`.toLowerCase());
    row.style.cssText = "display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 10px 14px; background: rgba(255, 255, 255, 0.03); border: 1px solid rgba(255, 255, 255, 0.06); border-radius: 8px; transition: all 0.15s;";
    
    row.innerHTML = `
      <label style="display: flex; align-items: center; gap: 12px; cursor: pointer; flex: 1; margin: 0; overflow: hidden;">
        <input type="checkbox" class="broadcast-user-checkbox" value="${u.id}" data-name="${escapeHtml(uName)}" onchange="updateBroadcastSelectedCount()" style="width: 18px; height: 18px; cursor: pointer; accent-color: #38bdf8; flex-shrink: 0;">
        <div style="overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">
          <div style="font-weight: 700; color: #fff; font-size: 13px; display: flex; align-items: center; gap: 8px; flex-wrap: wrap;">
            <span>${escapeHtml(uName)}</span>
            ${statusBadge}
            ${botBadge}
            <span style="color: #64748b; font-size: 11px; font-weight: normal;">#ID: ${u.id}</span>
          </div>
          <div style="color: #94a3b8; font-size: 12px; margin-top: 2px;">
            ${escapeHtml(u.email)}${uPhone}
          </div>
        </div>
      </label>
      <button type="button" class="btn btn-secondary" onclick="selectOnlyThisBroadcastUser(${u.id})" style="padding: 4px 10px; font-size: 11px; flex-shrink: 0; background: rgba(255, 255, 255, 0.05); border-color: rgba(255, 255, 255, 0.12); color: #cbd5e1;" title="إرسال لهذا العميل فقط">
        🎯 اختيار هذا فقط
      </button>
    `;
    checklist.appendChild(row);
  });

  updateBroadcastSelectedCount();
}
window.populateBroadcastTargets = populateBroadcastTargets;

function selectOnlyThisBroadcastUser(userId) {
  selectBroadcastMode('custom_select');
  
  document.querySelectorAll(".broadcast-user-checkbox").forEach(cb => {
    cb.checked = (parseInt(cb.value) === userId);
  });
  
  updateBroadcastSelectedCount();
  
  const targetRow = document.getElementById(`user-row-${userId}`);
  if (targetRow) {
    targetRow.style.borderColor = "#38bdf8";
    targetRow.style.background = "rgba(56, 189, 248, 0.12)";
    setTimeout(() => {
      targetRow.style.borderColor = "rgba(255, 255, 255, 0.06)";
      targetRow.style.background = "rgba(255, 255, 255, 0.03)";
    }, 1500);
  }
}
window.selectOnlyThisBroadcastUser = selectOnlyThisBroadcastUser;

function broadcastSelectAll(checked) {
  document.querySelectorAll(".broadcast-user-checkbox").forEach(cb => {
    const row = cb.closest(".broadcast-user-row");
    if (!row || row.style.display !== "none") {
      cb.checked = checked;
    }
  });
  updateBroadcastSelectedCount();
}
window.broadcastSelectAll = broadcastSelectAll;

function filterBroadcastUsers(query) {
  const q = (query || "").toLowerCase().trim();
  document.querySelectorAll(".broadcast-user-row").forEach(row => {
    const text = row.getAttribute("data-search") || "";
    if (!q || text.includes(q)) {
      row.style.display = "flex";
    } else {
      row.style.display = "none";
    }
  });
}
window.filterBroadcastUsers = filterBroadcastUsers;

function updateBroadcastSelectedCount() {
  const checked = document.querySelectorAll(".broadcast-user-checkbox:checked");
  const badge = document.getElementById("broadcast-selected-count-badge");
  if (badge) {
    badge.textContent = `${checked.length} محددين`;
    if (checked.length > 0) {
      badge.style.background = "#0284c7";
    } else {
      badge.style.background = "#475569";
    }
  }
}
window.updateBroadcastSelectedCount = updateBroadcastSelectedCount;

async function loadBroadcastAudience() {
  if (currentAdminUsers && currentAdminUsers.length > 0) {
    populateBroadcastTargets(currentAdminUsers);
    return;
  }
  const checklist = document.getElementById("broadcast-users-checklist");
  if (checklist) {
    checklist.innerHTML = `<div style="text-align: center; padding: 20px; color: #94a3b8; font-size: 13px;">جاري تحميل المشتركين...</div>`;
  }
  try {
    const users = await adminApiRequest("/admin/users");
    currentAdminUsers = users || [];
    populateBroadcastTargets(currentAdminUsers);
  } catch (err) {
    console.error("Failed to load audience for broadcast:", err);
    if (checklist) {
      checklist.innerHTML = `<div style="text-align: center; padding: 20px; color: #f87171; font-size: 13px;">فشل تحميل قائمة المشتركين. يرجى إعادة المحاولة.</div>`;
    }
  }
}
window.loadBroadcastAudience = loadBroadcastAudience;

function setupBroadcastMediaHandlers() {
  const fileInput = document.getElementById("broadcast-media-file");
  const uploadBox = document.getElementById("broadcast-upload-box");
  const msgTextarea = document.getElementById("broadcast-message");
  const charCounter = document.getElementById("broadcast-char-counter");
  const removeBtn = document.getElementById("btn-remove-broadcast-media");

  if (removeBtn) {
    removeBtn.onclick = (e) => {
      e.stopPropagation();
      removeBroadcastMedia();
    };
  }
  
  if (fileInput) {
    fileInput.onchange = (e) => {
      if (e.target.files && e.target.files.length > 0) {
        handleBroadcastFileSelect(e.target.files[0]);
      }
    };
  }
  
  if (uploadBox) {
    uploadBox.onclick = (e) => {
      // Don't trigger if clicked on child button or input
      if (e.target.closest("button") || e.target.closest("input")) return;
      triggerBroadcastFileInput();
    };

    uploadBox.onkeydown = (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        triggerBroadcastFileInput();
      }
    };

    uploadBox.ondragover = (e) => {
      e.preventDefault();
      uploadBox.style.borderColor = "#38bdf8";
      uploadBox.style.backgroundColor = "rgba(56, 189, 248, 0.1)";
    };
    
    uploadBox.ondragleave = (e) => {
      e.preventDefault();
      uploadBox.style.borderColor = "rgba(56, 189, 248, 0.35)";
      uploadBox.style.backgroundColor = "rgba(0, 0, 0, 0.2)";
    };
    
    uploadBox.ondrop = (e) => {
      e.preventDefault();
      uploadBox.style.borderColor = "rgba(56, 189, 248, 0.35)";
      uploadBox.style.backgroundColor = "rgba(0, 0, 0, 0.2)";
      if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
        handleBroadcastFileSelect(e.dataTransfer.files[0]);
      }
    };
  }
  
  if (msgTextarea && charCounter) {
    msgTextarea.oninput = () => {
      const len = msgTextarea.value.length;
      if (len > 1024) {
        charCounter.textContent = `${len} حرف (تنبيه: سيتجاوز كابشن الميديا وسيرسل كرسالة متابعة)`;
        charCounter.style.color = "#f59e0b";
      } else {
        charCounter.textContent = `${len} حرف (الحد الأقصى للكابشن: 1024)`;
        charCounter.style.color = "#94a3b8";
      }
    };
  }
}
window.setupBroadcastMediaHandlers = setupBroadcastMediaHandlers;

function uploadBroadcastWithProgress(formData, onProgress) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    const token = localStorage.getItem("admin_token");
    
    xhr.open("POST", `${API_BASE_URL}/admin/broadcast`, true);
    if (token) {
      xhr.setRequestHeader("Authorization", `Bearer ${token}`);
    }

    if (xhr.upload && typeof onProgress === "function") {
      xhr.upload.onprogress = (event) => {
        if (event.lengthComputable && event.total > 0) {
          const percent = Math.round((event.loaded / event.total) * 100);
          onProgress({
            loaded: event.loaded,
            total: event.total,
            percent: percent
          });
        }
      };
    }

    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        try {
          const data = JSON.parse(xhr.responseText);
          resolve(data);
        } catch (e) {
          resolve({ status: "success", message: "تم إرسال البث بنجاح!" });
        }
      } else if (xhr.status === 401 || xhr.status === 403) {
        localStorage.removeItem("admin_token");
        showToast("انتهت صلاحية الجلسة. يرجى تسجيل الدخول مجدداً.", "error");
        showAuthScreen();
        reject(new Error("Unauthorized"));
      } else {
        let errMsg = "حدث خطأ أثناء معالجة البث على السيرفر.";
        try {
          const errData = JSON.parse(xhr.responseText);
          if (errData.detail) {
            errMsg = typeof errData.detail === "string" ? errData.detail : JSON.stringify(errData.detail);
          }
        } catch (_) {}
        reject(new Error(errMsg));
      }
    };

    xhr.onerror = () => {
      reject(new Error("فشل الاتصال بالسيرفر أثناء رفع المرفق. يرجى التحقق من اتصال الإنترنت وإعادة المحاولة."));
    };

    xhr.ontimeout = () => {
      reject(new Error("انتهت مهلة انتظار رفع الملف على السيرفر (تجاوز 5 دقائق)."));
    };

    xhr.timeout = 300000; // 5 minutes
    xhr.send(formData);
  });
}
window.uploadBroadcastWithProgress = uploadBroadcastWithProgress;

let isBroadcasting = false;

async function handleAdminBroadcast(e) {
  e.preventDefault();
  if (isBroadcasting) {
    console.warn("⚠️ Broadcast submission already in progress, ignoring duplicate trigger.");
    return;
  }
  isBroadcasting = true;

  const msgText = (document.getElementById("broadcast-message")?.value || "").trim();
  const urlInput = document.getElementById("broadcast-media-url");
  const mediaUrl = urlInput ? urlInput.value.trim() : "";
  
  if (!msgText && !broadcastSelectedFile && !mediaUrl) {
    showToast("يرجى كتابة نص للرسالة أو إرفاق وسائط (صورة/فيديو) أولاً.", "error");
    isBroadcasting = false;
    return;
  }
  
  let targetUserId = null;
  let targetUserIds = [];
  let targetGroup = null;
  let targetText = "كافة المشتركين";

  if (currentBroadcastMode === "all") {
    targetGroup = "all";
    targetText = "جميع المشتركين (All Users)";
  } else if (currentBroadcastMode === "group_active") {
    targetGroup = "active";
    targetText = "المشتركين ذوي الاشتراكات النشطة فقط";
  } else if (currentBroadcastMode === "group_expired") {
    targetGroup = "expired";
    targetText = "المشتركين ذوي الاشتراكات المنتهية فقط";
  } else if (currentBroadcastMode === "custom_select") {
    const checked = document.querySelectorAll(".broadcast-user-checkbox:checked");
    targetUserIds = Array.from(checked).map(cb => parseInt(cb.value));
    if (targetUserIds.length === 0) {
      showToast("⚠️ يرجى تحديد عميل واحد على الأقل من القائمة بالأسفل.", "error");
      return;
    }
    if (targetUserIds.length === 1) {
      const singleName = checked[0].getAttribute("data-name") || `#${targetUserIds[0]}`;
      targetUserId = targetUserIds[0];
      targetUserIds = [];
      targetText = `العميل (${singleName} - ID: ${targetUserId})`;
    } else {
      targetText = `${targetUserIds.length} عملاء محددين`;
    }
  }
  
  let mediaDesc = "";
  if (broadcastSelectedFile) {
    mediaDesc = broadcastSelectedFile.type.startsWith("video/") || /\.(mp4|mov|webm)$/i.test(broadcastSelectedFile.name) ? " مع فيديو 🎥" : " مع صورة 📷";
  } else if (mediaUrl) {
    mediaDesc = " مع رابط وسائط 🔗";
  }
  
  if (!confirm(`هل أنت متأكد من رغبتك في إرسال هذا البث${mediaDesc} إلى (${targetText})؟`)) return;
  
  const progressContainer = document.getElementById("broadcast-upload-progress-container");
  const progressBar = document.getElementById("broadcast-progress-bar");
  const progressPercent = document.getElementById("broadcast-progress-percent");
  const progressDetails = document.getElementById("broadcast-progress-details");
  const progressStatus = document.getElementById("broadcast-progress-status");
  const progressTitle = document.getElementById("broadcast-progress-title");
  const progressIcon = document.getElementById("broadcast-progress-icon");

  if (broadcastSelectedFile && progressContainer) {
    progressContainer.classList.remove("hidden");
    if (progressBar) progressBar.style.width = "0%";
    if (progressPercent) progressPercent.textContent = "0%";
    if (progressTitle) {
      progressTitle.textContent = "جاري رفع المرفق إلى السيرفر...";
      progressTitle.style.color = "#fff";
    }
    if (progressIcon) progressIcon.textContent = "📤";
    if (progressStatus) {
      progressStatus.textContent = "جاري بدء نقل البيانات...";
      progressStatus.style.color = "#38bdf8";
    }
    const totalMb = (broadcastSelectedFile.size / (1024 * 1024)).toFixed(2);
    if (progressDetails) progressDetails.textContent = `0 MB من ${totalMb} MB`;
  }

  setButtonLoading("btn-send-broadcast", true);
  try {
    const formData = new FormData();
    formData.append("message_text", msgText);
    if (targetUserIds.length > 0) {
      formData.append("target_user_ids", targetUserIds.join(","));
    } else if (targetUserId) {
      formData.append("target_user_id", targetUserId);
    } else if (targetGroup) {
      formData.append("target_group", targetGroup);
    }

    if (broadcastSelectedFile) {
      formData.append("media_file", broadcastSelectedFile);
      const isVideo = broadcastSelectedFile.type.startsWith("video/") || /\.(mp4|mov|webm|avi|mkv)$/i.test(broadcastSelectedFile.name);
      formData.append("media_type", isVideo ? "video" : "photo");
    } else if (mediaUrl) {
      formData.append("media_url", mediaUrl);
    }
    
    const onProgress = (prog) => {
      if (!progressContainer) return;
      const loadedMb = (prog.loaded / (1024 * 1024)).toFixed(2);
      const totalMb = (prog.total / (1024 * 1024)).toFixed(2);
      
      if (progressBar) progressBar.style.width = `${prog.percent}%`;
      if (progressPercent) progressPercent.textContent = `${prog.percent}%`;
      if (progressDetails) progressDetails.textContent = `${loadedMb} MB من ${totalMb} MB`;
      
      if (prog.percent < 100) {
        if (progressStatus) progressStatus.textContent = `جاري الرفع الفعلي بسرعة اتصالك... (${prog.percent}%)`;
      } else {
        if (progressBar) progressBar.style.width = "100%";
        if (progressPercent) progressPercent.textContent = "100%";
        if (progressTitle) {
          progressTitle.textContent = "اكتمل رفع الملف 100%! 🚀";
          progressTitle.style.color = "#10b981";
        }
        if (progressIcon) progressIcon.textContent = "⚙️";
        if (progressStatus) {
          progressStatus.textContent = "جاري إطلاق البث للمشتركين وتسجيل الإشعارات...";
          progressStatus.style.color = "#10b981";
        }
      }
    };

    const res = await uploadBroadcastWithProgress(formData, onProgress);

    if (res.status === "success" || res.message) {
      showToast(res.message || "تم إرسال البث بنجاح!", "success");
      document.getElementById("broadcast-message").value = "";
      if (urlInput) urlInput.value = "";
      removeBroadcastMedia();
      const charCounter = document.getElementById("broadcast-char-counter");
      if (charCounter) {
        charCounter.textContent = "0 حرف (الحد الأقصى للكابشن: 1024)";
        charCounter.style.color = "#94a3b8";
      }
      if (progressStatus) {
        progressStatus.textContent = "✅ تم البث والتوزيع بنجاح!";
        progressStatus.style.color = "#10b981";
      }
      setTimeout(() => {
        if (progressContainer) progressContainer.classList.add("hidden");
      }, 4000);
      if (typeof loadBroadcastHistory === "function") {
        loadBroadcastHistory();
        setTimeout(loadBroadcastHistory, 3000);
      }
    }
  } catch (error) {
    console.error("Broadcast failed:", error);
    showToast(error.message || "حدث خطأ أثناء إرسال البث", "error");
    if (progressStatus) {
      progressStatus.textContent = `❌ ${error.message || "فشل الرفع"}`;
      progressStatus.style.color = "#ef4444";
    }
    if (progressTitle) {
      progressTitle.textContent = "فشل في إرسال البث";
      progressTitle.style.color = "#ef4444";
    }
  } finally {
    setButtonLoading("btn-send-broadcast", false);
    isBroadcasting = false;
  }
}
window.handleAdminBroadcast = handleAdminBroadcast;

// ==========================================
// BROADCAST HISTORY & DELIVERY LOGS
// ==========================================
async function loadBroadcastHistory() {
  const tbody = document.getElementById("broadcast-history-tbody");
  const badge = document.getElementById("broadcast-history-badge");
  if (!tbody) return;

  try {
    tbody.innerHTML = `<tr><td colspan="7" style="text-align: center; padding: 25px; color: #94a3b8;"><span class="spinner" style="display: inline-block; margin-left: 8px;"></span> جاري تحميل سجل البث...</td></tr>`;
    const res = await adminApiRequest("/admin/broadcast/history");
    const campaigns = (res && res.campaigns) ? res.campaigns : [];

    if (badge) {
      badge.textContent = `${campaigns.length} حملة`;
    }

    if (campaigns.length === 0) {
      tbody.innerHTML = `<tr><td colspan="7" style="text-align: center; padding: 35px; color: #64748b;">لا توجد حملات بث سابقة حتى الآن.</td></tr>`;
      return;
    }

    let html = "";
    campaigns.forEach(c => {
      // Date formatting
      let dateStr = "—";
      if (c.created_at) {
        try {
          const d = new Date(c.created_at);
          dateStr = d.toLocaleDateString("ar-EG", { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
        } catch (_) {
          dateStr = c.created_at.split("T")[0];
        }
      }

      // Target group label
      let targetBadge = "";
      if (c.target_group === "active") {
        targetBadge = `<span style="background: rgba(16, 185, 129, 0.15); color: #10b981; border: 1px solid rgba(16, 185, 129, 0.3); padding: 3px 8px; border-radius: 6px; font-size: 11px; font-weight: 600;">المشتركين النشطين</span>`;
      } else if (c.target_group === "expired") {
        targetBadge = `<span style="background: rgba(245, 158, 11, 0.15); color: #f59e0b; border: 1px solid rgba(245, 158, 11, 0.3); padding: 3px 8px; border-radius: 6px; font-size: 11px; font-weight: 600;">الاشتراكات المنتهية</span>`;
      } else if (c.target_group === "custom" || c.target_user_ids) {
        const uCount = c.target_user_ids ? c.target_user_ids.split(",").length : 1;
        targetBadge = `<span style="background: rgba(139, 92, 246, 0.15); color: #a78bfa; border: 1px solid rgba(139, 92, 246, 0.3); padding: 3px 8px; border-radius: 6px; font-size: 11px; font-weight: 600;">محدد (${uCount} عملاء)</span>`;
      } else {
        targetBadge = `<span style="background: rgba(56, 189, 248, 0.15); color: #38bdf8; border: 1px solid rgba(56, 189, 248, 0.3); padding: 3px 8px; border-radius: 6px; font-size: 11px; font-weight: 600;">الجميع (All)</span>`;
      }

      // Message preview & Media badge
      let mediaBadge = "";
      if (c.media_type === "photo") {
        mediaBadge = `<span style="display: inline-flex; align-items: center; gap: 3px; background: rgba(56, 189, 248, 0.12); color: #38bdf8; border: 1px solid rgba(56, 189, 248, 0.25); border-radius: 4px; padding: 1px 6px; font-size: 11px; margin-left: 6px;">📷 صورة</span>`;
      } else if (c.media_type === "video") {
        mediaBadge = `<span style="display: inline-flex; align-items: center; gap: 3px; background: rgba(168, 85, 247, 0.12); color: #c084fc; border: 1px solid rgba(168, 85, 247, 0.25); border-radius: 4px; padding: 1px 6px; font-size: 11px; margin-left: 6px;">🎥 فيديو</span>`;
      }

      const cleanText = (c.message_text || "").replace(/\n+/g, " ").trim();
      const previewText = cleanText.length > 55 ? cleanText.substring(0, 55) + "..." : cleanText || "بدون نص (وسائط فقط)";

      // Delivery ratio & Percentage
      const total = c.total_targets || 0;
      const success = c.successful_deliveries || 0;
      const pct = total > 0 ? Math.round((success / total) * 100) : (success > 0 ? 100 : 0);
      let pctColor = "#10b981";
      if (pct < 50) pctColor = "#ef4444";
      else if (pct < 100) pctColor = "#f59e0b";

      // Status badge
      let statusBadge = "";
      if (c.status === "completed") {
        statusBadge = `<span style="color: #10b981; background: rgba(16, 185, 129, 0.1); border: 1px solid rgba(16, 185, 129, 0.25); padding: 2px 8px; border-radius: 12px; font-size: 11px; font-weight: 600;">🟢 مكتملة</span>`;
      } else if (c.status === "processing") {
        statusBadge = `<span style="color: #38bdf8; background: rgba(56, 189, 248, 0.1); border: 1px solid rgba(56, 189, 248, 0.25); padding: 2px 8px; border-radius: 12px; font-size: 11px; font-weight: 600;">🟡 قيد الإرسال</span>`;
      } else {
        statusBadge = `<span style="color: #ef4444; background: rgba(239, 68, 68, 0.1); border: 1px solid rgba(239, 68, 68, 0.25); padding: 2px 8px; border-radius: 12px; font-size: 11px; font-weight: 600;">🔴 تعثرت</span>`;
      }

      html += `
        <tr style="border-bottom: 1px solid rgba(255, 255, 255, 0.05); transition: background 0.15s ease;" onmouseover="this.style.background='rgba(255,255,255,0.02)'" onmouseout="this.style.background='transparent'">
          <td style="padding: 12px 10px; font-weight: 700; color: #fff;">#${c.id}</td>
          <td style="padding: 12px 10px; color: #cbd5e1; white-space: nowrap;">${dateStr}</td>
          <td style="padding: 12px 10px;">${targetBadge}</td>
          <td style="padding: 12px 10px; max-width: 280px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;" title="${escapeHtml(c.message_text || '')}">
            ${mediaBadge}<span style="color: #e2e8f0;">${escapeHtml(previewText)}</span>
          </td>
          <td style="padding: 12px 10px; text-align: center; white-space: nowrap;">
            <span style="font-weight: 700; color: #fff;">${success}</span> / <span style="color: #94a3b8;">${total}</span>
            <span style="display: inline-block; margin-right: 6px; font-size: 11px; font-weight: 700; color: ${pctColor}; background: rgba(255,255,255,0.04); border-radius: 4px; padding: 1px 5px;">${pct}%</span>
          </td>
          <td style="padding: 12px 10px; text-align: center;">${statusBadge}</td>
          <td style="padding: 12px 10px; text-align: center;">
            <button type="button" class="btn btn-secondary" onclick="viewBroadcastDeliveries(${c.id})" style="padding: 5px 12px; font-size: 12px; display: inline-flex; align-items: center; gap: 5px; border-color: rgba(56, 189, 248, 0.3); color: #38bdf8;">
              <span>👥</span>
              <span>سجل التسليم</span>
            </button>
          </td>
        </tr>
      `;
    });

    tbody.innerHTML = html;
  } catch (err) {
    console.error("Failed to load broadcast history:", err);
    tbody.innerHTML = `<tr><td colspan="7" style="text-align: center; padding: 25px; color: #ef4444;">فشل تحميل سجل البث: ${escapeHtml(err.message || 'خطأ غير معروف')}</td></tr>`;
  }
}
window.loadBroadcastHistory = loadBroadcastHistory;

async function viewBroadcastDeliveries(campaignId) {
  const modal = document.getElementById("broadcast-deliveries-modal");
  const title = document.getElementById("broadcast-deliveries-title");
  const infoCard = document.getElementById("broadcast-campaign-info-card");
  const tbody = document.getElementById("broadcast-deliveries-tbody");
  if (!modal) return;

  modal.classList.remove("hidden");
  document.body.style.overflow = "hidden";

  if (title) title.innerHTML = `<span>📊</span> تفاصيل تسليم حملة البث #${campaignId}`;
  if (infoCard) infoCard.innerHTML = `<div style="text-align: center; color: #94a3b8; padding: 10px;"><span class="spinner" style="display: inline-block; margin-left: 6px;"></span> جاري جلب بيانات الحملة...</div>`;
  if (tbody) tbody.innerHTML = `<tr><td colspan="6" style="text-align: center; padding: 30px; color: #94a3b8;"><span class="spinner" style="display: inline-block; margin-left: 6px;"></span> جاري تحميل تقرير المستلمين...</td></tr>`;

  try {
    const res = await adminApiRequest(`/admin/broadcast/history/${campaignId}/deliveries`);
    const campaign = res.campaign || {};
    const deliveries = res.deliveries || [];

    // Render Info Card
    let mediaSnippet = "";
    if (campaign.media_url) {
      mediaSnippet = `
        <div style="margin-top: 8px;">
          <a href="${escapeHtml(campaign.media_url)}" target="_blank" rel="noopener noreferrer" style="display: inline-flex; align-items: center; gap: 5px; color: #38bdf8; text-decoration: none; font-size: 12px; background: rgba(56, 189, 248, 0.1); padding: 4px 10px; border-radius: 6px; border: 1px solid rgba(56, 189, 248, 0.25);">
            <span>${campaign.media_type === 'video' ? '🎥' : '📷'}</span>
            <span>عرض المرفق بالكامل</span>
            <span>↗</span>
          </a>
        </div>
      `;
    }

    if (infoCard) {
      infoCard.innerHTML = `
        <div style="display: flex; justify-content: space-between; align-items: flex-start; flex-wrap: wrap; gap: 12px;">
          <div style="flex: 1; min-width: 250px;">
            <div style="font-size: 11px; color: #94a3b8; margin-bottom: 4px; font-weight: 600;">نص الرسالة المرسلة:</div>
            <div style="font-size: 13px; color: #e2e8f0; line-height: 1.6; max-height: 120px; overflow-y: auto; white-space: pre-wrap; background: rgba(0,0,0,0.3); padding: 10px 14px; border-radius: 8px; border: 1px solid rgba(255,255,255,0.05); font-family: inherit;">${escapeHtml(campaign.message_text || 'بدون نص')}</div>
            ${mediaSnippet}
          </div>
          <div style="display: flex; gap: 14px; flex-wrap: wrap;">
            <div style="background: rgba(15, 23, 42, 0.8); border: 1px solid rgba(255,255,255,0.08); border-radius: 10px; padding: 10px 16px; text-align: center; min-width: 90px;">
              <div style="font-size: 11px; color: #94a3b8;">إجمالي المستهدفين</div>
              <div style="font-size: 20px; font-weight: 800; color: #fff; margin-top: 2px;">${campaign.total_targets || deliveries.length}</div>
            </div>
            <div style="background: rgba(16, 185, 129, 0.1); border: 1px solid rgba(16, 185, 129, 0.25); border-radius: 10px; padding: 10px 16px; text-align: center; min-width: 90px;">
              <div style="font-size: 11px; color: #10b981;">تم الاستلام بنجاح</div>
              <div style="font-size: 20px; font-weight: 800; color: #10b981; margin-top: 2px;">${campaign.successful_deliveries || 0}</div>
            </div>
            <div style="background: rgba(239, 68, 68, 0.1); border: 1px solid rgba(239, 68, 68, 0.25); border-radius: 10px; padding: 10px 16px; text-align: center; min-width: 90px;">
              <div style="font-size: 11px; color: #ef4444;">تعذر الاستلام</div>
              <div style="font-size: 20px; font-weight: 800; color: #ef4444; margin-top: 2px;">${campaign.failed_deliveries || 0}</div>
            </div>
          </div>
        </div>
      `;
    }

    // Render Deliveries Table
    if (deliveries.length === 0) {
      tbody.innerHTML = `<tr><td colspan="6" style="text-align: center; padding: 30px; color: #64748b;">لا توجد سجلات مستلمين مسجلة لهذه الحملة.</td></tr>`;
      return;
    }

    let rowsHtml = "";
    deliveries.forEach((d) => {
      // Bot status
      const botBadge = d.bot_delivered
        ? `<span style="display: inline-flex; align-items: center; gap: 4px; color: #10b981; font-weight: 700; background: rgba(16, 185, 129, 0.1); padding: 3px 8px; border-radius: 6px; font-size: 12px;">✅ تم الإرسال</span>`
        : `<span style="display: inline-flex; align-items: center; gap: 4px; color: #ef4444; background: rgba(239, 68, 68, 0.1); padding: 3px 8px; border-radius: 6px; font-size: 12px;">❌ لم يبدأ البوت</span>`;

      // Saved Messages status
      const savedBadge = d.saved_msgs_delivered
        ? `<span style="display: inline-flex; align-items: center; gap: 4px; color: #10b981; font-weight: 700; background: rgba(16, 185, 129, 0.1); padding: 3px 8px; border-radius: 6px; font-size: 12px;">✅ تم الإرسال</span>`
        : `<span style="display: inline-flex; align-items: center; gap: 4px; color: #94a3b8; background: rgba(255, 255, 255, 0.05); padding: 3px 8px; border-radius: 6px; font-size: 12px;">❌ غير متاح</span>`;

      // Overall status
      let overallBadge = "";
      if (d.status === "delivered" || d.bot_delivered || d.saved_msgs_delivered) {
        overallBadge = `<span style="color: #10b981; background: rgba(16, 185, 129, 0.15); border: 1px solid rgba(16, 185, 129, 0.3); padding: 3px 10px; border-radius: 12px; font-size: 11px; font-weight: 700;">🟢 تم الاستلام</span>`;
      } else {
        overallBadge = `<span style="color: #ef4444; background: rgba(239, 68, 68, 0.15); border: 1px solid rgba(239, 68, 68, 0.3); padding: 3px 10px; border-radius: 12px; font-size: 11px; font-weight: 700;">🔴 لم يصل</span>`;
      }

      rowsHtml += `
        <tr style="border-bottom: 1px solid rgba(255, 255, 255, 0.04); transition: background 0.15s ease;" onmouseover="this.style.background='rgba(255,255,255,0.02)'" onmouseout="this.style.background='transparent'">
          <td style="padding: 10px 12px;">
            <div style="font-weight: 700; color: #fff;">${escapeHtml(d.user_name || 'مشترك #' + d.user_id)}</div>
            <div style="font-size: 11px; color: #64748b;">ID: ${d.user_id}</div>
          </td>
          <td style="padding: 10px 12px; font-family: monospace; color: #cbd5e1; direction: ltr; text-align: right;">
            ${d.phone ? escapeHtml(d.phone) : '<span style="color: #64748b;">—</span>'}
          </td>
          <td style="padding: 10px 12px; text-align: center;">${botBadge}</td>
          <td style="padding: 10px 12px; text-align: center;">${savedBadge}</td>
          <td style="padding: 10px 12px; text-align: center;">${overallBadge}</td>
          <td style="padding: 10px 12px; font-size: 12px; color: #94a3b8; max-width: 200px;">
            ${d.error_detail ? `<span style="color: #fbbf24;">${escapeHtml(d.error_detail)}</span>` : '<span style="color: #10b981;">وصل إلى المشترك بنجاح 🚀</span>'}
          </td>
        </tr>
      `;
    });

    tbody.innerHTML = rowsHtml;
  } catch (err) {
    console.error("Failed to load campaign deliveries:", err);
    if (tbody) tbody.innerHTML = `<tr><td colspan="6" style="text-align: center; padding: 25px; color: #ef4444;">فشل جلب تفاصيل المستلمين: ${escapeHtml(err.message || 'خطأ غير معروف')}</td></tr>`;
  }
}
window.viewBroadcastDeliveries = viewBroadcastDeliveries;

function closeBroadcastDeliveriesModal() {
  const modal = document.getElementById("broadcast-deliveries-modal");
  if (modal) modal.classList.add("hidden");
  document.body.style.overflow = "auto";
}
window.closeBroadcastDeliveriesModal = closeBroadcastDeliveriesModal;


// ==========================================
// 8. INITIALIZATION & LISTENERS
// ==========================================
document.addEventListener("DOMContentLoaded", () => {
  // Wire Broadcast controls
  setupBroadcastMediaHandlers();
  const broadcastForm = document.getElementById("admin-broadcast-form");
  if (broadcastForm) {
    broadcastForm.addEventListener("submit", handleAdminBroadcast);
  }

  // Check auth status & route
  const token = localStorage.getItem("admin_token");
  if (token) {
    navigateAdmin(window.location.pathname, false);
  } else {
    showAuthScreen();
  }

  // Sidebar navigation with History API
  document.querySelectorAll(".nav-tab").forEach(tab => {
    tab.addEventListener("click", (e) => {
      e.preventDefault();
      const tabTarget = tab.getAttribute("data-tab");
      const routeTarget = tab.getAttribute("data-route") || TAB_TO_ADMIN_ROUTE[tabTarget] || "/admin";
      navigateAdmin(routeTarget);
    });
  });

  // Browser back/forward navigation
  window.addEventListener("popstate", () => {
    const activeToken = localStorage.getItem("admin_token");
    if (activeToken) {
      navigateAdmin(window.location.pathname, false);
    } else {
      showAuthScreen();
    }
  });

  // Form handlers
  document.getElementById("admin-login-form").addEventListener("submit", handleAdminLogin);
  document.getElementById("admin-edit-form").addEventListener("submit", handleAdminEditSave);
  document.getElementById("btn-close-admin-modal").addEventListener("click", closeAdminEditModal);

  // Live Log Stream Handlers
  const btnToggleStream = document.getElementById("btn-toggle-log-stream");
  if (btnToggleStream) {
    btnToggleStream.addEventListener("click", toggleLogStream);
  }

  const btnClearLogs = document.getElementById("btn-clear-logs");
  if (btnClearLogs) {
    btnClearLogs.addEventListener("click", clearLogConsole);
  }

  // Tenant filter change → reconnect stream with new filter
  const tenantSelect = document.getElementById("log-filter-tenant");
  if (tenantSelect) {
    tenantSelect.addEventListener("change", reconnectLogStream);
  }

  // Logout handler
  const handleLogout = () => {
    localStorage.removeItem("admin_token");
    sessionStorage.removeItem("admin_challenge_token");
    closeAdminMobileDrawer();
    showToast("تم تسجيل الخروج بنجاح وأمان.", "info");
    showAuthScreen();
  };
  const logoutBtn = document.getElementById("btn-logout");
  if (logoutBtn) logoutBtn.addEventListener("click", handleLogout);
  const logoutMobileBtn = document.getElementById("btn-logout-mobile");
  if (logoutMobileBtn) logoutMobileBtn.addEventListener("click", handleLogout);
  const mobileTopLogoutBtn = document.getElementById("btn-admin-mobile-logout");
  if (mobileTopLogoutBtn) mobileTopLogoutBtn.addEventListener("click", handleLogout);
  const drawerLogoutBtn = document.getElementById("btn-admin-drawer-logout");
  if (drawerLogoutBtn) drawerLogoutBtn.addEventListener("click", handleLogout);

  // Mobile Drawer Toggle Listeners
  const btnDrawerToggle = document.getElementById("btn-admin-drawer-toggle");
  if (btnDrawerToggle) btnDrawerToggle.addEventListener("click", openAdminMobileDrawer);
  const btnCloseDrawer = document.getElementById("btn-close-admin-drawer");
  if (btnCloseDrawer) btnCloseDrawer.addEventListener("click", closeAdminMobileDrawer);
  const drawerBackdrop = document.getElementById("admin-drawer-backdrop");
  if (drawerBackdrop) drawerBackdrop.addEventListener("click", closeAdminMobileDrawer);
  const btnBottomMenu = document.getElementById("btn-admin-bottom-menu");
  if (btnBottomMenu) btnBottomMenu.addEventListener("click", openAdminMobileDrawer);

  // Mobile Bottom Nav Click Handlers
  document.querySelectorAll(".admin-mobile-bottom-nav .bottom-nav-item[data-route]").forEach(btn => {
    btn.addEventListener("click", (e) => {
      e.preventDefault();
      const route = btn.getAttribute("data-route");
      if (route) navigateAdmin(route);
    });
  });

  // Mobile Drawer Nav Click Handlers
  document.querySelectorAll(".admin-mobile-drawer .drawer-nav-item[data-route]").forEach(btn => {
    btn.addEventListener("click", (e) => {
      e.preventDefault();
      const route = btn.getAttribute("data-route");
      if (route) {
        navigateAdmin(route);
        closeAdminMobileDrawer();
      }
    });
  });

  // Refresh stats every 30 seconds if stats tab is active and auto-refresh is enabled
  setInterval(() => {
    if (!adminAutoRefreshEnabled) return;
    const dashboardVisible = !document.getElementById("dashboard-view").classList.contains("hidden");
    const statsTabActive = document.querySelector('.nav-tab[data-tab="tab-stats"]')?.classList.contains("active");
    if (dashboardVisible && statsTabActive) {
      loadAdminStats();
    }
  }, 30000);

  // Initialize mobile header scroll behavior
  initMobileHeaderScroll();
});

window.exportUsersCSV = function() {
  const list = Array.isArray(window.lastFilteredAdminUsers) && window.lastFilteredAdminUsers.length
    ? window.lastFilteredAdminUsers
    : (currentAdminUsers || []);
  const rows = [["ID", "Name", "Email", "Plan", "Status", "Operational", "Engines", "Remaining Days", "Subscription End"]];
  list.forEach(u => {
    rows.push([
      u.id,
      u.full_name || "",
      u.email || "",
      u.subscription_plan || "",
      u.subscription_status || "",
      u.operational_label || u.operational_status || "",
      u.telegram_accounts_count || 0,
      u.remaining_days ?? 0,
      u.subscription_end || ""
    ]);
  });
  downloadCSVFile(`autotele-users-${new Date().toISOString().slice(0, 10)}.csv`, rows);
};

// ==========================================
// TROUBLESHOOTING & SYSTEM DIAGNOSTICS HUB
// ==========================================
window.runSystemDiagnostics = async function() {
  const pingBtn = document.getElementById("btn-troubleshoot-ping");
  const latencyBadge = document.getElementById("badge-db-latency");
  const resultsBox = document.getElementById("troubleshoot-results-box");
  const dbResult = document.getElementById("ping-result-db");
  const redisResult = document.getElementById("ping-result-redis");
  const botsResult = document.getElementById("ping-result-bots");
  const overallBadge = document.getElementById("troubleshoot-overall-badge");

  if (latencyBadge) latencyBadge.textContent = "جاري الفحص...";
  if (pingBtn) pingBtn.style.opacity = "0.7";

  try {
    const data = await adminApiRequest("/admin/troubleshoot/ping", { method: "POST" });
    
    if (resultsBox) resultsBox.classList.remove("hidden");

    if (dbResult) {
      dbResult.textContent = `${data.db.latency_ms} ms (${data.db.healthy ? 'ممتاز ✅' : 'خطأ ❌'})`;
      dbResult.style.color = data.db.healthy ? '#27c93f' : '#e11d48';
    }

    if (redisResult) {
      redisResult.textContent = `${data.redis.latency_ms} ms (${data.redis.healthy ? 'ممتاز ✅' : 'خطأ ❌'})`;
      redisResult.style.color = data.redis.healthy ? '#27c93f' : '#e11d48';
    }

    if (botsResult && data.userbots) {
      botsResult.textContent = `${data.userbots.active || 0} نشط / ${data.userbots.total || 0} إجمالي`;
      botsResult.style.color = (data.userbots.active || 0) > 0 ? '#10b981' : '#38bdf8';
    }

    if (latencyBadge) {
      latencyBadge.textContent = `${data.db.latency_ms} ms`;
      latencyBadge.style.color = data.overall_healthy ? '#10b981' : '#f43f5e';
    }

    if (overallBadge) {
      overallBadge.style.display = "inline-block";
      if (data.overall_healthy) {
        overallBadge.textContent = "✅ الأنظمة تعمل بكفاءة تامة";
        overallBadge.style.background = "rgba(16, 185, 129, 0.15)";
        overallBadge.style.color = "#10b981";
        overallBadge.style.border = "1px solid rgba(16, 185, 129, 0.3)";
      } else {
        overallBadge.textContent = "⚠️ يوجد بطء أو مشكلة اتصال";
        overallBadge.style.background = "rgba(225, 29, 72, 0.15)";
        overallBadge.style.color = "#f43f5e";
        overallBadge.style.border = "1px solid rgba(225, 29, 72, 0.3)";
      }
    }

    showToast(`نتائج الفحص: قاعدة البيانات (${data.db.latency_ms}ms) | Redis (${data.redis.latency_ms}ms)`, data.overall_healthy ? "success" : "warning");
    
    // Also refresh system stats
    loadAdminHealth();
  } catch (error) {
    console.error("System diagnostics failed:", error);
    if (latencyBadge) latencyBadge.textContent = "فشل ❌";
    showToast("فشل إجراء الفحص الشامل للأنظمة.", "error");
  } finally {
    if (pingBtn) pingBtn.style.opacity = "1";
  }
};

window.clearSystemCache = async function() {
  if (!confirm("هل ترغب في تنظيف الذاكرة المؤقتة (Cache) وكاش المحادثات والقنوات المؤقت؟ هذا الإجراء آمن ولن يؤثر على الجلسات النشطة.")) return;

  const cachePill = document.getElementById("badge-clear-cache");
  if (cachePill) cachePill.textContent = "جاري المسح...";

  try {
    const res = await adminApiRequest("/admin/troubleshoot/clear-cache", { method: "POST" });
    showToast(res.message || "تم تنظيف الذاكرة المؤقتة بنجاح!", "success");
    if (cachePill) cachePill.textContent = "تم التنظيف ✅";
    setTimeout(() => {
      if (cachePill) cachePill.textContent = "تنظيف 🧹";
    }, 3000);
  } catch (error) {
    console.error("Clear cache failed:", error);
    if (cachePill) cachePill.textContent = "خطأ ❌";
  }
};

window.syncTelegramEngines = async function() {
  const syncPill = document.getElementById("badge-sync-bots");
  if (syncPill) syncPill.textContent = "جاري المزامنة...";

  try {
    const res = await adminApiRequest("/admin/troubleshoot/resync-bots", { method: "POST" });
    showToast(res.message || "تمت مزامنة محركات تيليجرام بنجاح!", "success");
    if (syncPill) syncPill.textContent = "تمت المزامنة ✅";
    loadAdminHealth();
    setTimeout(() => {
      if (syncPill) syncPill.textContent = "مزامنة 🔄";
    }, 3000);
  } catch (error) {
    console.error("Sync engines failed:", error);
    if (syncPill) syncPill.textContent = "خطأ ❌";
  }
};

// ==========================================
// SYSTEM HEALTH MONITORING ENGINE
// ==========================================
async function loadAdminHealth() {
  try {
    const data = await adminApiRequest("/admin/system-stats");
    
    // DB & Redis Health
    const dbStatus = document.getElementById("health-db-status");
    if (data.db_healthy) {
      dbStatus.textContent = "متصلة ونشطة";
      dbStatus.style.background = "rgba(39, 201, 63, 0.12)";
      dbStatus.style.color = "#27c93f";
    } else {
      dbStatus.textContent = "غير متصلة (عطل)";
      dbStatus.style.background = "rgba(225, 29, 72, 0.12)";
      dbStatus.style.color = "#e11d48";
    }
    
    const redisStatus = document.getElementById("health-redis-status");
    if (data.redis_healthy) {
      redisStatus.textContent = "متصل ونشط";
      redisStatus.style.background = "rgba(39, 201, 63, 0.12)";
      redisStatus.style.color = "#27c93f";
    } else {
      redisStatus.textContent = "غير متصل (عطل)";
      redisStatus.style.background = "rgba(225, 29, 72, 0.12)";
      redisStatus.style.color = "#e11d48";
    }
    
    // Userbots breakdown
    const activeBots = data.userbots.active;
    const pausedBots = data.userbots.paused;
    const stoppedBots = data.userbots.stopped;
    const errorBots = data.userbots.error;
    const totalBots = activeBots + pausedBots + stoppedBots + errorBots;
    
    document.getElementById("health-userbots-status").textContent = `${activeBots} نشط / ${totalBots} إجمالي`;
    document.getElementById("health-bot-active").textContent = activeBots;
    document.getElementById("health-bot-paused").textContent = pausedBots;
    document.getElementById("health-bot-stopped").textContent = stoppedBots;
    document.getElementById("health-bot-error").textContent = errorBots;
    
    // CPU
    const cpu = Math.round(data.cpu_percent);
    document.getElementById("health-cpu-val").textContent = `${cpu}%`;
    document.getElementById("health-cpu-bar").style.width = `${cpu}%`;
    
    // RAM
    const ramPercent = Math.round(data.ram.percent);
    document.getElementById("health-ram-val").textContent = `${data.ram.used_mb} MB / ${data.ram.total_mb} MB (${ramPercent}%)`;
    document.getElementById("health-ram-bar").style.width = `${ramPercent}%`;
    
    // Disk
    const diskPercent = Math.round(data.disk.percent);
    document.getElementById("health-disk-val").textContent = `${data.disk.used_gb} GB / ${data.disk.total_gb} GB (${diskPercent}%)`;
    document.getElementById("health-disk-bar").style.width = `${diskPercent}%`;
    
  } catch (error) {
    console.error("Failed to load system stats:", error);
  }
}

function startHealthPolling() {
  if (healthInterval) clearInterval(healthInterval);
  healthInterval = setInterval(loadAdminHealth, 5000);
}

function stopHealthPolling() {
  if (healthInterval) {
    clearInterval(healthInterval);
    healthInterval = null;
  }
}

async function loadSubscriptionsLifecycle() {
  try {
    const expiringData = await adminApiRequest("/admin/subscriptions/expiring");
    
    document.getElementById("sub-counter-2d").textContent = expiringData.expiring_2d.length;
    document.getElementById("sub-counter-24h").textContent = expiringData.expiring_24h.length;
    document.getElementById("sub-counter-expired").textContent = expiringData.expired.length;
    
    const allUsers = [
      ...expiringData.expiring_24h.map(u => ({ ...u, alert_group: "24h" })),
      ...expiringData.expiring_2d.map(u => ({ ...u, alert_group: "2d" })),
      ...expiringData.expired.map(u => ({ ...u, alert_group: "expired" }))
    ];
    
    const tableBody = document.getElementById("admin-subs-table-body");
    if (tableBody) {
      if (allUsers.length === 0) {
        tableBody.innerHTML = `<tr><td colspan="8" style="text-align: center; padding: 20px; color: #708499;">لا توجد تنبيهات اشتراكات حالية (جميع المستخدمين في وضع آمن)</td></tr>`;
      } else {
        tableBody.innerHTML = allUsers.map(u => {
          let planText = "باقة تجريبية";
          if (u.plan === "weekly") planText = "باقة أسبوعية";
          else if (u.plan === "monthly") planText = "باقة شهرية";
          else if (u.plan === "half_year") planText = "باقة 6 شهور";
          else if (u.plan === "yearly") planText = "باقة سنوية";
          
          let statusBadge = "";
          if (u.status === "active") {
            statusBadge = `<span class="badge" style="background: rgba(39, 201, 63, 0.12); color: #27c93f; border-color: rgba(39, 201, 63, 0.2);">نشط</span>`;
          } else {
            statusBadge = `<span class="badge" style="background: rgba(225, 29, 72, 0.12); color: #e11d48; border-color: rgba(225, 29, 72, 0.2);">منتهي</span>`;
          }
          
          const alert2d = u.alert_2d_sent ? "🟢 تم الإرسال" : "⚪ معلق";
          const alert24h = u.alert_24h_sent ? "🟡 تم الإرسال" : "⚪ معلق";
          const alertExpired = u.alert_expired_sent ? "🔴 تم الإرسال" : "⚪ معلق";
          const shutdownText = u.shutdown_executed ? "🔒 تم الإيقاف" : "🔓 نشط";
          
          const expDate = new Date(u.end_date).toLocaleString('en-GB', { timeZone: 'Africa/Cairo', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false });
          
          return `
            <tr style="border-bottom: 1px solid rgba(255, 255, 255, 0.04);">
              <td style="padding: 12px 10px; font-weight: 500;">${escapeHtml(u.email)}</td>
              <td style="padding: 12px 10px;">${planText}</td>
              <td style="padding: 12px 10px;">${statusBadge}</td>
              <td style="padding: 12px 10px; font-size: 13px; color: #a0aec0; direction: ltr; text-align: right;">${expDate}</td>
              <td style="padding: 12px 10px; text-align: center; font-size: 12px;">${alert2d}</td>
              <td style="padding: 12px 10px; text-align: center; font-size: 12px;">${alert24h}</td>
              <td style="padding: 12px 10px; text-align: center; font-size: 12px;">${alertExpired}</td>
              <td style="padding: 12px 10px; text-align: center; font-size: 12px; font-weight: 600; color: ${u.shutdown_executed ? '#ef4444' : '#10b981'};">${shutdownText}</td>
            </tr>
          `;
        }).join("");
      }
    }
    
    const logsData = await adminApiRequest("/admin/subscriptions/notifications");
    const logsBody = document.getElementById("admin-sub-logs-table-body");
    if (logsBody) {
      if (logsData.length === 0) {
        logsBody.innerHTML = `<tr><td colspan="6" style="text-align: center; padding: 20px; color: #708499;">لا توجد سجلات إشعارات مرسلة بعد.</td></tr>`;
      } else {
        logsBody.innerHTML = logsData.map(log => {
          let typeText = "";
          if (log.type === "2_days_before") typeText = "⚠️ قبل يومين";
          else if (log.type === "24_hours_before") typeText = "⏳ قبل 24 ساعة";
          else if (log.type === "expired") typeText = "❌ عند الانتهاء";
          
          const sentDate = new Date(log.sent_at).toLocaleString('en-GB', { timeZone: 'Africa/Cairo', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false });
          const statusBadge = log.success 
            ? `<span class="badge" style="background: rgba(39, 201, 63, 0.12); color: #27c93f;">ناجح</span>`
            : `<span class="badge" style="background: rgba(225, 29, 72, 0.12); color: #e11d48;">فاشل</span>`;
          const safeDetails = escapeHtml(log.details || 'تم التسليم لقناة تيليجرام');
            
          return `
            <tr style="border-bottom: 1px solid rgba(255, 255, 255, 0.04);">
              <td style="padding: 12px 10px; font-weight: 500;">${escapeHtml(log.email)}</td>
              <td style="padding: 12px 10px; font-size: 13px;">${typeText}</td>
              <td style="padding: 12px 10px; font-size: 13px; color: #a0aec0;">${escapeHtml(log.channel || '')}</td>
              <td style="padding: 12px 10px; font-size: 13px; color: #a0aec0; direction: ltr; text-align: right;">${sentDate}</td>
              <td style="padding: 12px 10px; text-align: center;">${statusBadge}</td>
              <td style="padding: 12px 10px; font-size: 12px; color: #718096;" title="${safeDetails}">${safeDetails}</td>
            </tr>
          `;
        }).join("");
      }
    }
  } catch (error) {
    console.error("Failed to load subscriptions lifecycle stats:", error);
  }
}

function startSubscriptionsPolling() {
  if (subscriptionsInterval) clearInterval(subscriptionsInterval);
  subscriptionsInterval = setInterval(loadSubscriptionsLifecycle, 8000);
}

function stopSubscriptionsPolling() {
  if (subscriptionsInterval) {
    clearInterval(subscriptionsInterval);
    subscriptionsInterval = null;
  }
}

function initMobileHeaderScroll() {
  const contentArea = document.querySelector(".content-area");
  const header = document.querySelector(".sidebar-header");
  if (!contentArea || !header) return;

  let lastScrollTop = 0;
  contentArea.addEventListener("scroll", () => {
    if (window.innerWidth > 768) {
      header.classList.remove("header-hidden");
      contentArea.classList.remove("header-hidden");
      return;
    }
    
    let scrollTop = contentArea.scrollTop;
    if (scrollTop > lastScrollTop && scrollTop > 60) {
      // Scrolling down -> hide header & expand content area
      header.classList.add("header-hidden");
      contentArea.classList.add("header-hidden");
    } else if (scrollTop < lastScrollTop) {
      // Scrolling up -> show header & push content area down
      header.classList.remove("header-hidden");
      contentArea.classList.remove("header-hidden");
    }
    lastScrollTop = scrollTop <= 0 ? 0 : scrollTop;
  }, { passive: true });
}

// ==========================================
// 8. LIVE TASKS & CAMPAIGNS MONITOR ENGINE
// ==========================================
let campaignsInterval = null;
let currentAdminCampaigns = [];
let currentCampaignStatusFilter = "all";

window.setCampaignStatusFilter = function(status, btn) {
  currentCampaignStatusFilter = status || "all";
  document.querySelectorAll("[data-camp-filter]").forEach(el => {
    el.classList.toggle("active", el.getAttribute("data-camp-filter") === currentCampaignStatusFilter);
  });
  if (btn) btn.classList.add("active");
  renderAdminCampaignsTable();
};

function startCampaignsPolling() {
  if (campaignsInterval) clearInterval(campaignsInterval);
  campaignsInterval = setInterval(() => {
    loadAdminActiveCampaigns(false);
  }, 10000);
}
window.startCampaignsPolling = startCampaignsPolling;

function stopCampaignsPolling() {
  if (campaignsInterval) {
    clearInterval(campaignsInterval);
    campaignsInterval = null;
  }
}
window.stopCampaignsPolling = stopCampaignsPolling;

function normalizeCampaignRecord(t) {
  const taskId = t.id ?? t.task_id ?? 0;
  const rawStatus = (t.status || "").toLowerCase();
  const normStatus = (rawStatus === "processing" || rawStatus === "active") ? "running" : rawStatus;
  const cur = t.completed_count ?? t.progress_current ?? 0;
  const tgt = t.target_count ?? t.progress_target ?? 0;
  return {
    ...t,
    _taskId: taskId,
    _userId: t.tenant_id ?? t.user_id ?? 0,
    _typeLabel: t.campaign_type_label || t.task_type || t.campaign_type || "نشر",
    _status: normStatus,
    _cur: cur,
    _tgt: tgt,
    _timeStr: t.created_at || t.start_time || t.scheduled_time || "--"
  };
}

async function loadAdminActiveCampaigns(isManual = false) {
  const tbody = document.getElementById("admin-campaigns-table-body");
  if (isManual && tbody) {
    tbody.innerHTML = `<tr><td colspan="8" class="text-center" style="padding: 24px; color: #708499;">جاري تحديث المهام والحملات الحية...</td></tr>`;
  }

  try {
    const res = await adminApiRequest("/admin/campaigns/active");
    if (!res || res.status !== "success") {
      throw new Error(res?.detail || "فشل جلب المهام والحملات الحية");
    }

    currentAdminCampaigns = (res.tasks || []).map(normalizeCampaignRecord);
    execDashboardState.campaigns = currentAdminCampaigns;
    updateAdminLastSyncLabel();

    const computedSummary = {
      running: currentAdminCampaigns.filter(t => t._status === "running").length,
      pending: currentAdminCampaigns.filter(t => t._status === "pending").length,
      completed: currentAdminCampaigns.filter(t => t._status === "completed").length,
      failed: currentAdminCampaigns.filter(t => t._status === "failed" || t._status === "stopped" || t._status === "cancelled").length
    };
    const summary = res.summary || computedSummary;

    const elRunning = document.getElementById("campaigns-stat-running");
    const elPending = document.getElementById("campaigns-stat-pending");
    const elCompleted = document.getElementById("campaigns-stat-completed");
    const elFailed = document.getElementById("campaigns-stat-failed");

    if (elRunning) elRunning.textContent = summary.running || 0;
    if (elPending) elPending.textContent = summary.pending || 0;
    if (elCompleted) elCompleted.textContent = summary.completed || 0;
    if (elFailed) elFailed.textContent = summary.failed || 0;

    setNavBadgeCount("nav-badge-campaigns", (summary.running || 0) + (summary.pending || 0), false);
    renderAdminCampaignsTable();
    if (isManual) {
      showToast("تم تحديث المهام والحملات الحية بنجاح ✅", "success", 2000);
    }
  } catch (err) {
    console.error("Failed to load active campaigns:", err);
    if (tbody) tbody.innerHTML = `<tr><td colspan="8" class="text-center red-text" style="padding: 24px;">تعذر تحميل المهام والحملات: ${escapeHtml(err.message)}</td></tr>`;
  }
}
window.loadAdminActiveCampaigns = loadAdminActiveCampaigns;

function filterAdminCampaignsTable() {
  renderAdminCampaignsTable();
}
window.filterAdminCampaignsTable = filterAdminCampaignsTable;

function renderAdminCampaignsTable() {
  const tbody = document.getElementById("admin-campaigns-table-body");
  if (!tbody) return;

  const searchQuery = (document.getElementById("admin-campaigns-search")?.value || "").toLowerCase().trim();
  let tasks = currentAdminCampaigns.filter(t => {
    if (currentCampaignStatusFilter !== "all" && t._status !== currentCampaignStatusFilter) return false;
    if (searchQuery) {
      const matchStr = `${t._taskId} ${t.user_email || ''} ${t.user_name || ''} ${t._typeLabel} ${t._status} ${t.result_summary || ''}`.toLowerCase();
      if (!matchStr.includes(searchQuery)) return false;
    }
    return true;
  });

  if (tasks.length === 0) {
    tbody.innerHTML = `
      <tr>
        <td colspan="8" class="text-center" style="padding: 32px 16px; color: #94a3b8;">
          <div style="font-weight: 700; color: #cbd5e1;">لا توجد مهام أو حملات مطابقة حالياً</div>
          <div style="font-size: 12px; color: #64748b; margin-top: 4px;">كافة العمليات خاملة أو مكتملة في النطاق المحدد.</div>
        </td>
      </tr>
    `;
    return;
  }

  tbody.innerHTML = tasks.map(t => {
    let typeDisplay = escapeHtml(t._typeLabel);
    if (t.task_type === "forward") typeDisplay = "إعادة توجيه (Forward)";
    else if (t.task_type === "bulk_send") typeDisplay = "نشر إعلاني (Bulk Send)";
    else if (t.task_type === "join") typeDisplay = "انضمام قنوات (Auto Join)";

    let statusBadge = '';
    const st = t._status;
    if (st === "running") {
      statusBadge = `<span class="badge" style="background: rgba(16, 185, 129, 0.15); color: #34d399; border: 1px solid rgba(16, 185, 129, 0.3); font-size: 11px; padding: 3px 8px; border-radius: 6px;"><span style="width: 6px; height: 6px; border-radius: 50%; background: #10b981; display: inline-block; margin-left: 4px;"></span>قيد النشر</span>`;
    } else if (st === "pending") {
      statusBadge = `<span class="badge" style="background: rgba(245, 158, 11, 0.15); color: #fbbf24; border: 1px solid rgba(245, 158, 11, 0.3); font-size: 11px; padding: 3px 8px; border-radius: 6px;">⏳ بانتظار الدور</span>`;
    } else if (st === "completed") {
      statusBadge = `<span class="badge" style="background: rgba(59, 130, 246, 0.15); color: #60a5fa; border: 1px solid rgba(59, 130, 246, 0.3); font-size: 11px; padding: 3px 8px; border-radius: 6px;">✅ مكتملة</span>`;
    } else if (st === "failed") {
      statusBadge = `<span class="badge" style="background: rgba(239, 68, 68, 0.15); color: #f87171; border: 1px solid rgba(239, 68, 68, 0.3); font-size: 11px; padding: 3px 8px; border-radius: 6px;">❌ خطأ</span>`;
    } else if (st === "stopped" || st === "cancelled") {
      statusBadge = `<span class="badge" style="background: rgba(148, 163, 184, 0.15); color: #94a3b8; border: 1px solid rgba(148, 163, 184, 0.3); font-size: 11px; padding: 3px 8px; border-radius: 6px;">🛑 متوقفة</span>`;
    } else {
      statusBadge = `<span class="badge" style="background: rgba(255, 255, 255, 0.08); color: #ccc; font-size: 11px; padding: 3px 8px; border-radius: 6px;">${escapeHtml(st)}</span>`;
    }

    const cur = t._cur;
    const tgt = t._tgt;
    const pct = t.progress_pct !== undefined ? t.progress_pct : (tgt > 0 ? Math.min(100, Math.round((cur / tgt) * 100)) : 0);
    const barColor = st === "failed" ? "#ef4444" : (st === "completed" ? "#3b82f6" : "#10b981");

    const progressCell = `
      <div style="min-width: 140px;">
        <div style="display: flex; justify-content: space-between; font-size: 11px; margin-bottom: 4px; color: #cbd5e1;" class="tnum">
          <span>${cur} / ${tgt}</span>
          <strong style="color: ${barColor};">${pct}%</strong>
        </div>
        <div style="width: 100%; height: 6px; background: rgba(255, 255, 255, 0.08); border-radius: 3px; overflow: hidden;">
          <div style="width: ${pct}%; height: 100%; background: ${barColor}; transition: width 0.3s ease;"></div>
        </div>
      </div>
    `;

    const canStop = t.can_stop || st === "running" || st === "pending";
    const actionCell = canStop
      ? `<button type="button" class="btn btn-sm btn-danger" onclick="stopAdminCampaignTask(${t._taskId})" style="padding: 4px 8px; font-size: 11px; border-radius: 6px; background: rgba(239, 68, 68, 0.15); color: #f87171; border: 1px solid rgba(239, 68, 68, 0.3); cursor: pointer;" title="إيقاف المهمة فوراً">🛑 إيقاف فوري</button>`
      : `<span style="color: #64748b; font-size: 11px;">-</span>`;

    const userNameDisplay = t.user_name ? `${escapeHtml(t.user_name)} (${escapeHtml(t.user_email)})` : escapeHtml(t.user_email || `Tenant #${t._userId}`);

    return `
      <tr style="border-bottom: 1px solid rgba(255,255,255,0.04);">
        <td class="mono-code" style="font-weight: 700; color: #38bdf8;">#${t._taskId}</td>
        <td>
          <div style="font-size: 12.5px; font-weight: 600; color: #fff;">${userNameDisplay}</div>
          <div class="mono-code" style="font-size: 11px; color: #64748b;">Tenant: ${t._userId}</div>
        </td>
        <td style="font-size: 12px; color: #cbd5e1;">${typeDisplay}</td>
        <td>${progressCell}</td>
        <td>${statusBadge}</td>
        <td class="tnum" style="font-size: 11px; color: #94a3b8; direction: ltr; text-align: right;">${escapeHtml(t._timeStr)}</td>
        <td style="font-size: 11.5px; color: #94a3b8; max-width: 200px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;" title="${escapeHtml(t.result_summary || '')}">
          ${escapeHtml(t.result_summary || '-')}
        </td>
        <td style="text-align: center;">${actionCell}</td>
      </tr>
    `;
  }).join("");
}

window.stopAdminCampaignTask = async function(taskId) {
  if (!confirm(`هل أنت متأكد من إيقاف المهمة #${taskId} بشكل فوري؟`)) return;
  try {
    const res = await adminApiRequest(`/admin/campaigns/${taskId}/stop`, { method: "POST" });
    showToast(res.message || "تم إرسال أمر إيقاف المهمة بنجاح", "success");
    loadAdminActiveCampaigns(true);
  } catch (err) {
    console.error("Stop campaign error:", err);
  }
};

// ==========================================
// 9. BULK SUBSCRIPTION EXTENSION ENGINE
// ==========================================
let bulkExtendDays = 3;

window.openBulkExtendModal = function() {
  const modal = document.getElementById("modal-bulk-extend");
  if (modal) modal.classList.remove("hidden");
};

window.closeBulkExtendModal = function() {
  const modal = document.getElementById("modal-bulk-extend");
  if (modal) modal.classList.add("hidden");
};

window.selectBulkDays = function(days, btn) {
  bulkExtendDays = days;
  document.querySelectorAll(".btn-bulk-days").forEach(b => {
    b.classList.remove("active");
    b.style.borderColor = "";
    b.style.color = "";
  });
  if (btn) {
    btn.classList.add("active");
    btn.style.borderColor = "#10b981";
    btn.style.color = "#10b981";
  }
};

window.submitBulkExtend = async function() {
  const reason = (document.getElementById("bulk-extend-reason")?.value || "").trim();
  if (!confirm(`هل أنت متأكد من تمديد اشتراكات جميع المشتركين النشطين بمقدار ${bulkExtendDays} أيام؟`)) return;
  setButtonLoading("btn-submit-bulk-extend", true);
  try {
    const res = await adminApiRequest("/admin/subscriptions/bulk-extend", {
      method: "POST",
      body: JSON.stringify({ days: bulkExtendDays, reason: reason })
    });
    showToast(res.message || `تم تمديد اشتراكات ${res.extended_count} مشترك بنجاح!`, "success", 4000);
    closeBulkExtendModal();
    if (typeof loadSubscriptionsLifecycle === "function") loadSubscriptionsLifecycle();
    loadAdminUsers();
  } catch (err) {
    console.error("Bulk extend error:", err);
  } finally {
    setButtonLoading("btn-submit-bulk-extend", false);
  }
};


window.quickSetSubscription = function(days, plan) {
  const dateInput = document.getElementById("edit-user-end-date");
  const planSelect = document.getElementById("edit-user-plan");
  const statusSelect = document.getElementById("edit-user-status");

  const now = new Date();
  let baseDate = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  if (dateInput && dateInput.value) {
    const parts = dateInput.value.split("-").map(Number);
    if (parts.length === 3 && !parts.some(isNaN)) {
      const existing = new Date(parts[0], parts[1] - 1, parts[2]);
      if (!isNaN(existing.getTime()) && existing > baseDate && statusSelect && statusSelect.value === "active") {
        baseDate = existing;
      }
    }
  }
  baseDate.setDate(baseDate.getDate() + days);
  const yyyy = baseDate.getFullYear();
  const mm = String(baseDate.getMonth() + 1).padStart(2, '0');
  const dd = String(baseDate.getDate()).padStart(2, '0');
  if (dateInput) {
    dateInput.value = `${yyyy}-${mm}-${dd}`;
  }
  if (planSelect) {
    ensureSelectOption(planSelect, plan, plan === 'biweekly' ? 'أسبوعين - 20$ (biweekly)' : 'اشتراك شهري - 40$ (monthly)');
    planSelect.value = plan;
  }
  if (statusSelect) {
    statusSelect.value = "active";
  }
  const label = plan === 'biweekly' ? 'أسبوعين ($20)' : 'شهر كامل ($40)';
  showToast(`⚡ تم ضبط الباقة (${label}) والحالة (نشط) حتى ${yyyy}-${mm}-${dd}. اضغط حفظ لتأكيد التعديل.`, "success");
};

window.quickExtendUserDirect = async function(plan) {
  const userId = document.getElementById("edit-user-id")?.value;
  if (!userId) return;
  const btnId = plan === "biweekly" ? "btn-direct-renew-biweekly" : "btn-direct-renew-monthly";
  const btn = document.getElementById(btnId);
  const origHtml = btn ? btn.innerHTML : "";
  if (btn) {
    btn.disabled = true;
    btn.textContent = "⏳ جاري التجديد...";
  }
  try {
    const res = await adminApiRequest(`/admin/users/${userId}/quick-extend`, {
      method: "POST",
      body: JSON.stringify({ plan })
    });
    if (res.status === "success") {
      showToast(res.message || "تم تجديد اشتراك العميل وتنشيط المحرك بنجاح ✅", "success", 4000);
      closeAdminEditModal();
      loadAdminUsers();
      if (typeof loadAdminStats === "function") loadAdminStats();
    }
  } catch (err) {
    console.error("Direct quick extend error:", err);
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = origHtml;
    }
  }
};

// ==========================================
// 8. DROPDOWN & REGISTRATION APPROVAL SUITE
// ==========================================

window.toggleUserDropdown = function(event, userId) {
  if (event) {
    event.stopPropagation();
    event.preventDefault();
  }
  const targetMenu = document.getElementById(`user-dropdown-${userId}`);
  const isAlreadyOpen = targetMenu && targetMenu.classList.contains("show");
  
  window.closeAllUserDropdowns();
  
  if (targetMenu && !isAlreadyOpen) {
    targetMenu.classList.add("show");
    // Smart flip if near bottom of viewport
    const rect = targetMenu.getBoundingClientRect();
    if (rect.bottom > window.innerHeight - 20) {
      targetMenu.style.top = "auto";
      targetMenu.style.bottom = "calc(100% + 4px)";
    } else {
      targetMenu.style.top = "calc(100% + 4px)";
      targetMenu.style.bottom = "auto";
    }
  }
};

window.closeAllUserDropdowns = function() {
  document.querySelectorAll(".user-dropdown-menu.show").forEach(menu => {
    menu.classList.remove("show");
  });
};

document.addEventListener("click", function(e) {
  if (!e.target.closest(".user-dropdown-wrapper")) {
    window.closeAllUserDropdowns();
  }
});

// Admin Approval Actions (تفعيل التجربة المجانية 3 أيام للمشتركين الجدد)
window.approveUserTrial = async function(userId, userName) {
  let displayName = userName;
  if (!displayName) {
    const list = window.currentAdminUsers || currentAdminUsers || [];
    const u = list.find(x => x.id === Number(userId));
    if (u) displayName = u.full_name || u.email;
  }
  if (!displayName) displayName = `#${userId}`;
  const confirmed = confirm(`هل أنت متأكد من قبول المشترك "${displayName}" وتفعيل باقة تجريبية مجانية لمدة 3 أيام؟`);
  if (!confirmed) return;

  try {
    showToast("جاري تفعيل الحساب وتخصيص البروكسي...", "info", 4000);
    const res = await adminApiRequest(`/admin/users/${userId}/approve_trial`, {
      method: "POST"
    });
    showToast(res.message || "تم تفعيل الاشتراك التجريبي لمدة 3 أيام بنجاح!", "success", 5000);
    await loadAdminUsers();
  } catch (err) {
    console.error("Failed to approve trial:", err);
    showToast(err.message || "فشل تفعيل الاشتراك التجريبي", "error", 6000);
  }
};

window.rejectUserRegistration = async function(userId, userName) {
  if (window.event) {
    try {
      window.event.stopPropagation();
      window.event.preventDefault();
    } catch(e) {}
  }
  let displayName = userName;
  if (!displayName) {
    const list = window.currentAdminUsers || (typeof currentAdminUsers !== "undefined" ? currentAdminUsers : []) || [];
    const u = list.find(x => x.id === Number(userId));
    if (u) displayName = u.full_name || u.email;
  }
  if (!displayName) displayName = `#${userId}`;
  const confirmed = confirm(`⚠️ هل أنت متأكد من رفض وحظر طلب التسجيل للمشترك "${displayName}"؟\nسيتم حذف الحساب بالكامل وحفظه في الأرشيف.`);
  if (!confirmed) return;

  try {
    showToast("جاري معالجة الرفض وحفظ الحساب في الأرشيف...", "info", 4000);
    if (typeof currentAdminUsers !== "undefined" && Array.isArray(currentAdminUsers)) {
      currentAdminUsers = currentAdminUsers.filter(x => x.id !== Number(userId));
      window.currentAdminUsers = currentAdminUsers;
      if (typeof renderFilteredAdminUsers === "function") {
        renderFilteredAdminUsers();
      }
    }
    const res = await adminApiRequest(`/admin/users/${userId}/reject_registration`, {
      method: "POST"
    });
    showToast(res.message || "تم رفض طلب التسجيل وحذف الحساب وأرشفة بياناته بنجاح", "success", 5000);
    await loadAdminUsers();
  } catch (err) {
    console.error("Failed to reject registration:", err);
    showToast(err.message || "فشل رفض طلب التسجيل", "error", 6000);
    await loadAdminUsers();
  }
};

window.approveAllPendingUsers = async function() {
  const confirmed = confirm("هل أنت متأكد من قبول وتفعيل كافة طلبات التسجيل المعلقة ومنح كل منهم 3 أيام تجريبية؟");
  if (!confirmed) return;

  try {
    showToast("جاري تفعيل كافة الطلبات المعلقة...", "info");
    const res = await adminApiRequest("/admin/users/approve_all_pending", {
      method: "POST"
    });
    showToast(res.message || "تم قبول وتفعيل جميع الطلبات بنجاح!", "success");
    await loadAdminUsers();
  } catch (err) {
    console.error("Failed to approve all pending users:", err);
    showToast(err.message || "فشل تفعيل الطلبات", "error");
  }
};
