"""Jurisdiction Cartridge Registry & Protocol (TX default + BC pack on the same spine)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Callable


@dataclass(frozen=True)
class JurisdictionCartridge:
    code: str  # "TX" | "BC"
    name: str
    short_label: str
    currency: str
    timezone: str
    efiling_portal: str
    efiling_url: str
    official_forms_url: str
    redaction_rule: str
    non_upl_cite: str
    court_tiers: dict[str, dict[str, Any]]
    claim_families: dict[str, dict[str, Any]]
    forms_library: list[dict[str, Any]]
    regulator_checklists: dict[str, list[dict[str, str]]] = field(default_factory=dict)
    blueprint_ids: dict[str, str] = field(default_factory=dict)
    verification_warnings: list[dict[str, str]] = field(default_factory=list)
    roll_day_fn: Callable[[date], tuple[date, str]] | None = None
    answer_deadline_fn: Callable[[date, str], dict[str, Any]] | None = None
    discovery_clocks_fn: Callable[[date, str], list[dict[str, Any]]] | None = None
    appeal_deadline_fn: Callable[[date, str], dict[str, Any]] | None = None

    def to_public_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "name": self.name,
            "short_label": self.short_label,
            "currency": self.currency,
            "efiling_portal": self.efiling_portal,
            "efiling_url": self.efiling_url,
            "official_forms_url": self.official_forms_url,
            "redaction_rule": self.redaction_rule,
            "non_upl_cite": self.non_upl_cite,
            "court_tiers": self.court_tiers,
            "claim_families": self.claim_families,
            "regulator_checklists": self.regulator_checklists,
            "blueprint_ids": self.blueprint_ids,
            "verification_warnings": self.verification_warnings,
        }


_REGISTRY: dict[str, JurisdictionCartridge] = {}


def register_cartridge(cartridge: JurisdictionCartridge) -> None:
    _REGISTRY[cartridge.code.upper()] = cartridge


def enabled_jurisdiction_codes() -> list[str]:
    """Env-gated list of enabled jurisdictions.
    Render Texas Beta sets CF2_ENABLED_JURISDICTIONS=TX to keep WTP data clean.
    Local dev defaults to TX,BC.
    """
    raw = (os.getenv("CF2_ENABLED_JURISDICTIONS") or "TX,BC").strip()
    codes = [c.strip().upper() for c in raw.split(",") if c.strip()]
    valid = [c for c in codes if c in _REGISTRY]
    return valid or ["TX"]


def get_cartridge(code: str | None = "TX") -> JurisdictionCartridge:
    key = (code or "TX").strip().upper()
    if key in _REGISTRY:
        return _REGISTRY[key]
    return _REGISTRY["TX"]


def blueprint_id_for(code: str, track: str, role: str) -> str:
    cartridge = get_cartridge(code)
    key = f"{(track or 'civil').strip().lower()}:{(role or 'plaintiff').strip().lower()}"
    return cartridge.blueprint_ids.get(key) or cartridge.blueprint_ids.get(track) or f"{cartridge.code.lower()}_{track}"


def list_enabled_cartridges() -> list[dict[str, Any]]:
    return [_REGISTRY[c].to_public_dict() for c in enabled_jurisdiction_codes() if c in _REGISTRY]


VALID_TRACKS = ("civil", "family", "municipal", "criminal", "eviction")


def enabled_track_codes() -> list[str]:
    """Env-gated list of enabled court tracks.
    Render Texas Civil Beta sets CF2_ENABLED_TRACKS=civil to keep beta isolated.
    Local dev defaults to civil,family,municipal.
    """
    raw = (os.getenv("CF2_ENABLED_TRACKS") or "civil,family,municipal").strip().lower()
    codes = [c.strip() for c in raw.split(",") if c.strip() in VALID_TRACKS]
    return codes or ["civil"]
