"use strict";
// This report is disposable. Never interpret feedback, markup or paths as code.
const $ = (selector) => document.querySelector(selector);
const snapshot = JSON.parse($("#data").textContent);
function display(state, firstView = "Outline", priorSelection = null) {
  const { nodes, order, feedback, changes } = state;
  const nav = $("nav"),
    body = $("#body"),
    aside = $("aside");
  const search = $("input[type=search]"),
    review = $("input[type=checkbox]");
  const filter = $("#section"),
    depth = $("#depth");
  const refs = (kind) => order.filter((ref) => ref === kind || ref.startsWith(kind + ":"));
  const kind = (ref) => ref.split(":")[0];
  const names = {
    question: "Research question",
    spine: "Narrative",
    source: "Evidence",
    claim: "Claim",
    term: "Term",
    example: "Example",
    exhibit: "Exhibit",
    section: "Section",
    paragraph: "Paragraph",
    intent: "Sentence intent",
  };
  const byType = Object.fromEntries(Object.keys(names).map((k) => [k, refs(k)]));
  const number = (k, r) => byType[k].indexOf(r) + 1;
  const index = (r) =>
    kind(r) === "question"
      ? "Q"
      : {
          spine: "N",
          section: "§",
          paragraph: "P",
          intent: "S",
          source: "E",
          claim: "C",
          term: "T",
          example: "Ex",
          exhibit: "F",
        }[kind(r)] + number(kind(r), r);
  const short = (r) => names[kind(r)] + (["question","spine"].includes(r) ? "" : " " + number(kind(r), r));
  const labels = {
    reader_question: "Reader’s question",
    source_id: "Source",
    takeaway: "Reader’s takeaway",
    warrant: "Why this supports the claim",
    condition: "Scope condition",
    file_sha256: "Snapshot digest",
    purpose: "Purpose",
    preserve: "Keep unchanged",
    previous: "Follows",
    force: "Claim strength",
  };
  const heading = (field) =>
    labels[field] || field.replaceAll("_", " ").replace(/^./, (c) => c.toUpperCase());
  const stringify = (v) =>
    Array.isArray(v)
      ? v.map(stringify).join(", ")
      : typeof v === "object" && v !== null
        ? Object.entries(v)
            .map(([k, s]) => heading(k) + " · " + stringify(s))
            .join(" / ")
        : String(v ?? "—");
  const children = new Map(order.map((k) => [k, []]));
  for (const ref of order) for (const dep of nodes[ref].depends_on) children.get(dep).push(ref);
  const childOf = (r) => children.get(r) || [];
  const using = (r, k) => nodes[r].depends_on.filter((t) => kind(t) === k);
  const related = (r, up) => {
    const seen = new Set(),
      work = [r];
    while (work.length) {
      const next = work.pop();
      for (const t of up ? nodes[next].depends_on : childOf(next)) {
        if (!seen.has(t)) {
          seen.add(t);
          work.push(t);
        }
      }
    }
    return order.filter((t) => seen.has(t));
  };
  const { section: sections, paragraph: paragraphs, intent: intents } = byType;
  const branches = (p) => childOf(p).filter((r) => kind(r) === "intent");
  // A local counterfactual only. Node numbers and all approvals refer to the
  // original snapshot. Moving an item never changes the report's source data.
  let trial = null;
  function trialOrder() {
    const sheet = trial || paragraphs;
    const sequence = sheet.flatMap((p) => [p, ...branches(p)]);
    const rank = new Map(sequence.map((r, i) => [r, i]));
    const issues = [];
    for (const ref of sequence) {
      for (const dep of nodes[ref].depends_on) {
        if (rank.get(dep) > rank.get(ref)) issues.push([ref, dep]);
      }
    }
    return issues;
  }

  function previewOrder(box) {
    const count = trial.filter((p, i) => p !== paragraphs[i]).length;
    const row = add(box, "div", "split");
    add(row, "strong", "", "Trial order · " + count + " paragraphs moved");
    button(row, "", "Restore order", () => {
      trial = null;
      draw();
    });
    const warnings = trialOrder();
    add(
      box,
      "p",
      "dim",
      "Preview only. Labels refer to the original order. Switching stages discards this trial.",
    );
    if (!warnings.length)
      add(
        box,
        "p",
        "dim",
        "No declared prerequisite appears late. Check that transitions still make sense.",
      );
    for (const [ref, dep] of warnings) {
      add(
        box,
        "p",
        "hold",
        index(ref) + " relies on " + index(dep) + ", which now comes later. " + nodes[dep].label,
      );
    }
  }
  function moveParagraph(p, step) {
    const next = (trial || paragraphs).slice();
    const pos = next.indexOf(p),
      to = pos + step;
    [next[pos], next[to]] = [next[to], next[pos]];
    trial = next.some((key, i) => key !== paragraphs[i]) ? next : null;
    selected = p;
    aside.dataset.selection = p;
    draw();
    inspect();
    const focus = [...body.querySelectorAll(".contract")].find((b) => b.dataset.ref === p);
    focus?.focus({ preventScroll: true });
  }
  const status = (r) => {
    const n = nodes[r];
    if (feedback.some((q) => q.targets.includes(r) && ["science", "structure"].includes(q.layer)))
      return ["Feedback", "hold"];
    if (n.review?.length || n.gaps.length || (n.wording && !n.wording.current))
      return ["Review", "hold"];
    if (n.wording?.current) return ["Selected", "good"];
    if (n.decision) return ["Frozen", "good"];
    if (kind(r) === "intent") return ["Open", ""];
    if (n.content.protected) return ["Protected", ""];
    if (changes?.changed.includes(r)) return ["Changed", ""];
    return ["", ""];
  };
  const make = (tag, cls = "", text = null) => {
    const el = document.createElement(tag);
    if (cls) el.className = cls;
    if (text !== null) el.textContent = text;
    return el;
  };
  function add(parent, tag, cls, text) {
    const el = make(tag, cls, text);
    parent.append(el);
    return el;
  }
  function button(parent, cls, text, action) {
    const el = add(parent, "button", cls, text);
    el.type = "button";
    el.addEventListener("click", action);
    return el;
  }
  function detail(parent, title) {
    const el = add(parent, "details");
    add(el, "summary", "", title);
    return el;
  }
  function badge(parent, r) {
    const [text, cls] = status(r);
    if (text) add(parent, "span", "status " + cls, text);
  }
  function selectButton(parent, cls, r, text = null) {
    const el = button(parent, cls, text, () => choose(r, el));
    el.dataset.ref = r;
    el.setAttribute("aria-pressed", String(selected === r));
    return el;
  }
  function jump(parent, r) {
    if (!nodes[r]) return add(parent, "code", "", r);
    const el = selectButton(parent, "link", r);
    add(el, "small", "", short(r));
    add(el, "span", "", nodes[r].label);
    badge(el, r);
    return el;
  }
  function item(parent, r, cls = "", caption = "") {
    const el = selectButton(parent, "row " + cls, r);
    add(el, "span", "number", index(r));
    const copy = add(el, "span", "copy");
    add(copy, "span", "", nodes[r].label);
    if (caption) add(copy, "small", "", caption);
    badge(el, r);
    return el;
  }
  let tab = firstView,
    selected =
      intents.find((r) => nodes[r].review.length) ||
      intents[0] ||
      paragraphs[0] ||
      refs("claim")[0] ||
      "question";
  if (priorSelection && nodes[priorSelection]) selected = priorSelection;
  aside.dataset.selection = selected;
  let last = null;
  function choose(r, el) {
    selected = r;
    aside.dataset.selection = r;
    if (!aside.contains(el)) last = el;
    document
      .querySelectorAll("button[data-ref]")
      .forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.ref === r)));
    inspect();
    aside.scrollTop = 0;
    if (window.matchMedia("(max-width:880px)").matches) {
      aside.focus({ preventScroll: true });
      aside.scrollIntoView({ block: "start" });
    } else if (aside.contains(document.activeElement) || !el.isConnected)
      aside.focus({ preventScroll: true });
  }
  function matches(r) {
    const n = nodes[r];
    return (
      (!review.checked || status(r)[1] === "hold" || status(r)[0] === "Open") &&
      [r, n.label, JSON.stringify(n.content), n.wording?.text, n.manuscript_text]
        .join(" ")
        .toLowerCase()
        .includes(search.value.trim().toLowerCase())
    );
  }
  function pathView(prose) {
    if (sections.some((s) => childOf(s).filter((p) => kind(p) === "paragraph").length > 1)) {
      if (trial) {
        previewOrder(add(body, "div", "trial"));
      } else if (!prose) {
        const row = add(body, "div", "split trialStart");
        add(row, "small", "", "Try a different order within a section.");
        button(row, "", "Try reordering", () => {
          trial = paragraphs.slice();
          search.value = "";
          review.checked = false;
          draw();
        });
      }
    }
    if (prose) {
      if (state.manuscript_issues.length) {
        add(
          body,
          "p",
          "note hold",
          "This version did not pass the source checks. Review the annotated manuscript before reading it here.",
        );
        return;
      }
      add(
        body,
        "p",
        "dim",
        state.working
          ? "Bracketed text describes each sentence’s purpose. No wording has been selected here."
          : state.planning_only
            ? "Selected sentences in reading order. Amber text is a prior choice awaiting review."
            : "Current manuscript sentences in outline order. Check the annotated source for the actual layout.",
      );
    }
    if (changes?.wording && prose) showWordingSummary(body);
    let count = 0;
    for (const section of [...sections, null]) {
      if (filter.value && filter.value !== section) continue;
      const group = (trial || paragraphs).filter(
        (r) => (using(r, "section")[0] || null) === section,
      );
      if (!group.length && (!section || !matches(section))) continue;
      const block = make("section");
      if (section) {
        const el = selectButton(block, "sectionTitle", section);
        add(el, "span", "number", index(section));
        add(el, "span", "", nodes[section].label);
        badge(el, section);
        add(block, "p", "lead", nodes[section].content.purpose || "Section purpose is still open.");
      } else add(block, "h2", "", "Outside the outline");
      let visible = 0;
      for (const p of group) {
        const all = branches(p);
        const subset = matches(p) && !review.checked ? all : all.filter(matches);
        if (!subset.length && !matches(p) && !(section && matches(section) && !review.checked))
          continue;
        const sub = add(block, "div", prose ? "" : "branch");
        const list = subset.length || review.checked ? subset : all;
        if (prose) {
          const text = add(sub, "p", "prose");
          list.forEach((r, i) => {
            if (i) text.append(" ");
            const n = nodes[r],
              words = n.wording?.text || n.manuscript_text;
            selectButton(
              text,
              words && (!n.wording || n.wording.current) ? "" : "hold",
              r,
              words || "[" + index(r) + " · " + n.label + "]",
            );
          });
          if (!list.length) jump(sub, p);
        } else {
          item(sub, p, "contract", nodes[p].content.reader_question);
          if (trial && section && group.length > 1 && !search.value.trim() && !review.checked) {
            const controls = add(sub, "div", "moves");
            for (const [step, text] of [
              [-1, "Move up"],
              [1, "Move down"],
            ]) {
              const action = button(controls, "", text, () => moveParagraph(p, step));
              action.setAttribute("aria-label", text + " " + index(p));
              action.disabled = !group[group.indexOf(p) + step];
            }
          }
          if (
            depth.getAttribute("aria-pressed") === "true" &&
            !review.checked &&
            !search.value.trim()
          ) {
            const held = all.filter((r) => status(r)[1] === "hold").length;
            if (held)
              add(
                sub,
                "small",
                "hold",
                held +
                  (held === 1
                    ? " sentence intent needs review."
                    : " sentence intents need review."),
              );
          } else list.forEach((r) => item(sub, r, "intent"));
          if (!all.length) add(sub, "small", "dim", "No sentence intents yet.");
        }
        visible++;
      }
      if (visible || (section && matches(section))) {
        if (!group.length) add(block, "p", "dim", "No paragraphs assigned.");
        body.append(block);
        count++;
      }
    }
    if (!count)
      add(
        body,
        "p",
        "dim",
        search.value || review.checked
          ? "No matching entries."
          : "The outline is open. Explore the evidence or select the research question.",
      );
  }
  function evidenceView() {
    const groups = {
      claim: "Publication claims",
      source: "Source snapshots",
      term: "Terms",
      example: "Examples",
      exhibit: "Figures and tables",
    };
    for (const [k, title] of Object.entries(groups)) {
      const list = byType[k].filter(matches);
      if (!list.length) continue;
      const b = add(body, "section");
      add(b, "h2", "", title);
      list.forEach((r) => {
        const d = nodes[r].content;
        const caption = k === "claim" ? d.warrant : k === "term" ? d.definition : d.locator;
        item(b, r, "", caption || "");
      });
    }
  }
  function feedbackView() {
    if (!feedback.length)
      add(
        body,
        "p",
        "dim",
        state.working
          ? "Open the frozen snapshot for the current review history."
          : "No open feedback.",
      );
    for (const q of feedback) {
      const part = add(body, "section", "line");
      add(part, "p", "eyebrow", heading(q.layer) + " · " + q.event_id + " · " + q.round_id);
      add(part, "h2", "", q.summary);
      for (const s of q.sources) add(part, "small", "", s.channel + " · " + s.locator + " ");
      if (q.reason) add(part, "p", "", q.reason);
      if (q.proposal) add(part, "p", "", q.proposal);
      if (q.prior_round)
        add(
          part,
          "p",
          "note hold",
          "This request came from an earlier round. Clarify the current scope in Desk.",
        );
      if (!q.targets.length)
        add(part, "p", "note hold", "Route this feedback before treating it as an edit.");
      for (const r of q.targets) jump(part, r);
      const hits = q.affected.filter((r) => kind(r) === "intent");
      if (hits.length) {
        const more = detail(part, "Affected sentences · " + hits.length);
        hits.forEach((r) => jump(more, r));
      }
    }
    for (const trace of state.plan_edits) {
      const sec = add(body, "section");
      add(sec, "h3", "", "Plan changes linked to " + trace.event_id + " · " + trace.round_id);
      trace.linked_edits.forEach((r) => jump(sec, r));
    }
    if (state.feedback_history.length) {
      const more = detail(body, "Previous routes · " + state.feedback_history.length);
      for (const q of state.feedback_history) {
        const row = add(more, "div", "line");
        add(row, "small", "", q.event_id + " · " + q.context.round_id + " · " + heading(q.layer));
        add(row, "p", "", q.request.summary);
        add(row, "p", "dim", q.reason);
        if (q.decision)
          add(row, "p", "good", heading(q.decision.outcome) + " · " + q.decision.reason);
      }
    }
  }
  function showWordingSummary(part) {
    const info = changes.wording;
    const entries = [
      info.edits.length + (info.edits.length === 1 ? " wording change" : " wording changes"),
      info.identical.length +
        (info.identical.length === 1 ? " identical selection" : " identical selections"),
      info.under_review.length + " awaiting review",
    ];
    if (changes.unchanged_protected?.length)
      entries.push("Unchanged · " + changes.unchanged_protected.join(", "));
    add(part, "p", info.under_review.length ? "dim" : "good", entries.join(" · "));
  }
  function changesView() {
    if (changes?.wording) {
      const b = add(body, "section");
      add(b, "h2", "", "Wording decisions");
      showWordingSummary(b);
      for (const edit of changes.wording.edits) {
        jump(b, edit.ref);
        const pair = add(b, "div", "pair");
        for (const [label, text] of [
          ["Before", edit.before],
          ["Selected", edit.after],
        ]) {
          const row = add(pair, "p");
          add(row, "small", "", label);
          row.append(text ?? "No selection in this version.");
        }
      }
    }
    if (!changes) add(body, "p", "dim", "Compare rounds with map --since ROUND.");
    else {
      add(body, "h2", "", changes.from_round + " → " + state.context.round_id);
      add(
        body,
        "p",
        "dim",
        changes.changed.length +
          " plan edits · " +
          changes.direct_text_edits.length +
          " source edits · " +
          changes.impacted_intents.length +
          " affected intents · " +
          changes.unaffected_intents.length +
          " outside this change",
      );
      if (changes.manuscript_changed)
        add(
          body,
          "p",
          "note hold",
          "The selected source changed. Review its relationship to the plan.",
        );
      for (const ref of intents)
        if (changes.direct_text_edits.includes(nodes[ref].content.intent_id)) jump(body, ref);
      if (changes.rules_changed)
        add(
          body,
          "p",
          "note hold",
          "Current rules changed. Revisit technical decisions for the paper.",
        );
      if (changes.style_changed) add(body, "p", "note", "The one-line style suggestion changed.");
      for (const change of changes.protected_changes || [])
        add(
          body,
          "p",
          "note hold",
          "Protected exhibit " +
            change.id +
            " changed. " + (change.placement ? change.placement.reason + " " : "") +
            "Review the original drawing and its use separately.",
        );
      for (const edit of changes.edits) {
        const box = add(body, "div", "line");
        jump(box, edit.ref);
        const fields = (handle) => ({
          ...handle?.content,
          previous: handle?.previous,
          depends_on: handle?.depends_on,
        });
        const a = fields(edit.before),
          b = fields(edit.after);
        for (const key of new Set([...Object.keys(a), ...Object.keys(b)])) {
          if (JSON.stringify(a[key]) === JSON.stringify(b[key])) continue;
          add(box, "h4", "", heading(key));
          const pair = add(box, "div", "pair");
          for (const [title, value] of [
            ["Before", a[key]],
            ["Current", b[key]],
          ]) {
            const p = add(pair, "p");
            add(p, "small", "", title);
            p.append(stringify(value));
          }
        }
      }
      if (changes.downstream.length) {
        add(body, "h4", "", "Depends on the change");
        changes.downstream.filter((r) => nodes[r]).forEach((r) => item(body, r));
      }
      if (changes.unaffected_intents.length) {
        add(body, "h4", "", "Outside the change");
        intents
          .filter((r) => changes.unaffected_intents.includes(nodes[r].content.intent_id))
          .forEach((r) => item(body, r));
      }
    }
    if (state.open_debt.length) add(body, "h3", "", "Open reviews");
    for (const d of state.open_debt)
      add(body, "p", "note hold", d.intents.join(", ") + " · " + d.reason);
    if (state.exhibit_reviews.length) {
      const panel = detail(body, "Exhibit decisions");
      for (const d of state.exhibit_reviews)
        add(panel, "p", "", d.round_id + " · " + d.actor + " · " + d.reason);
    }
    if (state.technical_decisions.length) {
      const h = detail(body, "Technical decisions · " + state.technical_decisions.length);
      for (const d of [...state.technical_decisions].reverse()) {
        const row = add(h, "div", "line");
        add(row, "small", "", d.actor + " · " + d.context.round_id + " · " + d.outcome);
        add(row, "p", "", d.reason);
        add(
          row,
          "p",
          "dim",
          Object.keys(d.fingerprints)
            .map((k) => k.replace(/^intent:/, ""))
            .join(", "),
        );
      }
    }
  }
  function inspect() {
    const r = selected,
      n = nodes[r],
      data = n.content;
    aside.replaceChildren();
    const row = add(aside, "div", "split");
    add(row, "span", "eyebrow", short(r));
    badge(row, r);
    button(row, "back", "Back to list", () => {
      const target = last?.isConnected ? last : nav.querySelector("[aria-pressed=true]");
      target.focus({ preventScroll: true });
      target.scrollIntoView({ block: "center" });
    });
    add(aside, "h2", "", n.label);
    if (n.wording) {
      add(aside, "p", n.wording.current ? "note good" : "note hold", n.wording.text);
      add(
        aside,
        "small",
        "",
        n.wording.current ? "Selected wording" : "Prior wording retained for comparison",
      );
    } else if (n.manuscript_text) add(aside, "p", "note", n.manuscript_text);
    for (const msg of n.review || n.gaps) {
      const q = feedback.find((t) => msg === "Review Desk event " + t.event_id);
      if (q && q.targets.includes(r)) continue;
      if (q) button(aside, "link hold", q.summary, () => switchTab("Feedback", true));
      else
        add(
          aside,
          "p",
          "note hold",
          msg === "Review open reconciliation debt."
            ? "Review the changed plan before reusing this sentence."
            : msg,
        );
    }
    const targets = feedback.filter((q) => q.targets.includes(r));
    for (const q of targets) {
      add(aside, "p", "note hold", q.summary);
      button(aside, "", "Inspect feedback", () => switchTab("Feedback", true));
    }
    const info = add(aside, "dl");
    const excluded = new Set([
      "id",
      "locks",
      "approval",
      "intent_id",
      "version",
      "label",
      "text",
      "title",
      "question",
      "statement",
      "file_sha256",
      "observed",
      "snapshot",
    ]);
    for (const [k, v] of Object.entries(data)) {
      if (
        excluded.has(k) ||
        k.endsWith("_ids") ||
        k.startsWith("requires_") ||
        k === "paragraph_id" ||
        v === null ||
        v === ""
      )
        continue;
      add(info, "dt", "", heading(k));
      add(info, "dd", "", stringify(v));
    }
    if (data.observed) {
      add(aside, "h4", "", "Core snapshot");
      add(aside, "small", "", "Check for newer records in Core before using this evidence.");
      const fields = add(aside, "dl");
      for (const [key, value] of Object.entries(data.observed)) {
        if (value === null || (Array.isArray(value) && !value.length)) continue;
        const title = key === "verified" ? "Extraction verified" : heading(key);
        add(fields, "dt", "", title);
        add(fields, "dd", "", stringify(value));
      }
    }
    if (n.decision) {
      const d = state.technical_decisions.find((t) => t.id === n.decision);
      add(info, "dt", "", "Technical decision");
      add(info, "dd", "", d.actor + " · " + d.context.round_id + " · " + d.reason);
    }
    if (kind(r) === "intent") {
      const p = nodes[using(r, "paragraph")[0]].content;
      if (p.reader_question) {
        add(info, "dt", "", "Reader’s question");
        add(info, "dd", "", p.reader_question);
      }
      if (p.takeaway) {
        add(info, "dt", "", "What the reader should understand");
        add(info, "dd", "", p.takeaway);
      }
      if (n.content.requires_intents?.length) {
        add(info, "dt", "", "Read first");
        add(info, "dd", "", n.content.requires_intents.map((t) => index("intent:" + t)).join(", "));
      }
    }
    const up = related(r, true).filter((k) => k !== "question");
    const down = related(r, false);
    if (up.length) {
      add(aside, "h4", "", "How this point is supported");
      const branch = add(aside, "div", "trace");
      for (const k of [
        "question",
        "spine",
        "source",
        "claim",
        "section",
        "paragraph",
        "intent",
        "term",
        "example",
        "exhibit",
      ]) {
        const rows = up.filter((t) => kind(t) === k);
        if (!rows.length) continue;
        const step = add(branch, "div", "step");
        rows.forEach((t) => jump(step, t));
      }
    }
    if (down.length) {
      add(aside, "h4", "", "What depends on this");
      const line = add(aside, "div", "trace");
      for (const t of down) jump(line, t);
    }
    if (kind(r) === "intent" && state.style) {
      add(aside, "h4", "", "Style suggestion");
      add(aside, "p", "dim", state.style);
    }
    const more = detail(aside, "Record details");
    add(more, "p", "", r);
    if (data.file_sha256) add(more, "code", "", data.file_sha256);
    if (data.locks?.length) add(more, "p", "", stringify(data.locks));
    if (n.decision) add(more, "p", "", "Decision · " + n.decision);
    if (n.wording)
      add(more, "p", "", "Wording · " + n.wording.decision_id + " · " + n.wording.actor);
    add(more, "p", "dim", "Direct links · " + (n.depends_on.join(", ") || "none"));
  }
  function draw() {
    body.replaceChildren();
    $("#tools").hidden = ["Feedback", "Changes"].includes(tab);
    filter.hidden = sections.length < 2 || tab === "Evidence";
    depth.hidden = tab !== "Outline" || !intents.length;
    depth.disabled = review.checked || !!search.value.trim();
    nav
      .querySelectorAll("button")
      .forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.tab === tab)));
    if (tab === "Outline") pathView(false);
    if (tab === "Reading") pathView(true);
    if (tab === "Evidence") evidenceView();
    if (tab === "Feedback") feedbackView();
    if (tab === "Changes") changesView();
    if (!body.childElementCount) add(body, "p", "dim", "No matching entries.");
  }
  function switchTab(name, move = false) {
    tab = name;
    search.value = "";
    review.checked = false;
    draw();
    if (move) nav.scrollIntoView({ block: "start" });
  }
  $("#paper").textContent = state.context.paper_id;
  $("#round").textContent =
    (state.illustrative ? "Fictional example" : "Private snapshot") +
    " · " +
    state.context.round_id;
  const head = $("#heading");
  head.replaceChildren();
  nav.replaceChildren();
  search.value = "";
  review.checked = false;
  filter.replaceChildren();
  add(filter, "option", "", "All sections").value = "";
  for (const section of sections)
    add(filter, "option", "", index(section) + " " + nodes[section].label).value = section;
  filter.onchange = draw;
  depth.setAttribute("aria-pressed", "false");
  depth.onclick = () => {
    depth.setAttribute("aria-pressed", String(depth.getAttribute("aria-pressed") !== "true"));
    draw();
  };
  const line = add(head, "div", "split");
  add(
    line,
    "div",
    "eyebrow",
    sections.length +
      " sections · " +
      paragraphs.length +
      " paragraphs · " +
      intents.length +
      " sentence intents",
  );
  const buttonQuestion = button(line, "question", "Research question", () =>
    choose("question", buttonQuestion),
  );
  add(head, "h1", "", nodes.question.label);
  if(nodes.spine) jump(head,"spine");
  add(head, "p", "dim", nodes.question.content.audience || "Reader to be specified");
  if (state.working)
    add(
      head,
      "p",
      "note",
      "Exploratory plan. Wording, decisions and review history belong to frozen rounds.",
    );
  for (const name of ["Outline", "Evidence", "Reading", "Feedback", "Changes"]) {
    const b = button(
      nav,
      "",
      name + (name === "Feedback" && feedback.length ? " (" + feedback.length + ")" : ""),
      () => switchTab(name),
    );
    b.dataset.tab = name;
  }
  search.oninput = draw;
  review.onchange = draw;
  draw();
  inspect();
  aside.scrollTop = 0;
}
const stages = $("#stages");
if (snapshot.walkthrough) {
  for (const [name, stage] of [
    ["Explore", "explore"],
    ["First draft", "before"],
    ["Review", "review"],
    ["After decisions", "after"],
  ]) {
    const button = document.createElement("button");
    button.textContent = name;
    button.type = "button";
    button.setAttribute("aria-pressed", String(stage === "review"));
    button.addEventListener("click", () => {
      const tab = $("nav [aria-pressed=true]").dataset.tab;
      for (const b of stages.children) b.setAttribute("aria-pressed", String(b === button));
      display(
        stage === "review" ? snapshot : snapshot.walkthrough[stage],
        tab,
        $("aside").dataset.selection,
      );
    });
    stages.append(button);
  }
}
display(snapshot);
