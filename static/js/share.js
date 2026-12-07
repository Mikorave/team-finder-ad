// Global share button handler
// Works for any element with class="share-button" and optional data-url attribute

(() => {
  const panel = document.querySelector(".share-panel");
  const linkField = document.getElementById("share-link");
  let trigger;

  function showLink(url) {
    if (!panel) {
      window.prompt("Скопируйте ссылку:", url);
      return;
    }
    linkField.value = url;
    panel.hidden = false;
    linkField.select();
    linkField.focus();
  }

  function closePanel() {
    panel.hidden = true;
    trigger?.focus();
  }

  panel?.querySelector(".share-close").addEventListener("click", closePanel);
  panel?.addEventListener("keydown", (event) => {
    if (event.key === "Escape") closePanel();
  });

  document.addEventListener("click", async (event) => {
    const button = event.target.closest(".share-button");
    if (!button) return;
    event.preventDefault();
    trigger = button;

    const url = new URL(button.dataset.url || window.location.href, window.location.origin).href;
    if (!navigator.clipboard?.writeText) {
      showLink(url);
      return;
    }
    try {
      await navigator.clipboard.writeText(url);
      if (panel) panel.hidden = true;
      window.toast("Ссылка скопирована");
    } catch {
      showLink(url);
    }
  });
})();
