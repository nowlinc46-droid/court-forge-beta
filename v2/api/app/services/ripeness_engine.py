"""Thin compatibility facade delegating strictly to the canonical CaseTruthRecord engine.

Eliminates duplicate date, count, readiness, or ripeness math anywhere in the backend.
"""
from __future__ import annotations

from app.db.models import CaseRecord
from app.schemas import DeadlineOut, ReadinessOut, RipenessActionOut
from app.services.cartridge_loader import load_cartridge
from app.services.case_truth import build_case_truth


def evaluate_ripeness(case: CaseRecord, cartridge: dict) -> list[RipenessActionOut]:
    return build_case_truth(case, cartridge).ripeness_actions


def compute_readiness(case: CaseRecord, cartridge: dict | None = None) -> ReadinessOut:
    cart = cartridge or load_cartridge(case.jurisdiction_id)
    return build_case_truth(case, cart).readiness


def serialize_deadlines(case: CaseRecord, cartridge: dict | None = None) -> list[DeadlineOut]:
    cart = cartridge or load_cartridge(case.jurisdiction_id)
    truth = build_case_truth(case, cart)
    return [DeadlineOut(**d.model_dump()) for d in truth.deadlines]
