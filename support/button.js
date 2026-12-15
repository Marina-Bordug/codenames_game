(() => {
  if (location.origin !== "https://codenames.typeowl.ru" || window !== window.top) return;

  function readBoard(form) {
    const team = form.closest(".team");
    const ours = ["red", "blu", "grn"].find(color => team.classList.contains(color));
    const board = { ours: [], opponents: [], neutral: [], assassin: [], all: [] };
    for (const card of document.querySelectorAll(".words .word")) {
      const word = card.querySelector(".word-label").textContent.trim();
      board.all.push(word);
      if (card.classList.contains("word-guessed")) continue;
      const color = ["red", "blu", "grn", "white", "black"].find(c => card.classList.contains("word-" + c));
      if (!color) throw new Error("Дождитесь появления цветов на доске.");
      const group = color === ours ? "ours" : ({ white: "neutral", black: "assassin" }[color] || "opponents");
      board[group].push(word);
    }
    if (!board.ours.length) throw new Error("На доске нет закрытых карточек вашей команды.");
    return board;
  }

  function mount(form) {
    const input = form.querySelector("#command-input");
    const panel = document.createElement("div");
    Object.assign(panel.style, { marginTop: "6px", zIndex: "1" });
    const button = document.createElement("button");
    button.type = "button";
    button.className = "primary";
    button.textContent = "Предложить шифр";
    Object.assign(button.style, { width: "100%", padding: "7px 4px", fontSize: "12px", textAlign: "center" });
    const status = document.createElement("div");
    status.setAttribute("role", "status");
    Object.assign(status.style, { fontSize: "12px", color: "var(--sub)", overflowWrap: "anywhere" });
    panel.append(button, status);
    form.after(panel);

    button.addEventListener("click", async () => {
      const draft = input.value;
      const room = location.hash;
      button.disabled = true;
      button.setAttribute("aria-busy", "true");
      button.textContent = "Думаю…";
      status.textContent = "";
      try {
        const result = await window.suggestCaptainClue(readBoard(form));
        if (!form.isConnected || location.hash !== room) return;
        if (result.error) throw new Error(result.error);
        if (draft !== input.value) {
          status.textContent = "Предложение: " + result.clue;
          return;
        }
        input.value = result.clue;
        input.dispatchEvent(new Event("input", { bubbles: true }));
        input.focus();
      } catch (error) {
        status.textContent = error.message;
      } finally {
        button.disabled = false;
        button.removeAttribute("aria-busy");
        button.textContent = "Предложить шифр";
      }
    });
    return panel;
  }

  let previousForm;
  let panel;
  function sync() {
    const form = document.querySelector("form.add-command");
    if (form === previousForm && (!form || panel?.isConnected)) return;
    panel?.remove();
    previousForm = form;
    panel = form ? mount(form) : null;
  }
  new MutationObserver(sync).observe(document, { childList: true, subtree: true });
  sync();
})();
