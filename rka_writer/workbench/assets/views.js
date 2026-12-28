import {
  $,
  el,
  div,
  row,
  split,
  h,
  p,
  small,
  button,
  tool,
  icon,
  badge,
  field,
  choices,
  details,
  input,
  api,
  dialog,
  closeModal,
  submit,
  notify,
  callout,
  showValues,
  refName,
  glyph,
  keyOf,
  kindOf,
  stable,
  objFor,
  list,
  roles,
  kinds,
  date,
  short,
  readable,
  linkButton,
  empty,
  related,
  gapList,
  run,
  names,
} from "./ui.js";
import { comparison } from "./dialogs.js";
import { traceDiagram } from "./trace.js";
import { openReport, sourceStanding, impactSummary, recordDate } from "./impact.js";

export function makeViews(a) {
  const { state: t, dialogs: d } = a;
  const display = (r) => a.select(r);
  const box = () => $("#main");
  const add = (kind, parent = null, label = "Add " + kind) =>
    button(label, () => d.edit(kind, null, parent), "compact", "plus");
  const title = (name, meta = "", actions = []) =>
    div("pageHeading", div("flex", h(1, name), meta && p(meta, "muted")), div("wrap", actions));
  function openIssue(ref) {
    const s = t.s;
    if (
      t.activity?.unknown &&
      [ref, ...related(s, ref, true)].some((k) => k.startsWith("source:") && objFor(s, k).origin)
    )
      return "Unverified";
    if (
      t.checks?.some((c) => c.status !== "current" && (c.ref === ref || c.affected.includes(ref)))
    )
      return "Check source";
    if (gapList(s, ref).length || t.review?.status[ref]?.review?.length) return "Open";
    return "";
  }
  function status(ref) {
    const n = t.s.nodes[ref];
    const issue = openIssue(ref);
    if (issue) return badge(issue, "amber");
    if (t.review?.status[ref]?.decision) return badge("Confirmed", "green");
    if (n && kindOf(ref) === "exhibit" && objFor(t.s, ref).protected) return badge("Protected");
    return null;
  }
  function pick(ref, children, cls = "pick") {
    const b = button(children, () => display(ref), cls);
    b.dataset.ref = ref;
    b.setAttribute("aria-pressed", String(t.ref === ref));
    return b;
  }
  function iconEdit(ref) {
    return tool("pencil", "Edit " + refName(ref).toLowerCase(), () => d.edit(kindOf(ref), ref));
  }
  function refLine(ref, sub) {
    const n = t.s.nodes[ref];
    return pick(ref, [
      icon(glyph(ref)),
      div("flex", p(n.label, "itemTitle"), sub && small(sub)),
      status(ref),
      icon("chevron-right", 14),
    ]);
  }
  function argument() {
    const s = t.s,
      r = s.record,
      q = r.plan,
      claims = list(s, "claim");
    const head = title("Argument", "", [
      button("Compare", () => a.navigate("narratives"), "compact", "git-compare-arrows"),
      button("New narrative", () => d.fork(), "primary compact", "git-branch"),
    ]);
    const intro = div(
      "focusBox",
      split(
        row(icon("target"), small("Central research question"), status("question")),
        iconEdit("question"),
      ),
      pick("question", [h(2, q.question)], "headline"),
      q.audience && row(icon("user", 14), small(q.audience)),
      q.thesis
        ? div("thesis", small("Working thesis"), p(q.thesis))
        : button("Add a working thesis", () => d.edit("question", "question"), "link", "plus"),
    );
    if (q.question_source) {
      const ref = "source:" + q.question_source;
      intro.append(
        pick(
          ref,
          [
            icon("corner-down-right", 15),
            small("Core decision"),
            el("span", "flex clamp1", s.nodes[ref].label),
          ],
          "useLine",
        ),
      );
    }
    const narrative = q.spine
      ? div(
          "narrativeLine",
          split(row(icon("route"), h(3, "Narrative"), status("spine")), iconEdit("spine")),
          pick("spine", p(q.spine), "plainPick"),
          (q.spine_claim_ids || []).map((id) =>
            pick(
              "claim:" + id,
              [
                icon("corner-down-right", 15),
                small("Central claim"),
                el("span", "flex clamp1", r.claims[id].statement),
              ],
              "useLine",
            ),
          ),
        )
      : empty(
          "What should the reader learn first?",
          "Describe how the paper will lead from its question to an answer.",
          add("spine", null, "Add narrative"),
        );
    const body = div("claimList");
    claims.forEach((ref, i) => {
      const key = keyOf(ref),
        obj = r.claims[key],
        uses = q.claim_sources[key] || [];
      const links = list(s, "paragraph").filter((x) => s.nodes[x].depends_on.includes(ref));
      for (const target of list(s, "intent")) {
        if (!s.nodes[target].depends_on.includes(ref)) continue;
        const parent = "paragraph:" + objFor(s, target).paragraph_id;
        if (!links.includes(parent)) links.push(parent);
      }
      const panel = div(
        "claim",
        split(
          row(
            el("span", "number", "C" + (i + 1)),
            q.spine_claim_ids?.includes(key) && badge("Central"),
            status(ref),
          ),
          row(
            iconEdit(ref),
            tool("messages-square", "Discuss claim", () => d.discuss(ref)),
          ),
        ),
        pick(ref, p(obj.statement, "claimTitle"), "plainPick"),
        obj.condition && p(obj.condition, "condition"),
        obj.warrant && p(obj.warrant, "warrant"),
      );
      if (ref === t.ref) panel.classList.add("selected");
      const support = div("evidenceLines");
      for (const k of uses) {
        const role = obj.relations?.[k] || r.evidence[k]?.role;
        support.append(
          pick(
            "source:" + k,
            [
              icon("corner-down-right", 15),
              badge(roles[role] || "Source", role === "counterevidence" ? "amber" : ""),
              el("span", "flex clamp1", s.nodes["source:" + k].label),
            ],
            "useLine",
          ),
        );
      }
      for (const [k, scope] of Object.entries(obj.directions || {})) {
        support.append(
          pick(
            "source:" + k,
            [icon("book-marked", 15), badge("Decision scope"), el("span", "flex clamp1", scope)],
            "useLine",
          ),
        );
      }
      panel.append(
        support,
        split(
          button(
            uses.length ? "Edit evidence links" : "Link evidence",
            () => d.edit("claim", ref),
            "link",
            "link-2",
          ),
          links.length
            ? button(
                links.length + " paragraph" + (links.length === 1 ? "" : "s"),
                () => a.navigate("outline", links[0]),
                "link",
                "list-tree",
              )
            : button(
                "Plan a paragraph",
                () => d.edit("paragraph", null, r.plan.outline[0]?.id, null, { claim_ids: [key] }),
                "link",
                "plus",
              ),
        ),
      );
      body.append(panel);
    });
    if (!claims.length)
      body.append(
        empty(
          "No publication claims yet",
          "Inspect a source in Core or start with a tentative claim. You can select evidence later.",
          row(
            s.paper.project && button("Browse Core", () => a.navigate("core"), "", "database"),
            button("Propose a claim", () => d.edit("claim"), "", "plus"),
          ),
        ),
      );
    const section = div(
      "sectionHeading",
      row(h(2, "Publication claims"), badge(claims.length)),
      add("claim"),
    );
    box().append(head, intro, narrative, section, body);
  }
  function outline() {
    const s = t.s,
      r = s.record,
      sections = r.plan.outline;
    box().append(
      title("Outline", "", [
        button("Paste outline", d.pasteOutline, "compact", "list-tree"),
        add("section"),
        add("paragraph", sections[0]?.id),
      ]),
    );
    const select = choices(
      [
        ["", "All sections"],
        ...sections.map((x) => [x.id, x.title]),
        ["parked", "Outside the outline"],
      ],
      t.section,
    );
    select.setAttribute("aria-label", "Outline section");
    select.onchange = () => {
      t.section = select.value;
      a.redraw();
    };
    const compact = button(
      "Paragraphs only",
      () => {
        t.compact = !t.compact;
        a.redraw();
      },
      "compact " + (t.compact ? "active" : ""),
      "list",
    );
    compact.setAttribute("aria-pressed", String(t.compact));
    const issues = button(
      "Open questions",
      () => {
        t.onlyGaps = !t.onlyGaps;
        a.redraw();
      },
      "compact " + (t.onlyGaps ? "active" : ""),
      "circle-alert",
    );
    issues.setAttribute("aria-pressed", String(t.onlyGaps));
    box().append(div("filters", select, compact, issues));
    const controls = (ref, i, len) => {
      const b = div("controls");
      for (const [direction, txt] of [
        ["up", "Move up"],
        ["down", "Move down"],
      ]) {
        const btn = tool("arrow-" + direction, txt + " · " + s.nodes[ref].label, () =>
          d.preview({ op: "move", ref, direction }),
        );
        btn.disabled = direction === "up" ? i === 0 : i === len - 1;
        b.append(btn);
      }
      if (kindOf(ref) === "paragraph")
        b.append(tool("arrow-right-left", "Move to another section", () => d.relocate(ref)));
      b.append(iconEdit(ref));
      return b;
    };
    const outside = Object.keys(r.paragraphs).filter(
      (id) => !sections.some((x) => x.paragraphs.includes(id)),
    );
    const groups = [
      ...sections,
      ...(outside.length ? [{ id: null, title: "Outside the outline", paragraphs: outside }] : []),
    ];
    let count = 0;
    groups.forEach((sec, j) => {
      if (t.section && t.section !== (sec.id || "parked")) return;
      const key = "section:" + sec.id;
      const b = div("unit");
      if (sec.id)
        b.append(
          div(
            "unitHead",
            pick(
              key,
              [
                el("span", "number", "§" + (j + 1)),
                div("flex", h(2, sec.title), p(sec.purpose || "Add a section purpose", "muted")),
              ],
              "outlineTitle",
            ),
            controls(key, j, sections.length),
          ),
        );
      else b.append(row(icon("archive"), h(2, sec.title)));
      let shown = 0;
      sec.paragraphs.forEach((id, i) => {
        const ref = "paragraph:" + id,
          contract = r.paragraphs[id],
          intents = list(s, "intent").filter((k) => s.nodes[k].depends_on.includes(ref));
        if (t.onlyGaps && !openIssue(ref) && !intents.some(openIssue)) return;
        const unit = div("contract");
        if (t.ref === ref) unit.classList.add("selected");
        const pin = "P" + (list(s, "paragraph").indexOf(ref) + 1);
        const heading = pick(
          ref,
          [
            el("span", "number", pin),
            div(
              "flex",
              p(contract.purpose, "itemTitle"),
              contract.reader_question && p(contract.reader_question, "muted"),
            ),
            status(ref),
          ],
          "outlineTitle",
        );
        unit.append(
          div(
            "unitHead",
            heading,
            sec.id
              ? controls(ref, i, sec.paragraphs.length)
              : row(
                  tool("arrow-right-left", "Place in outline", () => d.relocate(ref)),
                  iconEdit(ref),
                ),
          ),
        );
        if (!t.compact) {
          if (contract.takeaway)
            unit.append(div("takeaway", small("Takeaway"), p(contract.takeaway)));
          intents.forEach((intent, k) =>
            unit.append(
              div(
                "unitHead sentence",
                pick(
                  intent,
                  [
                    el("span", "number", "S" + (k + 1)),
                    p(s.nodes[intent].label, "flex"),
                    status(intent),
                  ],
                  "outlineTitle",
                ),
                controls(intent, k, intents.length),
              ),
            ),
          );
          unit.append(button("Add intent", () => d.edit("intent", null, id), "link", "plus"));
        }
        b.append(unit);
        shown++;
      });
      if (sec.id)
        b.append(button("Add paragraph", () => d.edit("paragraph", null, sec.id), "link", "plus"));
      if (!t.onlyGaps || shown || !sec.paragraphs.length) {
        box().append(b);
        count++;
      }
    });
    if (!count)
      box().append(
        empty(
          t.onlyGaps ? "No open questions in this view" : "Start with a section",
          "Describe its job in the argument. You can then assign paragraphs and plan individual sentence functions.",
          t.onlyGaps ? null : add("section", null, "Create a section"),
        ),
      );
  }
  function graph() {
    const s = t.s;
    const look = choices(
      [
        ["both", "Both directions"],
        ["before", "What supports it"],
        ["after", "What depends on it"],
      ],
      t.trace,
    );
    look.setAttribute("aria-label", "Trace direction");
    look.onchange = () => {
      t.trace = look.value;
      a.redraw();
    };
    box().append(
      title("Trace", "Follow a link to inspect its basis or see what a change would affect.", look),
    );
    const ref = t.ref;
    const up = related(s, ref, true),
      down = related(s, ref);
    const focus = div(
      "traceFocus",
      row(icon(glyph(ref)), small(refName(ref)), status(ref)),
      h(2, s.nodes[ref].label),
      row(
        button("Discuss", () => d.discuss(ref), "compact", "messages-square"),
        ["exhibit", "example"].includes(kindOf(ref))
          ? null
          : button("Edit", () => d.edit(kindOf(ref), ref), "compact", "pencil"),
      ),
    );
    const chain = div("graphGrid");
    function side(keys, name) {
      const b = div("graphCol", row(h(3, name), badge(keys.length)));
      for (const k of [
        "question",
        "source",
        "claim",
        "spine",
        "section",
        "paragraph",
        "intent",
        "term",
        "exhibit",
        "example",
      ]) {
        const matches = keys.filter((i) => kindOf(i) === k);
        if (!matches.length) continue;
        const step = div("graphStep", small(names[k]));
        matches.forEach((i) => {
          const direct = s.nodes[ref].depends_on.includes(i) || s.nodes[i].depends_on.includes(ref);
          step.append(pick(i, [p(s.nodes[i].label), direct && small("Direct link")], "graphNode"));
        });
        b.append(step);
      }
      if (!keys.length) b.append(p("No declared links.", "muted"));
      return b;
    }
    if (t.trace !== "after") chain.append(side(up, "Basis"));
    if (t.trace !== "before") chain.append(side(down, "Affected work"));
    const diagram = traceDiagram(s, ref, up, down, t.trace, display);
    box().append(focus);
    if (diagram) box().append(diagram);
    box().append(chain);
  }
  function records() {
    const s = t.s;
    const b = box();
    const items = list(s, "source"),
      terms = list(s, "term");
    b.append(
      title("Selected sources", "", [
        button("Local observation", d.local, "compact", "plus"),
        s.paper.project && button("Check for changes", () => a.recheck(), "compact", "refresh-cw"),
        s.paper.project &&
          button("Browse Core", () => a.navigate("core"), "primary compact", "database"),
      ]),
    );
    if (t.activity?.unknown)
      b.append(
        callout(
          "Core activity is unavailable. Earlier checks describe the last successful read. You can still inspect the saved versions.",
          "warn",
        ),
      );
    if (t.activity?.pending)
      b.append(
        callout(
          "Core has more change pages. Reopen the paper to continue. Selected records have been checked directly.",
          "warn",
        ),
      );
    if (t.checks?.length) {
      const changed = t.checks.filter((c) => c.status !== "current");
      const last = date(
        t.checks
          .map((r) => r.observed_at)
          .sort()
          .at(-1),
      );
      const unchecked = items.filter(
        (k) => objFor(s, k).origin && !t.checks.some((c) => c.ref === k),
      ).length;
      b.append(
        callout(
          (changed.length
            ? changed.length +
              " source records changed or could not be verified. Saved versions have not been replaced."
            : "Selected records match the last Core read. Check scientific support separately.") +
            " Latest check · " +
            last +
            (unchecked ? " · " + unchecked + " unchecked" : ""),
          changed.length ? "warn" : "",
        ),
      );
      for (const c of changed)
        b.append(
          pick(c.ref, [
            badge(c.status, "amber"),
            el("span", "flex", c.label),
            small(c.intents.length + " intents"),
          ]),
        );
    }
    if (!items.length)
      b.append(
        empty(
          "No sources selected",
          s.paper.project
            ? "Browse Core to inspect a record and its scope before selecting it."
            : "Record an observation from your notes. To read Core, create a linked paper.",
        ),
      );
    for (const ref of items) {
      const item = objFor(s, ref);
      b.append(
        refLine(
          ref,
          [readable(item.snapshot?.kind) || "Local", roles[item.role] || item.role, item.locator]
            .filter(Boolean)
            .join(" · "),
        ),
      );
    }
    b.append(div("sectionHeading", row(h(2, "Terms"), badge(terms.length)), add("term")));
    terms.forEach((ref) => b.append(refLine(ref, objFor(s, ref).definition)));
    if (!terms.length) b.append(p("Keep labels open until their meaning is clear.", "muted"));
    for (const group of ["exhibit", "example"]) {
      const matches = list(s, group);
      if (matches.length)
        b.append(
          div("sectionHeading", h(2, group === "exhibit" ? "Figures and tables" : "Examples")),
        );
      for (const ref of matches) b.append(refLine(ref, objFor(s, ref).locator));
    }
  }
  function follow(kind, id, label) {
    if (!["journal", "claim"].includes(kind)) return null;
    const journal = kind === "journal";
    return button(
      journal ? "View claims from this journal" : "View linked observations",
      () => {
        closeModal();
        t.kind = journal ? "claim" : "observation";
        t.researcher = false;
        t.query = "";
        t.offsets = [0];
        t.filter = { kind, id, label };
        a.navigate("core");
      },
      "link",
      "network",
    );
  }
  function inspectCore(view) {
    const s = t.s,
      r = s.record,
      record = view.rows.at(-1),
      key = record.id;
    const saved = Object.keys(r.evidence).find(
      (k) => r.evidence[k].origin && r.evidence[k].source_id === key,
    );
    const existing = saved && r.evidence[saved];
    const usable =
      record.kind === "decision" || (record.kind === "journal" && record.attribution === "pi");
    const same = existing && existing.captured_sha256 === view.basis[key];
    const pickClaim = choices([["", "Keep in selected sources"], ...optionsForClaims(s)], "");
    const use = choices(
      usable && (!existing || same) ? { direction: "Decision for this claim", ...roles } : roles,
      roles[existing?.role] ? existing.role : "context",
    );
    const locator = input(
      existing?.locator || "",
      "e.g. Table 2, row B or a specific journal passage",
    );
    const scope = input(
      existing?.scope || "",
      "What does this material allow the paper to say?",
      2,
    );
    const limit = input(
      existing?.snapshot?.use_limit || "",
      "e.g. A hypothesis to test, with no claim of a completed result.",
      2,
    );
    const locs = record.fields.locators || [];
    const observation = choices(
      [
        ["", "Select a locator"],
        ...locs.map((l) => [l.id, l.label || l.relative_path || l.locator_value || l.id]),
      ],
      existing?.snapshot?.locator_id || "",
    );
    observation.onchange = () => {
      const loc = locs.find((l) => l.id === observation.value);
      if (loc)
        locator.value = [
          loc.label || loc.relative_path || loc.id,
          loc.locator_kind,
          loc.locator_value || loc.locator_start,
        ]
          .filter(Boolean)
          .join(" · ");
    };
    const content = div(
      "formStack",
      row(badge(kinds[record.kind]), badge(readable(record.status)), recordDate(s, record)),
      h(3, record.label),
      el("code", "", key),
    );
    if (record.attribution) content.append(small("Attribution · " + record.attribution));
    if (record.kind === "claim") {
      const v = view.verification;
      content.append(
        callout(
          "Extraction " +
            (record.fields.verified ? "verified" : "unverified") +
            " · evidence " +
            readable(record.fields.evidence_status) +
            " · scope " +
            readable(record.fields.scope_readiness) +
            ". These are separate judgments.",
        ),
      );
      if (!v || v.unavailable)
        content.append(
          callout(
            "Core could not supply the verification pack. Treat the evidence as unresolved.",
            "warn",
          ),
        );
      else {
        const b = details(
          "Reviewed evidence (" + v.evidence.length + ") · Warnings (" + v.warnings.length + ")",
        );
        for (const w of v.warnings) b.append(callout(w.message || w.code, "warn"));
        for (const e of v.evidence) {
          const obs = e.observation;
          b.append(
            div(
              "evidencePreview",
              row(badge(readable(e.role)), p(obs.name, "strong")),
              p(obs.summary, "pre"),
              small(
                (e.locators || []).map((l) => l.label || l.locator_value || l.id).join(", ") ||
                  "No locator",
              ),
              button(
                "Inspect observation",
                () => fetchSource("observation", obs.id),
                "link",
                "eye",
              ),
            ),
          );
        }
        if (v.contradictions?.length)
          b.append(details("Contradicting claims", showValues(v.contradictions)));
        if (v.review_flags?.length)
          b.append(details("Open review flags", showValues(v.review_flags)));
        b.open = !!(v.warnings.length || v.evidence.length);
        content.append(b);
      }
      const journal = view.rows[0];
      const origin = details(
        "Source journal · " + short(journal.label, 65),
        p(journal.fields.content, "pre"),
      );
      origin.open = ["retracted", "superseded"].includes(journal.status);
      content.append(
        div(
          "sourceStanding",
          row(
            small("Claim row"),
            badge(readable(record.fields.currentness?.state || record.status)),
          ),
          row(
            small("Source journal"),
            badge(readable(journal.status), origin.open ? "amber" : ""),
            recordDate(s, journal),
          ),
        ),
        origin,
      );
      if (origin.open)
        content.append(
          callout(
            "The originating journal is no longer current. Keep it for history and inspect the next record before relying on this claim.",
            "warn",
          ),
        );
    }
    const journal = view.rows.find((r) => r.kind === "journal");
    if (journal) {
      const matches = div("guideRows");
      const inspectMentions = async (offset = 0) => {
        const response = await api("mentions", { paper: s.paper.id, key: journal.id, offset });
        if (!matches.isConnected || t.s !== s) return;
        matches.replaceChildren(
          small(
            "Checked " +
              response.scanned +
              " entries on these pages. A mention alone cannot change the status of a source.",
          ),
        );
        for (const item of response.rows)
          matches.append(
            button(
              div(
                "flex",
                row(badge("Text reference"), recordDate(s, item)),
                p(short(item.label, 125), "strong"),
                p(item.excerpt, "pre"),
              ),
              () => fetchSource("journal", item.id),
              "coreRecord",
            ),
          );
        if (!response.rows.length)
          matches.append(p("No explicit references on these pages.", "muted"));
        if (response.next !== null)
          matches.append(
            button(
              "Search more entries",
              () => inspectMentions(response.next),
              "link",
              "arrow-right",
            ),
          );
      };
      content.append(
        button("Find mentions of this journal", () => inspectMentions(), "link", "search"),
        matches,
      );
    }
    const full = details(
      "Record and provenance",
      showValues(record.fields),
      small("Read " + date(record.retrieved_at)),
      el("code", "", record.sha256),
    );
    full.open = record.kind !== "claim";
    content.append(full);
    const links = new Map();
    for (const item of view.rows) {
      if (item.fields.superseded_by)
        links.set(item.fields.superseded_by, [item.kind, "Inspect successor"]);
      for (const id of item.fields.related_decisions || [])
        links.set(id, ["decision", "Related decision"]);
      for (const id of item.fields.related_journal || [])
        links.set(id, ["journal", "Related journal"]);
    }
    if (links.size) {
      const nav = div("guideRows");
      for (const [id, [kind, title]] of links) {
        if (typeof id !== "string" || id === key) continue;
        nav.append(
          button(title + " · " + id, () => fetchSource(kind, id), "link", "corner-down-right"),
        );
      }
      const related = details("Linked records (" + nav.childElementCount + ")", nav);
      related.open = view.rows.some((r) => !!r.fields.superseded_by);
      content.append(related);
    }
    const followLink = follow(record.kind, key, record.label);
    if (followLink) content.append(followLink);
    const scopeOfDecision = input("", "Explain which part applies to this claim.", 2);
    const guidanceField = field(
      "What applies to this claim?",
      scopeOfDecision,
      "This guides your interpretation. It provides no scientific support or technical approval.",
    );
    const locatorField = field("Exact source locator", locator);
    const scopeField = field("Scope of use", scope);
    function chooseRole() {
      const direction = use.value === "direction";
      guidanceField.hidden = !direction;
      scopeField.hidden = direction;
      locatorField.hidden = !!(direction && same);
    }
    pickClaim.onchange = () => {
      const id = pickClaim.value;
      const used = (r.plan.claim_sources?.[id] || []).includes(saved);
      const option = use.querySelector('[value="direction"]');
      if (option) {
        option.disabled = !id || used;
        use.value = option.disabled
          ? r.claims[id]?.relations?.[saved] || existing?.role || "context"
          : "direction";
        if (!existing && !locator.value) locator.value = key;
        scopeOfDecision.value = r.claims[id]?.directions?.[saved] || "";
      }
      chooseRole();
    };
    use.onchange = chooseRole;
    pickClaim.onchange();
    if (usable && existing && !same)
      content.append(
        callout(
          "This record differs from the saved copy. Review the source change separately before linking a decision.",
          "warn",
        ),
      );
    content.append(
      h(3, "Use in this paper"),
      field("Link to a publication claim", pickClaim),
      field("Role", use),
    );
    if (locs.length) content.append(field("Observation locator", observation));
    content.append(locatorField, scopeField, guidanceField);
    if (record.kind === "claim") {
      content.append(
        field(
          "Limit on use",
          limit,
          "Describe what any unassessed or incomplete evidence permits.",
        ),
      );
      content.append(
        small(
          "Selecting a claim also preserves its source journal. The verification report is checked again on save.",
        ),
      );
    }
    const open = () =>
      dialog(
        "Inspect Core record",
        content,
        [
          submit(
            existing ? "Review updated selection" : "Review selection",
            () => {
              if (use.value === "direction") {
                const id = pickClaim.value;
                if (!id) throw new Error("Select the claim that this decision guides.");
                const ref = "claim:" + id;
                const applies = scopeOfDecision.value.trim();
                if (!applies) throw new Error("Describe how the decision applies to this claim.");
                const proposal = same
                  ? {
                      op: "edit",
                      ref,
                      values: { directions: { ...r.claims[id].directions, [saved]: applies } },
                    }
                  : {
                      op: "guide",
                      ref,
                      values: {},
                      selection: {
                        kind: record.kind,
                        key,
                        basis: view.basis,
                        locator: locator.value,
                        scope: applies,
                      },
                    };
                return d.preview(proposal, {
                  back: open,
                  onSave: (next) => a.navigate("trace", next.focus),
                });
              }
              const cmd = {
                op: "bind",
                kind: record.kind,
                key,
                scope: scope.value,
                locator: locator.value,
                role: use.value,
                claim: pickClaim.value,
                observation_locator: observation.value,
                use_limit: limit.value,
                basis: view.basis,
                verification_sha256: view.verification_sha256,
              };
              return d.preview(cmd, {
                back: open,
                onSave: (next) => a.navigate("sources", next.focus),
              });
            },
            "arrow-right",
          ),
        ],
        { wide: true, sub: s.paper.project.name + " · Read-only" },
      );
    open();
  }
  function optionsForClaims(s) {
    return list(s, "claim").map((r) => [keyOf(r), s.nodes[r].label]);
  }
  async function fetchSource(kind, key, linked_claim = null) {
    const s = t.s;
    const result = await api("inspect", { paper: s.paper.id, kind, key, linked_claim });
    if (s === t.s) inspectCore(result);
  }
  function core() {
    const s = t.s;
    box().append(
      title(
        "Core library",
        s.paper.project?.name || "Local paper",
        s.paper.project && button("Refresh", () => a.redraw(), "compact", "refresh-cw"),
      ),
    );
    if (!s.paper.project) {
      box().append(
        empty(
          "No project connected",
          "Choose a Core project when you create a paper. This keeps the sources for each paper separate.",
          button("New paper", d.createPaper, "", "plus"),
        ),
      );
      return;
    }
    const tabs = div("tabs");
    const reset = (k) => {
      t.researcher = k === "researcher";
      t.kind = t.researcher ? "journal" : k;
      t.offsets = [0];
      t.filter = null;
      a.redraw();
    };
    for (const [k, label] of Object.entries({ ...kinds, researcher: "Researcher input" }))
      tabs.append(
        button(label, () => reset(k), (t.researcher ? "researcher" : t.kind) === k ? "on" : ""),
      );
    const query = input(t.query, "Find records by keyword or exact ID");
    query.maxLength = 256;
    query.setAttribute("aria-label", "Find Core records");
    const search = el(
      "form",
      "filterSearch",
      query,
      button("Search", () => go(), "", "search"),
    );
    const go = () => {
      t.query = query.value.trim();
      t.offsets = [0];
      a.redraw();
    };
    search.onsubmit = (e) => {
      e.preventDefault();
      go();
    };
    const listBox = div("coreList", p("Reading project records…", "muted"));
    box().append(tabs);
    if (t.filter) {
      const { kind, id, label } = t.filter;
      box().append(
        split(
          button(
            [
              small(kind === "journal" ? "From journal" : "For claim"),
              el("span", "clamp1", short(label, 80)),
            ],
            () => fetchSource(kind, id),
            "link",
            "network",
          ),
          button("Clear filter", () => reset(t.kind), "link", "x"),
        ),
      );
    }
    if (t.researcher)
      box().append(
        p(
          "Journal entries attributed to the PI. Inspect the exact wording and date before linking a direction.",
          "muted",
        ),
      );
    box().append(search, listBox);
    const load = async () => {
      try {
        const filter = t.filter ? { [t.filter.kind]: t.filter.id } : {};
        const result = await api("browse", {
          paper: s.paper.id,
          kind: t.kind,
          researcher: !!t.researcher,
          query: t.query,
          offset: t.offsets.at(-1),
          ...filter,
        });
        if (!listBox.isConnected) return;
        listBox.replaceChildren();
        listBox.append(
          split(
            small(
              (t.query ? "Scanned " + result.scanned + " records · " : "") +
                result.rows.length +
                " shown",
            ),
            small("Only selected records are stored."),
          ),
        );
        if (t.kind === "claim" && (t.query || !result.rows.length)) {
          listBox.append(
            div(
              "guideSuggestion",
              p("A decision or later journal may change how a claim applies."),
              div(
                "wrap",
                button("Check researcher input", () => reset("researcher"), "compact", "user"),
                button("Check decisions", () => reset("decision"), "compact", "book-marked"),
              ),
            ),
          );
        }
        for (const record of result.rows) {
          const isSelected = Object.values(s.record.evidence).some(
            (e) => e.origin && e.source_id === record.id,
          );
          const open = button(
            [
              div(
                "flex",
                row(
                  badge(
                    readable(record.status),
                    ["superseded", "retracted", "needs review", "contradicted"].includes(
                      record.status,
                    )
                      ? "amber"
                      : "",
                  ),
                  isSelected && badge("Selected", "green"),
                  record.attribution === "pi" && badge("PI"),
                  recordDate(s, record),
                ),
                p(record.label, "itemTitle clamp2"),
                record.summary !== record.label && p(record.summary, "muted clamp2"),
              ),
              icon("chevron-right"),
            ],
            () => fetchSource(record.kind, record.id, filter.claim),
            "coreRecord",
          );
          listBox.append(open);
        }
        if (!result.rows.length)
          listBox.append(
            empty(
              t.query ? "No matches on these pages" : "No records in this view",
              result.next
                ? "Search the next pages to continue."
                : "Try another record type or a different keyword.",
            ),
          );
        const prev = button(
          "Previous",
          () => {
            t.offsets.pop();
            a.redraw();
          },
          "compact",
          "arrow-left",
        );
        const next = button(
          t.query ? "Search next pages" : "Next",
          () => {
            t.offsets.push(result.next);
            a.redraw();
          },
          "compact",
          "arrow-right",
        );
        prev.disabled = t.offsets.length < 2;
        next.disabled = result.next === null;
        listBox.append(split(prev, next));
      } catch (e) {
        if (listBox.isConnected)
          listBox.replaceChildren(
            callout(e.message, "warn"),
            button("Reconnect", a.reconnect, "", "refresh-cw"),
          );
      }
    };
    run(load);
  }
  function thread(messages, allItems = false) {
    const s = t.s;
    const items = div("thread");
    const entries = new Map(s.discussion.map((m) => [m.id, m]));
    const responses = new Map(
      s.discussion.filter((m) => m.responds_to).map((m) => [m.responds_to, m]),
    );
    const responseNames = {
      keep: "Keep as written",
      explain: "Clarify locally",
      discuss: "Discuss technical meaning",
    };
    for (const m of [...messages].reverse()) {
      const ref = s.order.find((k) => stable(k) === stable(m.ref));
      const old = m.head !== s.head;
      const note = div(
        "entry",
        split(el("b", "", m.author), small(date(m.time))),
        row(
          small(
            {
              note: "Research note",
              question: "Question",
              collaborator: "Collaborator feedback",
              proposal: "External proposal",
              response: responseNames[m.action],
            }[m.channel],
          ),
          old && badge("Earlier plan"),
        ),
      );
      if (allItems)
        note.append(
          ref
            ? button(
                short(m.label, 90),
                () => {
                  t.inspector = "discussion";
                  a.select(ref, true);
                },
                "anchor",
                glyph(ref),
              )
            : small("Earlier item · " + m.label),
        );
      note.append(p(m.message, "pre"));
      if (m.responds_to) {
        const original = entries.get(m.responds_to);
        if (original)
          note.append(
            details(
              "Feedback from " + original.author,
              p(original.message, "pre"),
              small(original.label),
            ),
          );
        if (responses.get(m.responds_to) !== m) note.append(badge("Earlier response"));
      }
      if (m.reply) {
        const resp = div(
          "reply",
          row(
            icon("network", 14),
            small(m.channel === "proposal" ? "External proposal" : "From the plan"),
          ),
          p(m.reply.message, "pre"),
        );
        for (const target of m.reply.links?.slice(0, 8) || [])
          if (s.nodes[target] && target !== ref)
            resp.append(
              button(
                short(s.nodes[target].label, 110),
                () => a.select(target),
                "anchor",
                glyph(target),
              ),
            );
        note.append(resp);
      }
      const change = s.history.find((v) => v.from_note === m.id);
      if (change)
        note.append(
          small("Linked change · " + change.label + " · " + date(change.time)),
          change.preservation &&
            button("Change report", () => openReport(a, change), "link", "list-checks"),
        );
      if (m.channel === "collaborator" && m.branch === s.branch) {
        const latest = responses.get(m.id);
        if (latest)
          note.append(
            div(
              "reply",
              small(responseNames[latest.action] + " · " + latest.author),
              p(latest.message, "pre"),
              s.nodes[latest.ref] &&
                button(
                  "See review target",
                  () => a.select(latest.ref, true),
                  "link",
                  "arrow-right",
                ),
            ),
          );
        note.append(
          button(
            latest ? "Revisit response" : "Respond to feedback",
            () => d.respond(m, ref, latest),
            "compact",
            "messages-square",
          ),
        );
      } else if (
        change ||
        (m.responds_to && (m.action === "keep" || responses.get(m.responds_to) !== m))
      ) {
        // A superseded response and a decision to leave text alone have no edit action.
      } else if (ref && !old && m.reply?.proposal)
        note.append(
          button(
            "Review proposal",
            () => d.preview(m.reply.proposal, { note: m.id }),
            "compact",
            "eye",
          ),
        );
      else if (
        ref &&
        !old &&
        ["claim", "paragraph", "section", "term", "intent", "question", "spine"].includes(
          kindOf(ref),
        )
      ) {
        note.append(
          button("Propose an edit", () => d.edit(kindOf(ref), ref, null, m.id), "link", "pencil"),
        );
      }
      items.append(note);
    }
    return items;
  }
  function discussions() {
    const s = t.s;
    box().append(
      title(
        "Discussion",
        "Each entry stays with its item and version.",
        button("New entry", () => d.discuss(t.ref, "note"), "primary compact", "plus"),
      ),
    );
    if (s.discussion.length) box().append(thread(s.discussion, true));
    else
      box().append(
        empty(
          "No discussion yet",
          "Select a claim, paragraph or sentence intent to keep the conversation with that part of the plan.",
          button("Discuss the question", () => d.discuss("question"), "", "messages-square"),
        ),
      );
  }
  function detailsView() {
    const side = $("#detail"),
      s = t.s,
      ref = t.ref;
    if (!s || !ref || !s.nodes[ref]) return;
    const n = s.nodes[ref],
      kind = kindOf(ref),
      data = objFor(s, ref);
    const notes = s.discussion.filter((m) => stable(m.ref) === stable(ref));
    const down = related(s, ref),
      direct = down.filter((r) => s.nodes[r].depends_on.includes(ref));
    const card = div("detailBody");
    const editable = !["exhibit", "example"].includes(kind);
    const tabs = div(
      "tabs",
      button("Details", () => a.panel("details"), t.inspector === "details" ? "on" : ""),
      button(
        "Discussion" + (notes.length ? " (" + notes.length + ")" : ""),
        () => a.panel("discussion"),
        t.inspector === "discussion" ? "on" : "",
      ),
    );
    side.replaceChildren(split(tabs, tool("x", "Close details", a.hideDetail)), card);
    card.append(
      split(
        row(icon(glyph(ref), 15), small(refName(ref)), status(ref)),
        editable ? iconEdit(ref) : null,
      ),
      h(3, n.label),
    );
    if (t.inspector === "discussion") {
      card.append(
        div(
          "wrap",
          button("Ask or add a note", () => d.discuss(ref), "primary compact", "messages-square"),
          button("Copy context", () => d.handoff(ref), "compact", "copy"),
        ),
      );
      if (!notes.length)
        card.append(
          p(
            "Ask about sources, impact or gaps in this part of the argument. You can also record a collaborator’s words.",
            "muted",
          ),
        );
      card.append(thread(notes));
      return;
    }
    const fields = {
      question: [
        ["audience", "Reader"],
        ["thesis", "Working thesis"],
      ],
      claim: [
        ["condition", "Scope"],
        ["warrant", "Warrant"],
        ["uncertainty", "Open question"],
      ],
      paragraph: [
        ["reader_question", "Reader’s question"],
        ["takeaway", "Takeaway"],
        ["entry", "Reader already knows"],
        ["exit", "Leads to"],
        ["owner", "Owner"],
      ],
      section: [["purpose", "Purpose"]],
      intent: [
        ["version", "Version"],
        ["non_claim_reason", "Transition"],
      ],
      term: [
        ["definition", "Definition"],
        ["variants", "Allowed variants"],
      ],
      exhibit: [
        ["kind", "Type"],
        ["locator", "Locator"],
        ["preserve", "Preserve"],
      ],
      source: [
        ["role", "Default role"],
        ["scope", "Scope"],
        ["locator", "Locator"],
        ["source_id", "Record"],
        ["revision", "Revision"],
      ],
    };
    for (const [k, label] of fields[kind] || [])
      if (data[k]) card.append(div("fact", small(label), p(String(data[k]), "pre")));
    if (kind === "source") {
      if (data.local_note) card.append(callout("Local observation. No Core verification."));
      if (data.retrieved_at) card.append(small("Captured " + date(data.retrieved_at)));
      const status = t.checks?.find((c) => c.ref === ref);
      if (n.standing || status) card.append(sourceStanding(n.standing, status));
      const successor =
        status?.successor || n.standing?.successor || n.standing?.journal?.successor;
      if (data.origin && successor)
        card.append(
          button(
            "Inspect successor",
            () =>
              fetchSource(successor.startsWith("jrn_") ? "journal" : data.snapshot.kind, successor),
            "link",
            "corner-down-right",
          ),
        );
      card.append(
        div(
          "wrap",
          button(
            "Read snapshot",
            async () => {
              const v = await api("source", {
                paper: s.paper.id,
                branch: s.branch,
                key: keyOf(ref),
              });
              if (t.s === s)
                dialog(
                  "Saved source",
                  div(
                    "formStack",
                    p(v.label, "strong"),
                    showValues(v.fields),
                    v.sha256 && el("code", "", v.sha256),
                  ),
                  [],
                  {
                    wide: true,
                    sub: v.retrieved_at
                      ? "Private snapshot · " + date(v.retrieved_at)
                      : "Local observation",
                  },
                );
            },
            "compact",
            "book-open",
          ),
          data.origin &&
            button(
              "Check in Core",
              () => fetchSource(data.snapshot.kind, data.source_id),
              "compact",
              "refresh-cw",
            ),
        ),
      );
      if (data.origin) {
        const followLink = follow(data.snapshot.kind, data.source_id, data.label);
        if (followLink) card.append(followLink);
      }
      card.append(
        button(
          "Propose a claim",
          () => d.edit("claim", null, null, null, { _source: keyOf(ref) }),
          "link",
          "plus",
        ),
      );
    }
    if (kind === "paragraph")
      card.append(
        button("Add sentence intent", () => d.edit("intent", null, keyOf(ref)), "link", "plus"),
      );
    if (kind === "claim")
      card.append(
        button(
          "Add a paragraph",
          () =>
            d.edit("paragraph", null, s.record.plan.outline[0]?.id, null, {
              claim_ids: [keyOf(ref)],
            }),
          "link",
          "plus",
        ),
      );
    if (kind === "section")
      card.append(
        button("Add a paragraph", () => d.edit("paragraph", null, keyOf(ref)), "link", "plus"),
      );
    const issues = [...new Set([...gapList(s, ref), ...(t.review?.status[ref]?.review || [])])];
    if (issues.length)
      card.append(
        div(
          "checkNotes",
          h(4, "Open questions"),
          issues.map((msg) => p(msg)),
        ),
      );
    const affected = t.checks?.find(
      (x) => x.status !== "current" && (x.ref === ref || x.affected.includes(ref)),
    );
    if (affected)
      card.append(
        callout(
          "A linked source changed or is unavailable. Inspect it before confirming this item.",
          "warn",
        ),
      );
    if (n.depends_on.length) {
      const group = div("detailSection", split(h(4, "Depends on"), small(n.depends_on.length)));
      for (const k of n.depends_on) {
        const direction = kind === "claim" && kindOf(k) === "source" && data.directions?.[keyOf(k)];
        const role = kind === "claim" && kindOf(k) === "source" ? data.relations?.[keyOf(k)] : null;
        group.append(
          pick(
            k,
            [
              icon(glyph(k), 15),
              div(
                "flex",
                small(direction ? "Decision scope" : roles[role] || refName(k)),
                p(s.nodes[k].label, "clamp2"),
                direction && p(direction, "pre"),
              ),
              icon("chevron-right", 14),
            ],
            "detailLink",
          ),
        );
      }
      card.append(group);
    }
    if (down.length) {
      const section = div(
        "detailSection",
        split(
          h(4, "Affected work"),
          button("Trace", () => a.navigate("trace", ref), "link", "network"),
        ),
      );
      const passages = new Set();
      const intents = down.filter((k) => kindOf(k) === "intent");
      for (const k of down) {
        if (kindOf(k) === "paragraph") passages.add(k);
        if (kindOf(k) === "intent")
          passages.add(s.nodes[k].depends_on.find((parent) => kindOf(parent) === "paragraph") || k);
      }
      section.append(
        p(
          passages.size
            ? passages.size +
                " passage" +
                (passages.size === 1 ? "" : "s") +
                " · " +
                intents.length +
                " sentence intent" +
                (intents.length === 1 ? "" : "s")
            : down.length + " dependent items",
          "muted",
        ),
      );
      for (const k of direct.slice(0, 5)) section.append(linkButton(s, k, () => a.select(k)));
      if (direct.length > 5)
        section.append(
          button("See all " + direct.length + " links", () => a.navigate("trace", ref), "link"),
        );
      card.append(section);
    }
    const lastChanged = s.history.find((v) => v.changed?.some((k) => stable(k) === stable(ref)));
    if (lastChanged)
      card.append(
        div(
          "detailSection",
          h(4, "Last change"),
          small(lastChanged.label + " · " + date(lastChanged.time)),
          lastChanged.reason && p(lastChanged.reason),
        ),
      );
    const actions = div(
      "wrap",
      button("Discuss", () => d.discuss(ref), "compact", "messages-square"),
    );
    if (s.branch === "main")
      actions.append(button("Review", () => a.navigate("review", ref), "compact", "list-checks"));
    card.append(actions);
    if (editable && kind !== "question")
      card.append(
        button(
          "Remove from plan",
          () => d.preview({ op: "remove", ref }),
          "link danger",
          "trash-2",
        ),
      );
  }
  function organize(item, archived) {
    const action = archived ? "Archive" : "Restore";
    const reason = input(
      "",
      archived ? "What did you learn from this direction?" : "Why revisit this direction?",
      2,
    );
    reason.maxLength = 1200;
    const body = div(
      "formStack",
      h(3, item.name),
      p(
        archived
          ? "This hides the alternative from the switcher. Its plan, history and discussion will stay here. You can restore it at any time."
          : "This returns the saved alternative to the narrative switcher. It leaves Main unchanged.",
      ),
      field("Reason (optional)", reason),
    );
    dialog(action + " narrative", body, [
      submit(
        action,
        async () => {
          const updated = await api("organize", {
            ...a.base(),
            other: item.id,
            head: item.head,
            archived,
            revision: item.revision || 0,
            reason: reason.value,
          });
          closeModal();
          a.update(updated, t.ref);
          a.navigate("narratives");
        },
        archived ? "archive" : "undo-2",
      ),
    ]);
  }
  function narratives() {
    const s = t.s;
    box().append(
      title(
        "Narratives",
        "Try a different argument without changing Main.",
        button("New narrative", () => d.fork(), "primary compact", "git-branch"),
      ),
    );
    const cards = div("branchList");
    for (const x of s.branches) {
      const active = x.id === s.branch;
      const b = div(
        "branchRow",
        row(icon("git-branch"), div("flex", h(3, x.name), small(x.latest + " · " + date(x.time)))),
        div(
          "wrap",
          active
            ? badge("Current", "green")
            : button("Open", () => a.open(s.paper.id, x.id, "argument"), "compact"),
          !active && button("Compare", () => compare(x.id), "compact", "git-compare-arrows"),
          !active &&
            x.id !== "main" &&
            button("Archive", () => organize(x, true), "quiet compact", "archive"),
        ),
      );
      cards.append(b);
    }
    box().append(cards);
    if (s.archived.length) {
      const hidden = details("Archived narratives (" + s.archived.length + ")");
      hidden.append(
        div(
          "branchList",
          s.archived.map((item) =>
            div(
              "branchRow",
              div(
                "flex",
                h(3, item.name),
                small(date(item.organized)),
                item.archive_reason && p(item.archive_reason),
              ),
              button("Restore", () => organize(item, false), "compact", "undo-2"),
            ),
          ),
        ),
      );
      box().append(hidden);
    }
    if (s.branches.length < 2)
      box().append(
        empty(
          "Explore another approach",
          "Duplicate the current plan, change the question or structure, then compare both arguments side by side.",
        ),
      );
    else if (s.branch !== "main")
      box().append(
        button("Review for adoption", () => adoption(s), "primary compact", "git-compare-arrows"),
      );
  }
  async function adoption(s) {
    const branch = s.branches.find((x) => x.id === s.branch);
    await a.open(s.paper.id, "main", "narratives");
    await d.preview({ op: "adopt", other: branch.id, head: branch.head }, { adopt: true });
  }
  function summaryPlan(r, label) {
    const b = div(
      "summaryPlan",
      h(3, label),
      p(r.plan.question, "strong"),
      r.plan.thesis && p(r.plan.thesis),
      r.plan.spine && p(r.plan.spine, "muted"),
    );
    const claims = Object.values(r.claims);
    if (claims.length) b.append(h(4, "Claims"), ...claims.map((c) => p(c.statement)));
    for (const sec of r.plan.outline) {
      b.append(h(4, sec.title));
      sec.paragraphs.forEach((id) => b.append(p(r.paragraphs[id].purpose)));
    }
    return b;
  }
  async function compare(other = null, version = null) {
    const s = t.s,
      response = await api("compare", { ...a.base(), other, version });
    if (t.s !== s) return;
    const from = s.branches.find((x) => x.id === s.branch),
      to = s.branches.find((x) => x.id === other);
    const labels = [from.name, to?.name || "Earlier version"];
    const body = div(
      "formStack",
      div("columns", summaryPlan(s.record, labels[0]), summaryPlan(response.record, labels[1])),
      impactSummary(s.nodes, response),
      comparison(s, response.change, labels, response.order, true),
    );
    const buttons = [];
    if (s.branch === "main" && other && response.change.changed.length) {
      buttons.push(
        submit(
          "Review adoption",
          () =>
            d.preview(
              { op: "adopt", other, head: response.head },
              { adopt: true, back: () => compare(other) },
            ),
          "git-branch",
        ),
      );
    } else if (other === "main" && response.change.changed.length) {
      buttons.push(
        submit(
          "Review for adoption",
          async () => {
            closeModal();
            await adoption(s);
          },
          "git-branch",
        ),
      );
    } else if (version)
      buttons.push(submit("Fork from this version", () => d.fork(version), "git-branch"));
    dialog("Compare plans", body, buttons, {
      wide: true,
      sub: "The earlier version remains available. Nothing changes during comparison.",
    });
  }
  function history() {
    const s = t.s;
    box().append(title("Version history", "Recover any working version as a separate narrative."));
    s.history.forEach((v, i) => {
      const note = s.discussion.find((m) => m.id === v.from_note);
      const li = div(
        "timelineItem",
        split(row(h(3, v.label), !i && badge("Current", "green")), small(date(v.time))),
        v.reason && p(v.reason),
        note && p("Discussion · " + note.message, "muted"),
        v.changed &&
          p(
            v.impacted.length +
              " affected intents" +
              (v.preservation
                ? " · " +
                  v.preservation.unchanged +
                  " plan items unchanged · " +
                  v.preservation.protected +
                  " protected exhibits verified"
                : ""),
            "muted",
          ),
        div(
          "wrap",
          v.preservation &&
            button("Change report", () => openReport(a, v), "compact", "list-checks"),
          i
            ? button(
                "Compare with current",
                () => compare(null, v.id),
                "compact",
                "git-compare-arrows",
              )
            : null,
          button("Fork from here", () => d.fork(v.id), "compact", "git-branch"),
        ),
      );
      box().append(li);
    });
  }
  function review() {
    const s = t.s;
    box().append(
      title("Technical review", "Confirm specific research choices when they are ready."),
    );
    if (s.branch !== "main") {
      box().append(
        callout("This is an alternative. Only Main can receive technical confirmation."),
        button("Open Main", () => a.open(s.paper.id, "main", "review"), "compact", "git-branch"),
      );
      return;
    }
    const v = t.review;
    if (!v) {
      box().append(p("Loading review status…", "muted"));
      return;
    }
    if (!v.ready)
      box().append(
        div(
          "focusBox",
          h(3, "Prepare a review snapshot"),
          p(
            "Save the current version for review. This does not confirm its content or authorize drafting.",
            "muted",
          ),
          submit(
            "Create snapshot",
            async () => {
              await api("snapshot", { paper: s.paper.id, base: s.head });
              await a.loadReview();
              a.redraw();
              notify("Review snapshot saved.");
            },
            "bookmark",
          ),
        ),
      );
    if (v.ready) {
      const checks = div("checkList"),
        form = div("formStack");
      const selected = () => [...checks.querySelectorAll("input:checked")].map((n) => n.value);
      const listRef = (r, checked = false) => {
        const cb = el("input");
        cb.type = "checkbox";
        cb.value = r;
        cb.checked = checked;
        return el(
          "label",
          "checkRow",
          cb,
          div("flex", small(refName(r)), p(s.nodes[r].label)),
          status(r),
        );
      };
      for (const r of [t.ref, ...s.order.filter((k) => k !== t.ref)])
        checks.append(listRef(r, r === t.ref));
      const counter = small("");
      function count() {
        counter.textContent = selected().length + " selected · " + s.order.length + " total";
      }
      checks.onchange = count;
      count();
      const clear = button(
        "Clear selection",
        () => {
          for (const cb of checks.querySelectorAll("input")) cb.checked = false;
          count();
        },
        "link",
      );
      if (v.debt.length) {
        const items = [...new Set(v.debt.flatMap((x) => x.intents))];
        const debt = div("checkList");
        for (const k of items) {
          const cb = el("input");
          cb.type = "checkbox";
          cb.value = k;
          const match = s.order.find((r) => stable(r) === "intent:" + k);
          debt.append(el("label", "checkRow", cb, p(match ? s.nodes[match].label : k)));
        }
        form.append(
          callout(
            "Earlier work is affected. Select only the intents you have reviewed. Their technical decisions still need separate confirmation.",
            "warn",
          ),
          debt,
          button(
            "Review affected work",
            () =>
              decision(
                [...debt.querySelectorAll("input:checked")].map((n) => n.value),
                "reconcile",
              ),
            "compact",
            "eye",
          ),
        );
      }
      form.append(
        split(h(3, "Current snapshot"), small(date(s.history[0].time))),
        split(counter, clear),
        checks,
        div(
          "wrap",
          button("Review selected", () => decision(selected(), "freeze"), "primary", "list-checks"),
          button("Reopen selection", () => decision(selected(), "reopen"), "", "undo-2"),
        ),
      );
      box().append(form);
    }
    if (v.decisions?.length) {
      box().append(div("sectionHeading", h(2, "Earlier decisions")));
      for (const event of [...v.decisions].reverse()) {
        box().append(
          div(
            "timelineItem",
            split(
              row(h(4, event.actor), badge(event.outcome === "freeze" ? "Confirmed" : "Reopened")),
              small(date(event.recorded_at)),
            ),
            p(event.reason),
            small(
              Object.keys(event.fingerprints)
                .map((k) => s.nodes[k]?.label || k)
                .join(" · "),
            ),
          ),
        );
      }
    }
  }
  async function decision(targets, outcome) {
    if (!targets.length) throw new Error("Choose the items you want to review.");
    const s = t.s;
    const request = { paper: s.paper.id, base: s.head, targets, outcome };
    const v = await api("technical", request);
    if (t.s !== s) return;
    if (v.source_status?.length) {
      await a.loadReview();
      if (t.s !== s) return;
      a.redraw(false);
    }
    const action = {
      freeze: "Confirm meaning",
      reopen: "Reopen meaning",
      reconcile: "Record review",
    }[outcome];
    const content = div(
      "formStack",
      p(
        "This action covers only the selected items. No wording or Core record will be changed.",
        "muted",
      ),
    );
    for (const r of targets) {
      const node = v.nodes?.[r];
      const title =
        node?.label || s.nodes[s.order.find((x) => stable(x) === "intent:" + r)]?.label || r;
      content.append(div("reviewItem", h(4, title), node && showValues(node.content)));
    }
    for (const [k, item] of Object.entries(v.nodes || {}))
      if (!targets.includes(k))
        content.append(details("Basis · " + short(item.label, 70), showValues(item.content)));
    if (v.source_status?.length) content.append(details("Core check", showValues(v.source_status)));
    if (outcome === "reopen")
      content.append(
        callout(
          "Revisit " + v.reopen_would_affect.length + " items, including the selection.",
          "warn",
        ),
        ...v.reopen_would_affect.map((k) => p(s.nodes[k]?.label || k)),
      );
    if (v.blockers?.length) content.append(...v.blockers.map((x) => callout(x, "warn")));
    const buttons = [];
    if (outcome !== "freeze" || !v.blockers.length) {
      const actor = input("", "Researcher name"),
        reason = input("", "Why is this choice appropriate?", 2);
      content.append(field("Researcher", actor), field("Reason", reason));
      buttons.push(
        submit(action, async () => {
          await api("technical", {
            ...request,
            actor: actor.value,
            reason: reason.value,
            expected: v.expected,
          });
          closeModal();
          await a.loadReview();
          a.redraw();
          notify("Review recorded locally.");
        }),
      );
    }
    if (t.s === s) dialog(action, content, buttons, { wide: true, sub: "Main · " + s.head });
  }
  return {
    argument,
    outline,
    trace: graph,
    core,
    sources: records,
    discussion: discussions,
    narratives,
    history,
    review,
    details: detailsView,
    fetchSource,
    compare,
  };
}
