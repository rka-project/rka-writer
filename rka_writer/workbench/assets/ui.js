import { icons } from "./icons.js";

export const $ = (selector, where = document) => where.querySelector(selector);
export const all = (selector, where = document) => [...where.querySelectorAll(selector)];
export const el = (tag, cls = "", ...children) => {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  for (const child of children.flat(Infinity))
    if (child !== null && child !== undefined && child !== false) node.append(child);
  return node;
};
export const div = (cls, ...children) => el("div", cls, ...children);
export const row = (...children) => div("row", ...children);
export const split = (...children) => div("split", ...children);
export const p = (msg, cls = "") => el("p", cls, msg);
export const small = (msg) => el("small", "muted", msg);
export const h = (level, msg) => el("h" + level, "", msg);
export const badge = (label, cls = "") => el("span", "badge " + cls, label);
export const readable = (word) =>
  word?.replaceAll("_", " ").replace(/^./, (x) => x.toUpperCase()) || "";
export const keyOf = (r) => r.slice(r.indexOf(":") + 1);
export const kindOf = (r) => r.split(":")[0];
export const stable = (r) => (r.startsWith("intent:") ? r.replace(/@\d+$/, "") : r);
export const short = (value, n = 120) =>
  value && value.length > n ? value.slice(0, n) + "…" : value;
export const date = (value) =>
  value && !Number.isNaN(Date.parse(value))
    ? new Date(value).toLocaleString("en-US", {
        year: "numeric",
        month: "short",
        day: "numeric",
        ...(/^\d{4}-\d{2}-\d{2}$/.test(value)
          ? { timeZone: "UTC" }
          : { hour: "numeric", minute: "2-digit" }),
      })
    : "";
export const names = {
  question: "Research question",
  spine: "Narrative",
  source: "Source",
  claim: "Publication claim",
  section: "Section",
  paragraph: "Paragraph",
  intent: "Sentence intent",
  term: "Term",
  exhibit: "Exhibit",
  example: "Example",
};
export const marks = {
  question: "target",
  spine: "route",
  source: "book-open",
  claim: "lightbulb",
  section: "list-tree",
  paragraph: "text-quote",
  intent: "corner-down-right",
  term: "book-marked",
  exhibit: "panels-top-left",
  example: "flask-conical",
};
export const kinds = {
  journal: "Journal",
  claim: "Claims",
  observation: "Evidence",
  decision: "Decisions",
  literature: "Literature",
};
export const roles = {
  support: "Support",
  qualifier: "Qualifier",
  counterevidence: "Counterevidence",
  context: "Context",
};
export const refName = (r) => names[kindOf(r)] || r;
export const glyph = (r) => marks[kindOf(r)] || "circle-dot";
export const list = (s, kind) => s.order.filter((r) => kindOf(r) === kind);
export const jumpTo = (s, r) => s.nodes[r]?.label || r;
export function icon(name, size = 16) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  for (const [key, value] of Object.entries({
    width: size,
    height: size,
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: "currentColor",
    "stroke-width": 1.8,
    "stroke-linecap": "round",
    "stroke-linejoin": "round",
    "aria-hidden": true,
  }))
    svg.setAttribute(key, value);
  for (const [type, attrs] of icons[name] || icons["circle-dot"]) {
    const item = document.createElementNS(svg.namespaceURI, type);
    for (const [key, value] of Object.entries(attrs)) item.setAttribute(key, value);
    svg.append(item);
  }
  return svg;
}
export function button(label, action, cls = "", symbol = "", title = "") {
  const node = el("button", cls, symbol && icon(symbol), label);
  node.type = "button";
  if (title) {
    node.title = title;
    node.setAttribute("aria-label", title);
  }
  if (action)
    node.addEventListener("click", (e) => {
      e.stopPropagation();
      run(() => action(e, node));
    });
  return node;
}
export const tool = (symbol, label, fn) => button("", fn, "quiet tool", symbol, label);
export const choices = (items, value, cls = "") => {
  const field = el("select", cls);
  for (const [k, v] of Array.isArray(items) ? items : Object.entries(items)) {
    const option = el("option", "", v);
    option.value = k;
    field.append(option);
  }
  if (value !== undefined) field.value = value;
  return field;
};
export function input(value = "", placeholder = "", multi = 0) {
  const n = el(multi ? "textarea" : "input");
  if (multi) n.rows = multi;
  else n.type = "text";
  n.value = value || "";
  n.placeholder = placeholder;
  n.maxLength = 4000;
  return n;
}
export function field(label, control, hint = "") {
  control.setAttribute("aria-label", label);
  return el("label", "field", el("span", "fieldLabel", label), control, hint && small(hint));
}
export const details = (title, ...children) =>
  el("details", "", el("summary", "", title), ...children);
export function fact(label, value) {
  if (value === null || value === undefined || value === "") return null;
  return div("fact", small(label), p(String(value)));
}
export const callout = (text, style = "") =>
  div("callout " + style, icon(style === "warn" ? "triangle-alert" : "info", 16), p(text));
export const empty = (title, body, action = null) =>
  div("empty", h(3, title), p(body, "muted"), action);
