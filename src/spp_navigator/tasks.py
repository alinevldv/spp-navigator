"""My tasks (PLAN.md step 31): everything that needs someone's action, in one list. Application layer.

Nothing new is calculated here. The list gathers what other screens already work out (authority
requests, stock warnings, open review decisions, plan reviews, export blockers, missing sign-offs)
and orders it by urgency. Pure function: the caller passes those results in.
"""

from dataclasses import dataclass

from .early_warning import AMBER, RED, StockWarning
from .plan_versions import CHANGED, DUE_SOON, NO_PLAN, OVERDUE, CalendarEntry

URGENT, SOON, TODO = "urgent", "soon", "to do"
_ORDER = {URGENT: 0, SOON: 1, TODO: 2}


@dataclass
class Task:
    priority: str  # urgent, soon or to do
    kind: str  # authority request, stock, review decision, plan review, export, sign-off
    group_id: str  # empty for tasks about several groups
    title: str
    detail: str
    owner_role: str  # the role that must act; empty means anyone
    link: str  # the web page where the task is done


def task_list(
    portfolio: list[dict],
    requests: list[dict],
    stock: list[StockWarning],
    calendar: list[CalendarEntry],
    blockers: dict[str, list[str]],
    signoffs: dict[str, list[dict]],
    supplier_answers: dict[str, int] | None = None,
    suppliers_overdue: list[str] | None = None,
    stockouts: list | None = None,
    events: list | None = None,
    documents: list | None = None,
    oversight_due: bool = False,
    crisis: list | None = None,
    notices: list | None = None,
    urgent_months: int = 3,
    as_of=None,
) -> list[Task]:
    """All open tasks, most urgent first.

    portfolio: views.portfolio_rows; requests: authority requests with status and hours_left;
    stock: early_warning.stock_warnings; calendar: plan_versions.review_calendar;
    blockers: export_blockers per in-scope group; signoffs: views.signoff_status per in-scope group.
    supplier_answers: {site ID: open proposals} and suppliers_overdue: site IDs that did not answer
    after every reminder (step 40). stockouts: projections (step 46) with a projected stock-out; one
    within urgent_months of as_of is urgent, a later one soon.
    """
    tasks: list[Task] = []
    for r in requests:  # R-G-3: two days to send the plan
        if r["status"] not in ("open", "overdue"):
            continue
        groups = ", ".join(r["group_ids"])
        when = "deadline passed" if r["status"] == "overdue" else f"{r['hours_left']:.0f} hours left"
        tasks.append(
            Task(
                URGENT,
                "authority request",
                "",
                f"Send the plan to {r['authority']}",
                f"{groups}: {when}",
                "",
                "/requests",
            )
        )
    for w in stock:
        if w.level in (RED, AMBER):
            tasks.append(
                Task(
                    URGENT if w.level == RED else SOON,
                    "stock",
                    w.group_id,
                    f"Stock {'below one month' if w.level == RED else 'below target'}: {w.inn}",
                    f"{w.cover_months} months of cover, target {w.target_months}",
                    "",
                    "/early-warning",
                )
            )
    inn_of = {p["group"]: p["inn"] for p in portfolio}
    for proj in stockouts or []:  # step 46: the plan says stock will run out
        months_ahead = _months_between(as_of, proj.first_stockout) if as_of else 0
        tasks.append(
            Task(
                URGENT if months_ahead <= urgent_months else SOON,
                "stock",
                proj.group_id,
                f"Projected stock-out: {inn_of.get(proj.group_id, proj.group_id)} in {proj.first_stockout}",
                f"{proj.short_units:,} units short over the next {len(proj.months)} months",
                "Supply Chain",
                f"/groups/{proj.group_id}",
            )
        )
    for action in crisis or []:  # step 53: crisis deadlines are all urgent
        if not action.active:
            continue
        name = f"Crisis {action.action_id} ({action.name})"
        if action.needs_review:  # R-CR-3
            tasks.append(
                Task(
                    URGENT,
                    "crisis",
                    "",
                    f"{name}: enter the deadlines",
                    action.review_reason,
                    "SPP coordinator",
                    "/crisis",
                )
            )
        for d in action.deadlines:
            if d.status in ("submitted", "submitted late"):
                continue
            left = "deadline passed" if d.status == "overdue" else f"{d.hours_left:.0f} hours left"
            tasks.append(
                Task(
                    URGENT,
                    "crisis",
                    "",
                    f"{name}: {d.what}",
                    f"due {d.due_local}, {left}",
                    d.owner_role,
                    "/crisis",
                )
            )
        for gid, why in action.immediate:  # R-CR-6
            tasks.append(
                Task(
                    URGENT,
                    "crisis",
                    gid,
                    f"Report {gid} to EMA immediately",
                    f"{why}; it is in {name}",
                    "SPP coordinator",
                    "/crisis",
                )
            )
    for priority, gid, title, detail in notices or []:  # step 54: the notification assistant
        tasks.append(Task(priority, "notification", gid, title, detail, "SPP coordinator", "/notifications"))
    for ev in events or []:  # step 48: a recorded risk event expected to cause a shortage
        groups = sorted({i.group_id for i in ev.impacts if i.gap_months > 0 or i.short_units > 0})
        tasks.append(
            Task(
                URGENT if ev.status == "active" else SOON,
                "risk event",
                "",
                f"Risk event {ev.event_id}: {ev.title}",
                f"shortage expected for {', '.join(groups)}",
                "Supply Chain",
                "/risk-events",
            )
        )
    for site in documents or []:  # step 49: supplier documents missing, expired or expiring
        for r in site.requirements:
            if r.status == "valid":
                continue
            when = f" on {r.valid_until}" if r.valid_until else ""
            tasks.append(
                Task(
                    SOON if r.status == "expired" else TODO,
                    "supplier document",
                    "",
                    f"{r.doc_type} {r.status}: {site.site_id} {site.name}",
                    f"{r.reference or 'none on file'}{when}",
                    "Quality Assurance",
                    "/suppliers",
                )
            )
    if oversight_due:  # step 52, R-RO-9: senior management oversees the plans
        tasks.append(
            Task(
                TODO,
                "oversight",
                "",
                "Review and acknowledge the oversight summary",
                "due yearly",
                "Senior management",
                "/oversight",
            )
        )
    for p in portfolio:  # Q2 and other undefined cases: a person must decide (step 12)
        if p.get("needs_review") and p.get("review_status") != "decided":
            tasks.append(
                Task(
                    SOON,
                    "review decision",
                    p["group"],
                    f"Decide the open review case: {p['inn']}",
                    p.get("review_status") or "open",
                    "",
                    f"/groups/{p['group']}",
                )
            )
    for c in calendar:  # R-G-6 yearly review, R-G-7 review after a change
        if c.status in (OVERDUE, CHANGED):
            detail = "review overdue" if c.status == OVERDUE else f"{c.changes} change(s) since the last plan"
            tasks.append(
                Task(SOON, "plan review", c.group_id, f"Review the plan: {c.inn}", detail, "", "/plans")
            )
        elif c.status in (DUE_SOON, NO_PLAN):
            detail = f"review due {c.next_review}" if c.status == DUE_SOON else "no plan stored yet"
            tasks.append(Task(TODO, "plan review", c.group_id, f"Plan review: {c.inn}", detail, "", "/plans"))
    for sid, n in sorted((supplier_answers or {}).items()):  # step 40: suppliers wait for an answer
        tasks.append(
            Task(
                SOON,
                "supplier answer",
                "",
                f"Review the answer from supplier {sid}",
                f"{n} proposed change(s)",
                "Supply Chain",
                "/suppliers",
            )
        )
    for sid in suppliers_overdue or []:
        tasks.append(
            Task(
                TODO,
                "supplier",
                "",
                f"Supplier {sid} has not confirmed its data",
                "no answer after the reminders",
                "Supply Chain",
                "/suppliers",
            )
        )
    inn = {p["group"]: p["inn"] for p in portfolio}
    for gid, problems in blockers.items():  # R-G-8, R-MM-1: what blocks the export
        if problems:
            more = f" (+{len(problems) - 1} more)" if len(problems) > 1 else ""
            tasks.append(
                Task(
                    TODO,
                    "export",
                    gid,
                    f"Complete the plan: {inn.get(gid, gid)}",
                    problems[0] + more,
                    "",
                    f"/plan?group={gid}",
                )
            )
    for gid, sections in signoffs.items():
        for s in sections:
            if not s["signed"]:
                tasks.append(
                    Task(
                        TODO,
                        "sign-off",
                        gid,
                        f"Sign off {s['section']}: {inn.get(gid, gid)}",
                        "not signed",
                        s["owner_role"],
                        "/edit",
                    )
                )
    return sorted(tasks, key=lambda t: _ORDER[t.priority])  # stable: keeps the order of kinds above


def for_role(tasks: list[Task], role: str) -> list[Task]:
    """The tasks of one role, plus the tasks anyone can do. An empty role keeps everything."""
    return [t for t in tasks if not role or not t.owner_role or t.owner_role == role]


def _months_between(as_of, month: str) -> int:
    """Whole calendar months from as_of's month to 'YYYY-MM' (December 2026 from November = 1)."""
    year, mon = int(month[:4]), int(month[5:7])
    return (year - as_of.year) * 12 + mon - as_of.month
