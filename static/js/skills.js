(() => {
  const picker = document.querySelector(".skill-picker");
  if (!picker) return;

  const staged = picker.dataset.editMode === "staged";
  const skillsChanged = picker.querySelector('[name="update_skills"]');
  const addButton = picker.querySelector(".add-skill-btn");
  const cancelButton = picker.querySelector(".cancel-skill-btn");
  const editor = picker.querySelector(".skill-input-wrapper");
  const input = picker.querySelector("#skill-input");
  const suggestions = picker.querySelector(".skill-suggestions");
  const feedback = picker.querySelector(".skill-feedback");
  const empty = picker.querySelector(".skill-empty");
  let searchTimer;
  let searchRequest;
  let adding = false;

  function showMessage(message) {
    feedback.textContent = message;
    feedback.hidden = !message;
  }

  function clearSuggestions() {
    clearTimeout(searchTimer);
    searchRequest?.abort();
    suggestions.replaceChildren();
    suggestions.hidden = true;
  }

  function closeEditor() {
    clearSuggestions();
    input.value = "";
    editor.hidden = true;
    addButton.setAttribute("aria-expanded", "false");
    addButton.focus();
  }

  async function post(url, data) {
    const response = await fetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": window.getCookie("csrftoken") || "",
      },
      body: JSON.stringify(data),
    });
    const result = response.headers.get("Content-Type")?.includes("application/json")
      ? await response.json()
      : {};
    if (!response.ok) {
      throw new Error(result.error || "Не удалось изменить навыки. Обновите страницу и попробуйте снова.");
    }
    return result;
  }

  function appendChip(skill) {
    const duplicate = [...picker.querySelectorAll(".skill-chip")].some((chip) =>
      staged
        ? chip.querySelector(".skill-name").textContent.toLowerCase() === skill.name.toLowerCase()
        : chip.dataset.id === String(skill.id)
    );
    if (duplicate) return;

    const chip = document.createElement("span");
    chip.className = "skill-chip";
    if (skill.id) chip.dataset.id = skill.id;

    const label = document.createElement("span");
    label.className = "skill-name";
    label.textContent = skill.name;
    chip.append(label);

    if (staged) {
      const field = document.createElement("input");
      field.type = "hidden";
      field.name = "skill_names";
      field.value = skill.name;
      chip.append(field);
      skillsChanged.value = "true";
    }

    const removeButton = document.createElement("button");
    removeButton.type = "button";
    removeButton.className = "remove-skill-btn";
    removeButton.setAttribute("aria-label", "Удалить навык " + skill.name);
    removeButton.textContent = "×";
    chip.append(removeButton);

    empty.before(chip);
    empty.hidden = true;
  }

  async function addSkill(skill) {
    if (adding) return;
    adding = true;
    input.disabled = true;
    cancelButton.disabled = true;
    clearSuggestions();
    try {
      const saved = staged
        ? skill
        : await post(picker.dataset.addUrl, skill.id ? { skill_id: skill.id } : { name: skill.name });
      appendChip(saved);
      closeEditor();
      showMessage("");
    } catch (error) {
      showMessage(error.message);
    } finally {
      adding = false;
      input.disabled = false;
      cancelButton.disabled = false;
      if (!editor.hidden) input.focus();
    }
  }

  function showSuggestion(skill, create = false) {
    const item = document.createElement("li");
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = create ? "Создать «" + skill.name + "»" : skill.name;
    button.addEventListener("click", () => addSkill(skill));
    item.append(button);
    suggestions.append(item);
  }

  async function loadSuggestions(query) {
    const controller = new AbortController();
    searchRequest = controller;
    const url = new URL(picker.dataset.searchUrl, window.location.origin);
    url.searchParams.set("q", query);

    try {
      const response = await fetch(url, { signal: controller.signal });
      if (!response.ok) throw new Error();
      const matches = await response.json();
      if (controller.signal.aborted) return;

      matches.forEach((skill) => showSuggestion(skill));
      if (!matches.some((skill) => skill.name.toLowerCase() === query.toLowerCase())) {
        showSuggestion({ name: query }, true);
      }
      suggestions.hidden = false;
    } catch {
      if (!controller.signal.aborted) showMessage("Не удалось загрузить подсказки.");
    }
  }

  addButton.addEventListener("click", () => {
    showMessage("");
    editor.hidden = false;
    addButton.setAttribute("aria-expanded", "true");
    input.focus();
  });
  cancelButton.addEventListener("click", closeEditor);

  input.addEventListener("input", () => {
    clearSuggestions();
    showMessage("");
    const query = input.value.trim();
    if (query) searchTimer = setTimeout(() => loadSuggestions(query), 200);
  });

  editor.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !adding) closeEditor();
    if (event.target === input && event.key === "Enter" && !event.isComposing) {
      event.preventDefault();
      const name = input.value.trim();
      if (name) addSkill({ name });
    }
  });

  picker.addEventListener("click", async (event) => {
    const button = event.target.closest(".remove-skill-btn");
    if (!button) return;
    const chip = button.closest(".skill-chip");
    button.disabled = true;
    try {
      if (!staged) {
        const url = picker.dataset.removeUrl.replace(/\/0\/remove\/$/, "/" + chip.dataset.id + "/remove/");
        await post(url, {});
      } else {
        skillsChanged.value = "true";
      }
      chip.remove();
      empty.hidden = Boolean(picker.querySelector(".skill-chip"));
      addButton.focus();
      showMessage("");
    } catch (error) {
      showMessage(error.message);
      button.disabled = false;
    }
  });
})();
