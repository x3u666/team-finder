async function postProjectAction(button) {
  const response = await fetch(button.dataset.url, {
    method: "POST",
    headers: { "X-CSRFToken": window.getCookie("csrftoken") },
  });
  if (!response.ok) throw new Error(response.status);
  const data = await response.json();
  if (data.status !== "ok") throw new Error(data.status);
  return data;
}

function addParticipant(list, { userId, userUrl, userName, userAvatar }) {
  if (document.getElementById("participant-" + userId)) return;

  document.getElementById("no-participants")?.remove();
  const profile = document.createElement("a");
  profile.href = userUrl;
  profile.id = "participant-" + userId;

  const item = document.createElement("div");
  item.className = "participant-item";
  const avatar = document.createElement("img");
  avatar.src = userAvatar;
  avatar.alt = "Аватар";
  avatar.className = "participant-avatar";

  const info = document.createElement("div");
  info.className = "participant-info";
  const name = document.createElement("span");
  name.className = "participant-name";
  name.textContent = userName;
  const role = document.createElement("span");
  role.className = "participant-role";
  role.textContent = "Участник";

  info.append(name, role);
  item.append(avatar, info);
  profile.append(item);
  list.append(profile);
}

const completeButton = document.getElementById("complete-project-btn");
completeButton?.addEventListener("click", async () => {
  completeButton.disabled = true;
  try {
    await postProjectAction(completeButton);
    document.querySelector(".project-status-black").textContent = "Закрыт";
    completeButton.remove();
    window.toast("Проект завершён");
  } catch {
    window.toast("Не удалось завершить проект", { type: "error" });
  } finally {
    completeButton.disabled = false;
  }
});

const participationButton = document.getElementById("participate-btn");
participationButton?.addEventListener("click", async () => {
  participationButton.disabled = true;
  try {
    const data = await postProjectAction(participationButton);
    const list = document.getElementById("participants-list");
    document.getElementById("participants-count").textContent = data.participant_count;

    if (data.participant) {
      addParticipant(list, participationButton.dataset);
      participationButton.textContent = "Отказаться от участия";
    } else {
      document.getElementById("participant-" + participationButton.dataset.userId)?.remove();
      if (data.participant_count === 0) {
        const empty = document.createElement("p");
        empty.id = "no-participants";
        empty.textContent = "Пока нет участников";
        list.append(empty);
      }
      if (data.project_status === "closed") {
        participationButton.remove();
      } else {
        participationButton.textContent = "Участвовать";
      }
    }
  } catch {
    window.toast("Не удалось изменить участие", { type: "error" });
  } finally {
    participationButton.disabled = false;
  }
});
