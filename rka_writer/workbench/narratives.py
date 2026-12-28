"""Three-way comparison. No guessed resolutions for divergent, ordered edits."""

from __future__ import annotations

from copy import deepcopy

from ..io_utils import dump, require, sha


def _distances(versions, head):
    pending = [(head, 0)]
    result = {}
    for ref, steps in pending:
        if not ref or ref in result:
            continue
        result[ref] = steps
        item = versions[ref]
        pending.extend(
            (item.get(link), steps + 1) for link in ("parent", "adopted_from")
        )
    return result


def common(versions, main, other):
    a, b = _distances(versions, main), _distances(versions, other)
    shared = set(a) & set(b)
    require(shared, "No common revision. Compare the plans manually.")
    return min(shared, key=lambda k: (a[k] + b[k], b[k], k))


_MISSING = object()


def _expand(record):
    r = deepcopy(record)
    # Represent list order separately from contents. Independent text edits
    # can then coexist with a reorder without silently resolving two orders.
    for obj, key, pk in ((r, "intents", "intent_id"), (r["plan"], "outline", "id")):
        values = obj[key]
        obj[key] = {
            "order": [v[pk] for v in values],
            "items": {v[pk]: v for v in values},
        }
    return r


def _include_additions(chosen, other, original):
    """Keep the chosen order and preserve new siblings from the other narrative."""
    result = list(chosen)
    original = set(original)
    for i, ref in enumerate(other):
        if ref in original or ref in result:
            continue
        following = next((k for k in other[i + 1 :] if k in result), None)
        result.insert(result.index(following) if following else len(result), ref)
    return result


def _collapse(r, current, alternative):
    for obj, key in ((r, "intents"), (r["plan"], "outline")):
        values = obj[key]
        # A delete-versus-edit decision owns the item's existence. Order is
        # resolved separately and may have come from the side that deleted it.
        order = [k for k in values["order"] if k in values["items"]]
        for side in (current, alternative):
            items = side if key == "intents" else side["plan"]
            available = [k for k in items[key]["order"] if k in values["items"]]
            order = _include_additions(order, available, ())
        values["order"] = order
        require(
            set(values["items"]) == set(values["order"])
            and len(values["items"]) == len(values["order"]),
            "The selected order omits or repeats an item. Reconcile the outline on the alternative.",
        )
        obj[key] = [values["items"][k] for k in values["order"]]
    return r


def combine(origin, current, alternative, resolutions):
    """Return the proposed merged record or only the unresolved comparisons."""
    require(isinstance(resolutions, dict), "Choose a resolution for each conflict.")
    conflicts = []
    used = set()
    first, left, right = map(_expand, (origin, current, alternative))

    def value(x):
        return None if x is _MISSING else x

    def visit(path, base, main, other):
        if main == other or other == base:
            return main
        if main == base:
            return other
        # A captured source or versioned intent is an indivisible unit.
        whole = (len(path) == 2 and path[0] == "evidence") or (
            len(path) == 3 and path[:2] == ("intents", "items")
        )
        if not whole and all(isinstance(t, dict) for t in (base, main, other)):
            output = {}
            for key in sorted(base.keys() | main.keys() | other.keys()):
                chosen = visit(
                    (*path, key), *(t.get(key, _MISSING) for t in (base, main, other))
                )
                if chosen is not _MISSING:
                    output[key] = chosen
            return output
        key = sha(dump(path))[:20]
        used.add(key)
        ordered = path in (("intents", "order"), ("plan", "outline", "order"))
        paragraphs = (
            path[:3] == ("plan", "outline", "items") and path[-1] == "paragraphs"
        )
        if ordered or paragraphs:
            # Never reintroduce a moved paragraph as if it were newly created.
            original = origin["paragraphs"] if paragraphs else base
            main, other = (
                _include_additions(main, other, original),
                _include_additions(other, main, original),
            )
            if main == other:
                used.remove(key)
                return main
        if key not in resolutions:
            conflicts.append(
                {
                    "key": key,
                    "path": list(path),
                    "base": value(base),
                    "main": value(main),
                    "alternative": value(other),
                }
            )
            return main
        require(resolutions[key] in ("main", "alternative"), "Unknown resolution.")
        return main if resolutions[key] == "main" else other

    proposed = visit((), first, left, right)
    require(
        resolutions.keys() <= used, "This resolution no longer matches the changes."
    )
    return (None if conflicts else _collapse(proposed, left, right)), conflicts