export function showValues(value) {
  if (Array.isArray(value))
    return value.length
      ? div(
          "nested",
          value.map((v) => showValues(v)),
        )
      : small("None recorded");
  if (value !== null && typeof value === "object")
    return div(
      "object",
      Object.entries(value)
        .filter(([, v]) => v != null && v !== "")
        .map(([k, v]) => div("pair", small(readable(k)), showValues(v))),
    );
  return p(typeof value === "boolean" ? (value ? "Yes" : "No") : String(value ?? "—"), "pre");
}
export async function api(op, data = {}) {
  let r;
  try {
    r = await fetch("/api/" + op, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Writer-Session": $('meta[name="writer-session"]').content,
      },
      body: JSON.stringify(data),
      cache: "no-store",
    });
  } catch {
    throw new Error("Cannot reach the local Workbench. Check the server and reopen this page.");
  }
  const result = await r.json();
  if (!r.ok) {
    const error = new Error(result.error || "Request failed.");
    error.status = r.status;
    throw error;
  }
  return result;
}
let timer;
export function notify(text, fail = false) {
  clearTimeout(timer);
  const message = $("#notice");
  message.replaceChildren(
    icon(fail ? "triangle-alert" : "circle-check"),
    el("span", "", text),
    tool("x", "Dismiss", () => (message.hidden = true)),
  );
  message.className = fail ? "error" : "";
  message.hidden = false;
  timer = setTimeout(() => (message.hidden = true), fail ? 9000 : 3400);
}
export async function run(action) {
  try {
    return await action();
  } catch (e) {
    const dialog = $("#dialog");
    if (dialog.open) {
      const box = $(".formError", dialog);
      if (box) {
        box.hidden = false;
        box.textContent = e.message;
        box.scrollIntoView({ block: "nearest" });
        return;
      }
    }
    notify(e.message, true);
  }
}
export function closeModal() {
  if ($("#dialog").open) $("#dialog").close();
}
let dismiss = closeModal;
export function dialog(title, content, buttons = [], { wide = false, back, sub = "" } = {}) {
  const node = $("#dialog");
  node.className = wide ? "wide" : "";
  const heading = h(2, title);
  heading.id = "dialog-title";
  const error = div("formError");
  error.hidden = true;
  error.setAttribute("role", "alert");
  dismiss = back || closeModal;
  node.oncancel = (e) => {
    e.preventDefault();
    dismiss();
  };
  const form = el(
    "form",
    "modal",
    div("modalTitle", div("", heading, sub && small(sub)), tool("x", "Close", closeModal)),
    div("modalBody", content, error),
    div(
      "modalFooter",
      button(
        back ? "Back" : !buttons.length ? "Done" : "Cancel",
        dismiss,
        "quiet",
        back ? "arrow-left" : "",
      ),
      buttons,
    ),
  );
  form.onsubmit = (e) => {
    e.preventDefault();
    if (buttons.length) buttons.at(-1).click();
  };
  node.replaceChildren(form);
  if (!node.open) node.showModal();
  const focus = $("[autofocus]", node) || $("input,textarea,select", node) || $("button", node);
  focus?.focus({ preventScroll: true });
  $(".modalBody", node).scrollTop = 0;
}
export function submit(label, fn, symbol = "check") {
  return button(
    label,
    async (e, node) => {
      if (node.disabled) return;
      node.disabled = true;
      try {
        await fn();
      } finally {
        node.disabled = false;
      }
    },
    "primary",
    symbol,
  );
}
export function linkButton(s, ref, fn) {
  const n = s.nodes[ref];
  return button(
    [
      icon(glyph(ref)),
      div("flex", small(refName(ref)), el("span", "", n?.label || ref)),
      icon("chevron-right", 14),
    ],
    fn,
    "linkRow",
  );
}
const dependencies = new WeakMap();
export function related(s, ref, up = false) {
  if (!dependencies.has(s)) {
    const uses = new Map(s.order.map((k) => [k, []]));
    for (const k of s.order) for (const item of s.nodes[k].depends_on) uses.get(item)?.push(k);
    dependencies.set(s, { uses, cache: new Map() });
  }
  const { uses, cache } = dependencies.get(s);
  const key = (up ? "up" : "down") + ref;
  if (cache.has(key)) return cache.get(key);
  const result = new Set([ref]);
  const q = [ref];
  while (q.length) {
    const t = q.pop();
    const next = up ? s.nodes[t]?.depends_on || [] : uses.get(t) || [];
    for (const a of next)
      if (!result.has(a)) {
        q.push(a);
        result.add(a);
      }
  }
  const ordered = s.order.filter((k) => k !== ref && result.has(k));
  cache.set(key, ordered);
  return ordered;
}
export function gapList(s, ref) {
  return [...new Set([ref, ...related(s, ref, true)].flatMap((r) => s.nodes[r]?.gaps || []))];
}
export function objFor(s, ref) {
  const r = s.record,
    k = keyOf(ref);
  switch (kindOf(ref)) {
    case "question":
      return r.plan;
    case "spine":
      return r.plan;
    case "claim":
      return r.claims[k];
    case "source":
      return r.evidence[k];
    case "paragraph":
      return r.paragraphs[k];
    case "intent":
      return r.intents.find((i) => i.intent_id + "@" + i.version === k);
    case "section":
      return r.plan.outline.find((i) => i.id === k);
    case "term":
      return r.terms[k];
    case "exhibit":
      return r.exhibits[k];
    case "example":
      return r.examples[k];
  }
  return {};
}
