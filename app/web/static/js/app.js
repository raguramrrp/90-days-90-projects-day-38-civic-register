/* CIVIC REGISTER — Reusable Overlay Manager, Search Autocomplete, Auth, Toast & Live SSE */

(function () {
  "use strict";

  const OverlayManager = {
    openDropdowns: new Set(),
    activeModal: null,
    lastFocus: null,

    closeAllDropdowns(exceptEl = null) {
      document.querySelectorAll("[data-dropdown].is-open").forEach((el) => {
        if (exceptEl && (el === exceptEl || el.contains(exceptEl))) return;
        el.classList.remove("is-open");
        const menu = el.querySelector(".cr-dropdown-menu, .cr-search-popover");
        if (menu) menu.classList.remove("is-open");
        const btn = el.querySelector("[aria-expanded]");
        if (btn) btn.setAttribute("aria-expanded", "false");
        this.openDropdowns.delete(el);
      });
    },

    toggleDropdown(containerEl) {
      const isOpen = containerEl.classList.contains("is-open");
      this.closeAllDropdowns(isOpen ? null : containerEl);
      if (isOpen) {
        containerEl.classList.remove("is-open");
        const menu = containerEl.querySelector(".cr-dropdown-menu, .cr-search-popover");
        if (menu) menu.classList.remove("is-open");
        const btn = containerEl.querySelector("[aria-expanded]");
        if (btn) btn.setAttribute("aria-expanded", "false");
      } else {
        containerEl.classList.add("is-open");
        const menu = containerEl.querySelector(".cr-dropdown-menu, .cr-search-popover");
        if (menu) menu.classList.add("is-open");
        const btn = containerEl.querySelector("[aria-expanded]");
        if (btn) btn.setAttribute("aria-expanded", "true");
        this.openDropdowns.add(containerEl);
      }
    },

    openModal(modalId) {
      this.closeAllDropdowns();
      const backdrop = document.getElementById(modalId);
      if (!backdrop) return;
      this.lastFocus = document.activeElement;
      if (this.activeModal && this.activeModal !== backdrop) {
        this.activeModal.classList.remove("is-open");
      }
      backdrop.classList.add("is-open");
      backdrop.setAttribute("aria-hidden", "false");
      document.body.classList.add("modal-open");
      this.activeModal = backdrop;
      const focusTarget = backdrop.querySelector("input, button, select, textarea, a");
      if (focusTarget) focusTarget.focus();
    },

    closeModal() {
      if (!this.activeModal) return;
      this.activeModal.classList.remove("is-open");
      this.activeModal.setAttribute("aria-hidden", "true");
      document.body.classList.remove("modal-open");
      const toFocus = this.lastFocus;
      this.activeModal = null;
      this.lastFocus = null;
      if (toFocus && typeof toFocus.focus === "function") toFocus.focus();
    },
  };

  window.CivicOverlays = OverlayManager;

  window.showToast = function (message, durationMs = 3600) {
    const region = document.getElementById("toast-region");
    if (!region) return;
    const toast = document.createElement("div");
    toast.className = "cr-toast";
    toast.setAttribute("role", "status");
    toast.textContent = message;
    region.appendChild(toast);
    setTimeout(() => {
      toast.remove();
    }, durationMs);
  };

  // Global Dropdown Trigger Binding
  document.addEventListener("click", (e) => {
    const trigger = e.target.closest("[data-dropdown-toggle]");
    if (trigger) {
      e.preventDefault();
      e.stopPropagation();
      const parent = trigger.closest("[data-dropdown]");
      if (parent) OverlayManager.toggleDropdown(parent);
      return;
    }

    // Modal triggers
    const modalBtn = e.target.closest("[data-open-modal]");
    if (modalBtn) {
      e.preventDefault();
      OverlayManager.openModal(modalBtn.getAttribute("data-open-modal"));
      return;
    }

    if (e.target.closest("[data-close-modal]")) {
      e.preventDefault();
      OverlayManager.closeModal();
      return;
    }

    if (OverlayManager.activeModal && e.target === OverlayManager.activeModal) {
      OverlayManager.closeModal();
      return;
    }

    // Outside click closes open dropdowns
    if (!e.target.closest("[data-dropdown]")) {
      OverlayManager.closeAllDropdowns();
    }
  });

  // Escape Key Handling
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      if (OverlayManager.activeModal) {
        OverlayManager.closeModal();
      } else {
        OverlayManager.closeAllDropdowns();
      }
    }
  });

  // Mobile Menu Toggle
  const mobileBtn = document.getElementById("mobile-nav-toggle");
  const navbar = document.getElementById("main-navbar");
  if (mobileBtn && navbar) {
    mobileBtn.addEventListener("click", () => {
      const open = navbar.classList.toggle("is-mobile-open");
      mobileBtn.setAttribute("aria-expanded", open ? "true" : "false");
    });
  }

  // Masthead Search Suggestions Popover
  const searchInput = document.getElementById("masthead-search-input");
  const searchWrap = document.getElementById("masthead-search-wrap");
  const searchPopover = document.getElementById("search-suggest-popover");
  let searchTimer = null;

  if (searchInput && searchPopover && searchWrap) {
    searchInput.addEventListener("input", () => {
      clearTimeout(searchTimer);
      const q = searchInput.value.trim();
      if (q.length < 2) {
        searchWrap.classList.remove("is-open");
        searchPopover.classList.remove("is-open");
        searchPopover.innerHTML = "";
        return;
      }
      searchTimer = setTimeout(async () => {
        try {
          const resp = await fetch(`/api/articles/search-suggest?q=${encodeURIComponent(q)}`);
          if (!resp.ok) return;
          const data = await resp.json();
          let html = "";
          if (data.districts && data.districts.length) {
            html += `<div class="cr-dropdown-header">Districts</div>`;
            data.districts.forEach((d) => {
              html += `<a class="cr-dropdown-item" href="/district/${encodeURIComponent(d.slug)}"><span>${d.name}</span><span class="cr-item-meta" style="margin:0">District</span></a>`;
            });
          }
          if (data.articles && data.articles.length) {
            html += `<div class="cr-dropdown-header">Articles</div>`;
            data.articles.forEach((a) => {
              html += `<a class="cr-dropdown-item" href="/article/${a.id}"><span>${a.title}</span></a>`;
            });
          }
          if (!html) {
            html = `<div class="cr-dropdown-item" style="color:#777">Press Enter to search all records for "${q.replace(/</g, "&lt;")}"</div>`;
          }
          searchPopover.innerHTML = html;
          searchWrap.classList.add("is-open");
          searchPopover.classList.add("is-open");
        } catch (_err) {
          /* ignore transient suggestion failure */
        }
      }, 220);
    });
  }

  // Sign In / Register Modal Forms
  const loginForm = document.getElementById("cr-login-form");
  if (loginForm) {
    loginForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const errBox = document.getElementById("cr-auth-error");
      errBox.style.display = "none";
      const formData = new FormData(loginForm);
      try {
        const resp = await fetch("/api/auth/login", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            email: formData.get("email"),
            password: formData.get("password"),
          }),
        });
        const data = await resp.json();
        if (!resp.ok) {
          errBox.textContent = data.detail || "Sign in failed.";
          errBox.style.display = "block";
          return;
        }
        window.location.reload();
      } catch (_err) {
        errBox.textContent = "Network error during sign in.";
        errBox.style.display = "block";
      }
    });
  }

  const registerForm = document.getElementById("cr-register-form");
  if (registerForm) {
    registerForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const errBox = document.getElementById("cr-auth-error");
      errBox.style.display = "none";
      const formData = new FormData(registerForm);
      try {
        const resp = await fetch("/api/auth/register", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            full_name: formData.get("full_name"),
            email: formData.get("email"),
            password: formData.get("password"),
          }),
        });
        const data = await resp.json();
        if (!resp.ok) {
          errBox.textContent = data.detail || "Registration failed.";
          errBox.style.display = "block";
          return;
        }
        window.location.reload();
      } catch (_err) {
        errBox.textContent = "Network error during registration.";
        errBox.style.display = "block";
      }
    });
  }

  // Language Toggle Switch (EN | தமிழ்)
  document.addEventListener("click", async (e) => {
    const langBtn = e.target.closest("[data-lang-btn]");
    if (!langBtn) return;
    e.preventDefault();
    const targetLang = langBtn.getAttribute("data-lang-btn");
    if (!targetLang) return;
    try {
      await fetch("/api/language", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ lang: targetLang }),
      });
    } catch (_err) {
      /* fallback to cookie redirect */
    }
    const url = new URL(window.location.href);
    url.searchParams.delete("lang");
    window.location.href = url.toString();
  });

  // Sign Out Handler
  document.querySelectorAll("[data-action='logout']").forEach((btn) => {
    btn.addEventListener("click", async () => {
      await fetch("/api/auth/logout", { method: "POST" });
      window.location.href = "/";
    });
  });

  // Image Lightbox Trigger
  document.addEventListener("click", (e) => {
    const trigger = e.target.closest("[data-lightbox-src]");
    if (!trigger) return;
    e.preventDefault();
    const imgEl = document.getElementById("cr-lightbox-img");
    const capEl = document.getElementById("cr-lightbox-caption");
    if (imgEl) imgEl.src = trigger.getAttribute("data-lightbox-src");
    if (capEl) capEl.textContent = trigger.getAttribute("data-lightbox-caption") || "";
    OverlayManager.openModal("image-lightbox-modal");
  });

  // Reusable Confirm Dialog Hook
  window.confirmAction = function (title, message, onConfirm) {
    const titleEl = document.getElementById("cr-confirm-title");
    const msgEl = document.getElementById("cr-confirm-message");
    const okBtn = document.getElementById("cr-confirm-ok");
    if (!titleEl || !msgEl || !okBtn) return;
    titleEl.textContent = title;
    msgEl.textContent = message;
    const cloned = okBtn.cloneNode(true);
    okBtn.parentNode.replaceChild(cloned, okBtn);
    cloned.addEventListener("click", () => {
      OverlayManager.closeModal();
      onConfirm();
    });
    OverlayManager.openModal("confirm-dialog-modal");
  };
})();
