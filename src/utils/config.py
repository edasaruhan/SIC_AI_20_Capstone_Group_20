"""Shared helpers for loading project configuration and paths."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = ROOT / "config" / "config.yaml"


@lru_cache(maxsize=1)
def load_config() -> dict:
    return yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))


def path_from_config(key: str) -> Path:
    """Resolve a path stored under ``data.<key>`` in config.yaml relative to the repo root."""
    return ROOT / load_config()["data"][key]


def load_emission_factors() -> dict[str, float]:
    with open(path_from_config("emission_factors_path"), encoding="utf-8") as f:
        return json.load(f)["emission_factors_gco2_per_kwh"]
