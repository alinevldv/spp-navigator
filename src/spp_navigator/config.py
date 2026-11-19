"""Load rule settings from config/rules.yaml."""

from pathlib import Path

import yaml


def load_config(path: str | Path = "config/rules.yaml") -> dict:
    """Return the settings as a plain dictionary."""
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)
