"""Alerts and watchlists (PLAN.md step 50): each person chooses what to hear about and how often;
the server sends a digest of what is new since the last one. Application layer, pure.

A watcher picks a role (their sign-offs plus tasks for anyone, as in My tasks), optionally products
and kinds of task, a lowest priority and daily or weekly. A digest lists only tasks that were not
in the previous one; a task that went away and comes back counts as new again.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

from .tasks import SOON, TODO, URGENT, Task, for_role

PRIORITY_RANK = {URGENT: 0, SOON: 1, TODO: 2}
EVERY = {"daily": timedelta(hours=23), "weekly": timedelta(days=6, hours=23)}


@dataclass
class Digest:
    new: list[Task]
    matching: list[Task]


def task_key(t: Task) -> str:
    """What makes a task the same one from one digest to the next."""
    return f"{t.kind}|{t.group_id}|{t.title}"


def matches(watcher: dict, t: Task) -> bool:
    """Whether a task belongs in this watcher's digest."""
    products, kinds = watcher.get("products") or [], watcher.get("kinds") or []
    if PRIORITY_RANK[t.priority] > PRIORITY_RANK[watcher.get("min_priority") or TODO]:
        return False
    if kinds and t.kind not in kinds:
        return False
    # A product filter keeps that product's tasks; tasks about no product (requests, suppliers,
    # risk events) stay only when their kind was chosen explicitly.
    return not products or t.group_id in products or (not t.group_id and bool(kinds))


def digest(watcher: dict, tasks: list[Task]) -> Digest:
    """The tasks for this watcher, and which of them are new since the last digest."""
    matching = [t for t in for_role(tasks, watcher.get("role") or "") if matches(watcher, t)]
    seen = set(watcher.get("seen") or [])
    return Digest([t for t in matching if task_key(t) not in seen], matching)


def is_due(watcher: dict, now: datetime) -> bool:
    last = watcher.get("last_sent_at")
    return last is None or now - last >= EVERY.get(watcher.get("frequency") or "daily", EVERY["daily"])


def email_text(watcher: dict, d: Digest, dataset_name: str, base_url: str) -> tuple[str, str]:
    """Subject and body of a digest."""
    urgent = sum(t.priority == URGENT for t in d.new)
    subject = f"SPP Navigator: {len(d.new)} new item(s) for you" + (f", {urgent} urgent" if urgent else "")
    lines = [f"Hello {watcher['name']},", "", f"New in {dataset_name} since your last update:", ""]
    for t in sorted(d.new, key=lambda t: PRIORITY_RANK[t.priority]):
        lines.append(f"[{t.priority}] {t.title}: {t.detail}")
        lines.append(f"    {base_url.rstrip('/')}{t.link}")
    lines += [
        "",
        f"{len(d.matching)} open item(s) in total match your watchlist.",
        "",
        "Change what you receive under Overview → Alerts.",
        "",
        "(Fictional data. Not for regulatory use.)",
    ]
    return subject, "\n".join(lines)
