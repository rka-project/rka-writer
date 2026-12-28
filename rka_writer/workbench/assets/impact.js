// One view of the same server-computed change before save and after reopening.
import {
  el,
  div,
  row,
  h,
  p,
  small,
  icon,
  badge,
  details,
  button,
  field,
  input,
  choices,
  api,
  dialog,
  refName,
  glyph,
  readable,
  date,
  short,
  list,
  keyOf,
  kindOf,
  roles,
  callout,
  showValues,
} from "./ui.js";

const actorName = (who) => (who === "pi" ? "PI" : readable(who));
const name = (nodes, ref) => nodes[ref]?.label || ref;
const stale = (v) => ["superseded", "retracted", "needs review", "contradicted"].includes(v);

export function recordDate(s, record) {
  const day = s.paper.starting_point?.document_date;
  const time = record.created_at || record.date;
  const label =
    record.date && !Number.isNaN(Date.parse(record.date)) ? date(record.date) : "Date unknown";
  if (!day || !time) return small(label);
  const after = (stamp) => {
    if (!stamp || Number.isNaN(Date.parse(stamp))) return false;
    if (/^\d{4}-\d{2}-\d{2}$/.test(stamp)) return stamp > day;
    const when = new Date(stamp);
    const calendar = [
      when.getFullYear(),
      String(when.getMonth() + 1).padStart(2, "0"),
      String(when.getDate()).padStart(2, "0"),
    ].join("-");
    return calendar > day;
  };
  const later = after(record.created_at);
  return row(
    small(label),
    (later || after(record.date)) &&
      badge(later ? "Recorded after document" : "Dated after document", "amber"),
  );
}

export function sourceStanding(info, last) {
  const block = div("sourceStanding");
  if (!info && !last) return null;
  if (info) {
    block.append(
      row(
        small("Saved record"),
        badge(readable(info.state), stale(info.state) ? "amber" : ""),
        info.attribution && small("Recorded by " + actorName(info.attribution)),
      ),
    );
    if (info.journal)
      block.append(
        row(
          small("Originating journal"),
          badge(readable(info.journal.state), stale(info.journal.state) ? "amber" : ""),
        ),
      );
    if (stale(info.journal?.state))
      block.append(
        p(
          "Check the origin before relying on this claim, even if the saved bytes match.",
          "warnText",
        ),
      );
  }
  if (last) {
    const copy = {
      current: "Matches the last read",
      changed: "Changed since capture",
      unknown: "Not verified",
    };
    block.append(
      small(
        "Saved copy · " +
          copy[last.status] +
          (last.observed_at ? " · " + date(last.observed_at) : ""),
      ),
    );
    if (last.standing && (!info || info.state !== last.standing))
      block.append(p("Latest record status · " + readable(last.standing), "warnText"));
  }
  return block;
}

function applicable(item, info) {
  return (
    item.local_note ||
    info?.kind === "decision" ||
    (info?.kind === "journal" && info.attribution === "pi")
  );
}

