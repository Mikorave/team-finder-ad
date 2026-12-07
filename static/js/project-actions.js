(() => {
  function bindAction(button, url, update) {
    button.addEventListener("click", async () => {
      button.disabled = true;
      try {
        const response = await fetch(url, {
          method: "POST",
          headers: { "X-CSRFToken": window.getCookie("csrftoken") || "" },
        });
        if (response.redirected) {
          window.location.assign(response.url);
          return;
        }

        const data = response.headers.get("Content-Type")?.includes("application/json")
          ? await response.json()
          : {};
        if (!response.ok || data.status !== "ok") {
          window.toast(data.message || "Не удалось выполнить действие.", { type: "error" });
          return;
        }
        update(data);
      } catch {
        window.toast("Не удалось связаться с сервером.", { type: "error" });
      } finally {
        button.disabled = false;
      }
    });
  }

  const completeButton = document.getElementById("complete-project-btn");
  if (completeButton) {
    bindAction(completeButton, completeButton.dataset.url, () => {
      document.querySelector(".project-status-black").textContent = "Закрыт";
      completeButton.remove();
      window.toast("Проект завершён");
    });
  }

  const participateButton = document.getElementById("participate-btn");
  if (participateButton) {
    const list = document.getElementById("participants-list");
    const count = document.getElementById("participants-count");
    const empty = document.getElementById("no-participants");
    const participant = document.getElementById("current-participant");

    bindAction(participateButton, participateButton.dataset.url, (data) => {
      const row = document.getElementById(participateButton.dataset.memberId);
      if (data.participant && !row) {
        list.append(participant.content.cloneNode(true));
      } else if (!data.participant) {
        row?.remove();
      }

      count.textContent = data.participants_count;
      empty.hidden = data.participants_count !== 0;
      participateButton.textContent = data.participant
        ? "Отказаться от участия"
        : "Присоединиться к проекту";

      if (data.project_status === "closed") {
        document.querySelector(".project-status-black").textContent = "Закрыт";
        if (!data.participant) participateButton.remove();
      }
    });
  }

  document.querySelectorAll("[data-favorite-url]").forEach((button) => {
    bindAction(button, button.dataset.favoriteUrl, ({ favorited }) => {
      button.classList.toggle("favorite", favorited);
      button.classList.toggle("not-favorite", !favorited);
      button.setAttribute("aria-pressed", String(favorited));
      button.title = favorited ? "Убрать из избранного" : "Добавить в избранное";

      const empty = document.getElementById("empty-favorites");
      if (empty && !favorited) {
        button.closest(".project-card").remove();
        empty.hidden = Boolean(document.querySelector(".project-card"));
      }
    });
  });
})();
