import {
  el,
  div,
  row,
  h,
  p,
  small,
  button,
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
  stable,
  kindOf,
  objFor,
  list,
  names,
  roles,
  date,
  readable,
} from "./ui.js";
import { guidance, impactSummary } from "./impact.js";

function required(value, msg) {
  if (!value?.trim()) throw new Error(msg);
  return value.trim();
}
function lines(value) {
  return value
    .split("\n")
    .map((t) => t.trim())
    .filter(Boolean);
}
function checkGroup(title, pairs, chosen = [], withRoles = null, defaultRole = () => "context") {
  const fields = [],
    selection = div("checkList");
  for (const [value, label] of pairs) {
    const check = el("input");
    check.type = "checkbox";
    check.checked = chosen.includes(value);
    check.value = value;
    const role = withRoles ? choices(roles, withRoles[value] || defaultRole(value)) : null;
    if (role) {
      role.setAttribute("aria-label", "Role for " + label);
      role.disabled = !check.checked;
      check.onchange = () => (role.disabled = !check.checked);
    }
    fields.push([check, role]);
    selection.append(div("checkRow", el("label", "", check, el("span", "", label)), role));
  }
  return {
    controls: new Map(fields.map(([check, role]) => [check.value, { check, role }])),
    node: pairs.length ? div("field", el("span", "fieldLabel", title), selection) : null,
    values: () => {
      const active = new Set(fields.filter(([c]) => c.checked).map(([c]) => c.value));
      // The order of a source list in the form need not match its order of use.
      return [...chosen.filter((k) => active.delete(k)), ...active];
    },
    roles: () =>
      Object.fromEntries(fields.filter(([c]) => c.checked).map(([c, s]) => [c.value, s.value])),
  };
}
function options(s, kind, exclude = "") {
  return list(s, kind)
    .filter((r) => r !== exclude)
    .map((r) => [keyOf(r), s.nodes[r].label]);
}
function recordFields(container, fields, values) {
  const items = {};
  for (const [name, label, rows, placeholder, hint] of fields) {
    const value = values[name];
    const control = input(Array.isArray(value) ? value.join("\n") : value, placeholder, rows);
    items[name] = control;
    container.append(field(label, control, hint));
  }
  return () => Object.fromEntries(Object.entries(items).map(([k, v]) => [k, v.value.trim()]));
}
function renderFieldValue(value) {
  if (value === undefined || value === null || value === "") return small("None");
  return showValues(value);
}
export function comparison(
  s,
  change,
  labels = ["Current", "Proposed"],
  order = [],
  compact = false,
) {
  const block = div("compareBlock");
  // Pair an intent with its prior version, leaving actual deletions visible.
  const removed = new Map(
    change.edits
      .filter((e) => !e.after && e.ref.startsWith("intent:"))
      .map((e) => [stable(e.ref), e]),
  );
  const replacements = new Set(
    change.edits.filter((e) => !e.before && e.ref.startsWith("intent:")).map((e) => stable(e.ref)),
  );
  const edits = change.edits
    .filter((e) => e.after || !replacements.has(stable(e.ref)))
    .map((e) =>
      e.before || !removed.has(stable(e.ref))
        ? e
        : { ...e, before: removed.get(stable(e.ref)).before },
    );
  const position = new Map(order.map((k, i) => [k, i]));
  if (order.length)
    edits.sort((a, b) => (position.get(a.ref) ?? Infinity) - (position.get(b.ref) ?? Infinity));
  const afterNames = new Map(
    edits.filter((item) => item.after).map((item) => [item.ref, item.after.label]),
  );
  const earlierNames = new Map(Object.keys(s.nodes).map((k) => [stable(k), s.nodes[k].label]));
  for (const [k, v] of [...afterNames]) afterNames.set(stable(k), v);
  const name = (k, updated = false) =>
    (updated && afterNames.get(k)) || s.nodes[k]?.label || earlierNames.get(k) || k;
  if (!change.edits.length)
    block.append(p("Both plans have the same declared structure.", "muted"));
  for (const edit of edits) {
    const { ref, before, after } = edit;
    const sec = div(
      "diffSection",
      row(
        icon(glyph(ref)),
        h(4, refName(ref)),
        badge(
          !after
            ? "Removed"
            : !before
              ? "Added"
              : before.content.version && after.content.version !== before.content.version
                ? "Version " + before.content.version + " → " + after.content.version
                : "Changed",
          !after ? "amber" : "",
        ),
      ),
    );
    const label = after?.label || before?.label;
    if (label && before?.label === after?.label) sec.append(p(label, "strong"));
    const old = { ...before?.content },
      current = { ...after?.content };
    if (before && after && before.previous !== after.previous) {
      old.follows = before.previous ? name(before.previous) : "First in group";
      current.follows = after.previous ? name(after.previous, true) : "First in group";
    }
    if (
      JSON.stringify(before?.depends_on) !== JSON.stringify(after?.depends_on) &&
      before &&
      after
    ) {
      old.basis = before.depends_on.map((k) => name(k));
      current.basis = after.depends_on.map((k) => name(k, true));
    } else if (!before && after) {
      const parent = after.depends_on.find(
        (k) => k.startsWith("section:") || k.startsWith("paragraph:"),
      );
      if (parent) current.inside = name(parent, true);
    }
    for (const k of new Set([...Object.keys(old), ...Object.keys(current)])) {
      if (
        [
          "approval",
          "locks",
          "file_sha256",
          "captured_sha256",
          "path",
          "retrieved_at",
          "origin",
          "intent_id",
          ...(compact ? ["directions"] : []),
          "version",
          "id",
        ].includes(k)
      )
        continue;
      if (JSON.stringify(old[k]) === JSON.stringify(current[k])) continue;
      if (!before || !after) {
        const value = after ? current[k] : old[k];
        if (value !== null && value !== "" && !(Array.isArray(value) && !value.length))
          sec.append(div("linePair", small(readable(k)), renderFieldValue(value)));
      } else {
        sec.append(
          div(
            "diffPair",
            small(readable(k)),
            div(
              "columns",
              div("was", small(labels[0]), renderFieldValue(old[k])),
              div("will", small(labels[1]), renderFieldValue(current[k])),
            ),
          ),
        );
      }
    }
    if (before?.content.file_sha256 !== after?.content.file_sha256 && after?.content.file_sha256) {
      sec.append(div("digest", small("Selected bytes"), el("code", "", after.content.file_sha256)));
    }
    block.append(sec);
  }
  if (compact) return block;
  const affected = change.impacted_intents.length;
  block.append(
    div(
      "impactSummary",
      h(4, "Review after this change"),
      p(
        affected +
          " sentence " +
          (affected === 1 ? "intent" : "intents") +
          " in scope · " +
          change.unaffected_intents.length +
          " outside this change.",
      ),
    ),
  );
  if (change.downstream.length) {
    const group = details("Dependent items (" + change.downstream.length + ")");
    for (const k of change.downstream)
      group.append(div("impactRow", icon(glyph(k)), p(s.nodes[k]?.label || k)));
    if (change.downstream.length <= 5) group.open = true;
    block.append(group);
  }
  return block;
}
export function makeDialogs(a) {
  const { state: t } = a;
  function createPaper() {
    const project = choices(
      [["", "Local only"], ...t.core.projects.map((x) => [x.id, x.name])],
      "",
    );
    const name = input("", "Working title");
    name.maxLength = 150;
    const question = input("", "What do you want this paper to answer?", 3);
    const reader = input("", "Who needs to understand the answer?", 2);
    const startingPoint = {};
    const reference = details(
      "Working from an earlier version?",
      small(
        "Optional. Identify the material you are starting from, using its original dates. Leave unknowns blank. This reference stays with the paper across alternatives.",
      ),
    );
    for (const [name, stamp, label, hint] of [
      ["document", "document_date", "Document", "Version, file or submission reference"],
      ["decisions", "decision_date", "Research decisions", "Which choices were already settled?"],
      [
        "pending",
        "pending_date",
        "Still to verify",
        "Which changes might be missing from the document?",
      ],
    ]) {
      const note = input("", hint, 2);
      note.maxLength = 500;
      const when = input();
      when.type = "date";
      startingPoint[name] = note;
      startingPoint[stamp] = when;
      reference.append(div("pointRow", field(label, note), field(label + " date", when)));
    }
    const pickRQ = div("questionSource");
    let seed = null,
      initial = "";
    project.onchange = async () => {
      if (initial && question.value === initial) question.value = "";
      seed = null;
      initial = "";
      const id = project.value;
      pickRQ.replaceChildren();
      if (!id) return;
      pickRQ.append(small("Checking the project’s research questions…"));
      try {
        const result = await api("questions", { project: id });
        if (project.value !== id) return;
        pickRQ.replaceChildren();
        if (!result.items.length) {
          pickRQ.append(small("Start with your own question."));
          return;
        }
        const list = choices(
          [["", "Use my own question"], ...result.items.map((r) => [r.id, r.question])],
          "",
        );
        list.onchange = () => {
          const selected = result.items.find((r) => r.id === list.value);
          seed = selected ? { id: selected.id, digest: selected.digest } : null;
          if (!selected) {
            if (question.value === initial) question.value = "";
            initial = "";
            return;
          }
          if (!question.value.trim() || question.value === initial)
            question.value = selected.question;
          initial = selected.question;
        };
        pickRQ.append(
          field(
            "Start from Core",
            list,
            "Optional. This preserves the selected decision as context. You can refine the wording below." +
              (result.limited ? " Showing the first 40 map entries." : ""),
          ),
        );
      } catch {
        if (project.value === id)
          pickRQ.replaceChildren(
            small("The research map could not be read. You can still enter a question."),
          );
      }
    };
    const view = div(
      "formStack",
      field("Paper name", name),
      field(
        "Core project",
        project,
        t.core.offline
          ? "Core is offline. Reconnect before creating a linked paper."
          : "Core stays read-only. Only selected sources are captured in this paper.",
      ),
      pickRQ,
      field("Central research question", question),
      field("Intended reader", reader, "You can come back to this later."),
      reference,
    );
    dialog(
      "New paper",
      view,
      [
        submit(
          "Create paper",
          async () => {
            const s = await api("create", {
              title: required(name.value, "Name the paper."),
              question: required(question.value, "Enter a research question."),
              audience: reader.value,
              project_id: project.value || null,
              starting_point: Object.fromEntries(
                Object.entries(startingPoint).map(([k, i]) => [k, i.value]),
              ),
              seed,
            });
            closeModal();
            await a.open(s.paper.id, "main", "argument");
            notify("Paper created locally.");
          },
          "plus",
        ),
      ],
      { sub: "Start with a question. The outline can wait." },
    );
    name.focus();
  }
  function fork(version) {
    const s = t.s,
      name = input("", "e.g. Start with the counterexample");
    name.maxLength = 70;
    const from = s.history.find((x) => x.id === (version || s.head));
    dialog(
      "New narrative",
      div(
        "formStack",
        field("Name this alternative", name),
        factLine("Starting point", from ? from.label + " · " + date(from.time) : "Current plan"),
        callout(
          "Try a different question, claim or outline here. Main stays intact until you explicitly adopt an alternative.",
        ),
      ),
      [
        submit(
          "Create alternative",
          async () => {
            const copy = await api("fork", {
              ...a.base(),
              name: required(name.value, "Enter a name."),
              version: version || null,
            });
            closeModal();
            await a.open(copy.paper.id, copy.branch, "argument");
            notify("Alternative created.");
          },
          "git-branch",
        ),
      ],
    );
  }
  function factLine(label, value) {
    return div("linePair", small(label), p(value));
  }
  async function preview(cmd, { back, note = null, onSave, adopt = false } = {}) {
    const s = t.s;
    const basis = { ...a.base(), cmd, note };
    const result = await api("change", basis);
    if (s !== t.s) return;
    if (result.conflicts) {
      const fields = [];
      const list = div(
        "formStack",
        callout(
          "Both narratives changed these items. Choose each version explicitly. Independent changes on Main will be preserved.",
          "warn",
        ),
      );
      for (const conflict of result.conflicts) {
        const choice = choices(
          { "": "Choose a version", main: "Keep Main", alternative: "Use the alternative" },
          "",
        );
        fields.push([conflict.key, choice]);
        const values = (value) => (value === null ? small("Removed") : showValues(value));
        const path = conflict.path
          .filter((k) => k !== "items")
          .map(readable)
          .join(" / ");
        list.append(
          div(
            "diffSection",
            h(4, path),
            details("Common starting point", values(conflict.base)),
            div(
              "columns",
              div("was", small("Main"), values(conflict.main)),
              div("will", small("Alternative"), values(conflict.alternative)),
            ),
            field("Resolution", choice),
          ),
        );
      }
      dialog(
        "Resolve differences",
        list,
        [
          submit(
            "Preview combined plan",
            () => {
              const resolutions = Object.fromEntries(
                fields.map(([key, c]) => [
                  key,
                  required(c.value, "Choose a version for each conflict."),
                ]),
              );
              return preview(
                { ...cmd, resolutions },
                { adopt: true, back: () => preview(cmd, { back, adopt }) },
              );
            },
            "arrow-right",
          ),
        ],
        { wide: true, back },
      );
      return;
    }
    const reason = input(
      "",
      adopt ? "Why should this become Main?" : "Optional rationale for this revision",
      2,
    );
    const body = div(
      "formStack",
      impactSummary(s.nodes, result),
      comparison(s, result.change, undefined, result.order, true),
    );
    if (cmd.op === "outline") {
      const counts = ["section", "paragraph", "intent"].map(
        (k) => result.change.edits.filter((e) => !e.before && e.ref.startsWith(k + ":")).length,
      );
      body.prepend(
        p(
          "Sections added · " +
            counts[0] +
            "   |   Paragraphs · " +
            counts[1] +
            "   |   Sentence intents · " +
            counts[2],
          "strong",
        ),
      );
    }
    const issues = [
      ...new Set(
        [...result.change.changed, ...result.change.downstream].flatMap(
          (k) => result.nodes[k]?.gaps || [],
        ),
      ),
    ];
    if (issues.length)
      body.append(
        callout("Open questions can stay in the plan. " + issues.slice(0, 6).join(" "), "warn"),
        ...(issues.length > 6
          ? [
              details(
                "More open questions (" + (issues.length - 6) + ")",
                ...issues.slice(6).map((i) => p(i)),
              ),
            ]
          : []),
      );

    if (note) body.append(callout("The original comment will stay linked to this change."));
    if (adopt)
      body.append(
        callout(
          "Only the proposed differences above will update Main. Other work on Main is preserved. Earlier versions remain in History.",
        ),
      );
    const from = s.branches.find((x) => x.id === s.branch).name;
    const target = choices(
      [
        ["current", from],
        ["new", "New alternative…"],
      ],
      !adopt &&
        s.branch === "main" &&
        s.paper.starting_point &&
        ["edit", "guide", "move", "remove"].includes(cmd.op)
        ? "new"
        : "current",
    );
    const name = input("", "e.g. Compare the two measures");
    name.maxLength = 70;
    reason.maxLength = 1200;
    const nameField = field("Name this alternative", name);
    const origin = div("destination", field("Save to", target), nameField);
    const action = submit(adopt ? "Adopt as Main" : "Save change", async () => {
      if (adopt) required(reason.value, "Explain this choice.");
      const fork = !adopt && target.value === "new";
      const request = fork
        ? { ...basis, alternative: required(name.value, "Name the new alternative.") }
        : basis;
      let token = result.preview;
      if (fork) {
        // The destination belongs to the reviewed operation. Have the server
        // bind it to this exact preview without silently updating the scope.
        const fresh = await api("change", request);
        if (
          t.s !== s ||
          !action.isConnected ||
          target.value !== "new" ||
          name.value.trim() !== request.alternative
        )
          return;
        if (fresh.from_preview !== result.preview)
          throw new Error("The plan or its basis changed. Review the edit again.");
        token = fresh.preview;
      }
      const next = await api("change", { ...request, preview: token, reason: reason.value });
      closeModal();
      if (fork) await a.open(next.paper.id, next.branch, t.tab, next.focus);
      else a.update(next, next.focus);
      if (onSave) onSave(next);
      const proof = next.history[0]?.preservation;
      notify(
        (fork ? "Alternative saved. " : adopt ? "Alternative adopted. " : "Saved. ") +
          (proof
            ? proof.unchanged + " plan items unchanged. See History for the report."
            : "No prose changed."),
      );
    });
    const selectTarget = () => {
      nameField.hidden = target.value !== "new";
      if (!adopt) action.textContent = nameField.hidden ? "Save change" : "Save alternative";
    };
    target.onchange = selectTarget;
    selectTarget();
    if (!adopt) body.prepend(origin);
    body.append(field(adopt ? "Decision rationale" : "Why change this?", reason));
    dialog(adopt ? "Review adoption" : "Review plan change", body, [action], {
      wide: true,
      back,
      sub: "Save only the displayed plan change. Technical confirmation stays separate.",
    });
  }
  function edit(kind, ref = null, parent = null, note = null, defaults = {}) {
    const s = t.s;
    const obj = { ...(ref ? objFor(s, ref) : {}), ...defaults };
    const form = div("formStack");
    let fields = [],
      groups = {},
      destination = null,
      termRole = null,
      questionSource = null,
      direction = null;
    if (kind === "question")
      fields = [
        ["question", "Central research question", 3],
        ["audience", "Intended reader", 2],
        ["thesis", "Working thesis", 3, "What do you expect to show?"],
      ];
    if (kind === "spine") {
      fields = [
        ["spine", "Narrative", 4, "How should the reader move from the question to the answer?"],
      ];
      groups.spine_claim_ids = checkGroup(
        "Claims central to this narrative",
        options(s, "claim"),
        obj.spine_claim_ids,
      );
      if (groups.spine_claim_ids.node)
        form.append(
          small(
            "Select a claim here only if changing it would put the entire argument in question. Link narrower claims to individual paragraphs.",
          ),
        );
    }
    if (kind === "claim") {
      fields = [
        ["statement", "Claim", 3, "What might this paper argue?"],
        ["condition", "Scope", 2, "Where does this hold?"],
        ["warrant", "Why does the evidence support it?", 3],
        ["uncertainty", "What remains open?", 2],
      ];
      const selected = ref
        ? s.record.plan.claim_sources[keyOf(ref)] || []
        : defaults._source
          ? [defaults._source]
          : [];
      groups.sources = checkGroup(
        "Evidence uses",
        options(s, "source"),
        selected,
        obj.relations || {},
        (k) => (roles[s.record.evidence[k].role] ? s.record.evidence[k].role : "context"),
      );
    }
    if (kind === "section")
      fields = [
        ["title", "Section title"],
        ["purpose", "Section purpose", 3],
      ];
    if (kind === "paragraph") {
      if (!ref) {
        destination = choices(
          [["", "Park outside the outline"], ...options(s, "section")],
          parent || "",
        );
        form.append(field("Section", destination));
      }
      fields = [
        ["purpose", "Paragraph purpose", 2, "What job does this paragraph do?"],
        ["reader_question", "Reader’s question", 2],
        ["takeaway", "Takeaway", 2],
        ["entry", "What is already clear?", 2],
        ["exit", "What comes next?", 2],
        ["owner", "Owner", 0, s.record.owner],
      ];
      groups.claim_ids = checkGroup("Claims", options(s, "claim"), obj.claim_ids);
      groups.requires_paragraphs = checkGroup(
        "Requires an earlier paragraph",
        options(s, "paragraph", ref),
        obj.requires_paragraphs,
      );
    }
    if (kind === "intent") {
      if (!ref) {
        destination = choices(options(s, "paragraph"), parent);
        form.append(field("Paragraph", destination));
      }
      fields = [
        ["text", "Sentence function", 3, "Describe the purpose of one sentence."],
        ["non_claim_reason", "If this is a transition, what does it connect?", 2],
      ];
      if (obj.claim_ids?.length) {
        form.append(
          details(
            "Literal claim checks (" + obj.claim_ids.length + ")",
            small(
              "These phrases belong to the revision record. A reasoning link cannot replace them.",
            ),
            ...obj.claim_ids.map((key) => p(s.record.claims[key].statement || key)),
          ),
        );
      }
      for (const [key, k, label] of [
        ["context_claim_ids", "claim", "Claims used by this sentence · meaning only"],
        ["term_lock_ids", "term", "Required terms"],
        ["evidence_use_ids", "source", "Direct evidence"],
        ["requires_intents", "intent", "Depends on these sentence intents"],
      ])
        groups[key] = checkGroup(
          label,
          options(s, k, ref).filter(([id]) => k !== "claim" || !obj.claim_ids?.includes(id)),
          obj[key],
        );
    }
    if (kind === "term")
      fields = [
        ["label", "Preferred term"],
        ["definition", "Definition", 3],
        ["variants", "Allowed variants", 3, "One per line"],
      ];
    if (kind === "source") {
      fields = [
        ["label", "Local label", 2],
        ["locator", "Source locator", 2],
        ["scope", "Scope for this paper", 3],
      ];
      if (obj.snapshot?.kind === "claim") {
        obj.use_limit = obj.snapshot.use_limit;
        fields.push(["use_limit", "Limit on use", 2, "What does the evidence permit?"]);
      }
      termRole = choices(roles, roles[obj.role] ? obj.role : "context");
    }
    const read = recordFields(form, fields, obj);
    if (kind === "question") {
      const decisions = options(s, "source").filter(
        ([key]) => s.record.evidence[key].snapshot?.kind === "decision",
      );
      if (decisions.length) {
        questionSource = choices(
          [["", "No linked decision"], ...decisions],
          obj.question_source || "",
        );
        form.append(
          field(
            "Decision behind the question",
            questionSource,
            "Choose a saved Core decision or detach it for a new direction. The source remains available. Your wording stays independent.",
          ),
        );
      }
    }
    if (termRole) form.append(field("Default role on new claims", termRole));
    if (kind === "claim") {
      direction = guidance(a, s, ref, obj.directions || {}, groups.sources.controls);
      if (direction.node) form.append(direction.node);
    }
    for (const group of Object.values(groups)) if (group.node) form.append(group.node);
    if (kind === "claim" && !groups.sources.node)
      form.append(callout("You can save an open claim and link evidence later."));
    const title = (ref ? "Edit " : "Add ") + names[kind].toLowerCase();
    function fieldsAsShown() {
      const values = read();
      if (questionSource) values.question_source = questionSource.value || null;
      if (values.variants !== undefined) values.variants = lines(values.variants);
      if (termRole) values.role = termRole.value;
      for (const [key, group] of Object.entries(groups)) values[key] = group.values();
      if (groups.sources) values.relations = groups.sources.roles();
      if (direction) values.directions = direction.values();
      return values;
    }
    // Keep the original form across Back. Never write display defaults,
    // trimming or an inferred evidence role into an untouched field.
    const initial = ref ? fieldsAsShown() : {};
    const open = () =>
      dialog(
        title,
        form,
        [
          submit(
            "Review change",
            async () => {
              const values = fieldsAsShown();
              if (ref) {
                for (const key of Object.keys(initial)) {
                  if (JSON.stringify(values[key]) === JSON.stringify(initial[key]))
                    delete values[key];
                }
              }
              const cmd = ref
                ? { op: "edit", ref, values }
                : { op: "add", kind, parent: destination?.value || parent, values };
              const selected = direction?.selected();
              if (selected) {
                cmd.op = "guide";
                cmd.selection = selected;
              }
              if (kind === "spine") {
                cmd.op = "edit";
                cmd.ref = "spine";
                delete cmd.kind;
                delete cmd.parent;
              }
              await preview(cmd, { back: open, note });
            },
            "arrow-right",
          ),
        ],
        {
          wide: kind === "paragraph" || kind === "claim",
          sub: "Leave unsettled details open. Save only after inspecting the effect.",
        },
      );
    open();
  }
  function relocate(ref) {
    const s = t.s;
    const parent = s.nodes[ref].depends_on.find((k) => k.startsWith("section:"));
    const items = [["", "Outside the outline"], ...options(s, "section")].filter(
      ([id]) => id !== (parent ? keyOf(parent) : ""),
    );
    const destination = choices(items);
    dialog(
      "Move paragraph",
      div(
        "formStack",
        p(s.nodes[ref].label),
        field("Destination", destination, "The paragraph’s sentence intents stay with it."),
      ),
      [
        submit(
          "Review move",
          () =>
            preview(
              { op: "move", ref, section: destination.value || null },
              { back: () => relocate(ref) },
            ),
          "arrow-right",
        ),
      ],
    );
  }
  function discuss(ref, mode = "question") {
    const s = t.s;
    const form = div("formStack");
    const body = input(
      "",
      "Ask about evidence or impact, or record a proposal in your own words.",
      4,
    );
    body.maxLength = 8000;
    const author = input("Researcher", "Contributor");
    author.maxLength = 120;
    const channel = choices(
      {
        question: "Ask the plan",
        note: "Research note",
        collaborator: "Collaborator feedback",
        proposal: "External proposal",
      },
      mode,
    );
    const chips = div("wrap");
    for (const text of [
      "What supports this?",
      "What is missing?",
      "What depends on this?",
      "What should the reader understand?",
    ]) {
      chips.append(
        button(
          text,
          () => {
            body.value = text;
            body.focus();
          },
          "chip",
        ),
      );
    }
    const placeholder = () => {
      chips.hidden = channel.value !== "question";
      if (channel.value === "collaborator" || channel.value === "proposal") {
        if (author.value === "Researcher") author.value = "";
      } else if (!author.value) author.value = "Researcher";
    };
    channel.onchange = placeholder;
    placeholder();
    form.append(
      factLine(refName(ref), s.nodes[ref].label),
      div("columns", field("Entry type", channel), field("Author or source", author)),
      field("Message", body),
      chips,
      small(
        "Local replies follow declared links. Try “Change the purpose to …”. Use External proposal to paste a scoped JSON suggestion from a separate discussion. Open-ended notes stay in the thread.",
      ),
    );
    dialog("Discuss this item", form, [
      submit(
        "Add to discussion",
        async () => {
          const next = await api("discuss", {
            ...a.base(),
            ref,
            message: required(body.value, "Enter a message."),
            author: required(author.value, "Identify the contributor."),
            channel: channel.value,
          });
          closeModal();
          t.inspector = "discussion";
          a.update(next, ref, true);
          notify("Discussion saved.");
        },
        "message-circle",
      ),
    ]);
    body.focus();
  }
  function respond(original, ref, latest) {
    const s = t.s;
    const action = choices(
      [
        ["", "Choose how to respond"],
        ["keep", "Keep as written"],
        ["explain", "Clarify locally"],
        ["discuss", "Discuss technical meaning"],
      ],
      "",
    );
    const options = s.order.filter((k) => !["source", "exhibit", "example"].includes(kindOf(k)));
    const target = choices(
      [
        ["", "Choose a current planning item"],
        ...options.map((k) => [k, refName(k) + " · " + s.nodes[k].label]),
      ],
      options.includes(ref) ? ref : "",
    );
    const targetField = field("Where should this be addressed?", target);
    const author = input("", "Researcher");
    author.maxLength = 120;
    const why = input("", "Explain why, or name the question that remains open.", 3);
    why.maxLength = 1200;
    const prompt = p("", "muted");
    const hints = {
      keep: "This keeps the current text and records the reason.",
      explain: "Point to the sentence or paragraph that needs an explanation.",
      discuss:
        "Point to the research question, claim or structure that needs a decision. No technical decision is granted.",
    };
    action.querySelector('[value="keep"]').disabled = !ref;
    action.onchange = () => {
      targetField.hidden = !action.value || action.value === "keep";
      prompt.textContent = hints[action.value] || "";
    };
    action.onchange();
    const entry = div(
      "formStack",
      small(original.author + " · " + date(original.time)),
      p(original.message, "pre"),
      small("Original item"),
      p(original.label),
      ref &&
        s.nodes[ref].label !== original.label &&
        div("", small("Current item"), p(s.nodes[ref].label)),
      latest && div("", small("Earlier response · " + latest.author), p(latest.message, "pre")),
      field("Response", action),
      prompt,
      targetField,
      field("Researcher", author),
      field("Reason or open question", why),
    );
    const basis = a.base();
    dialog(
      "Respond to feedback",
      entry,
      [
        submit("Record response", async () => {
          if (t.s !== s) throw new Error("Reload the feedback before responding.");
          const chosen = required(action.value, "Choose a response.");
          const dest =
            chosen === "keep"
              ? ref
              : required(target.value, "Choose where to discuss this change.");
          const next = await api("respond", {
            ...basis,
            note: original.id,
            previous: latest?.id || null,
            ref: dest,
            action: chosen,
            author: required(author.value, "Identify the researcher."),
            reason: required(why.value, "Record a reason or an open question."),
          });
          closeModal();
          t.inspector = "discussion";
          a.update(next, dest, true);
          notify("Response recorded. No plan or manuscript changes.");
        }),
      ],
      { sub: "The original feedback stays in Discussion. Plan changes have a separate preview." },
    );
  }
  async function handoff(ref) {
    const packet = await api("handoff", { ...a.base(), ref });
    const box = input(JSON.stringify(packet, null, 2), "", 14);
    box.readOnly = true;
    box.className = "packet";
    dialog(
      "Review discussion context",
      div(
        "formStack",
        p(
          "Only the selected argument, its declared basis and the last eight entries on this item are included. Check this text before sharing it in a subscription session.",
        ),
        box,
      ),
      [
        submit(
          "Copy context",
          async () => {
            await navigator.clipboard.writeText(box.value);
            closeModal();
            notify("Context copied. Nothing was sent.");
          },
          "copy",
        ),
      ],
      { wide: true },
    );
  }
  function pasteOutline() {
    const example =
      "# Introduction | Explain the decision\n- Compare routes | Why do the rankings differ? | Each measure counts a different population.\n  - Identify what each route measures.\n  - Explain how the rankings can reverse.\n# Method\n- Describe the pilot.";
    const area = input("", example, 12);
    area.maxLength = 64000;
    area.className = "packet";
    const form = div(
      "formStack",
      p(
        "Start each section with #. Use a bullet for a paragraph and indent a bullet for a sentence intent. The fields after each | are optional.",
      ),
      el(
        "pre",
        "outlineSyntax",
        "# Title | Section purpose\n- Purpose | Reader’s question | Takeaway\n  - Sentence intent",
      ),
      field(
        "Outline text",
        area,
        "Up to 300 items. All sections are peers. Attach claims and sources after import.",
      ),
    );
    const open = () =>
      dialog(
        "Paste outline",
        form,
        [
          submit(
            "Review outline",
            () => {
              required(area.value, "Paste your outline.");
              return preview(
                { op: "outline", text: area.value },
                { back: open, onSave: (next) => a.navigate("outline", next.focus) },
              );
            },
            "arrow-right",
          ),
        ],
        {
          wide: true,
          sub: "Append to this narrative in one change. Existing sections stay in place.",
        },
      );
    open();
  }
  function local() {
    const content = div(
      "formStack",
      callout("This observation stays in Writer. It has no Core verification or attribution."),
    );
    const read = recordFields(
      content,
      [
        ["label", "Source name"],
        ["locator", "Where did it come from?", 2, "e.g. Lab notebook, page 17"],
        ["content", "Observation", 5],
        ["scope", "Scope of use", 2],
      ],
      {},
    );
    const open = () =>
      dialog("Local observation", content, [
        submit(
          "Review selection",
          () =>
            preview(
              { op: "local", ...read() },
              { back: open, onSave: (next) => a.navigate("sources", next.focus) },
            ),
          "arrow-right",
        ),
      ]);
    open();
  }
  return {
    createPaper,
    edit,
    relocate,
    discuss,
    respond,
    handoff,
    preview,
    fork,
    local,
    pasteOutline,
    comparison,
  };
}
