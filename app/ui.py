"""Small display helpers shared by the pages. Presentation only: no rules, no calculations."""

import html
import json
from datetime import date

import streamlit as st

from spp_navigator.explanations import explain

LEVEL_COLOURS = {  # background, text
    "HIGH": ("#fde2e1", "#9b1c1c"),
    "MEDIUM": ("#fff1d6", "#8a5300"),
    "LOW": ("#dff3e4", "#1d6b35"),
    "OUT OF SCOPE": ("#eceef1", "#4a5160"),
}


def level_badge(level: str) -> str:
    """HTML for a coloured level label."""
    bg, fg = LEVEL_COLOURS.get(level, ("#eceef1", "#4a5160"))
    return (
        f"<span style='background:{bg};color:{fg};padding:2px 10px;border-radius:10px;"
        f"font-weight:600;font-size:0.9em'>{level}</span>"
    )


def style_levels(value: object) -> str:
    """pandas Styler function: colour a cell holding a level name."""
    bg, fg = LEVEL_COLOURS.get(str(value), (None, None))
    return f"background-color:{bg};color:{fg};font-weight:600" if bg else ""


def banner() -> None:
    st.markdown(
        "<div style='background:#fff4e5;border:1px solid #f5c26b;color:#6b4200;padding:6px 12px;"
        "border-radius:6px;font-size:0.9em'><b>Fictional data. Not for regulatory use.</b> "
        "All companies, sites and figures are invented.</div>",
        unsafe_allow_html=True,
    )


def plain(value: object) -> object:
    """Make a value readable in a table or JSON view (dates as text, enums as their name)."""
    if isinstance(value, date):
        return value.isoformat()
    if hasattr(value, "value") and isinstance(value.value, str):
        return value.value
    if isinstance(value, dict):
        return {k: plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(v) for v in value]
    return value


def why_row(entry: dict, result: str, inputs_view=None, cfg: dict | None = None) -> None:
    """One rule shown as Rule | Inputs | Result side by side (pilot feedback, requirements section 10)."""
    c1, c2, c3 = st.columns([1.1, 2.6, 1.0])
    with c1:
        key = RULE_KEYS.get(entry["rule"])
        icon = info(cfg, key) if cfg and key else ""
        st.markdown(f"**{entry['rule']}**{icon}", unsafe_allow_html=True)
        st.caption(entry["source"])
    with c2:
        st.markdown(entry["summary"])
        if inputs_view is not None:
            inputs_view()
    with c3:
        st.markdown(
            level_badge(result) if result in LEVEL_COLOURS else f"**{result}**", unsafe_allow_html=True
        )


def raw_inputs(entry: dict) -> None:
    """Expander with every input behind a score, exactly as the pipeline recorded it."""
    with st.expander("All inputs"):
        st.code(json.dumps(plain(entry["inputs"]), indent=2, ensure_ascii=False), language="json")


def supply_map_dot(supply_map: dict, group_label: str) -> str:
    """Graphviz DOT for the supply chain map: one box per step, sites inside, left to right.

    Red border = open, unmitigated vulnerability; dashed = not active or only submitted.
    """
    lines = [
        "digraph G {",
        "rankdir=LR; compound=true; nodesep=0.25; ranksep=0.6;",
        'graph [fontname="Helvetica" fontsize=11];',
        'node [shape=box style="rounded,filled" fillcolor="#ffffff" fontname="Helvetica" fontsize=10];',
        f'label="{_esc(group_label)}"; labelloc=t;',
    ]
    first_nodes = []
    for i, step in enumerate(supply_map["steps"]):
        lines.append(f'subgraph cluster_{i} {{ label="{_esc(step["step_name"])}"; style="rounded,filled"; ')
        lines.append('fillcolor="#f4f6f9"; color="#c9d0db";')
        for j, s in enumerate(step["sites"]):
            node = f"n{i}_{j}"
            if j == 0:
                first_nodes.append((i, node))
            share = f"{s['volume_share_pct']:g}% · " if s["volume_share_pct"] is not None else ""
            status = []
            if s["approval_status"] == "submitted":
                status.append("submitted")
            if not s["active"]:
                days = f", {s['activation_time_days']} d to activate" if s["activation_time_days"] else ""
                status.append(f"inactive{days}")
            if s.get("single_source"):
                status.append("single source")
            label = f"{s['site_id']} {s['name']}\\n{s['city']}, {s['country']}\\n{share}{s['material']}"
            if status:
                label += "\\n(" + "; ".join(status) + ")"
            style = (
                'style="rounded,filled,dashed"'
                if (not s["active"] or s["approval_status"] == "submitted")
                else ""
            )
            colour = 'color="#c81e1e" penwidth=2.2 fillcolor="#fff5f5"' if s["vulnerable"] else ""
            lines.append(f'{node} [label="{_esc(label)}" {style} {colour}];')
        lines.append("}")
    for (i, a), (_, b) in zip(first_nodes, first_nodes[1:], strict=False):
        lines.append(f'{a} -> {b} [ltail=cluster_{i} lhead=cluster_{i + 1} color="#7a8599"];')
    lines.append("}")
    return "\n".join(lines)


