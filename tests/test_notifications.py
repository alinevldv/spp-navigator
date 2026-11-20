"""Notification assistant (PLAN.md step 54, R-NT-1 to R-NT-8)."""

import copy
from datetime import date

import pytest
from conftest import ALPENROSE, AS_OF, UNION_LIST

from spp_navigator.loaders import load_dataset
from spp_navigator.notifications import (
    DUE_SOON,
    NOT_YET_KNOWN,
    NOTIFIED,
    OVERDUE,
    PLANNED,
    assistant_tasks,
    draft,
    follow_ups,
    market_action_views,
    months_before,
    national_rule,
    notice_clock,
    notification_gaps,
)
from spp_navigator.pipeline import assess_dataset
from spp_navigator.reference import load_union_list_details


@pytest.fixture(scope="module")
def ds():
    return load_dataset(ALPENROSE)


@pytest.fixture(scope="module")
def results(ds, cfg):
    return assess_dataset(ds, load_union_list_details(UNION_LIST), cfg, AS_OF)


def new_rules(cfg, on="2026-12-01"):
    changed = copy.deepcopy(cfg)
    changed["notification_assistant"]["new_regulation_applies_from"] = on
    return changed


def test_months_before_keeps_the_day_or_takes_the_month_end():
    assert months_before(date(2027, 1, 31), 2) == date(2026, 11, 30)
    assert months_before(date(2027, 6, 30), 12) == date(2026, 6, 30)
    assert months_before(date(2027, 3, 31), 1) == date(2027, 2, 28)


def test_r_nt_1_two_months_today_with_the_legal_source(ds, results, cfg):
    views = {v.market_action_id: v for v in market_action_views(ds, results, AS_OF, cfg)}
    ma01 = views["MA01"]
    assert (ma01.clock.months, ma01.clock.regime) == (2, "current rules")
    assert "Directive 2001/83/EC" in ma01.clock.source
    assert (ma01.notify_by, ma01.status, ma01.days_left) == (date(2026, 11, 30), DUE_SOON, 11)
    assert (views["MA02"].notify_by, views["MA02"].status) == (
        date(2026, 10, 31),
        OVERDUE,
    )  # flagged: date passed
    assert views["MA03"].status == PLANNED and views["MA03"].authority == "Läkemedelsverket"


def test_r_nt_1_new_regulation_12_and_6_months_only_once_its_date_is_set(ds, results, cfg):
    assert cfg["notification_assistant"]["new_regulation_applies_from"] == ""  # D5: switched off
    later = new_rules(cfg)
    views = {v.market_action_id: v for v in market_action_views(ds, results, AS_OF, later)}
    assert (views["MA03"].clock.months, views["MA03"].notify_by) == (12, date(2026, 6, 30))  # withdrawal
    assert (views["MA02"].clock.months, views["MA02"].clock.regime) == (6, "new Regulation")  # suspension
    assert (
        notice_clock("permanent cessation", "PT", date(2026, 11, 30), [], later).months == 2
    )  # before the date


def test_r_nt_3_a_national_period_counts_only_when_sourced_and_verified(cfg):
    row = dict(
        country="DE", authority="BfArM", notice_months=6.0, legal_source="", verified_by="", verified_on=None
    )
    assert national_rule("DE", [row])[0] is None and "not verified" in national_rule("DE", [row])[1]
    assert notice_clock("temporary suspension", "DE", date(2027, 6, 1), [row], cfg).months == 2
    ok = {**row, "legal_source": "Test law § 1", "verified_by": "R. Weber", "verified_on": date(2026, 11, 1)}
    clock = notice_clock("temporary suspension", "DE", date(2027, 6, 1), [ok], cfg)
    assert (clock.months, clock.source, clock.regime) == (6, "Test law § 1", "DE national rule")
    shorter = {**ok, "notice_months": 1.0}
    assert (
        notice_clock("temporary suspension", "DE", date(2027, 6, 1), [shorter], cfg).months == 2
    )  # EU is longer


def test_alpenrose_national_rules_ship_unverified(ds):
    rows = ds.tables["national_notification_rules"]
    assert rows and all(r["notice_months"] is None and not r["verified_by"] for r in rows)


