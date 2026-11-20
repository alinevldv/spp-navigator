"""Supplier documents (PLAN.md step 49): which certificates and agreements each external site must
hold, and which are missing, expiring or expired. Application layer, pure. Company policy in config
supplier_documents (required documents by relationship, warning period), not an EMA rule.
"""

from dataclasses import dataclass, field
from datetime import date, timedelta

from .loaders import Dataset

VALID, EXPIRING, EXPIRED, MISSING = "valid", "expiring", "expired", "missing"


@dataclass
class Requirement:
    doc_type: str
    status: str  # valid, expiring, expired, missing
    reference: str = ""
    valid_until: date | None = None


@dataclass
class SiteDocuments:
    site_id: str
    name: str
    relationship: str
    requirements: list[Requirement] = field(default_factory=list)

    @property
    def worst(self) -> str:
        order = [MISSING, EXPIRED, EXPIRING, VALID]
        return min((r.status for r in self.requirements), key=order.index, default=VALID)


def document_status(ds: Dataset, as_of: date, cfg: dict) -> list[SiteDocuments]:
    """Per external site, each required document with its status; sites with problems first."""
    settings = cfg["supplier_documents"]
    soon = as_of + timedelta(days=settings["expiring_within_days"])
    docs: dict[tuple[str, str], list[dict]] = {}
    for d in ds.tables.get("supplier_documents", []):
        docs.setdefault((d["site_id"], d["doc_type"]), []).append(d)
    out = []
    for s in sorted(ds.tables.get("sites", []), key=lambda s: s["site_id"]):
        required = settings["required"].get(s.get("relationship") or "", [])
        if not required:
            continue
        site = SiteDocuments(s["site_id"], s["name"], s["relationship"])
        for kind in required:
            held = docs.get((s["site_id"], kind), [])
            if not held:
                site.requirements.append(Requirement(kind, MISSING))
                continue
            # The one that lasts longest counts (a renewal replaces the old certificate).
            best = max(held, key=lambda d: d["valid_until"] or date.max)
            until = best["valid_until"]
            status = VALID if until is None or until > soon else EXPIRING if until >= as_of else EXPIRED
            site.requirements.append(Requirement(kind, status, best["reference"], until))
        out.append(site)
    order = [MISSING, EXPIRED, EXPIRING, VALID]
    return sorted(out, key=lambda s: (order.index(s.worst), s.site_id))
