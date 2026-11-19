"""Recovery options per product (PLAN.md step 18)."""

import pytest
from conftest import ALPENROSE

from spp_navigator.loaders import load_dataset
from spp_navigator.recovery import recovery_options


@pytest.fixture(scope="module")
def ds():
    return load_dataset(ALPENROSE)


def test_G14_inactive_backup_site_270_days(ds):
    opt = recovery_options(ds, "G14").options[0]
    assert (opt.kind, opt.site_id, opt.step_code, opt.activation_days) == (
        "inactive registered site",
        "S05",
        "FinProdMan",
        270,
    )


def test_G13_submitted_site_120_days(ds):
    opt = recovery_options(ds, "G13").options[0]
    assert (opt.kind, opt.site_id, opt.activation_days) == ("submitted site", "S07", 120)


def test_M_01_named_alternative_G01_second_api_source(ds):
    named = [o for o in recovery_options(ds, "G01").options if o.kind == "named alternative"]
    assert [o.site_id for o in named] == ["S13"] and named[0].source == "M-01 risk control strategy"


def test_crisis_list_alternatives_G15(ds):
    assert {o.site_id for o in recovery_options(ds, "G15").options} == {"S03", "S20"}


def test_known_activation_times_come_first(ds):
    for gid in ("G13", "G14", "G15", "G01"):
        days = [o.activation_days for o in recovery_options(ds, gid).options]
        known = [d for d in days if d is not None]
        assert days[: len(known)] == sorted(known)


def test_past_mitigations_with_durations(ds):
    past = {p.code: p for p in recovery_options(ds, "G01").past_mitigations}
    assert set(past["PrioSupCritCustom"].events) == {"SH01", "SH05"}
    assert past["ChangeTransport"].average_duration_days == 50  # SH02: 1 Oct to 20 Nov 2025
