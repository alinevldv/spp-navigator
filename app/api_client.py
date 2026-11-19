"""Optional: let the Streamlit app read from the HTTP API instead of the package (PLAN.md step 9).

Set SPP_API_URL (for example http://localhost:8000) to use it. Presentation only: the API returns
exactly what spp_navigator.views returns, so the pages display the same numbers either way.
"""

import os
from datetime import date

import httpx


def api_url() -> str | None:
    """The API base URL from the environment, or None to use the package directly."""
    return os.environ.get("SPP_API_URL") or None


def fetch_portfolio(client: httpx.Client, dataset_name: str, as_of: date) -> dict:
    """The portfolio (summary, countries, rows) of the dataset with this name, from the API."""
    datasets = client.get("/datasets").raise_for_status().json()
    match = next((d for d in datasets if d["name"] == dataset_name), None)
    if match is None:
        raise LookupError(f"The API has no dataset named '{dataset_name}'")
    response = client.get(f"/datasets/{match['id']}/portfolio", params={"as_of": as_of.isoformat()})
    return response.raise_for_status().json()


def client(base_url: str) -> httpx.Client:
    return httpx.Client(base_url=base_url, timeout=30)