// A linked source and a researcher's decision can each guide many claims.
// A direction here records only the selected interpretation for this claim.
export function guidance(a, s, ref, current, excluded) {
  const rows = div("guideRows");
  const controls = new Map();
  const box = details(
    "Researcher decisions",
    small(
      "Link only the part that governs this claim. Guidance stays separate from scientific support.",
    ),
    rows,
  );
  let selection = null;
  function update() {
    const count = [...controls.values()].filter((x) => x.checked).length + Number(!!selection);
    box.querySelector("summary").textContent =
      "Researcher decisions" + (count ? " · " + count + " linked" : "");
  }
  for (const source of list(s, "source")) {
    const k = keyOf(source),
      obj = s.record.evidence[k];
    const info = s.nodes[source].standing;
    if (!applicable(obj, info) && !Object.hasOwn(current, k)) continue;
    const label = name(s.nodes, source);
    const checkbox = el("input");
    checkbox.type = "checkbox";
    checkbox.checked = Object.hasOwn(current, k);
    const area = input(current[k] || "", "Which commitment or limit applies here?", 2);
    area.setAttribute("aria-label", "How this applies · " + label);
    const uses = excluded.get(k);
    const sync = () => {
      area.hidden = !checkbox.checked;
      if (uses) {
        uses.check.disabled = checkbox.checked;
        uses.role.disabled = checkbox.checked || !uses.check.checked;
        checkbox.disabled = uses.check.checked;
      }
      update();
    };
    if (uses) uses.check.addEventListener("change", sync);
    checkbox.addEventListener("change", sync);
    controls.set(k, checkbox);
    const origin = obj.local_note ? "Local note" : readable(info?.kind);
    const summary = row(
      small(origin),
      info?.attribution && small("Recorded by " + actorName(info.attribution)),
      info && badge(readable(info.state), stale(info.state) ? "amber" : ""),
    );
    const content = div(
      "guideSource",
      summary,
      el("label", "guideLabel", checkbox, el("span", "", label)),
      small(obj.locator),
      area,
    );
    content.append(
      button(
        "Read saved record",
        async () => {
          const r = await api("source", { paper: s.paper.id, branch: s.branch, key: k });
          if (s === a.state.s && content.isConnected) {
            const earlier = content.querySelector(".savedExcerpt");
            if (earlier) earlier.remove();
            else
              content.append(
                p(
                  r.fields.chosen || r.fields.verbatim_input || r.fields.content,
                  "savedExcerpt pre",
                ),
              );
          }
        },
        "link",
        "book-open",
      ),
    );
    rows.append(content);
    sync();
  }
  const pending = div("guidePending");
  box.append(pending);
  // Browse only after an explicit request. The search page never becomes a
  // binding. The selected response is reread on preview and again on save.
  if (s.paper.project && ref) {
    const query = input("", "Find a decision, journal entry or exact ID");
    query.maxLength = 256;
    query.setAttribute("aria-label", "Search researcher input");
    const type = choices(
      [
        ["journal", "Researcher input"],
        ["decision", "Core decisions"],
      ],
      "journal",
    );
    type.setAttribute("aria-label", "Direction type");
    const results = div("guideResults");
    const search = button("Find guidance", () => find(), "compact", "search");
    let seq = 0;
    function reset() {
      seq++;
      results.replaceChildren();
      search.disabled = false;
    }
    query.oninput = type.onchange = reset;
    query.onkeydown = (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        search.click();
      }
    };
    async function find(offset = 0) {
      const request = ++seq,
        kind = type.value;
      results.replaceChildren(small("Checking this project…"));
      search.disabled = true;
      try {
        const result = await api("browse", {
          paper: s.paper.id,
          kind,
          researcher: kind === "journal",
          query: query.value.trim(),
          offset,
        });
        if (request !== seq || !results.isConnected || a.state.s !== s) return;
        results.replaceChildren(
          small(result.rows.length + " shown · " + result.scanned + " checked on these pages"),
        );
        for (const r of result.rows) {
          const known = list(s, "source").find(
            (k) =>
              s.record.evidence[keyOf(k)].origin && s.record.evidence[keyOf(k)].source_id === r.id,
          );
          const item = button(
            [
              div(
                "flex",
                row(
                  recordDate(s, r),
                  badge(readable(r.status)),
                  r.attribution && small(actorName(r.attribution)),
                  known && badge("Selected"),
                ),
                p(r.label, "itemTitle clamp2"),
                r.summary !== r.label && p(r.summary, "muted clamp2"),
              ),
              icon("chevron-right"),
            ],
            async () => {
              if (known) {
                const existing = controls.get(keyOf(known));
                if (!existing) throw new Error("Inspect this saved source before linking it.");
                existing.closest(".guideSource").scrollIntoView({ block: "center" });
                existing.focus();
                return;
              }
              const turn = ++seq;
              const inspection = await api("inspect", { paper: s.paper.id, kind, key: r.id });
              if (seq !== turn || a.state.s !== s || !results.isConnected) return;
              const record = inspection.rows.at(-1),
                fields = record.fields;
              const reading = p(fields.chosen || fields.verbatim_input || fields.content, "pre");
              const accept = button(
                "Use this direction",
                () => {
                  const scope = input("", "Only the selected part of this decision applies.", 2);
                  const locator = input(record.id, "Section or entry ID");
                  selection = { kind, key: r.id, basis: inspection.basis, scope, locator };
                  pending.replaceChildren(
                    div(
                      "guideSource",
                      row(
                        badge("Proposed link"),
                        recordDate(s, record),
                        small(actorName(record.attribution) || "Attribution unknown"),
                      ),
                      p(record.label, "strong"),
                      reading,
                      field("What applies to this claim?", scope),
                      field("Direction locator", locator),
                      button(
                        "Remove proposed link",
                        () => {
                          selection = null;
                          pending.replaceChildren();
                          update();
                        },
                        "link",
                        "x",
                      ),
                    ),
                  );
                  update();
                  results.replaceChildren();
                  scope.focus();
                },
                "compact",
                "link-2",
              );
              results.replaceChildren(
                row(
                  recordDate(s, record),
                  badge(readable(record.status)),
                  small(actorName(record.attribution) || "Attribution unknown"),
                ),
                p(record.label, "strong"),
                reading,
                stale(record.status) &&
                  callout("Historical entry. Check its successor before using it.", "warn"),
                details("Full record", showValues(fields)),
                div(
                  "wrap",
                  button("Back to matches", () => find(offset), "compact", "arrow-left"),
                  accept,
                ),
              );
            },
            "coreRecord",
          );
          results.append(item);
        }
        if (result.next !== null)
          results.append(button("Continue search", () => find(result.next), "link", "arrow-right"));
        if (!result.rows.length)
          results.append(p("Try a different keyword or look under Core decisions.", "muted"));
      } finally {
        if (seq === request) search.disabled = false;
      }
    }
    box.append(div("directionSearch", type, query, search), results);
  }
  update();
  box.open = !!Object.keys(current).length;
  return {
    node: controls.size || (s.paper.project && ref) ? box : null,
    values: () =>
      Object.fromEntries(
        [...controls.entries()]
          .filter(([, c]) => c.checked)
          .map(([key, c]) => {
            const v = c.closest(".guideSource").querySelector("textarea").value.trim();
            if (!v) throw new Error("Describe the scope of each selected direction.");
            return [key, v];
          }),
      ),
    selected: () => {
      if (!selection) return null;
      const { kind, key, basis, scope, locator } = selection;
      if (!scope.value.trim() || !locator.value.trim())
        throw new Error("Describe where this direction applies and identify its source.");
      return { kind, key, basis, scope: scope.value, locator: locator.value };
    },
  };
}