def test_r_nt_2_every_impacted_country_and_ema_for_a_centralised_product(ds, cfg):
    (gap,) = notification_gaps(ds, cfg)
    assert (gap.event_id, gap.group_id, gap.notified) == ("SH19", "G06", ["EU"])  # EMA already told
    countries = [c for c, _ in gap.missing]
    assert "DE" in countries and "MT" in countries and "NO" in countries and "EU" not in countries
    assert ("DE", "BfArM") in gap.missing


def test_r_nt_6_alternatives_or_a_higher_class_never_remove_a_country(ds, results, cfg):
    d = draft(ds, results, "SH19", "DE", cfg, alternatives="Two other insulin products are available")
    assert d.authority == "BfArM" and d.fields[[f.label for f in d.fields].index("Alternatives")].value
    (gap,) = notification_gaps(ds, cfg)
    assert len(gap.missing) == 15  # unchanged by alternatives
    texts = " ".join(t for row in assistant_tasks([], [gap], [], []) for t in row).lower()
    assert "not needed" not in texts and "no need" not in texts and "unnecessary" not in texts


def test_r_nt_4_minimum_fields_filled_or_marked_not_yet_known(ds, results, cfg):
    d = draft(ds, results, "SH19", "DE", cfg)
    assert not d.ready and d.missing_minimum == ["Expected end date"]  # a potential shortage: end unknown
    fields = {f.label: f for f in d.fields}
    assert fields["Marketing authorisation number"].value == "EU/1/24/1871/001-004"
    assert fields["Other authorities notified"].value == "EMA (EU) on 2026-09-15"
    assert fields["Contact"].minimum and fields["Contact"].value
    marked = draft(ds, results, "SH19", "DE", cfg, not_yet_known=["Expected end date"])
    assert marked.ready and {f.label: f.value for f in marked.fields}["Expected end date"] == NOT_YET_KNOWN
    with pytest.raises(KeyError):
        draft(ds, results, "SH99", "DE", cfg)


def test_r_nt_7_updates_while_open_and_a_resumption_notice_once_it_ended(ds, cfg):
    kinds = {(f.event_id, f.kind) for f in follow_ups(ds, AS_OF, cfg)}
    assert kinds == {("SH19", "update")}  # older resolved shortages are past the resumption window
    ended = copy.deepcopy(ds)
    ev = next(e for e in ended.tables["shortage_events"] if e["event_id"] == "SH19")
    ev.update(status="Resolved", end_date=date(2026, 11, 10))
    assert {(f.event_id, f.kind) for f in follow_ups(ended, AS_OF, cfg)} == {("SH19", "resumption")}
    ended.tables["shortage_notifications"].append(
        dict(
            notification_id="SH19-2",
            event_id="SH19",
            authority="EMA",
            country="EU",
            notified_on=date(2026, 11, 12),
        )
    )
    assert follow_ups(ended, AS_OF, cfg) == []


def test_r_nt_8_a_critical_product_needs_a_transfer_statement_under_the_new_regulation(ds, results, cfg):
    critical = copy.deepcopy(ds)
    p15 = next(p for p in critical.tables["products"] if p["product_id"] == "P15")
    assert results[p15["product_group_id"]]["union_list_match"]  # G15 is on the Union list
    now = {v.market_action_id: v for v in market_action_views(critical, results, AS_OF, cfg)}
    assert now["MA03"].before_notifying == []  # current rules: no such duty
    later = {v.market_action_id: v for v in market_action_views(critical, results, AS_OF, new_rules(cfg))}
    assert later["MA03"].before_notifying and "letter of access" in later["MA03"].before_notifying[0]
    assert later["MA02"].before_notifying == []  # a suspension, not a cessation


