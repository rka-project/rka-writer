import {
  $,
  el,
  div,
  row,
  h,
  p,
  small,
  button,
  tool,
  icon,
  badge,
  choices,
  details,
  api,
  dialog,
  submit,
  notify,
  callout,
  date,
  run,
} from "./ui.js";
import { makeDialogs } from "./dialogs.js";
import { makeViews } from "./views.js";
import { openReport } from "./impact.js";

const t = {
  s: null,
  papers: [],
  core: { projects: [], connecting: true },
  tab: "library",
  ref: null,
  inspector: "details",
  panel: true,
  query: "",
  kind: "journal",
  offsets: [0],
  section: "",
  compact: false,
  onlyGaps: false,
  trace: "both",
  review: null,
  checks: null,
};
const tabs = {
  argument: ["Argument", "lightbulb"],
  outline: ["Outline", "list-tree"],
  trace: ["Trace", "network"],
  sources: ["Selected sources", "book-marked"],
  core: ["Core library", "database"],
  narratives: ["Narratives", "git-branch"],
  discussion: ["Discussion", "messages-square"],
  review: ["Technical review", "list-checks"],
  history: ["History", "history"],
};
const a = {
  state: t,
  open,
  update,
  select,
  panel,
  hideDetail,
  navigate,
  redraw,
  reconnect,
  loadReview,
  recheck,
  base: () => ({ paper: t.s.paper.id, branch: t.s.branch, base: t.s.head }),
};
a.dialogs = makeDialogs(a);
const d = a.dialogs,
  views = makeViews(a);