export function impactSummary(old, result, saved = false) {
  const r = result.impact,
    nodes = result.nodes;
  const label = (k) => name(nodes[k] ? nodes : old, k);
  const byKey = (k) => nodes[k] || old[k];
  const parentOf = (k) => byKey(k)?.depends_on.find((d) => d.startsWith("paragraph:"));
  const groupOf = (k) => (kindOf(k) === "intent" ? parentOf(k) || k : k);
  const touched = [...r.direct, ...r.dependent];
  const unique = new Set(
    touched.filter((k) => ["intent", "paragraph"].includes(kindOf(k))).map(groupOf),
  );
  const count = (n, label) => n + " " + label + (n === 1 ? "" : "s");
  const head = div(
    "impactHeader",
    h(3, saved ? "Saved scope" : "Scope of this change"),
    div(
      "impactCounts",
      [
        [r.direct.length, "Edited items"],
        [unique.size, "Passages in scope"],
        [result.change.unaffected_intents.length, "Intents outside scope"],
      ].map(([n, k]) => div("", el("b", "", n), small(k))),
    ),
    small(
      count(result.change.impacted_intents.length, "sentence intent") +
        " in scope. Related sentences are grouped by paragraph.",
    ),
  );
  const confirmed = Object.entries(result.confirmed || {});
  if (confirmed.length) {
    const prior = details(
      "Earlier technical confirmations (" + confirmed.length + ")",
      small(
        "Recheck these items if this change reaches Main. A saved alternative leaves Main intact.",
      ),
      ...confirmed.map(([ref, id]) => div("scopeRow", p(name(old, ref)), small(id))),
    );
    prior.open = confirmed.length <= 3;
    head.append(prior);
  }
  function location(k) {
    const key = keyOf(k).replace(/@\d+$/, "");
    if (kindOf(k) === "intent" && !/^intent-[a-f0-9]{12}/.test(key)) return key;
    if (kindOf(k) === "paragraph" && !/^paragraph-[a-f0-9]{12}/.test(key)) return key;
    return "";
  }
  const changedClaims = r.direct.filter((k) => kindOf(k) === "claim");
  function chain(k) {
    const parts = [];
    for (let next = r.parents[k]; next && parts.length < 5; next = r.parents[next])
      parts.unshift(next);
    if (parts.length && r.parents[parts[0]]) parts.unshift(null);
    return [...parts, k]
      .map((ref) => {
        if (!ref) return "…";
        if (location(ref)) return location(ref);
        if (changedClaims.length === 1 && ref === changedClaims[0]) return "Edited claim";
        return short(label(ref), 42);
      })
      .join(" → ");
  }
  function inventory(title, refs) {
    const group = details(title + " (" + refs.length + ")");
    const content = div("scopeRows");
    const render = () => {
      if (content.childElementCount || !group.open) return;
      for (const k of refs) {
        content.append(
          div(
            "scopeRow",
            row(
              icon(glyph(k), 14),
              small(refName(k)),
              location(k) && badge(location(k)),
              r.previous[k] && badge("New version"),
            ),
            p(label(k)),
          ),
        );
      }
    };
    group.append(content);
    group.ontoggle = render;

    return group;
  }
  function reading(section, v) {
    if (!v) return null;
    const {
      kind,
      recorded_by,
      recorded_at,
      locator,
      source_id,
      sha256,
      verbatim_input,
      content,
      ...fields
    } = v;
    return details(
      section,
      row(
        badge(readable(kind)),
        recorded_by && small("Recorded by " + actorName(recorded_by)),
        recorded_at && small(date(recorded_at)),
      ),
      small(locator === source_id ? locator : locator + " · " + source_id),
      verbatim_input && div("", small("Verbatim input"), p(verbatim_input, "pre")),
      content &&
        (verbatim_input ? details("Journal summary", p(content, "pre")) : p(content, "pre")),
      showValues(fields),
      small("Saved source digest"),
      el("code", "", sha256),
    );
  }
  if (r.directions.length)
    head.append(
      div(
        "decisionBasis",
        h(4, "Applicable decisions"),
        r.directions.map((d) => {
          const readings = result.direction_records?.[d.source] || {};
          const v = readings.after || readings.before;
          return div(
            "scopeRow",
            small(label(d.claim)),
            p(short(label(d.source), 135), "strong"),
            v &&
              row(
                badge(readable(v.kind)),
                v.recorded_by && small("Recorded by " + actorName(v.recorded_by)),
              ),
            d.before && d.before !== d.after && p("Earlier scope · " + d.before, "muted"),
            p(d.after || "Removed from this claim", "pre"),
            reading("Earlier record", readings.before),
            reading("Source wording", readings.after),
          );
        }),
      ),
    );
  head.append(
    small(
      "Only direct edits change the plan. Review scope follows recorded links. Check any unrecorded assumptions.",
    ),
  );
  const observations = result.observations || {};
  const issues = Object.entries(observations).filter(
    ([, v]) =>
      v.gaps?.length ||
      stale(v.standing?.state) ||
      (v.last_check && (v.last_check.status !== "current" || stale(v.last_check.standing))),
  );
  if (issues.length) {
    head.append(
      callout(
        saved
          ? "The following sources needed review when this version was saved."
          : "Some linked sources need review. You can keep this as working material.",
        "warn",
      ),
    );
    head.append(
      details(
        "Source concerns (" + issues.length + ")",
        ...issues.map(([k, v]) =>
          div(
            "scopeRow",
            p(label(k), "strong"),
            sourceStanding(v.standing, v.last_check),
            (v.last_check?.successor || v.standing?.successor) &&
              small("Successor · " + (v.last_check?.successor || v.standing?.successor)),
            ...(v.gaps || []).map((issue) => p(issue, "warnText")),
          ),
        ),
      ),
    );
  }
  if (r.evidence?.length) {
    head.append(
      details(
        "Evidence and context (" + r.evidence.length + ")",
        ...r.evidence.map((item) => {
          const rec = byKey(item.source);
          const role = item.after ? roles[item.after] || readable(item.after) : "Removed";
          const observed = observations[item.source];
          return div(
            "scopeRow",
            small(label(item.claim)),
            row(badge(role), p(label(item.source))),
            observed?.locator && small(observed.locator),
            observed?.scope && p(observed.scope, "pre"),
            observed?.use_limit && p("Limit on use · " + observed.use_limit, "pre"),
            item.before &&
              item.before !== item.after &&
              small("Previously · " + roles[item.before]),
            sourceStanding(
              observations[item.source]?.standing || rec.standing,
              observations[item.source]?.last_check,
            ),
            ...(observations[item.source]?.gaps || rec.gaps).map((s) => p(s, "warnText")),
          );
        }),
      ),
    );
  }
  head.append(inventory("Direct changes", r.direct));
  if (r.dependent.length) {
    const group = details("Review without rewriting");
    const grouped = new Map();
    for (const k of r.dependent) {
      const id = groupOf(k);
      if (!grouped.has(id)) grouped.set(id, []);
      grouped.get(id).push(k);
    }
    const n = grouped.size;
    group.querySelector("summary").textContent = "Review without rewriting (" + n + ")";
    const body = div("scopeRows");
    group.append(body);
    const draw = () => {
      if (!group.open || body.childElementCount) return;
      for (const [id, refs] of grouped) {
        const parap = kindOf(id) === "paragraph";
        const line = div(
          "scopeRow",
          row(icon(glyph(id), 14), small(refName(id)), location(id) && badge(location(id))),
          p(label(id), "strong"),
        );
        if (parap) {
          for (const k of refs)
            if (k !== id) line.append(row(location(k) && badge(location(k)), p(label(k))));
        }
        const usedAsParent = new Set(refs.map((k) => r.parents[k]));
        const paths = refs.filter((k) => !usedAsParent.has(k)).map(chain);
        line.append(
          div(
            "scopePaths",
            paths.map((path) => small(path)),
          ),
        );
        body.append(line);
      }
    };
    group.ontoggle = draw;
    head.append(group);
  }
  if (r.outside.length) head.append(inventory("Outside the declared effect", r.outside));
  if (r.protected.length) {
    head.append(
      details(
        "Protected exhibits (" + r.protected.length + ")",
        ...r.protected.map((fig) =>
          div(
            "scopeRow",
            p(fig.label, "strong"),
            fig.preserve && p(fig.preserve),
            fig.uses.length > 0 &&
              small(
                "Used by · " +
                  fig.uses.map((k) => location(k) || short(name(old, k), 60)).join(", "),
              ),
            small(
              (fig.same_bytes ? "Identical file" : "File not verified") +
                " · " +
                count(fig.uses.length, "earlier use") +
                " · " +
                (fig.retained ? "All retained" : "Check removed uses"),
            ),
            fig.file_sha256 && el("code", "", fig.file_sha256),
          ),
        ),
        small(
          "Covers the registered artwork and planning links only. Check the rendered document separately.",
        ),
      ),
    );
  }
  if (saved)
    head.append(
      details(
        "Verification details",
        small("Unchanged content, order and declared links · " + r.unchanged + " items"),
        el("code", "", r.unchanged_sha256),
        small("Exact preview"),
        el("code", "", result.receipt.preview),
        result.receipt.records?.map((digest, i) =>
          div("", small(i ? "Saved plan" : "Parent plan"), el("code", "", digest)),
        ),
      ),
    );
  return head;
}

