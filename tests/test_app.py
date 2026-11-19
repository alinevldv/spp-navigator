"""Smoke test: every page of the Streamlit app runs on the Alpenrose data without an error."""

import os
from pathlib import Path

import pytest

os.environ["SPP_DB_URL"] = "sqlite://"  # an in-memory database: the tests never write a file

st_testing = pytest.importorskip("streamlit.testing.v1", reason="install with pip install -e '.[app]'")
APP = str(Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py")


@pytest.fixture
def app():
    at = st_testing.AppTest.from_file(APP, default_timeout=60)
    at.run()
    assert not at.exception, at.exception
    return at


def test_portfolio_page_shows_summary(app):
    # The summary tiles are HTML with an "i" explanation each; check the numbers inside them.
    html = " ".join(m.value for m in app.markdown)
    assert "In scope<span class='spp-i'" in html and "<div class='v'>19</div>" in html
    assert "High<span class='spp-i'" in html and "<div class='v'>8</div>" in html
    assert "Final risk classification" in html  # the explanation text is on the page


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


def test_edit_page_signs_off_and_logs(app):
    app.sidebar.text_input[0].input("Test User").run()
    app.session_state["group"] = "G02"
    app.switch_page("screens/edit_data.py").run()
    sign = next(b for b in app.button if b.label == "Sign off")
    sign.click().run()
    assert not app.exception, app.exception
    assert app.session_state["data"].ds.signoffs  # reloaded from the database after the sign-off
    assert any(s["product_group_id"] == "G02" for s in app.session_state["data"].ds.signoffs)
