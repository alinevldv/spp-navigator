"""First-plan checklist (PLAN.md step 36): for one product group, the steps from a new product to an
exportable plan, each with its status and the page where it is done. Application layer, pure.

The checks are the ones the tool already makes (scope R-G-1, the completeness meter of step 13, the
export gate R-G-8 / R-MM-1, review decisions, sign-offs); this module only puts them in the order
a person would work through them.
"""

from dataclasses import dataclass

from .completeness import MISSING, plan_sections
from .loaders import Dataset

DONE, TODO, NOT_NEEDED = "done", "to do", "not needed"


@dataclass
class Item:
    step: str
    status: str  # done, to do, not needed
    detail: str
    link: str


def plan_checklist(
    ds: Dataset, result: dict, cfg: dict, blockers: list[str], signoffs: list[dict]
) -> list[Item]:
    """The ordered steps for one group. blockers: export_blockers([gid]); signoffs: signoff_status."""
    gid = result["product_group_id"]
    t = ds.tables
    products = [p for p in t.get("products", []) if p["product_group_id"] == gid]
    items = [
        Item(
            "Add the products of the group",
            DONE if products else TODO,
            f"{len(products)} product(s)" if products else "no product yet",
            "/company-data?table=products",
        )
    ]
    if not result["in_scope"]:  # R-G-1: no SPP needed, nothing else applies
        items.append(
            Item(
                "Check the scope (R-G-1)",
                NOT_NEEDED,
                f"no SPP needed: {result['scope_reason']}",
                "/company-data?table=products",
            )
        )
        return items
    items.append(
        Item("Check the scope (R-G-1)", DONE, f"in scope: {result['scope_reason']}", f"/groups/{gid}")
    )

    entities = {e["entity_id"] for e in t.get("legal_entities", [])}
    no_mah = [p["product_id"] for p in products if p.get("mah_entity_id") not in entities]
    items.append(
        Item(
            "Link each product to its MAH",
            TODO if no_mah else DONE,
            f"no known MAH for {', '.join(no_mah)}" if no_mah else "every product has its MAH",
            "/company-data?table=legal_entities",
        )
    )

    links = [lk for lk in t.get("supply_links", []) if lk["product_group_id"] == gid]
    for step, label in (("FinProdMan", "finished-product"), ("ActSub", "active substance")):
        sites = sorted({lk["site_id"] for lk in links if lk["step_code"] == step})
        items.append(
            Item(
                f"Add the {label} sites",
                DONE if sites else TODO,
                ", ".join(sites) if sites else "none in the supply chain yet",
                "/chain-constructor",
            )
        )

    months = [m for m in t.get("market_volumes", []) if m["product_group_id"] == gid]
    items.append(
        Item(
            "Enter market volumes (R-PI-2)",
            DONE if months else TODO,
            f"{len(months)} country-month row(s)"
            if months
            else "no market data: the EU share cannot be worked out",
            "/company-data?table=market_volumes",
        )
    )

    for section in plan_sections(ds, result, cfg):  # the completeness meter (step 13)
        missing = [f.field_id for f in section.fields if f.status == MISSING]
        items.append(
            Item(
                f"Complete {section.section}",
                TODO if missing else DONE,
                f"missing: {', '.join(missing)}"
                if missing
                else f"{section.done} of {section.required} fields",
                f"/plan?group={gid}",
            )
        )

    if result.get("needs_review"):
        decided = result.get("review_status") == "decided"
        items.append(
            Item(
                "Decide the open review case",
                DONE if decided else TODO,
                "decided" if decided else "the rules leave this case open: a reviewer decides",
                f"/groups/{gid}",
            )
        )

    unsigned = [s["section"] for s in signoffs if not s["signed"]]
    items.append(
        Item(
            "Get every section signed off",
            TODO if unsigned else DONE,
            f"not signed: {', '.join(unsigned)}" if unsigned else "all signed",
            "/edit",
        )
    )
    items.append(
        Item(
            "Clear what blocks the export",
            TODO if blockers else DONE,
            blockers[0] + (f" (+{len(blockers) - 1} more)" if len(blockers) > 1 else "")
            if blockers
            else "ready to export",
            f"/export?group={gid}",
        )
    )
    return items
