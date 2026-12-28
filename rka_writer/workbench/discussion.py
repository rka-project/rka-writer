"""Small, transparent discussion aids grounded strictly in the current graph.

The researcher can leave arbitrary notes in any language. Questions about
sources, dependencies and gaps use declared edges. No model is invoked.
"""

from __future__ import annotations

import re

from ..graph import _bundle, _dependents
from ..io_utils import require
from .edits import PRIMARY

ALIASES = {
    "question": {
        "question": "question",
        "research question": "question",
        "研究问题": "question",
        "问题": "question",
        "audience": "audience",
        "reader": "audience",
        "读者": "audience",
        "目标读者": "audience",
        "thesis": "thesis",
        "核心论点": "thesis",
        "论点": "thesis",
    },
    "claim": {
        "claim": "statement",
        "statement": "statement",
        "主张": "statement",
        "论断": "statement",
        "warrant": "warrant",
        "理由": "warrant",
        "论据": "warrant",
        "condition": "condition",
        "条件": "condition",
        "范围": "condition",
        "scope": "condition",
        "uncertainty": "uncertainty",
        "不确定性": "uncertainty",
    },
    "section": {
        "title": "title",
        "标题": "title",
        "purpose": "purpose",
        "目的": "purpose",
    },
    "paragraph": {
        "purpose": "purpose",
        "目的": "purpose",
        "段落目的": "purpose",
        "reader question": "reader_question",
        "读者问题": "reader_question",
        "takeaway": "takeaway",
        "结论": "takeaway",
        "要点": "takeaway",
        "entry": "entry",
        "前提": "entry",
        "exit": "exit",
        "过渡": "exit",
    },
    "intent": {
        "intent": "text",
        "sentence intent": "text",
        "句子意图": "text",
        "意图": "text",
        "功能": "text",
    },
    "spine": {
        "spine": "spine",
        "narrative": "spine",
        "主线": "spine",
        "叙事主线": "spine",
    },
    "term": {
        "term": "label",
        "术语": "label",
        "definition": "definition",
        "定义": "definition",
    },
}


def proposal(kind, ref, message):
    if kind not in ALIASES:
        return None
    options = ALIASES[kind]
    words = "|".join(re.escape(k) for k in sorted(options, key=len, reverse=True))
    match = re.fullmatch(
        rf"(?:please\s+)?(?:change|set|revise|update|replace)\s+(?:(?:the|this|my|our)\s+)?({words}|it)\s+(?:with|to|as)\s+(.+)",
        message,
        re.IGNORECASE | re.DOTALL,
    )
    if not match:
        match = re.fullmatch(
            rf"(?:请|我想|建议)?(?:把|将)?(?:这[条个句段]的?)?({words}|它)(?:改成|改为|调整为|设置为|换成)[：:\s]*(.+)",
            message,
            re.DOTALL,
        )
    if not match:
        return None
    field = options.get(match[1].lower(), PRIMARY[kind])
    value = match[2].strip()
    if len(value) > 1 and (value[0], value[-1]) in {('"', '"'), ("“", "”"), ("‘", "’")}:
        value = value[1:-1].strip()
    if not value:
        return None
    return {"op": "edit", "ref": ref, "values": {field: value}}


def answer(nodes, ref, message):
    require(ref in nodes, "Choose an item in this version.")
    kind = ref.split(":")[0]
    change = proposal(kind, ref, message)
    if change:
        return {
            "topic": "proposal",
            "message": "Review the proposed change and its effects. Discussion alone leaves the plan intact.",
            "proposal": change,
            "links": [ref],
        }
    basis = _bundle(nodes, ref)
    affected = _dependents(nodes, [ref])
    sources = [k for k in basis if k.startswith("source:")]
    claims = [k for k in basis if k.startswith("claim:")]
    if re.search(
        r"\b(impact|affected|depends?|revisit|changes? if|downstream|reopen)\b|影响|波及|依赖|牵动|重审",
        message,
        re.IGNORECASE,
    ):
        uses = [
            k
            for k in nodes
            if k in affected and k != ref and k.startswith(("paragraph:", "intent:"))
        ]
        paragraphs = sum(k.startswith("paragraph:") for k in uses)
        return {
            "topic": "impact",
            "message": f"Following the declared links reaches {paragraphs} paragraphs and {len(uses) - paragraphs} sentence intents. Check the first use before changing this item."
            if uses
            else "No downstream paragraph or sentence links are recorded. Check whether a link is missing.",
            "links": uses,
        }
    if re.search(
        r"\b(why|supports?|evidence|sources?|warrants?|basis|grounds?|justify|journal|counterevidence)\b|证据|根据|依据|来源|为什么|理由|反证",
        message,
        re.IGNORECASE,
    ):
        if not sources and (ref in ("question", "spine") or kind == "section"):
            claims = list(
                dict.fromkeys(
                    k
                    for node in affected
                    if node.startswith(("paragraph:", "intent:"))
                    for k in nodes[node]["depends_on"]
                    if k.startswith("claim:")
                )
            )
            claims = [k for k in nodes if k in claims]
            sources = [
                k
                for k in nodes
                if k.startswith("source:")
                and any(k in _bundle(nodes, c) for c in claims)
            ]
        warrants = [nodes[k]["content"].get("warrant") for k in claims]
        result = " ".join(w for w in warrants if w)
        if sources:
            count = len(sources)
            result += f" This plan references {count} source {'record' if count == 1 else 'records'}. Inspect the recorded scope and role before using them."
        else:
            result += " No evidence is linked here. Select a relevant record or leave the claim open."
        if any(
            "counterevidence" in nodes[k]["content"].get("relations", {}).values()
            for k in claims
        ):
            result += " The author also recorded counterevidence."
        return {
            "topic": "basis",
            "message": result.strip(),
            "links": list(dict.fromkeys([*claims, *sources])),
        }
    if re.search(
        r"\b(missing|open|blocked|unclear|gaps?|risks?|unresolved|left|next)\b|还缺|缺少|缺什么|未解决|阻碍|漏洞|风险|下一步",
        message,
        re.IGNORECASE,
    ):
        gaps = [k for k in nodes if (k in basis or k in affected) and nodes[k]["gaps"]]
        message = " ".join(dict.fromkeys(n for k in gaps for n in nodes[k]["gaps"]))
        return {
            "topic": "review",
            "message": message
            or "No declared dependency gaps here. Check whether the evidence justifies the inference and the reader has enough context.",
            "links": gaps,
        }
    if re.search(
        r"\b(reader|purpose|takeaway|understand|explain)\b|读者|想说明|段落目的|解释",
        message,
        re.IGNORECASE,
    ):
        items = [
            k
            for k in nodes
            if k.startswith("paragraph:") and (k in affected or k in basis)
        ]
        return {
            "topic": "reader",
            "message": " ".join(
                " ".join(
                    filter(
                        None,
                        (
                            nodes[k]["content"].get("reader_question"),
                            nodes[k]["content"].get("takeaway"),
                        ),
                    )
                )
                for k in items[:3]
            ).strip()
            or "The plan does not yet record a reader question and takeaway here.",
            "links": items,
        }
    return None