def test_tasks_from_the_assistant(ds, results, cfg):
    tasks = assistant_tasks(
        market_action_views(ds, results, AS_OF, cfg),
        notification_gaps(ds, cfg),
        follow_ups(ds, AS_OF, cfg),
        ["G01"],
    )
    titles = [t[2] for t in tasks]
    assert titles[0] == "Notify SÚKL of the temporary suspension of P01 in CZ" and tasks[0][0] == "urgent"
    assert "Notify 15 authorities of shortage SH19" in titles
    assert "Stock of G01 is red: is this a shortage to notify?" in titles


# ---- through the API ------------------------------------------------------------------------------

pytest.importorskip("fastapi", reason="install with pip install -e '.[api]'")
from fastapi.testclient import TestClient  # noqa: E402

from api.main import create_app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    return TestClient(create_app("sqlite://"))


@pytest.fixture(scope="module")
def dsid(client):
    return client.get("/datasets").json()[0]["id"]


def test_api_overview_and_tasks(client, dsid):
    n = client.get(f"/datasets/{dsid}/notifications").json()
    assert n["regime"] == "current rules" and n["new_regulation_applies_from"] == ""
    assert [a["market_action_id"] for a in n["market_actions"]] == ["MA02", "MA01", "MA03"]
    assert n["gaps"][0]["event_id"] == "SH19" and n["stock_checks"] == ["G01"]
    assert all(not r["national_period_used"] for r in n["national_rules"])
    kinds = [t["kind"] for t in client.get(f"/datasets/{dsid}/tasks").json()["tasks"]]
    assert kinds.count("notification") == 5


def test_api_draft_files(client, dsid):
    body = {"event_id": "SH19", "country": "DE", "not_yet_known": ["Expected end date"]}
    d = client.post(f"/datasets/{dsid}/notifications/draft", json=body).json()
    assert d["ready"] and d["authority"] == "BfArM"
    word = client.post(f"/datasets/{dsid}/notifications/draft-file", json=body)
    assert word.status_code == 200 and word.content[:2] == b"PK"  # a .docx is a zip file
    assert 'filename="notification_SH19_DE.docx"' in word.headers["content-disposition"]
    fields = client.post(
        f"/datasets/{dsid}/notifications/draft-file", params={"format": "csv"}, json=body
    ).text
    assert fields.splitlines()[0] == "field,value,minimum" and "Expected end date,not yet known,yes" in fields


def test_r_nt_5_recording_a_sent_notification_counts_in_r_sc_2(client, dsid):
    before = client.get(f"/datasets/{dsid}/groups/G01").json()["notification_count"]
    people = {p["name"]: p for p in client.get(f"/datasets/{dsid}/people").json()}
    costa = {"X-Person": str(people["P. Costa"]["id"]), "X-User": "P. Costa"}
    body = {
        "event_id": "SH05",
        "country": "PL",
        "authority": "URPL",
        "notified_on": "2026-02-10",
        "authority_reference": "URPL/2026/77 (fictional)",
        "user": "P. Costa",
    }
    novak = {"X-Person": str(people["S. Novak"]["id"]), "X-User": "S. Novak"}
    assert (
        client.post(
            f"/datasets/{dsid}/notifications/record", json={**body, "user": "S. Novak"}, headers=novak
        ).status_code
        == 403
    )
    r = client.post(f"/datasets/{dsid}/notifications/record", json=body, headers=costa)
    assert r.status_code == 201 and r.json()["notification_id"].startswith("SH05-")
    assert client.get(f"/datasets/{dsid}/groups/G01").json()["notification_count"] == before + 1
    row = next(
        n
        for n in client.get(f"/datasets/{dsid}/tables/shortage_notifications").json()
        if n["notification_id"] == r.json()["notification_id"]
    )
    assert row["authority_reference"] == "URPL/2026/77 (fictional)"


def test_r_nt_5_a_market_action_recorded_as_notified(client, dsid):
    r = client.post(
        f"/datasets/{dsid}/market-actions/MA01/notified",
        json={"notified_on": "2026-11-19", "authority_reference": "INF-1", "user": "P. Costa"},
    )
    assert r.status_code == 200
    ma01 = next(
        a
        for a in client.get(f"/datasets/{dsid}/notifications").json()["market_actions"]
        if a["market_action_id"] == "MA01"
    )
    assert ma01["status"] == NOTIFIED
