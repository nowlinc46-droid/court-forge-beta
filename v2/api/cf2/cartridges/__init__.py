"""Initialize and export registered jurisdiction cartridges (TX default + BC pack)."""
from __future__ import annotations

from cf2.cartridges.base import (
    JurisdictionCartridge,
    enabled_jurisdiction_codes,
    enabled_track_codes,
    get_cartridge,
    list_enabled_cartridges,
)
from cf2.cartridges.bc import register_bc
from cf2.cartridges.tx import register_tx

register_tx()
register_bc()

__all__ = [
    "JurisdictionCartridge",
    "enabled_jurisdiction_codes",
    "enabled_track_codes",
    "get_cartridge",
    "list_enabled_cartridges",
]
