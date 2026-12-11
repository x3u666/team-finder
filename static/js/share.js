document.addEventListener("click", async (event) => {
  const button = event.target.closest(".share-button");
  if (!button) return;
  event.preventDefault();

  const url = new URL(button.dataset.url || window.location.href, window.location.href).href;
  try {
    await navigator.clipboard.writeText(url);
    window.toast("Ссылка скопирована");
  } catch {
    window.prompt("Скопируйте ссылку", url);
  }
});
