/* The assistant panel, and the filter on the list of studies (ADR-0013).
 *
 * The panel shows the assistant's own page: its #conversation is fetched and moved here,
 * already escaped by the server. Nothing in this file builds markup from text. Without
 * this file the button is a link to that page, and everything still works.
 */
"use strict";

const PHONE = matchMedia("(max-width: 40rem)");
const POLL_MS = 2000;
const SLOW_MS = 10000;
const OPEN = "assistant-open";
const PICKED = "assistant-picked";

const launcher = document.querySelector(".launcher");
const panel = document.getElementById("assistant");
// The assistant is either in the panel or, on its own page, in the page itself.
const home = panel ?? document.getElementById("assistant-page");
const place = home?.querySelector(".place");
const spoken = home?.querySelector("[role=status]");
const conversation = () => home.querySelector("#conversation");

let sending = false;
let slow = 0;

async function fetchConversation(address, options) {
  const reply = await fetch(address, options);
  const page = new DOMParser().parseFromString(await reply.text(), "text/html");
  const found = page.getElementById("conversation");
  if (!found) throw new Error(`no conversation in a reply of ${reply.status}`);
  return document.adoptNode(found);
}

function working(question) {
  const sign = document.getElementById("working").content.cloneNode(true);
  const asked = sign.querySelector(".question");
  if (question) asked.textContent = question;
  else asked.remove();
  const label = sign.querySelector(".working-text");
  clearTimeout(slow);
  slow = setTimeout(() => {
    label.textContent = label.dataset.slow;
  }, SLOW_MS);
  return sign;
}

function scrollToLast() {
  const last = conversation()?.querySelector(".thread")?.lastElementChild;
  last?.scrollIntoView({ block: "start" });
}

function show(next) {
  clearTimeout(slow);
  place.replaceChildren(next);
  prepare();
}

function prepare() {
  const now = conversation();
  if (!now) return;
  const search = now.querySelector(".pick-search");
  if (search) {
    search.hidden = false;
    search.addEventListener("input", () => filterQuestions(now, search.querySelector("input")));
    for (const id of JSON.parse(sessionStorage.getItem(PICKED) ?? "[]")) pick(id);
  }
  scrollToLast();
  if (now.querySelector("[data-pending]")) setTimeout(poll, POLL_MS);
}

/* A question asked from another page, or before this one was opened. */
async function poll() {
  if (sending) return;
  try {
    const next = await fetchConversation(home.dataset.address);
    if (sending) return;
    if (next.querySelector("[data-pending]")) {
      setTimeout(poll, POLL_MS);
      return;
    }
    show(next);
    spoken.textContent = "The answer is ready.";
  } catch {
    complain("The connection was lost. Reload the page to see the answer.");
  }
}

function complain(message) {
  const now = conversation();
  now.querySelector(".composer .problem")?.remove();
  const line = document.createElement("p");
  line.className = "problem";
  line.setAttribute("role", "alert");
  line.textContent = message;
  now.querySelector(".composer").prepend(line);
}

function setBusy(busy) {
  sending = busy;
  const now = conversation();
  now.setAttribute("aria-busy", String(busy));
  for (const button of now.querySelectorAll("button")) button.disabled = busy;
  // Not disabled, which would drop the keyboard focus.
  const box = now.querySelector("textarea");
  if (box) box.readOnly = busy;
}

async function send(form, button) {
  if (sending) return;
  const data = new URLSearchParams(new FormData(form, button));
  const question = (data.get("question") ?? "").trim();
  const starting = data.has("new");
  if (!starting && !question) return;
  const box = conversation().querySelector("textarea");
  const thread = conversation().querySelector(".thread");
  const welcome = thread.querySelector(".welcome");
  setBusy(true);
  conversation().querySelector(".composer .problem")?.remove();
  if (!starting) {
    if (welcome) welcome.hidden = true;
    thread.append(working(question));
    box.value = "";
    scrollToLast();
    spoken.textContent = "The assistant is working on your question.";
  }
  try {
    const next = await fetchConversation(form.action, { method: "POST", body: data });
    const refused = next.querySelector(".composer .problem");
    show(next);
    spoken.textContent = starting ? "New conversation." : refused ? "" : "The answer is ready.";
  } catch {
    clearTimeout(slow);
    thread.querySelector(".exchange.waiting")?.remove();
    if (welcome) welcome.hidden = false;
    box.value = question;
    spoken.textContent = "";
    complain("Something went wrong. Reload the page, then try again.");
  }
  setBusy(false);
  if (!PHONE.matches) conversation().querySelector("textarea")?.focus({ preventScroll: true });
}

