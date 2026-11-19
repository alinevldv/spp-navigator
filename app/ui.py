"""Small display helpers shared by the pages. Presentation only: no rules, no calculations."""

import json
from datetime import date

import streamlit as st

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


def why_row(entry: dict, result: str, inputs_view=None) -> None:
    """One rule shown as Rule | Inputs | Result side by side (pilot feedback, requirements section 10)."""
    c1, c2, c3 = st.columns([1.1, 2.6, 1.0])
    with c1:
        st.markdown(f"**{entry['rule']}**")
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
