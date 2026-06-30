// ---------- Loading Screen ----------
window.addEventListener("load", () => {
  const ls = document.getElementById("loading-screen");
  if (ls) setTimeout(() => ls.classList.add("hide"), 400);
});

// ---------- AOS ----------
document.addEventListener("DOMContentLoaded", () => {
  if (window.AOS) AOS.init({ duration: 800, once: true, easing: "ease-out-cubic" });
});

// ---------- Dark Mode Toggle ----------
function applyTheme(theme) {
  document.documentElement.setAttribute("data-theme", theme);
  localStorage.setItem("lab-theme", theme);
  const icon = document.querySelector("#themeToggle i");
  if (icon) icon.className = theme === "dark" ? "fa-solid fa-sun" : "fa-solid fa-moon";
}
document.addEventListener("DOMContentLoaded", () => {
  const saved = localStorage.getItem("lab-theme") || "light";
  applyTheme(saved);
  const toggle = document.getElementById("themeToggle");
  if (toggle) {
    toggle.addEventListener("click", () => {
      const current = document.documentElement.getAttribute("data-theme");
      applyTheme(current === "dark" ? "light" : "dark");
    });
  }
});

// ---------- Toast Notifications ----------
function showToast(message, type = "info") {
  let container = document.querySelector(".toast-container-custom");
  if (!container) {
    container = document.createElement("div");
    container.className = "toast-container-custom";
    document.body.appendChild(container);
  }
  const icons = { success: "fa-circle-check", danger: "fa-circle-exclamation", warning: "fa-triangle-exclamation", info: "fa-circle-info" };
  const toast = document.createElement("div");
  toast.className = `custom-toast ${type}`;
  toast.innerHTML = `<i class="fa-solid ${icons[type] || icons.info}"></i><span>${message}</span>`;
  container.appendChild(toast);
  setTimeout(() => {
    toast.style.transition = "all .4s ease";
    toast.style.opacity = "0";
    toast.style.transform = "translateX(120%)";
    setTimeout(() => toast.remove(), 400);
  }, 4000);
}

// ---------- Stat Counters ----------
function animateCounters() {
  document.querySelectorAll(".stat-counter[data-target]").forEach((el) => {
    const target = parseInt(el.getAttribute("data-target"), 10);
    const obj = { val: 0 };
    if (window.gsap) {
      gsap.to(obj, {
        val: target, duration: 2, ease: "power2.out",
        onUpdate: () => (el.textContent = Math.floor(obj.val).toLocaleString()),
      });
    } else {
      el.textContent = target.toLocaleString();
    }
  });
}
const counterObserver = new IntersectionObserver(
  (entries) => {
    entries.forEach((entry) => {
      if (entry.isIntersecting) {
        animateCounters();
        counterObserver.disconnect();
      }
    });
  },
  { threshold: 0.3 }
);
document.addEventListener("DOMContentLoaded", () => {
  const statsSection = document.querySelector("#stats");
  if (statsSection) counterObserver.observe(statsSection);
});

// ---------- Sidebar toggle (mobile) ----------
document.addEventListener("DOMContentLoaded", () => {
  const btn = document.getElementById("sidebarToggle");
  const sidebar = document.querySelector(".sidebar");
  if (btn && sidebar) {
    btn.addEventListener("click", () => sidebar.classList.toggle("show"));
  }
});

// ---------- Navbar scroll effect ----------
window.addEventListener("scroll", () => {
  const nav = document.querySelector(".navbar-glass");
  if (nav) nav.classList.toggle("scrolled", window.scrollY > 30);
});

// ---------- SweetAlert confirm helper ----------
function confirmAction(message, onConfirm) {
  if (!window.Swal) {
    if (confirm(message)) onConfirm();
    return;
  }
  Swal.fire({
    title: "Are you sure?",
    text: message,
    icon: "warning",
    showCancelButton: true,
    confirmButtonColor: "#6c5ce7",
    cancelButtonColor: "#d63031",
    confirmButtonText: "Yes, proceed",
    background: document.documentElement.getAttribute("data-theme") === "dark" ? "#181a2e" : "#fff",
    color: document.documentElement.getAttribute("data-theme") === "dark" ? "#eef0fb" : "#1a1c2e",
  }).then((result) => {
    if (result.isConfirmed) onConfirm();
  });
}

// ---------- Global Search (dashboard topbar) ----------
function setupGlobalSearch() {
  const input = document.getElementById("globalSearchInput");
  const results = document.getElementById("globalSearchResults");
  if (!input || !results) return;
  let timer = null;
  input.addEventListener("input", () => {
    clearTimeout(timer);
    const q = input.value.trim();
    if (!q) { results.innerHTML = ""; results.classList.add("d-none"); return; }
    timer = setTimeout(() => {
      fetch(`/api/search?q=${encodeURIComponent(q)}`)
        .then((r) => r.json())
        .then((data) => {
          let html = "";
          (data.resources || []).forEach((r) => (html += `<div class="px-3 py-2 border-bottom"><i class="fa-solid fa-box me-2 text-primary"></i>${r.name} <small class="text-muted">(${r.category})</small></div>`));
          (data.students || []).forEach((s) => (html += `<div class="px-3 py-2 border-bottom"><i class="fa-solid fa-user me-2 text-success"></i>${s.name} <small class="text-muted">${s.email}</small></div>`));
          (data.bookings || []).forEach((b) => (html += `<div class="px-3 py-2 border-bottom"><i class="fa-solid fa-calendar-check me-2 text-info"></i>${b.student} <small class="text-muted">(${b.status})</small></div>`));
          results.innerHTML = html || '<div class="px-3 py-2 text-muted">No results found</div>';
          results.classList.remove("d-none");
        });
    }, 300);
  });
  document.addEventListener("click", (e) => {
    if (!results.contains(e.target) && e.target !== input) results.classList.add("d-none");
  });
}
document.addEventListener("DOMContentLoaded", setupGlobalSearch);

// ---------- Unread Notification Badge ----------
function refreshUnreadBadge() {
  const badge = document.getElementById("notifBadge");
  if (!badge) return;
  fetch("/api/notifications/unread-count")
    .then((r) => r.json())
    .then((data) => {
      if (data.count > 0) {
        badge.textContent = data.count;
        badge.classList.remove("d-none");
      } else {
        badge.classList.add("d-none");
      }
    })
    .catch(() => {});
}
document.addEventListener("DOMContentLoaded", () => {
  refreshUnreadBadge();
  setInterval(refreshUnreadBadge, 20000);
});
