// The QwenTrans web app: the desktop app's two pages, set for a phone.

import * as core from "./core.js";

// Reading sizes in px. Short text is set large, the way a headword is.
const SIZE_HEADWORD = 28;
const SIZE_PHRASE = 20;
const SIZE_PASSAGE = 16;

const KEY_STORAGE = "qwentrans.apiKey";
const IS_MAC = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent);
const TOUCH = matchMedia("(pointer: coarse)");

const $ = (id) => document.getElementById(id);
const input = $("input");
const output = $("output");
const pronunciation = $("pronunciation");
const sourceLanguage = $("source-language");
const targetLanguage = $("target-language");
const status = $("status");
const runButton = $("run");
const runLabels = [...runButton.querySelectorAll(".labels > span")];
const clearButton = $("clear");
const copyButton = $("copy");
const segments = [...document.querySelectorAll(".segments button")];
const keyDialog = $("key-dialog");
const keyInput = $("key-input");

let mode = core.AUTO;
let request = 0; // bumped per request; stale streams notice and stop
let controller = null;
let busy = false;
let started = 0;
let plan = null;
let items = [];
let translation = "";
let error = "";
let runAfterKey = false;

// --- Storage -----------------------------------------------------------------

function loadKey() {
  try {
    return localStorage.getItem(KEY_STORAGE) || "";
  } catch {
    return "";
  }
}

function saveKey(key) {
  try {
    if (key) localStorage.setItem(KEY_STORAGE, key);
    else localStorage.removeItem(KEY_STORAGE);
  } catch {
    // Private browsing can refuse storage; the key then lasts for this visit.
  }
  sessionKey = key;
}

let sessionKey = loadKey();

// --- Appearance --------------------------------------------------------------

/** Pick a type size for the text's length, counting CJK as double width. */
function readingSize(text) {
  let width = 0;
  for (const char of text) width += char.codePointAt(0) > 0x2e7f ? 2 : 1;
  if (!text.includes("\n") && width <= 24) return SIZE_HEADWORD;
  if (width <= 140) return SIZE_PHRASE;
  return SIZE_PASSAGE;
}

function fitInput() {
  input.style.fontSize = `${readingSize(input.value.trim())}px`;
  input.style.height = "auto";
  input.style.height = `${input.scrollHeight}px`;
}

function setStatus(message) {
  status.textContent = message;
  status.title = message;
}

function currentPlan() {
  return core.makePlan(input.value, mode);
}

/** Keep the page headings and the main button in step with the input. */
function refreshDirection() {
  const next = currentPlan();
  if (next.text) {
    sourceLanguage.textContent = core.displayName(next.source);
    targetLanguage.textContent = core.displayName(next.target);
  } else {
    sourceLanguage.textContent = "中文 or English";
    targetLanguage.textContent = "";
  }
  for (const label of runLabels) label.classList.toggle("off", label.dataset.mode !== next.mode);
  runButton.disabled = !next.text;
}

function element(tag, className, text, style) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  if (style) Object.assign(node.style, style);
  return node;
}

/**
 * Typeset a dictionary entry. The headword's own pronunciation is left out:
 * it belongs to the source page, under the headword.
 */
function renderEntry(size) {
  const shown = [];
  let senses = null;

  for (const item of items) {
    if (item.kind === core.SENSE) {
      if (!senses) senses = output.appendChild(element("table", "senses"));
      const row = senses.insertRow();
      row.insertCell().textContent = item.text;
      row.insertCell().textContent = item.extra;
      shown.push(item.kind);
      continue;
    }
    senses = null;
    switch (item.kind) {
      case core.PHONETIC:
        if (!shown.length) continue;
        // Another reading of the same headword.
        output.append(
          element("p", "note", `${plan.text} ${item.text}`, { marginTop: "30px" }),
        );
        break;
      case core.TRANSLATION: {
        const line = element("p", "answer", undefined, {
          fontSize: `${size}px`,
          marginTop: shown.length ? "8px" : "0",
        });
        line.append(element("mark", "", item.text));
        output.append(line);
        break;
      }
      case core.TRANSLATION_PHONETIC:
        output.append(element("p", "note", item.text, { marginTop: "8px" }));
        break;
      case core.POS:
        output.append(element("p", "pos", item.text));
        break;
      case core.EXAMPLE: {
        const chinese = core.detectLanguage(item.text) === core.CHINESE;
        output.append(
          element("p", chinese ? "example-chinese" : "example-latin", item.text, {
            marginTop: shown.at(-1) === core.EXAMPLE ? "12px" : "28px",
          }),
        );
        if (item.extra) {
          output.append(element("p", "note", item.extra, { marginTop: "3px" }));
        }
        break;
      }
      default:
        output.append(element("p", "plain", item.text));
    }
    shown.push(item.kind);
  }
}

function render() {
  output.replaceChildren();
  if (plan) {
    const size = readingSize(plan.text);
    if (plan.mode === core.DICT) renderEntry(size);
    else if (translation) {
      output.append(element("p", "translation", translation, { fontSize: `${size}px` }));
    }
  }
  if (error) {
    const alert = element("p", "alert", error);
    if (output.childElementCount) alert.style.marginTop = "18px";
    output.append(alert);
  }
  copyButton.disabled = !textToCopy();
}

// --- Requests ----------------------------------------------------------------

function describeError(exc) {
  if (exc instanceof core.ApiError) return exc.message;
  if (exc instanceof TypeError) return "Could not reach DashScope. Check the connection and try again.";
  return exc?.message || String(exc);
}

