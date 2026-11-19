"""Single points of failure across the portfolio (PLAN.md step 15). Application layer, pure.

For every site (manufacturing sites and key-input suppliers): which product groups it serves, at
which steps, with what share, and whether each group has an alternative. A site is a single point
of failure for a group when no other approved or submitted site exists for that step and material
(the same sites SC-C1 counts, so an inactive backup is an alternative), or when it is the only
qualified supplier of a key input (single_source).
"""

from dataclasses import dataclass, field

from .loaders import Dataset


@dataclass
class Dependency:
    group_id: str
    final_class: str  # '' for out-of-scope groups
    step_code: str
    material: str
    volume_share_pct: float | None
    alternatives: list[str]  # other approved or submitted sites for the same step and material
    single_point: bool


@dataclass
class SiteDependencies:
    site_id: str
    name: str
    city: str
    country: str
    dependencies: list[Dependency] = field(default_factory=list)

    @property
    def groups(self) -> list[str]:
        return sorted({d.group_id for d in self.dependencies})

    @property
    def single_point_groups(self) -> list[str]:
        return sorted({d.group_id for d in self.dependencies if d.single_point})

    @property
    def high_single_point_groups(self) -> list[str]:
        return sorted({d.group_id for d in self.dependencies if d.single_point and d.final_class == "HIGH"})


def site_dependencies(ds: Dataset, results: dict[str, dict], cfg: dict) -> list[SiteDependencies]:
    """Every site with what depends on it, most critical first.

    Ranked by: HIGH groups for which the site is a single point of failure, then all groups for
    which it is one, then the number of groups it serves.
    """
    counted = set(cfg["supply_chain"]["counted_approval_statuses"])
    sites = {
        s["site_id"]: SiteDependencies(s["site_id"], s["name"], s["city"], s["country"])
        for s in ds.tables.get("sites", [])
    }
    links = ds.tables.get("supply_links", [])

    def final(gid: str) -> str:
        r = results.get(gid, {})
        return getattr(r.get("final_class"), "value", "") if r.get("in_scope") else ""

    for lk in links:
        if lk["site_id"] not in sites:
            continue
        same = [
            o["site_id"]
            for o in links
            if (o["product_group_id"], o["step_code"], o["material"])
            == (lk["product_group_id"], lk["step_code"], lk["material"])
            and o["site_id"] != lk["site_id"]
            and o["approval_status"] in counted
        ]
        # Only a site that actually supplies volume can fail the supply; a 0% backup is not a risk.
        supplies = (lk["volume_share_pct"] or 0) > 0
        sites[lk["site_id"]].dependencies.append(
            Dependency(
                lk["product_group_id"],
                final(lk["product_group_id"]),
                lk["step_code"],
                lk["material"],
                lk["volume_share_pct"],
                sorted(set(same)),
                single_point=supplies and not same,
            )
        )
    for ki in ds.tables.get("key_inputs", []):
        site = sites.get(ki["supplier_site_id"])
        if site is None:
            continue
        site.dependencies.append(
            Dependency(
                ki["product_group_id"],
                final(ki["product_group_id"]),
                "SupplyRawExcPack",
                f"{ki['material']} ({ki['input_type']})",
                None,
                [],
                single_point=bool(ki["single_source"]),
            )
        )
    ranked = [s for s in sites.values() if s.dependencies]
    return sorted(
        ranked,
        key=lambda s: (
            -len(s.high_single_point_groups),
            -len(s.single_point_groups),
            -len(s.groups),
            s.site_id,
        ),
    )
