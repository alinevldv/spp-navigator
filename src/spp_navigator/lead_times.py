"""Regulatory lead times (PLAN.md step 45). Application layer, pure.

A site helps supply only once it may supply: a registered site that is switched off needs its
activation time; a site submitted for approval needs the rest of the assessment; a site not in the
marketing authorisation needs qualification, stability data and a variation first. EMA's site count
(R-SC-1) counts approved and submitted sites at once, so a draft can improve a score long before the
new site can actually deliver. These times are company estimates in config regulatory_lead_times.
"""

from dataclasses import dataclass
from datetime import date, timedelta

DAYS_PER_MONTH = 30.4
ACTIVE, INACTIVE, SUBMITTED, NEW = (
    "supplying now",
    "registered, switched off",
    "submitted for approval",
    "new site",
)


@dataclass
class Availability:
    step_code: str
    material: str
    site_id: str
    kind: str  # supplying now, registered switched off, submitted for approval, new site
    months: float  # until it can supply
    available_from: date
    basis: str  # where the time comes from


def new_site_months(step_code: str, cfg: dict) -> float:
    """Company estimate for qualifying and registering a new site for this step."""
    table = cfg["regulatory_lead_times"]["new_site_months"]
    return float(table.get(step_code, table["default"]))


def months_until_supply(link: dict, is_new: bool, cfg: dict) -> tuple[str, float, str]:
    """(kind, months, basis) for one supply link."""
    lt = cfg["regulatory_lead_times"]
    days = link.get("activation_time_days")
    if is_new:
        return NEW, new_site_months(link["step_code"], cfg), "company estimate for a new site"
    if link.get("approval_status") == "submitted":
        recorded = (days or 0) / DAYS_PER_MONTH
        return (
            SUBMITTED,
            max(float(lt["submitted_site_months"]), recorded),
            "company estimate for the rest of the approval",
        )
    if not link.get("active"):
        if days:
            return INACTIVE, days / DAYS_PER_MONTH, "activation time recorded for the site"
        return INACTIVE, float(lt["inactive_site_months"]), "company estimate (no activation time recorded)"
    return ACTIVE, 0.0, ""


def chain_timeline(current: dict, draft: dict, cfg: dict, as_of: date) -> list[Availability]:
    """For a constructor draft: when each new, submitted or switched-off site could supply.

    current / draft: chains as in constructor.chain_from_dataset. Sites supplying now are left out.
    """
    known = {(lk["step_code"], lk["material"], lk["site_id"]): lk for lk in current["links"]}
    out = []
    for lk in draft["links"]:
        key = (lk["step_code"], lk["material"], lk["site_id"])
        before = known.get(key)
        if before is not None and lk.get("active") and not before.get("active"):
            # Switched on in the draft: it still needs its activation time before it supplies.
            kind, months, basis = months_until_supply({**lk, "active": False}, False, cfg)
        else:
            kind, months, basis = months_until_supply(lk, before is None, cfg)
        if kind == ACTIVE:
            continue
        out.append(
            Availability(
                lk["step_code"],
                lk["material"],
                lk["site_id"],
                kind,
                round(months, 1),
                as_of + timedelta(days=round(months * DAYS_PER_MONTH)),
                basis,
            )
        )
    return sorted(out, key=lambda a: (a.months, a.step_code, a.site_id))