function setBusy(value) {
  busy = value;
  clearButton.textContent = value ? "Stop" : "Clear";
  clearButton.title = value ? "Stop (Esc)" : "Clear both pages (Esc)";
}

async function run() {
  const next = currentPlan();
  if (!next.text) return;
  if (!sessionKey) {
    runAfterKey = true;
    openKeyDialog();
    return;
  }
  controller?.abort();
  controller = new AbortController();
  const id = ++request;
  const signal = controller.signal;

  plan = next;
  items = [];
  translation = "";
  error = "";
  started = performance.now();
  pronunciation.hidden = true;
  setBusy(true);
  setStatus(plan.mode === core.DICT ? "Looking up…" : "Translating…");
  render();
  if (TOUCH.matches) input.blur(); // put the keyboard away so the answer shows

  const lookingUp = plan.mode === core.DICT;
  try {
    const stream = lookingUp
      ? core.lookup(plan, sessionKey, signal)
      : core.translate(plan, sessionKey, signal);
    for await (const part of stream) {
      if (id !== request) return;
      if (lookingUp) {
        if (part.kind === core.PHONETIC && !items.length) {
          pronunciation.textContent = part.text;
          pronunciation.hidden = false;
        }
        items.push(part);
      } else {
        translation = part;
      }
      render();
    }
  } catch (exc) {
    if (id !== request) return;
    error = `${lookingUp ? "Lookup" : "Translation"} failed. ${describeError(exc)}`;
  }
  if (id !== request) return;
  setBusy(false);
  if (error) setStatus("Failed");
  else if (!(items.length || translation.trim())) {
    error = "Nothing came back. Try again.";
    setStatus("");
  } else {
    const seconds = ((performance.now() - started) / 1000).toFixed(1);
    setStatus(`${lookingUp ? "Looked up" : "Translated"} in ${seconds} s`);
  }
  render();
}

/** The answer itself: the best translation, not the whole entry. */
function textToCopy() {
  if (!plan || plan.mode === core.MT) return translation;
  for (const kind of [core.TRANSLATION, core.SENSE]) {
    const item = items.find((candidate) => candidate.kind === kind);
    if (item) return item.text;
  }
  return "";
}

async function copyTranslation() {
  const text = textToCopy();
  if (!text) return;
  try {
    await navigator.clipboard.writeText(text);
    setStatus("Copied");
  } catch {
    setStatus("Could not copy");
  }
}

function clearOrStop() {
  if (busy) {
    request++; // the running stream sees this and stops
    controller?.abort();
    setBusy(false);
    setStatus("Stopped");
    return;
  }
  plan = null;
  items = [];
  translation = "";
  error = "";
  input.value = "";
  pronunciation.hidden = true;
  setStatus("");
  render();
  fitInput();
  refreshDirection();
  input.focus();
}

// --- Key dialog --------------------------------------------------------------

function openKeyDialog() {
  keyInput.value = sessionKey;
  keyDialog.showModal();
  keyInput.focus();
}

$("key-button").addEventListener("click", () => {
  runAfterKey = false;
  openKeyDialog();
});
$("key-cancel").addEventListener("click", () => keyDialog.close("cancel"));
$("key-form").addEventListener("submit", () => {
  saveKey(keyInput.value.trim());
  keyDialog.returnValue = "save";
});
keyDialog.addEventListener("close", () => {
  const go = runAfterKey && keyDialog.returnValue === "save" && sessionKey;
  runAfterKey = false;
  if (go) run();
});

// --- Wiring ------------------------------------------------------------------

input.addEventListener("input", () => {
  pronunciation.hidden = true;
  fitInput();
  refreshDirection();
});

input.addEventListener("keydown", (event) => {
  if (event.key !== "Enter" || event.isComposing || event.keyCode === 229) return;
  // A phone has no Cmd key, so its return key ("go") runs the request.
  if (event.metaKey || event.ctrlKey || (TOUCH.matches && !event.shiftKey)) {
    event.preventDefault();
    run();
  }
});

document.addEventListener("keydown", (event) => {
  if (keyDialog.open) return;
  if (event.key === "Escape") {
    event.preventDefault();
    clearOrStop();
  } else if ((event.metaKey || event.ctrlKey) && event.shiftKey && event.key.toLowerCase() === "c") {
    event.preventDefault();
    copyTranslation();
  }
});

// Clicking anywhere on the blank source page puts the caret in the text.
$("source-page").addEventListener("click", (event) => {
  if (event.target === event.currentTarget) input.focus();
});

for (const button of segments) {
  button.addEventListener("click", () => {
    mode = button.dataset.mode;
    for (const other of segments) other.setAttribute("aria-checked", String(other === button));
    refreshDirection();
  });
}

runButton.addEventListener("click", run);
clearButton.addEventListener("click", clearOrStop);
copyButton.addEventListener("click", copyTranslation);
addEventListener("resize", fitInput);

$("run-keys").textContent = IS_MAC ? "⌘↵" : "Ctrl+↵";
navigator.storage?.persist?.().catch(() => {});

// "?q=..." looks the text up straight away, so a Shortcut or bookmark can
// hand text to the app.
const params = new URLSearchParams(location.search);
const query = params.get("q");
if (query) {
  history.replaceState(null, "", location.pathname);
  input.value = query;
}
fitInput();
refreshDirection();
if (query) run();
else if (!TOUCH.matches) input.focus();