export async function openReport(a, revision) {
  const s = a.state.s;
  const outcome = await api("report", { ...a.base(), version: revision.id });
  if (a.state.s !== s) return;
  const link = new URL(location.href);
  link.hash = [s.paper.id, s.branch, "history", "question", revision.id].join("/");
  const copy = button(
    "Copy local link",
    async () => {
      await navigator.clipboard.writeText(link.href);
      copy.textContent = "Link copied";
    },
    "compact",
    "link-2",
  );
  dialog(
    "Change report",
    div(
      "formStack",
      revision.reason && p(revision.reason, "strong"),
      outcome.original &&
        details(
          "Original feedback · " + outcome.original.author,
          p(outcome.original.message, "pre"),
          small(outcome.original.label),
        ),
      outcome.note &&
        details(
          (outcome.original ? "Researcher response · " : "Original discussion · ") +
            outcome.note.author,
          p(outcome.note.message, "pre"),
        ),
      impactSummary(outcome.before, outcome, true),
      a.dialogs.comparison(
        { nodes: outcome.before },
        outcome.change,
        ["Before", "Saved"],
        Object.keys(outcome.nodes),
        true,
      ),
    ),
    [copy],
    {
      wide: true,
      sub: "Checked against the saved parent and revision. Covers the working plan only.",
    },
  );
}
