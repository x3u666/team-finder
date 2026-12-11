document.addEventListener("click", async (event) => {
  const button = event.target.closest("button[data-favorite-url]");
  if (!button || button.disabled) return;

  button.disabled = true;
  try {
    const response = await fetch(button.dataset.favoriteUrl, {
      method: "POST",
      headers: { "X-CSRFToken": window.getCookie("csrftoken") },
    });
    const data = await response.json();
    if (response.status === 403 && data.login_url) {
      window.location.assign(data.login_url);
      return;
    }
    if (!response.ok || data.status !== "ok") {
      throw new Error(response.status);
    }

    if (!data.favorited && document.body.dataset.page === "favorites") {
      window.location.reload();
      return;
    }

    const label = data.favorited ? "Удалить из избранного" : "Добавить в избранное";
    button.classList.toggle("favorite", data.favorited);
    button.classList.toggle("not-favorite", !data.favorited);
    button.setAttribute("aria-pressed", String(data.favorited));
    button.setAttribute("aria-label", label);
    button.title = label;
  } catch {
    window.toast("Не удалось обновить избранное", { type: "error" });
  } finally {
    button.disabled = false;
  }
});
