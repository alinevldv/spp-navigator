"""The API as it runs inside a visitor's browser on GitHub Pages (api/browser.py): the same answers
as over the network. The browser itself is covered by web/e2e-pages."""

import asyncio
import json

import pytest
from fastapi.testclient import TestClient

from api import browser
from api.main import create_app


@pytest.fixture(scope="module")
def app():
    return browser.start("sqlite://")


def ask(app, method, target, body=None, headers=()):
    content = json.dumps(body).encode() if body is not None else b""
    headers = [("Content-Type", "application/json"), *headers]
    return asyncio.run(browser.call(app, method, target, headers, content))


@pytest.mark.parametrize(
    "target",
    [
        "/datasets/1/portfolio?as_of=2026-11-19",
        "/datasets/1/groups/G04?as_of=2026-11-19",
        "/datasets/1/groups/G04/sensitivity",
        "/datasets/99/portfolio",  # a refusal is passed on too
    ],
)
def test_same_answer_as_over_the_network(app, target):
    status, headers, content = ask(app, "GET", target)
    network = TestClient(create_app("sqlite://")).get(target)
    assert (status, content) == (network.status_code, network.content)
    assert dict(headers)["content-type"] == network.headers["content-type"]


def test_files_arrive_whole(app):
    status, headers, content = ask(app, "GET", "/datasets/1/groups/G01/evidence-pack?as_of=2026-11-19&user=T")
    assert status == 200 and content[:2] == b"PK"
    assert "filename" in dict(headers)["content-disposition"]


def test_roles_are_still_checked(app, monkeypatch):
    monkeypatch.setenv("SPP_REQUIRE_SIGN_IN", "true")
    assert ask(app, "POST", "/datasets/1/oversight", {})[0] == 401
    assert ask(app, "POST", "/datasets/1/oversight", {}, [("X-Person", "test")])[0] != 401


def test_a_database_replaced_by_another_tab_is_read_again(tmp_path):
    mine, theirs = tmp_path / "mine.sqlite", tmp_path / "theirs.sqlite"
    here, other_tab = browser.start(f"sqlite:///{mine}"), browser.start(f"sqlite:///{theirs}")
    ask(other_tab, "PATCH", "/datasets/1", {"name": "Renamed elsewhere", "user": "T"})
    mine.write_bytes(theirs.read_bytes())
    browser.reload_database(here)
    assert json.loads(ask(here, "GET", "/datasets")[2])[0]["name"] == "Renamed elsewhere"


def test_a_failure_inside_is_a_500_not_a_crash():
    broken = browser.start("sqlite://")
    broken.state.engine.db = None
    assert ask(broken, "GET", "/datasets")[0] == 500
