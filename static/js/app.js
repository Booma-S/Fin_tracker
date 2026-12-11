(() => {
  const root = document.documentElement;
  const themeKey = "fintrack-theme";

  function applyTheme(theme, persist = true) {
    const isDark = theme === "dark";
    root.classList.toggle("dark", isDark);
    document.querySelectorAll("[data-theme-toggle]").forEach((button) => {
      button.setAttribute("aria-pressed", String(isDark));
      button.setAttribute("aria-label", isDark ? "Switch to light mode" : "Switch to dark mode");
      const label = button.querySelector("[data-theme-label]");
      if (label) label.textContent = isDark ? "Light appearance" : "Dark appearance";
    });
    if (persist) {
      try {
        localStorage.setItem(themeKey, theme);
      } catch (_error) {
        // The theme still works for the current page if storage is unavailable.
      }
    }
    document.dispatchEvent(new CustomEvent("fintrack:theme-change", { detail: { theme } }));
  }

  document.querySelectorAll("[data-theme-toggle]").forEach((button) => {
    button.addEventListener("click", () => {
      applyTheme(root.classList.contains("dark") ? "light" : "dark");
    });
  });
  applyTheme(root.classList.contains("dark") ? "dark" : "light", false);

  const moreButton = document.querySelector("[data-more-toggle]");
  const moreMenu = document.getElementById("more-menu");
  if (moreButton && moreMenu) {
    moreButton.addEventListener("click", () => {
      const isOpen = !moreMenu.hidden;
      moreMenu.hidden = isOpen;
      moreButton.setAttribute("aria-expanded", String(!isOpen));
    });
    document.addEventListener("click", (event) => {
      if (!moreMenu.contains(event.target) && !moreButton.contains(event.target)) {
        moreMenu.hidden = true;
        moreButton.setAttribute("aria-expanded", "false");
      }
    });
  }

  const dialog = document.getElementById("quick-add-dialog");
  document.querySelectorAll("[data-open-quick-add]").forEach((button) => {
    button.addEventListener("click", () => {
      if (dialog && !dialog.open) dialog.showModal();
    });
  });

  document.addEventListener("click", (event) => {
    if (event.target.closest("[data-close-quick-add]")) dialog?.close();
  });

  if (dialog) {
    dialog.addEventListener("click", (event) => {
      if (event.target === dialog) dialog.close();
    });
  }

  function addToast(message, level = "success") {
    if (!message) return;
    let region = document.getElementById("toast-region");
    if (!region) {
      region = document.createElement("div");
      region.id = "toast-region";
      region.className = "toast-region";
      region.setAttribute("aria-live", "polite");
      document.body.append(region);
    }
    const toast = document.createElement("div");
    toast.className = `toast toast--${level}`;
    const text = document.createElement("span");
    text.textContent = message;
    const close = document.createElement("button");
    close.type = "button";
    close.className = "icon-button";
    close.setAttribute("aria-label", "Dismiss notification");
    close.textContent = "×";
    close.addEventListener("click", () => toast.remove());
    toast.append(text, close);
    region.append(toast);
    window.setTimeout(() => toast.remove(), 5200);
  }

  document.body.addEventListener("fintrack-toast", (event) => {
    addToast(event.detail?.message, event.detail?.level || "success");
  });

  document.querySelectorAll("[data-toast]").forEach((toast) => {
    window.setTimeout(() => {
      toast.classList.add("toast-leaving");
      window.setTimeout(() => toast.remove(), 180);
    }, 5200);
    toast.querySelector("[data-toast-close]")?.addEventListener("click", () => toast.remove());
  });

  document.body.addEventListener("htmx:beforeRequest", (event) => {
    event.detail.elt?.classList.add("htmx-requestable");
  });
  document.body.addEventListener("htmx:afterRequest", (event) => {
    event.detail.elt?.classList.remove("htmx-requestable");
  });
})();
