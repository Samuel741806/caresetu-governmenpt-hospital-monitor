/* CareSetu — shared browser helpers */
(() => {
  "use strict";

  /* Mobile navigation ------------------------------------------------------ */
  const toggle = document.querySelector(".nav-toggle");
  const nav = document.getElementById("primary-nav");
  if (toggle && nav) {
    const closeNav = () => {
      nav.classList.remove("is-open");
      toggle.setAttribute("aria-expanded", "false");
    };
    toggle.addEventListener("click", () => {
      const open = nav.classList.toggle("is-open");
      toggle.setAttribute("aria-expanded", String(open));
    });
    nav.addEventListener("click", (event) => {
      if (event.target.closest("a")) closeNav();
    });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") closeNav();
    });
    document.addEventListener("click", (event) => {
      if (!nav.classList.contains("is-open")) return;
      if (!nav.contains(event.target) && !toggle.contains(event.target)) closeNav();
    });
    window.addEventListener("resize", () => {
      if (window.innerWidth > 940) closeNav();
    });
  }

  /* Flash messages --------------------------------------------------------- */
  document.querySelectorAll(".flash-close").forEach((btn) => {
    btn.addEventListener("click", () => {
      const flash = btn.closest(".flash");
      if (flash) {
        flash.style.transition = "opacity .18s ease, transform .18s ease";
        flash.style.opacity = "0";
        flash.style.transform = "translateY(-4px)";
        setTimeout(() => flash.remove(), 190);
      }
    });
  });

  /* Dialogs ---------------------------------------------------------------- */
  document.querySelectorAll("[data-dialog-close]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const dialog = btn.closest("dialog");
      if (dialog) dialog.close();
    });
  });
  document.querySelectorAll("dialog").forEach((dialog) => {
    dialog.addEventListener("click", (event) => {
      if (event.target !== dialog) return;
      const rect = dialog.getBoundingClientRect();
      if (
        event.clientX < rect.left || event.clientX > rect.right ||
        event.clientY < rect.top || event.clientY > rect.bottom
      ) {
        dialog.close();
      }
    });
  });

  /* Demo credentials on the sign-in page ----------------------------------- */
  const emailInput = document.getElementById("email");
  const passwordInput = document.getElementById("password");
  if (emailInput && passwordInput) {
    document.querySelectorAll("[data-demo-email]").forEach((btn) => {
      btn.addEventListener("click", () => {
        emailInput.value = btn.dataset.demoEmail || "";
        passwordInput.value = btn.dataset.demoPassword || "";
        document.querySelectorAll("[data-demo-email]").forEach((b) => b.classList.remove("is-active"));
        btn.classList.add("is-active");
        passwordInput.focus();
        if (window.toast) window.toast("Demo credentials filled — press Sign in.", "info");
      });
    });
  }

  /* Numbers inside counters use tabular figures already; nothing else to do. */
})();

/* ---------------------------------------------------------------------------
   Global helpers (intentionally on window for page scripts)
   --------------------------------------------------------------------------- */

const STATUS_LABELS = {
  available: "Available",
  busy: "Consulting",
  on_break: "On break",
  on_leave: "On leave",
  booked: "Booked",
  checked_in: "Checked in",
  in_consultation: "In consultation",
  completed: "Completed",
  cancelled: "Cancelled",
  no_show: "No show",
};

const STATUS_TONES = {
  available: "success",
  busy: "warning",
  on_break: "warning",
  on_leave: "muted",
  booked: "info",
  checked_in: "info",
  in_consultation: "warning",
  completed: "success",
  cancelled: "muted",
  no_show: "danger",
};

function statusTone(status) {
  return STATUS_TONES[status] || "muted";
}

function statusLabel(status) {
  return STATUS_LABELS[status] || (status || "").replaceAll("_", " ");
}

function statusBadge(status) {
  return `<span class="badge badge-${statusTone(status)}"><span class="dot"></span>${escapeHTML(statusLabel(status))}</span>`;
}

function escapeHTML(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function initials(name) {
  const clean = String(name || "").replace("Dr.", "").replaceAll(".", "").trim();
  const parts = clean.split(/\s+/).filter(Boolean);
  if (!parts.length) return "?";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

function formatTime(value) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" });
}

function toast(message, type = "info", timeout = 4200) {
  const region = document.getElementById("toast-region");
  if (!region) return;
  const el = document.createElement("div");
  el.className = "toast" + (type === "error" ? " is-error" : type === "success" ? " is-success" : "");
  el.setAttribute("role", "status");
  el.innerHTML = `<span class="toast-dot" aria-hidden="true"></span><span>${escapeHTML(message)}</span>`;
  region.appendChild(el);
  setTimeout(() => {
    el.style.transition = "opacity .2s ease, transform .2s ease";
    el.style.opacity = "0";
    el.style.transform = "translateY(6px)";
    setTimeout(() => el.remove(), 210);
  }, timeout);
}

async function fetchJSON(url, options = {}) {
  const config = {
    credentials: "same-origin",
    headers: { Accept: "application/json", ...(options.headers || {}) },
    ...options,
  };
  if (options.body && typeof options.body !== "string") {
    config.body = JSON.stringify(options.body);
    config.headers["Content-Type"] = "application/json";
  }
  const response = await fetch(url, config);
  let data = null;
  try {
    data = await response.json();
  } catch (error) {
    /* Some responses may have no JSON body. */
  }
  if (!response.ok || (data && data.ok === false)) {
    const message = (data && (data.error || data.message)) || `Request failed (${response.status})`;
    const error = new Error(message);
    error.status = response.status;
    error.payload = data;
    throw error;
  }
  return data || {};
}

function setButtonLoading(button, loading, loadingText = "Working…") {
  if (!button) return;
  if (loading) {
    button.dataset.originalHtml = button.innerHTML;
    button.classList.add("is-loading");
    button.disabled = true;
    button.innerHTML = `<span class="spinner" aria-hidden="true"></span>${escapeHTML(loadingText)}`;
  } else {
    if (button.dataset.originalHtml) button.innerHTML = button.dataset.originalHtml;
    button.classList.remove("is-loading");
    button.disabled = false;
  }
}

window.toast = toast;
window.fetchJSON = fetchJSON;
window.escapeHTML = escapeHTML;
window.initials = initials;
window.statusTone = statusTone;
window.statusLabel = statusLabel;
window.statusBadge = statusBadge;
window.setButtonLoading = setButtonLoading;
window.formatTime = formatTime;