/* The public demo: recorded questions to pick from. */
function pick(id) {
  const source = conversation().querySelector(`[data-pick="${CSS.escape(id)}"]`);
  if (!source) return;
  const thread = conversation().querySelector(".thread");
  const said = document.createElement("article");
  said.className = "exchange";
  const asked = document.createElement("h2");
  asked.className = "question";
  asked.textContent = source.querySelector("summary").textContent;
  said.append(asked, source.querySelector(".reply").cloneNode(true));
  const welcome = thread.querySelector(".welcome");
  if (welcome) welcome.hidden = true;
  thread.append(said);
}

function filterQuestions(now, input) {
  const words = input.value.toLowerCase().split(/\s+/).filter(Boolean);
  let left = 0;
  for (const group of now.querySelectorAll(".pick-group")) {
    let any = false;
    for (const item of group.querySelectorAll("[data-pick]")) {
      const text = item.querySelector("summary").textContent.toLowerCase();
      item.hidden = !words.every((word) => text.includes(word));
      if (!item.hidden) {
        any = true;
        left += 1;
      }
    }
    group.hidden = !any;
  }
  now.querySelector(".pick-none").hidden = left > 0;
}

async function openPanel(restoring) {
  launcher.hidden = true;
  if (restoring) panel.setAttribute("open", ""); // Leaves the focus where it is.
  else if (PHONE.matches) panel.showModal();
  else panel.show();
  sessionStorage.setItem(OPEN, "1");
  if (!conversation()) {
    place.replaceChildren(working());
    try {
      show(await fetchConversation(home.dataset.address));
    } catch {
      clearTimeout(slow);
      place.replaceChildren(document.getElementById("unreachable").content.cloneNode(true));
      return;
    }
  }
  if (!restoring && !PHONE.matches) place.querySelector("textarea, input[type=search]")?.focus();
}

function closed() {
  sessionStorage.removeItem(OPEN);
  launcher.hidden = false;
  launcher.focus();
}

if (home) {
  home.addEventListener("submit", (event) => {
    event.preventDefault();
    send(event.target, event.submitter);
  });
  home.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && panel?.open) {
      event.preventDefault();
      panel.close();
    } else if (
      event.key === "Enter" &&
      event.target.matches("textarea") &&
      !event.shiftKey &&
      !event.isComposing &&
      !PHONE.matches
    ) {
      event.preventDefault();
      event.target.form.requestSubmit();
    }
  });
  home.addEventListener("click", (event) => {
    const chosen = event.target.closest("[data-pick] > summary");
    if (!chosen) return;
    event.preventDefault();
    const id = chosen.parentElement.dataset.pick;
    pick(id);
    const before = JSON.parse(sessionStorage.getItem(PICKED) ?? "[]");
    sessionStorage.setItem(PICKED, JSON.stringify([...before, id].slice(-20)));
    scrollToLast();
    spoken.textContent = "The recorded answer is shown.";
  });
}

if (panel) {
  launcher.setAttribute("role", "button");
  launcher.setAttribute("aria-haspopup", "dialog");
  launcher.addEventListener("click", (event) => {
    if (event.ctrlKey || event.metaKey || event.shiftKey) return;
    event.preventDefault();
    openPanel(false);
  });
  launcher.addEventListener("keydown", (event) => {
    if (event.key !== " ") return;
    event.preventDefault();
    openPanel(false);
  });
  panel.querySelector(".close").addEventListener("click", () => panel.close());
  panel.addEventListener("close", closed);
  // On a phone the panel would cover the page that was just opened.
  if (sessionStorage.getItem(OPEN) && !PHONE.matches) openPanel(true);
} else if (home) {
  prepare();
}

const filters = document.querySelector(".filters");
if (filters) {
  const text = filters.querySelector("input");
  const status = filters.querySelector("select");
  const count = filters.querySelector("[role=status]");
  const rows = [...document.querySelectorAll("tr[data-status]")];
  const none = document.querySelector(".none-found");
  const apply = () => {
    const words = text.value.toLowerCase().split(/\s+/).filter(Boolean);
    let left = 0;
    for (const row of rows) {
      const content = row.textContent.toLowerCase();
      const fits =
        (!status.value || row.dataset.status === status.value) &&
        words.every((word) => content.includes(word));
      row.hidden = !fits;
      left += fits ? 1 : 0;
    }
    none.hidden = left > 0;
    count.textContent = `Showing ${left} of ${rows.length} studies`;
  };
  filters.hidden = false;
  text.addEventListener("input", apply);
  status.addEventListener("change", apply);
  apply();
}
