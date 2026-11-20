"""Search everywhere (PLAN.md step 33): find product groups, products, sites, countries, procedures
and shortage events by any word. Application layer, pure.

Every search word must appear (in any order, upper or lower case) in what an item is known by:
its IDs, names, aliases and codes. Exact ID matches come first, then items whose name starts with
the search, then the rest.
"""

from dataclasses import dataclass

from .loaders import Dataset


@dataclass
class Hit:
    kind: str  # product group, product, site, country, procedure, shortage event
    id: str
    label: str
    detail: str
    link: str  # web page that shows it


def search(ds: Dataset, query: str, limit: int = 25) -> list[Hit]:
    """Items matching every word of query, best first, at most limit."""
    words = query.lower().split()
    if not words:
        return []
    ranked = []
    for order, (hit, text) in enumerate(_items(ds)):
        haystack = text.lower()
        if all(w in haystack for w in words):
            q = query.strip().lower()
            rank = 0 if hit.id.lower() == q else 1 if hit.label.lower().startswith(q) else 2
            ranked.append((rank, order, hit))
    return [hit for _, _, hit in sorted(ranked, key=lambda x: (x[0], x[1]))][:limit]


def _items(ds: Dataset) -> list[tuple[Hit, str]]:
    """Every searchable item with the text it can be found by."""
    t = ds.tables
    items: list[tuple[Hit, str]] = []
    for g in t.get("product_groups", []):
        gid = g["product_group_id"]
        items.append(
            (
                Hit(
                    "product group",
                    gid,
                    f"{gid} {g['inn']}",
                    f"{g['pharmaceutical_form']} · {g['atc']}",
                    f"/groups/{gid}",
                ),
                " ".join([gid, g["inn"], g["pharmaceutical_form"], g["atc"], g["routes"]]),
            )
        )
    for p in t.get("products", []):
        gid = p["product_group_id"]
        items.append(
            (
                Hit(
                    "product",
                    p["product_id"],
                    p["trade_name"] or p["product_id"],
                    f"group {gid} · {p['ma_numbers']}",
                    f"/groups/{gid}",
                ),
                " ".join(
                    str(p.get(c) or "")
                    for c in ("product_id", "trade_name", "rim_product_code", "ma_numbers", "inn")
                ),
            )
        )
    aliases: dict[str, list[str]] = {}
    for a in t.get("site_aliases", []):
        aliases.setdefault(a["site_id"], []).append(a["alias"])
    users: dict[str, set[str]] = {}
    for link in t.get("supply_links", []):
        users.setdefault(link["site_id"], set()).add(link["product_group_id"])
    for s in t.get("sites", []):
        sid = s["site_id"]
        used = sorted(users.get(sid, set()))
        detail = f"{s['city']}, {s['country']} · {s['relationship']}" + (
            f" · used by {', '.join(used)}" if used else ""
        )
        items.append(
            (
                Hit("site", sid, f"{sid} {s['name']}", detail, f"/what-if?site={sid}"),
                " ".join([sid, s["name"], s["city"], s["country"], *aliases.get(sid, [])]),
            )
        )
    countries = sorted(
        {c.strip() for p in t.get("products", []) for c in (p.get("markets") or "").split(";") if c.strip()}
    )
    for c in countries:
        items.append((Hit("country", c, c, "products marketed here", f"/country?c={c}"), c))
    for p in t.get("procedures", []):
        items.append(
            (
                Hit("procedure", p["procedure_id"], p["title"], p["doc_ref"], "/procedures"),
                " ".join([p["procedure_id"], p["title"], p["doc_ref"]]),
            )
        )
    for e in t.get("shortage_events", []):
        gid = e["product_group_id"]
        items.append(
            (
                Hit(
                    "shortage event",
                    e["event_id"],
                    f"{e['event_id']} {gid}",
                    f"{e['start_date']} · {e['status']} · {e['root_cause_code']}",
                    f"/groups/{gid}",
                ),
                " ".join(str(e.get(c) or "") for c in ("event_id", "root_cause_code", "notes")),
            )
        )
    return items
