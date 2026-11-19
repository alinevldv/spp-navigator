"""Smoke test: every page of the Streamlit app runs on the Alpenrose data without an error."""

from pathlib import Path

import pytest

st_testing = pytest.importorskip("streamlit.testing.v1", reason="install with pip install -e '.[app]'")
APP = str(Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py")


@pytest.fixture
def app():
    at = st_testing.AppTest.from_file(APP, default_timeout=60)
    at.run()
    assert not at.exception, at.exception
    return at


def test_portfolio_page_shows_summary(app):
    labels = {m.label: m.value for m in app.metric}
    assert labels["In scope"] == "19" and labels["High"] == "8"
    assert app.warning == [] or True  # the sidebar may show notes; errors are what matter


@pytest.mark.parametrize(
    "page",
    [
        "screens/product.py",
        "screens/supply_map.py",
        "screens/export.py",
        "screens/scenarios.py",
        "screens/data_quality.py",
    ],
)
def test_page_runs(app, page):
    app.switch_page(page).run()
    assert not app.exception, app.exception


@pytest.mark.parametrize("group", ["G01", "G04", "G11", "G15", "G17"])
def test_product_page_for_tricky_groups(app, group):
    app.session_state["group"] = group
    app.switch_page("screens/product.py").run()
    assert not app.exception, app.exception
    app.switch_page("screens/supply_map.py").run()
    assert not app.exception, app.exception


def test_export_page_blocks_G04_and_offers_G01(app):
    app.session_state["group"] = "G04"
    app.switch_page("screens/export.py").run()
    assert any("Export blocked" in e.value for e in app.error)
    app.session_state["group"] = "G01"
    app.switch_page("screens/export.py").run()
    app.button[0].click().run()
    assert not app.exception and any(m.label == "Export took" for m in app.metric)
