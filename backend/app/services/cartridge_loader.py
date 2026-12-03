"""Versioned JSON Jurisdiction Cartridge loader with [NOT SOURCED] discipline."""
from __future__ import annotations

from functools import lru_cache
import json
from pathlib import Path

CARTRIDGES_DIR = Path(__file__).resolve().parents[1] / "cartridges"
SUPPORTED_CARTRIDGES = ("tx_trcp", "fed_frcp", "ca_ccp", "us_univ")


@lru_cache(maxsize=16)
def load_cartridge(jurisdiction_id: str) -> dict:
    cid = jurisdiction_id if jurisdiction_id in SUPPORTED_CARTRIDGES else "us_univ"
    path = CARTRIDGES_DIR / f"{cid}.json"
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def list_cartridges() -> list[dict]:
    return [load_cartridge(cid) for cid in SUPPORTED_CARTRIDGES]


def get_rule(cartridge: dict, rule_key: str) -> dict:
    rules = cartridge.get("rules", {})
    if rule_key in rules:
        return rules[rule_key]
    return {
        "citation": "[NOT SOURCED]",
        "text": f"[NOT SOURCED] — Rule '{rule_key}' is not loaded for {cartridge.get('short', 'this jurisdiction')}.",
    }