const mobile = () => window.matchMedia("(max-width:1000px)").matches;
let opening = 0;
let activityRequest = null;
function rail() {
  const rail = $("#rail");
  const brand = el("img", "logo");
  brand.src = "/mark.svg";
  brand.alt = "";
  const logo = row(
    brand,
    div("flex", el("b", "brand", "RKA Writer"), p("Research Workbench", "subtle")),
    tool("x", "Close navigation", () => document.body.classList.remove("showNav")),
  );
  logo.classList.add("branding");
  const papers = button(
    [icon("library"), "Papers"],
    () => library(),
    "navBtn " + (!t.s ? "current" : ""),
  );
  const create = button("New paper", d.createPaper, "newPaper", "plus");
  rail.replaceChildren(logo, div("navGroup", papers, create));
  if (t.s) {
    const s = t.s;
    const names = choices(
      t.papers.map((x) => [x.id, x.title]),
      s.paper.id,
    );
    names.onchange = () => run(() => open(names.value));
    names.setAttribute("aria-label", "Current paper");
    const holder = div("navGroup", small("Paper"), names);
    const project = s.paper.project;
    holder.append(
      div(
        "projectName",
        icon(project ? "database" : "folder-open", 13),
        el(
          "span",
          "clamp1",
          project?.name || (s.paper.example ? "Fictional example" : "Local only"),
        ),
      ),
    );
    rail.append(holder);
    const link = (id) =>
      button(
        [
          icon(tabs[id][1]),
          el("span", "flex", tabs[id][0]),
          id === "discussion" && s.discussion.length > 0 ? small(s.discussion.length) : null,
        ],
        () => navigate(id),
        "navBtn " + (id === t.tab ? "current" : ""),
        "",
        tabs[id][0],
      );
    const plan = div(
      "navGroup",
      small("Research"),
      ["argument", "outline", "trace", "sources"].map(link),
    );
    if (project) plan.append(link("core"));
    rail.append(
      plan,
      div("navGroup", small("Review"), ["narratives", "discussion", "review", "history"].map(link)),
    );
  } else {
    const recent = div("navGroup", small("Recent papers"));
    for (const item of t.papers.slice(0, 6))
      recent.append(
        button(
          [icon("file-text"), el("span", "clamp1", item.title)],
          () => open(item.id),
          "navBtn",
        ),
      );
    if (t.papers.length) rail.append(recent);
  }
  const footer = div(
    "railFooter",
    button("Workbench guide", guide, "navBtn", "circle-question-mark"),
    row(icon("lock-keyhole", 14), small("Private · This device")),
  );
  rail.append(footer);
}
function header() {
  const s = t.s,
    online = !t.core.offline && !t.core.connecting && !t.activity?.unknown;
  const meta = button(
    [
      el("span", "dot " + (online ? "online" : "")),
      t.core.connecting ? "Connecting" : online ? "Core online" : "Core offline",
    ],
    reconnect,
    "connection",
    "",
    online ? "Refresh Core connection" : "Reconnect Core",
  );
  const menu = tool("menu", "Open navigation", () => document.body.classList.add("showNav"));
  menu.classList.add("hamburger");
  const group = row(menu);
  if (s) {
    group.append(
      el("b", "crumb clamp1", s.paper.title),
      icon("chevron-right", 14),
      el("span", "muted crumbView", tabs[t.tab][0]),
    );
    const branches = choices(
      s.branches.map((x) => [x.id, x.name]),
      s.branch,
      "branchSelect",
    );
    branches.setAttribute("aria-label", "Narrative");
    branches.onchange = () => run(() => open(s.paper.id, branches.value, t.tab));
    const holder = row(icon("git-branch", 15), branches);
    holder.classList.add("branchChoice");
    group.append(holder);
  } else group.append(el("b", "crumb", "Papers"));
  group.classList.add("breadcrumbs");
  const end = row(meta);
  if (online)
    end.append(badge(t.core.search === "lexical" ? "Keyword search" : "Read-only", "mode"));
  if (s?.paper.project && t.checks?.some((c) => c.status !== "current")) {
    end.append(button("Check sources", () => navigate("sources"), "link danger", "circle-alert"));
  }
  if (s) {
    end.append(tool("refresh-cw", "Reload paper", () => open(s.paper.id, s.branch, t.tab, t.ref)));
    const toggle = tool("panel-right", "Toggle details", () => {
      if (mobile() ? document.body.classList.contains("showPanel") : t.panel) hideDetail();
      else {
        t.panel = true;
        redraw(false);
        if (mobile()) document.body.classList.add("showPanel");
      }
    });
    end.append(toggle);
  }
  $("#header").replaceChildren(group, end);
}
function guide() {
  const b = div("formStack");
  for (const [headline, text] of [
    [
      "Build a paper around a question",
      "Create a local paper or choose a Core project. Add publication claims, then select sources and explain their role. Inspection alone stores nothing.",
    ],
    [
      "Work from the reader’s perspective",
      "Choose a narrative and create sections. For each paragraph, identify the reader’s question and takeaway. Attach claims and add individual sentence functions. Use Trace to follow prerequisites.",
    ],
    [
      "Explore an alternative",
      "In Review plan change, choose Save to → New alternative. Compare the result with Main. Review conflicts and the combined plan before adoption. Inspect the scope again under History → Change report.",
    ],
    [
      "Record a decision separately from evidence",
      "Open a publication claim and expand Researcher decisions. Read the source, state exactly what applies and review the affected passages. Attach a claim to a single sentence if the rest of the paragraph is independent.",
    ],
    [
      "Discuss one item",
      "Ask a local question about support, gaps or impact. A request such as “Change the purpose to compare the two rankings” can produce an editable proposal. For open-ended analysis, review and copy the bounded context into your own subscription session. No model runs here.",
    ],
    [
      "Confirm only what is settled",
      "Create a technical snapshot on Main. Inspect each proposed decision and its sources. A working edit never accepts wording or updates Core. Recheck selected sources before relying on them.",
    ],
    [
      "Keep private work local",
      "Write access is confined to the selected Writer library. Do not expose the loopback port. Research records and notes are stored as local plaintext.",
    ],
  ]) {
    b.append(div("guideStep", h(3, headline), p(text, "muted")));
  }
  dialog("Workbench guide", b, [], {
    wide: true,
    sub: "Research planning · No inference or shared-document writes",
  });
}
function home() {
  const hero = div(
    "pageHeading",
    div(
      "",
      h(1, "Papers"),
      p("Develop a question, trace its evidence and compare ways to tell the story.", "muted"),
    ),
    button("New paper", d.createPaper, "primary", "plus"),
  );
  const mount = div("home", hero);
  if (t.core.offline)
    mount.append(
      callout("Core is unavailable. Local papers and saved sources are still accessible.", "warn"),
    );
  const library = div("papersList");
  if (t.papers.length) {
    library.append(div("paperHeader", small("Paper"), small("Project"), small("Last edited")));
    for (const item of t.papers) {
      library.append(
        button(
          [
            row(
              icon("file-text", 18),
              div(
                "flex",
                p(item.title, "strong"),
                item.starting_point &&
                  small(
                    (item.starting_point.document_date || "Date unknown") +
                      " · " +
                      (item.starting_point.document || "Document unknown"),
                  ),
              ),
            ),
            el(
              "span",
              "muted",
              item.project?.name || (item.example ? "Fictional example" : "Local only"),
            ),
            small(date(item.updated)),
            icon("chevron-right"),
          ],
          () => open(item.id),
          "paperLink",
        ),
      );
    }
    mount.append(library);
  }
  const sample = t.papers.find((x) => x.example);
  const choice = sample
    ? button("Open example", () => open(sample.id), "compact", "book-open")
    : submit(
        "Try the example",
        async () => {
          const s = await api("create", { sample: true });
          await open(s.paper.id);
        },
        "book-open",
      );
  const illustration = div("previewFigure");
  for (const [name, glyph, desc] of [
    ["Question", "target", "Which library plan reaches more of the city?"],
    ["Claim", "lightbulb", "One route can serve more districts and fewer people."],
    ["Evidence", "book-open", "Pilot log · Routes A and B"],
    ["Paragraph", "text-quote", "Explain why the rankings differ."],
  ]) {
    illustration.append(div("sampleRow", icon(glyph, 16), small(name), p(desc)));
  }
  mount.append(
    div(
      "trySample",
      div(
        "tryCopy",
        badge("Fictional example"),
        h(2, "Mobile library routes"),
        p(
          "Follow one claim from a pilot study into the outline. Try a different narrative without changing the original.",
          "muted",
        ),
        choice,
      ),
      illustration,
    ),
  );
  const status = div(
    "homeFoot",
    row(
      icon("database"),
      small(
        t.core.connecting
          ? "Connecting to Core…"
          : t.core.offline
            ? "Core offline"
            : t.core.projects.length + " Core projects · Read-only",
      ),
    ),
    button("Refresh connection", reconnect, "link", "refresh-cw"),
  );
  mount.append(status);
  $("#main").append(mount);
}
function route() {
  const href = t.s
    ? "#" + [t.s.paper.id, t.s.branch, t.tab, encodeURIComponent(t.ref || "question")].join("/")
    : "#papers";
  if (location.hash !== href) history.replaceState(null, "", href);
}
function showStartingPoint(s) {
  const point = s.paper.starting_point;
  if (!point || !["argument", "trace", "core", "history", "review"].includes(t.tab)) return;
  const section = details("Starting point · " + (point.document_date || "Date unknown"));
  section.className = "startingPoint";
  for (const [k, label, when] of [
    ["document", "Document", "document_date"],
    ["decisions", "Research decisions", "decision_date"],
    ["pending", "Still to verify", "pending_date"],
  ]) {
    section.append(
      div(
        "startingLine",
        div("", small(label), p(point[when] || "Date unknown", "muted")),
        p(point[k] || "Unknown"),
      ),
    );
  }
  section.append(
    small(
      "Recorded at setup. Check History for later edits and Technical review for actual confirmations.",
    ),
  );
  section.open = t.tab === "argument";
  $("#main").querySelector(".pageHeading")?.after(section);
}
function redraw(reset = true) {
  document.body.classList.remove("showNav");
  if (reset) document.body.classList.remove("showPanel");
  document.body.classList.toggle("withPaper", !!t.s);
  document.body.classList.toggle("withDetail", !!t.s && t.panel);
  $("#main").replaceChildren();
  $("#detail").replaceChildren();
  rail();
  header();
  if (!t.s) home();
  else {
    views[t.tab]();
    showStartingPoint(t.s);
    if (t.s.file_changes?.length)
      $("#main").prepend(
        callout(
          "A linked file differs from the saved version. Preserve the external change and reconcile it before saving or confirming. " +
            t.s.file_changes.join(", "),
          "warn",
        ),
      );
    if (t.ref) views.details();
  }
  if (reset) {
    $("#main").scrollTop = 0;
    $("#detail").scrollTop = 0;
  }
  route();
}
function panel(mode) {
  t.inspector = mode;
  t.panel = true;
  document.body.classList.add("withDetail");
  views.details();
}
function hideDetail() {
  t.panel = !mobile() ? false : t.panel;
  document.body.classList.remove("showPanel");
  document.body.classList.toggle("withDetail", !!t.s && t.panel);
}
function select(ref, keepMode = false) {
  if (!t.s?.nodes[ref]) return;
  t.ref = ref;
  t.panel = true;
  if (!keepMode) t.inspector = "details";
  const scroll = $("#main").scrollTop;
  redraw(false);
  $("#main").scrollTop = scroll;
  $("#detail").scrollTop = 0;
  if (mobile()) document.body.classList.add("showPanel");
}
function navigate(view, ref = null) {
  if (!t.s) return;
  t.tab = view;
  if (ref && t.s.nodes[ref]) {
    t.ref = ref;
    t.inspector = "details";
    t.panel = true;
  }
  if (view === "outline" && ref) {
    t.section = "";
    t.onlyGaps = false;
  }
  if (view === "core" || view === "narratives" || view === "history") t.panel = false;
  else if (view === "argument" || view === "trace" || view === "discussion" || view === "sources")
    t.panel = true;
  redraw();
  if (view === "review")
    run(async () => {
      await loadReview();
      if (t.tab === "review") redraw(false);
    });
  if (view === "outline" && ref)
    [...document.querySelectorAll("#main [data-ref]")]
      .find((n) => n.dataset.ref === ref)
      ?.scrollIntoView({ block: "center" });
}
async function library() {
  const sequence = ++opening;
  const papers = await api("papers");
  if (sequence !== opening) return;
  t.s = null;
  t.activity = null;
  t.ref = null;
  t.papers = papers;
  redraw();
}
async function loadReview() {
  const s = t.s;
  if (!s || s.branch !== "main") {
    t.review = null;
    return;
  }
  try {
    const info = await api("review", { paper: s.paper.id, base: s.head });
    if (t.s === s) {
      t.review = info;
      if (info.checks) t.checks = info.checks;
    }
  } catch (e) {
    if (t.s === s) {
      t.review = null;
      throw e;
    }
  }
}
async function open(paper, branch = "main", tab = "argument", ref = null) {
  const sequence = ++opening;
  const [s, papers] = await Promise.all([api("read", { paper, branch }), api("papers")]);
  if (sequence !== opening) return;
  Object.assign(t, {
    s,
    papers,
    ref: Object.hasOwn(s.nodes, ref) ? ref : "question",
    panel: !["core", "narratives", "history"].includes(tab),
    tab: Object.hasOwn(tabs, tab) ? tab : "argument",
    section: "",
    compact: false,
    query: "",
    offsets: [0],
    kind: "journal",
    researcher: false,
    filter: null,
    trace: "both",
    onlyGaps: false,
    inspector: "details",
    checks: s.checks,
    review: null,
  });
  t.activity = null;
  redraw();
  if (s.paper.project) await observeActivity(true);
  if (sequence !== opening || t.s !== s) return;
  if (s.paper.project && t.tab !== "core") redraw(false);
  await loadReview();
  if (t.s === s && t.tab !== "core") redraw(false);
}
// Follow only the visible paper. A signal must never replace an open form,
// change the review selection or adopt newer source bytes.
async function observeActivity(initial = false) {
  const s = t.s;
  if (!s?.paper.project || activityRequest === s) return;
  if (
    !initial &&
    (document.hidden ||
      $("#dialog").open ||
      !Object.values(s.record.evidence).some((e) => e.origin))
  )
    return;
  activityRequest = s;
  const key = a.base();
  const state = () =>
    JSON.stringify([
      !!t.activity?.unknown,
      !!t.activity?.pending,
      t.checks?.map((c) => [c.ref, c.status]),
    ]);
  const prior = state();
  try {
    const activity = await api("activity", key);
    if (t.s !== s) return;
    const retry = t.activity?.unknown;
    t.activity = activity;
    t.checks = activity.checks;
    if (
      activity.touched.length ||
      activity.pending ||
      retry ||
      (initial && t.checks.some((c) => c.status === "unknown"))
    ) {
      const report = await api("check", key);
      if (t.s !== s) return;
      t.checks = report.sources;
    }
  } catch (e) {
    if (t.s !== s) return;
    if (e.status === 409) {
      notify("Another session saved a change. Reload the paper to review it.", true);
      return;
    }
    t.activity = { unknown: true };
  } finally {
    if (activityRequest === s) activityRequest = null;
  }
  if (initial || t.s !== s || prior === state()) return;
  if (!t.activity.unknown) await loadReview();
  if (t.s !== s) return;
  if (t.tab === "core" || t.tab === "review" || $("#dialog").open) header();
  else redraw(false);
  if (t.activity.unknown) notify("Core could not be reached. Saved sources are available locally.");
  else if (t.checks.some((c) => c.status !== "current"))
    notify("A selected source needs review. Open Selected sources to inspect it.");
}
function update(s, ref, discussion = false) {
  const old = t.s;
  t.s = s;
  t.ref = s.nodes[ref] ? ref : "question";
  t.papers = t.papers.map((p) => (p.id === s.paper.id ? s.paper : p));
  if (!discussion) t.inspector = "details";
  if (old.head !== s.head) {
    t.review = null;
    t.checks = s.checks;
  }
  if (t.section && !s.record.plan.outline.some((sec) => sec.id === t.section)) t.section = "";
  t.panel = true;
  const top = $("#main").scrollTop;
  redraw(false);
  $("#main").scrollTop = top;
  if (old.head !== s.head && s.branch === "main")
    run(async () => {
      await loadReview();
      if (t.s === s && t.tab !== "core") redraw(false);
    });
  if (discussion && mobile()) document.body.classList.add("showPanel");
}
async function recheck() {
  const s = t.s;
  notify("Checking selected sources…");
  const data = await api("check", a.base());
  if (s !== t.s) return;
  t.checks = data.sources;
  if (data.sources.length && data.sources.every((c) => c.status !== "unknown")) t.activity = null;
  await loadReview();
  if (s !== t.s) return;
  redraw(false);
  notify("Core check completed.");
}
async function reconnect() {
  try {
    t.core = await api("projects");
  } catch {
    t.core = { projects: [], offline: true };
  }
  if (!t.s) {
    redraw();
    return;
  }
  if (!t.core.offline && t.s.paper.project && (t.activity?.unknown || !t.activity))
    await observeActivity(true);
  if (!t.s) return;
  if (t.tab === "core") redraw();
  else header();
}
async function openLocation() {
  const [paper, branch, view, ref, report] = location.hash.slice(1).split("/");
  try {
    t.papers = await api("papers");
    if (paper && paper !== "papers")
      await open(paper, branch, view, ref ? decodeURIComponent(ref) : null);
    else redraw();
  } catch (e) {
    t.s = null;
    redraw();
    notify(e.message, true);
  }
  await reconnect();
  if (
    report &&
    view === "history" &&
    t.s?.paper.id === paper &&
    t.s.branch === branch &&
    !$("#dialog").open
  ) {
    const saved = t.s.history.find((v) => v.id === report && v.preservation);
    if (saved) await run(() => openReport(a, saved));
    else notify("This report is unavailable in the selected narrative.", true);
  }
}
async function start() {
  $("#notice").hidden = true;
  $("#scrim").onclick = () => document.body.classList.remove("showNav", "showPanel");
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !$("#dialog").open)
      document.body.classList.remove("showNav", "showPanel");
  });
  await openLocation();
  window.addEventListener("hashchange", () => {
    if ($("#dialog").open) {
      route();
      notify("Finish the open review before following another link.");
      return;
    }
    if (location.hash === "#papers") {
      library();
      return;
    }
    run(openLocation);
  });
  const refresh = () => run(() => observeActivity());
  document.addEventListener("visibilitychange", refresh);
  window.addEventListener("focus", refresh);
  window.setInterval(refresh, 30000);
}
run(start);
