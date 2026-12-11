"""Loads the shared 1-to-1 station map (v2/shared/stations.json) used by both server and web."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

SHARED_MAP = Path(__file__).resolve().parents[2] / "shared" / "stations.json"
CLOSED = "CLOSED"


@lru_cache(maxsize=1)
def load_map() -> dict:
    return json.loads(SHARED_MAP.read_text(encoding="utf-8"))


def station_ids() -> list[str]:
    return [s["id"] for s in load_map()["stations"]]


def get_station(station_id: str) -> dict | None:
    return next((s for s in load_map()["stations"] if s["id"] == station_id), None)


def transitions() -> dict[str, list[str]]:
    return load_map()["transitions"]


def branches(station_id: str) -> list[dict]:
    return load_map().get("branches", {}).get(station_id, [])


def posture(posture_id: str) -> dict | None:
    return next((p for p in load_map()["postures"] if p["id"] == posture_id), None)
