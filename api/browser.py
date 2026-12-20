"""Run the API inside a visitor's browser, for the GitHub Pages version (docs/HOSTING.md).

GitHub Pages only serves files, so there Python itself runs in the browser (Pyodide). There is no
network between the web app and the API: the web app hands each call to `call()`, which passes it to
the same FastAPI app the hosted version uses. No rule, check or endpoint is different.
"""

import logging
import sys
from urllib.parse import unquote

from fastapi import FastAPI

log = logging.getLogger("spp_navigator.browser")


async def _run_here(func, *args, **_options):
    """Stands in for 'run this in another thread': a browser's Python has one thread only."""
    return func(*args)


def start(db_url: str) -> FastAPI:
    """Build the API. The timer for supplier reminders and alert digests is not started here."""
    if sys.platform == "emscripten":
        import anyio.to_thread

        anyio.to_thread.run_sync = _run_here
    from .main import create_app

    return create_app(db_url)


def reload_database(app: FastAPI) -> None:
    """The database file was replaced (another tab saved a change): forget everything read from it."""
    engine = app.state.engine
    engine.db.dispose()
    engine._cache.clear()
    engine._union_cache = (None,)


async def call(
    app: FastAPI, method: str, target: str, headers: list[tuple[str, str]], body: bytes
) -> tuple[int, list[tuple[str, str]], bytes]:
    """One API call: (status, headers, content). `target` is the path with its query, as in a URL."""
    path, _, query = target.partition("?")
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method,
        "scheme": "https",
        "path": unquote(path),
        "raw_path": path.encode(),
        "root_path": "",
        "query_string": query.encode(),
        "headers": [(k.lower().encode("latin-1"), v.encode("latin-1")) for k, v in headers],
        "client": ("browser", 0),
        "server": ("browser", 443),
    }
    answer: dict = {"status": 500, "headers": [], "body": bytearray()}

    async def receive() -> dict:
        return {"type": "http.request", "body": body, "more_body": False}

    async def send(message: dict) -> None:
        if message["type"] == "http.response.start":
            answer["status"] = message["status"]
            answer["headers"] = [(k.decode("latin-1"), v.decode("latin-1")) for k, v in message["headers"]]
        elif message["type"] == "http.response.body":
            answer["body"] += message.get("body", b"")

    try:
        await app(scope, receive, send)
    except Exception:  # noqa: BLE001 - as on a server: the caller gets "500", the log the details
        log.exception("%s %s failed", method, path)
    return answer["status"], answer["headers"], bytes(answer["body"])