def _esc(text: str) -> str:
    return str(text).replace('"', "'")


# ---- the "i" explanations (texts: spp_navigator.explanations) ----------------------------------

INFO_CSS = """
<style>
.spp-i { position: relative; display: inline-flex; align-items: center; justify-content: center;
  width: 16px; height: 16px; margin-left: 5px; border-radius: 50%; border: 1.5px solid #003399;
  color: #003399; font: italic 700 11px/1 Georgia, serif; cursor: help; vertical-align: middle;
  background: transparent; }
.spp-i:focus { outline: 2px solid #003399; outline-offset: 2px; }
.spp-i .spp-tip { display: none; position: absolute; z-index: 1000; left: 50%; top: 22px;
  transform: translateX(-30%); width: 320px; padding: 10px 12px; border-radius: 8px;
  background: #1f2937; color: #f3f4f6; font: normal 400 12.5px/1.45 -apple-system, "Segoe UI", sans-serif;
  text-align: left; box-shadow: 0 6px 20px rgba(0,0,0,.25); white-space: normal; }
.spp-i .spp-tip b { color: #fff; }
.spp-i .spp-tip em { display: block; margin-top: 6px; color: #b8c2d6; font-size: 11.5px; }
.spp-i:hover .spp-tip, .spp-i:focus .spp-tip { display: block; }
@media (prefers-color-scheme: dark) { .spp-i { border-color: #8fa8ff; color: #8fa8ff; } }
.spp-tile { border: 1px solid rgba(128,128,128,.25); border-radius: 10px; padding: 8px 12px; }
.spp-tile .l { font-size: 13px; opacity: .75; } .spp-tile .v { font-size: 28px; font-weight: 600; }
</style>
"""


def inject_info_css() -> None:
    st.markdown(INFO_CSS, unsafe_allow_html=True)


def info(cfg: dict, key: str) -> str:
    """HTML for an "i" icon that shows the explanation on hover or keyboard focus."""
    e = explain(cfg, key)
    return (
        f"<span class='spp-i' tabindex='0' role='button' aria-label='About {_html(e.title)}: "
        f"{_html(e.text)}'>i<span class='spp-tip' role='tooltip'><b>{_html(e.title)}</b><br>"
        f"{_html(e.text)}<em>{_html(e.source)}</em></span></span>"
    )


def help_text(cfg: dict, key: str) -> str:
    """The same explanation as plain text, for Streamlit's own help= tooltips (widgets, columns)."""
    e = explain(cfg, key)
    return f"{e.title}: {e.text} ({e.source})"


def labelled(text: str, cfg: dict, key: str, tag: str = "span") -> None:
    """A label or heading followed by its "i"."""
    st.markdown(f"<{tag} style='margin:0'>{text}{info(cfg, key)}</{tag}>", unsafe_allow_html=True)


def tile(label: str, value: object, cfg: dict, key: str) -> str:
    """HTML for a summary tile with its "i"."""
    head = f"<div class='l'>{label}{info(cfg, key)}</div>"
    return f"<div class='spp-tile'>{head}<div class='v'>{value}</div></div>"


def tiles(items: list[tuple[str, object, str]], cfg: dict) -> None:
    """A row of summary tiles: (label, value, explanation key)."""
    for col, (label, value, key) in zip(st.columns(len(items)), items, strict=True):
        col.markdown(tile(label, value, cfg, key), unsafe_allow_html=True)


# Which explanation goes with each rule's "why" row.
RULE_KEYS = {
    "R-G-1": "in_scope",
    "R-PI-1": "pi1",
    "R-PI-2": "pi2",
    "R-PI-3": "patient_impact",
    "R-SC-1": "structural",
    "R-SC-2": "notifications",
    "R-SC-3": "supply_risk",
    "R-FC-1": "final_class",
    "R-MM-1": "measures",
}


def _html(text: str) -> str:
    return html.escape(str(text), quote=True)
