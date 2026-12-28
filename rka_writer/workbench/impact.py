"""Bounded change previews and reproducible comparisons of saved plan versions."""

from __future__ import annotations

from collections import defaultdict, deque

from ..graph import _closure, delta, project
from ..io_utils import dump, require, sha
from .edits import saved_ref


def linked_files(record, files):
    """Select by use, not by every file ever copied into the packet."""
    paths = set()
    for group in ("evidence", "exhibits"):
        for item in record.get(group, {}).values():
            path = item.get("path", "basis.md" if group == "evidence" else None)
            if path:
                paths.add(path)
    return {path: files.get(path) for path in sorted(paths)}


def _routes(nodes, changed):
    """One shortest declared explanation per dependent, deterministic in plan order."""
    uses = defaultdict(list)
    for ref, node in nodes.items():
        for key in node["depends_on"]:
            uses[key].append(ref)
    parents = {key: None for key in nodes if key in changed}
    queue = deque(parents)
    while queue:
        ref = queue.popleft()
        for child in uses[ref]:
            if child not in parents:
                parents[child] = ref
                queue.append(child)
    return parents


def _proof(nodes, refs):
    return sha(dump({k: nodes[k]["digest"] for k in refs}))


def review(before, old_files, after, new_files, *, legacy=False):
    """Record separate sets for actual edits, review-only items and the rest.

    Compare both graphs so a removed use cannot silently disappear. The proof
    covers declared content, dependencies, ordering and linked file digests.
    """
    change = delta(before, old_files, after, new_files, versioned_order=legacy)
    old = project(before, old_files, versioned_order=legacy)
    new = project(after, new_files, versioned_order=legacy)
    changed = set(change["changed"])
    upstream = _routes(old, changed)
    downstream = _routes(new, changed)
    reached = set(upstream) | set(downstream)
    require(
        reached == changed | set(change["downstream"]),
        "Impact changed. Reopen this preview.",
    )
    retained = [key for key in new if key not in changed]
    outside = [key for key in retained if key not in reached]
    require(
        _proof(old, retained) == _proof(new, retained),
        "A retained item changed. Review the plan again.",
    )
    # Keep the response proportional to the plan even on long chains.
    parents = {key: downstream.get(key, upstream.get(key)) for key in reached - changed}
    before_by_name = {saved_ref(k): k for k in old}
    order = list(new) + [key for key in old if key not in new]
    focus = [k for k in order if k in reached]
    subjects = {ref for ref in focus if ref.startswith("claim:")}
    evidence = {}
    for nodes in (old, new):
        # Include inherited guidance even on a local sentence edit. Traversing
        # from these items to their prerequisites never expands the edit set.
        # A local edit need not bring in every source ever cited by a
        # downstream paragraph. A changed source still shows its claim uses.
        basis = scope(nodes, focus if legacy else changed)
        subjects.update(ref for ref in basis if ref.startswith("claim:"))
    directions = {}
    for ref in sorted(subjects):
        for step, nodes in [("before", old), ("after", new)]:
            obj = nodes.get(ref, {}).get("content", {})
            roles = dict(obj.get("relations", {}))
            if not legacy:
                # Older plans can have uses with only a source default.
                plan = before if step == "before" else after
                for key in plan["plan"].get("claim_sources", {}).get(ref[6:], []):
                    roles.setdefault(key, plan["evidence"][key].get("role", "context"))
            for key, role in roles.items():
                use = evidence.setdefault(
                    (ref, key), {"claim": ref, "source": "source:" + key}
                )
                use[step] = role
            for key, applies in obj.get("directions", {}).items():
                item = directions.setdefault(
                    (ref, key), {"claim": ref, "source": "source:" + key}
                )
                item[step] = applies
    protected = []
    for key, fig in before.get("exhibits", {}).items():
        if not fig.get("protected"):
            continue
        ref = "exhibit:" + key
        prior = old[ref]["content"].get("file_sha256")
        current = new.get(ref, {}).get("content", {}).get("file_sha256")
        users = [r for r, obj in old.items() if ref in obj["depends_on"]]
        live = {saved_ref(r) for r, obj in new.items() if ref in obj["depends_on"]}
        protected.append(
            {
                "ref": ref,
                "label": old[ref]["label"],
                "file_sha256": prior,
                "same_bytes": bool(prior and current == prior),
                "uses": users,
                "retained": all(saved_ref(r) in live for r in users),
                "preserve": fig.get("preserve", ""),
            }
        )
    # Include a stable counterpart for an intent whose version number changed.
    counterparts = {
        k: before_by_name[saved_ref(k)]
        for k in new
        if k in changed and k not in old and saved_ref(k) in before_by_name
    }
    prior_versions = set(counterparts.values())
    report = {
        "direct": [k for k in focus if k in changed and k not in prior_versions],
        "dependent": [k for k in focus if k not in changed],
        "parents": parents,
        "previous": counterparts,
        "outside": outside,
        "unchanged": len(retained),
        "unchanged_sha256": _proof(new, retained),
        "protected": protected,
        "directions": list(directions.values()),
        "evidence": list(evidence.values()),
    }
    return change, report


def scope(nodes, targets):
    """Include exact sources upstream of any touched object."""
    return _closure(
        {ref: node["depends_on"] for ref, node in nodes.items()},
        set(targets) & nodes.keys(),
    )


def receipt(report, preview, *, revisions=None, observations=None, confirmed=None):
    proof = {
        "preview": preview,
        "scope_sha256": sha(dump(report)),
        "outside": len(report["outside"]),
        "unchanged": report["unchanged"],
        "unchanged_sha256": report["unchanged_sha256"],
        "protected": sum(
            x["same_bytes"] and x["retained"] for x in report["protected"]
        ),
    }
    if revisions is not None:
        proof["records"] = list(revisions)
        proof["basis_sha256"] = sha(dump(observations))
    if confirmed is not None:
        proof["confirmed_sha256"] = sha(dump(confirmed))
    return proof
