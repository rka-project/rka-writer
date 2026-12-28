// A visual projection of declared dependencies. Never infer support from proximity.
import {
  div,
  el,
  button,
  p,
  small,
  icon,
  badge,
  kindOf,
  keyOf,
  glyph,
  objFor,
  roles,
  split,
} from "./ui.js";

const layout = [
  ["source", "Sources"],
  ["claim", "Claims"],
  ["paragraph", "Paragraphs"],
  ["intent", "Intents"],
];

function svgNode(tag, attrs) {
  const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [key, value] of Object.entries(attrs)) el.setAttribute(key, value);
  return el;
}
function context(s, ref, up, down, direction) {
  const affected = direction === "before" ? [] : down;
  const support = direction === "after" ? [] : up;
  const keys = new Set([ref, ...affected, ...support]);
  // Bring the direct bases of downstream items into the overview of
  // a section or question, even when an observation has no incoming edges.
  if (direction === "both" && ["question", "section", "spine"].includes(kindOf(ref))) {
    const work = [...affected];
    while (work.length)
      for (const dep of s.nodes[work.pop()].depends_on) {
        if (!keys.has(dep)) {
          keys.add(dep);
          work.push(dep);
        }
      }
  }
  return keys;
}

export function traceDiagram(s, ref, up, down, direction, select) {
  const keys = context(s, ref, up, down, direction);
  // A sentence can use a claim directly without assigning that claim to its
  // whole paragraph. Show that path without drawing across unrelated cards.
  const claims = new Set(s.nodes[ref].depends_on.filter((k) => kindOf(k) === "claim"));
  const direct = kindOf(ref) === "intent" && direction !== "after" && claims.size > 0;
  const sources = new Set([...claims].flatMap((k) => s.nodes[k].depends_on));
  const include = (k) =>
    !direct || k === ref || claims.has(k) || (kindOf(k) === "source" && sources.has(k));
  const groups = layout
    .map(([kind, label]) => [
      kind,
      label,
      s.order.filter((k) => keys.has(k) && include(k) && kindOf(k) === kind),
    ])
    .filter(([, , list]) => list.length);
  if (groups.length < 2) return null;
  const frame = div("traceDiagram");
  const canvas = div("traceCanvas");
  const scroller = div("traceScroll", canvas);
  const paths = svgNode("svg", {
    class: "connections",
    "aria-hidden": "true",
    width: "100%",
    height: "100%",
  });
  const elements = new Map(),
    links = [];
  const note = small("Each line follows a declared link. Select an item to narrow the view.");
  const expand = button(
    "Show more",
    () => {
      limit += 5;
      build();
    },
    "link",
    "plus",
  );
  let limit = 5;
  frame.append(split(el("b", "", "Evidence to intent"), expand), scroller, note);
  function build() {
    elements.clear();
    links.length = 0;
    expand.hidden = groups.every(([, , refs]) => refs.length <= limit);
    canvas.replaceChildren(paths);
    for (const [, label, refs] of groups) {
      const col = div("traceCol", div("traceLabel", small(label), badge(refs.length)));
      const shown = refs.slice(0, limit);
      if (refs.includes(ref) && !shown.includes(ref)) shown[shown.length - 1] = ref;
      for (const key of shown) {
        const n = s.nodes[key],
          node = button(
            [icon(glyph(key), 14), p(n.label, "clamp3")],
            () => select(key),
            "traceItem" + (ref === key ? " selected" : ""),
          );
        node.dataset.ref = key;
        node.title = n.label;
        node.setAttribute("aria-pressed", String(key === ref));
        node.onmouseenter = node.onfocus = () => highlight(key);
        node.onmouseleave = node.onblur = () => highlight(null);
        elements.set(key, node);
        col.append(node);
      }
      if (shown.length < refs.length)
        col.append(small("+" + (refs.length - shown.length) + " more"));
      canvas.append(col);
    }
    requestAnimationFrame(draw);
  }
  function highlight(key) {
    for (const link of links) {
      const active = link.from === key || link.to === key;
      link.el.classList.toggle("highlight", active);
      link.el.classList.toggle("fade", !!key && !active);
    }
  }
  function draw() {
    if (!canvas.isConnected) return;
    paths.replaceChildren();
    links.length = 0;
    const bounds = canvas.getBoundingClientRect();
    const rects = new Map([...elements].map(([key, n]) => [key, n.getBoundingClientRect()]));
    for (const [to, target] of rects) {
      for (const from of s.nodes[to].depends_on) {
        const source = rects.get(from);
        if (!source || source.right >= target.left) continue;
        // A long edge crossing intervening cards would suggest spurious links.
        // Keep non-adjacent links in the complete dependency lists below.
        if (elements.get(from).parentElement.nextElementSibling !== elements.get(to).parentElement)
          continue;
        const x = source.right - bounds.left,
          y = source.top + source.height / 2 - bounds.top;
        const x2 = target.left - bounds.left,
          y2 = target.top + target.height / 2 - bounds.top;
        const role = kindOf(to) === "claim" ? objFor(s, to).relations?.[keyOf(from)] : null;
        const group = svgNode("g", { class: role === "counterevidence" ? "counter" : "" });
        const desc = svgNode("title", {});
        const decision =
          kindOf(to) === "claim" &&
          kindOf(from) === "source" &&
          objFor(s, to).directions?.[keyOf(from)];
        desc.textContent = decision
          ? "Decision scope · " + decision
          : roles[role] || "Declared dependency";
        group.append(
          desc,
          svgNode("path", {
            d:
              "M " +
              x +
              " " +
              y +
              " C " +
              (x + x2) / 2 +
              " " +
              y +
              ", " +
              (x + x2) / 2 +
              " " +
              y2 +
              ", " +
              x2 +
              " " +
              y2,
          }),
          svgNode("circle", { cx: x2 - 2, cy: y2, r: 2.2 }),
        );
        paths.append(group);
        links.push({ from, to, el: group });
      }
    }
    note.textContent =
      (direct
        ? "Showing the claims used directly by this sentence and their sources. "
        : "Lines show direct links between adjacent columns. ") +
      (groups.some(([, , refs]) => refs.length > limit) ? "Some items are collapsed. " : "") +
      "See the lists below for all prerequisites, including earlier sentences.";
  }
  build();
  const observer = new ResizeObserver(() => {
    if (!canvas.isConnected) observer.disconnect();
    else draw();
  });
  observer.observe(canvas);
  document.fonts.ready.then(draw);
  return frame;
}
