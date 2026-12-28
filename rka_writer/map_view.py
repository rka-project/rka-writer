"""Self-contained, read-only argument map. Only repository assets execute."""

import base64
import hashlib
import json
from pathlib import Path


def render(view, *, walkthrough=None):
    """Only the bundled example may combine multiple fictional time points."""
    if walkthrough:
        for item in (
            view,
            walkthrough["explore"],
            walkthrough["before"],
            walkthrough["after"],
        ):
            if not item["illustrative"] or any(
                item["context"][key] != view["context"][key]
                for key in ("paper_id", "project_id")
            ):
                raise ValueError("the staged walkthrough is for one fictional paper")
        view = {**view, "walkthrough": walkthrough}
    root = Path(__file__).with_name("map_assets")
    js = (root / "map.js").read_text(encoding="utf-8")
    css = (root / "map.css").read_text(encoding="utf-8")
    data = json.dumps(view, ensure_ascii=True, allow_nan=False).translate(
        {60: r"\u003c", 62: r"\u003e", 38: r"\u0026"}
    )
    token = base64.b64encode(hashlib.sha256(js.encode()).digest()).decode()
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<meta http-equiv="Content-Security-Policy" content="'
        f"default-src 'none'; script-src 'sha256-{token}'; "
        "style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"
        '"><title>Argument map · RKA Writer</title>'
        f"<style>{css}</style></head><body>"
        "<noscript>This offline view uses JavaScript. The same record is available as JSON.</noscript>"
        '<header><b>RKA</b><span>Writer</span><span id="paper"></span>'
        '<small id="round"></small></header>'
        '<div class="shell"><main>'
        '<div id="stages" role="group" aria-label="Example stages"></div>'
        '<div id="heading"></div><nav aria-label="Views"></nav>'
        '<div id="tools"><input type="search" aria-label="Find in this view" placeholder="Find in this view">'
        '<select id="section" aria-label="Limit to one section"></select>'
        '<button id="depth" type="button" aria-pressed="false">Paragraphs only</button>'
        '<label><input type="checkbox"> Needs review</label></div>'
        '<div id="body"></div></main>'
        '<aside tabindex="-1" aria-label="Selection details"></aside></div>'
        "<footer>Private, read-only snapshot. Follow the source references to check the evidence. "
        "Decisions and edits stay in the paper workspace.</footer>"
        f'<script type="application/json" id="data">{data}</script>'
        f"<script>{js}</script></body></html>\n"
    )
