"""Transparent Artifact Billing Router (Free to Prepare · Pay for Artifacts · Price Shown First).

- Default local / beta promo mode: CF2_PAYWALL_MODE=off (Binder unlocked immediately; price still shown transparently).
- Production web checkout: CF2_PAYWALL_MODE=stripe + STRIPE_SECRET_KEY -> Stripe Checkout Session -> webhook completes ServiceOrder.
- Configurable price: CF2_BINDER_PRICE_CENTS (default 4900 = $49.00).
"""
from __future__ import annotations

import os
from datetime import datetime

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from cf2.db import get_db
from cf2.models import Case, Clock, Fact, Party, ServiceOrder, User, WhopEntitlement

router = APIRouter(prefix="/api/v2")


def binder_price_cents() -> int:
    raw = (os.getenv("CF2_BINDER_PRICE_CENTS") or "4900").strip()
    try:
        val = int(raw)
        return val if val >= 0 else 4900
    except ValueError:
        return 4900


def binder_price_display() -> str:
    return f"${binder_price_cents() / 100.0:,.2f}"


def check_pipeline_earned(db: Session, case: Case) -> dict:
    """Verify the case completed Intake + Clocks + 6/6 Pre-Flight Scanner before earning the free Beta Binder."""
    missing: list[str] = []
    has_party = db.scalars(select(Party.id).where(Party.case_id == case.id, Party.confirmed.is_(True))).first() is not None
    has_fact = db.scalars(select(Fact.id).where(Fact.case_id == case.id, Fact.confirmed.is_(True))).first() is not None
    if not (has_party or has_fact):
        missing.append("Confirm at least one Party or Fact in My Clerk Kiosk (Stage 1 · Intake)")

    has_clock = db.scalars(select(Clock.id).where(Clock.case_id == case.id, Clock.due_date.is_not(None))).first() is not None
    if not has_clock:
        missing.append("Compute at least one Texas statutory deadline on the Wall Calendar (Stage 2 · Clocks)")

    scan = (case.m6_state or {}).get("preflight_scan") or {}
    if not scan.get("ready"):
        missing.append("Pass the 6/6 Pre-Flight Scanner on your filing PDF in eFile Workbench (Stage 4)")

    return {"earned": len(missing) == 0, "missing": missing}


def is_binder_unlocked(db: Session, case_id: str) -> bool:
    mode = (os.getenv("CF2_PAYWALL_MODE") or "beta_earned").strip().lower()
    if mode == "off":
        return True
    case = db.get(Case, case_id)
    if case and (case.m6_state or {}).get("binder_paid"):
        return True
    if case and case.user_id:
        from cf2.routes_auth import is_vip_user
        user = db.get(User, case.user_id)
        if user and is_vip_user(user):
            return True
        if user and user.email:
            trk_low = (case.track or "civil").lower()
            allowed_kinds = (
                ("family_suite",)
                if trk_low == "family"
                else (
                    ("criminal_suite",)
                    if trk_low == "criminal"
                    else (("eviction_suite",) if trk_low == "eviction" else ("civil_suite",))
                )
            )
            ent = db.scalar(
                select(WhopEntitlement).where(
                    WhopEntitlement.email == user.email.strip().lower(),
                    WhopEntitlement.product_kind.in_(allowed_kinds),
                )
            )
            if ent is not None:
                return True
    paid = db.scalars(
        select(ServiceOrder).where(
            ServiceOrder.case_id == case_id,
            ServiceOrder.service_kind == "binder_artifact",
            ServiceOrder.status == "completed",
        )
    ).first()
    return bool(paid)


class BetaUnlockIn(BaseModel):
    wtp_answer: str = "yes_anchor"  # yes_anchor | lower_29 | only_free | skip


@router.post("/cases/{case_id}/billing/beta-unlock")
def beta_unlock_binder(case_id: str, body: BetaUnlockIn, db: Session = Depends(get_db)):
    """Value Moment unlock: requires Intake + Clocks + 6/6 Scanner (when beta_earned), logs PII-free WTP tap, unlocks unlimited recompiles for this case."""
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(404, "Case not found")

    mode = (os.getenv("CF2_PAYWALL_MODE") or "beta_earned").strip().lower()
    if mode in ("whop", "stripe") and not is_binder_unlocked(db, case.id):
        raise HTTPException(
            402,
            f"Compiled Case Binder ({binder_price_display()}) requires checkout unlock in {mode} mode.",
        )
    earned_info = check_pipeline_earned(db, case)
    if mode != "off" and not earned_info["earned"]:
        raise HTTPException(
            409,
            {"detail": "Complete Intake, Clocks, and 6/6 Pre-Flight Scanner first to earn your free Beta Binder.", "missing": earned_info["missing"]},
        )

    ans = (body.wtp_answer or "skip").strip().lower()
    if ans not in ("yes_anchor", "lower_29", "only_free", "skip"):
        ans = "skip"

    cents = binder_price_cents()
    db.add(
        ServiceOrder(
            case_id=case.id,
            service_kind="wtp_signal",
            station_id="S15",
            status="completed",
            provider="beta_value_moment",
            amount_cents=cents,
            payload={
                "anchor_cents": cents,
                "answer": ans,
                "role": case.role or "",
                "court_tier": case.court_tier or "",
            },
            completed_at=datetime.utcnow(),
        )
    )

    existing_unlock = db.scalars(
        select(ServiceOrder).where(
            ServiceOrder.case_id == case.id,
            ServiceOrder.service_kind == "binder_artifact",
            ServiceOrder.status == "completed",
        )
    ).first()
    if not existing_unlock:
        db.add(
            ServiceOrder(
                case_id=case.id,
                service_kind="binder_artifact",
                station_id="S15",
                status="completed",
                provider="beta_earned",
                amount_cents=0,
                payload={"list_price_cents": cents, "unlimited_recompiles": True},
                completed_at=datetime.utcnow(),
            )
        )
    db.commit()
    return {
        "unlocked": True,
        "unlimited_recompiles": True,
        "wtp_recorded": ans,
        "download_url": f"/api/v2/cases/{case.id}/binder.pdf",
    }


@router.post("/cases/{case_id}/billing/checkout")
def start_binder_checkout(case_id: str, db: Session = Depends(get_db)):
    """Create a transparent price-shown-first checkout order for the Compiled Interactive Case Binder PDF."""
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(404, "Case not found")

    cents = binder_price_cents()
    mode = (os.getenv("CF2_PAYWALL_MODE") or "beta_earned").strip().lower()

    if mode == "off":
        order = ServiceOrder(
            case_id=case.id,
            service_kind="binder_artifact",
            station_id="S15",
            status="completed",
            provider="beta_promo",
            amount_cents=0,
            payload={"list_price_cents": cents, "note": "Beta tester promo unlock"},
            completed_at=datetime.utcnow(),
        )
        db.add(order)
        db.commit()
        return {
            "order_id": order.id,
            "status": "completed",
            "unlocked": True,
            "price_display": binder_price_display(),
            "download_url": f"/api/v2/cases/{case.id}/binder.pdf",
        }

    if mode == "whop":
        if is_binder_unlocked(db, case.id):
            return {
                "status": "completed",
                "unlocked": True,
                "price_display": binder_price_display(),
                "download_url": f"/api/v2/cases/{case.id}/binder.pdf",
            }
        from cf2.cartridges import tx_municipal
        trk_low = (case.track or "civil").lower()
        if trk_low == "family":
            whop_url = (
                os.getenv("CF2_WHOP_FAMILY_URL")
                or "https://whop.com/courtforge-pro-se-courthouse/texas-family-custody-suite"
            ).strip()
            price_disp = "$49.00"
        elif trk_low == "eviction":
            whop_url = (
                os.getenv("CF2_WHOP_EVICTION_URL")
                or "https://whop.com/courtforge-pro-se-courthouse/texas-housing-evictions-pass-trcp-510/"
            ).strip()
            price_disp = "$49.00"
        else:
            whop_url = (os.getenv("CF2_WHOP_CIVIL_URL") or tx_municipal.WHOP_CIVIL_SUITE_URL).strip()
            price_disp = binder_price_display()
        return {
            "status": "pending",
            "unlocked": False,
            "price_display": price_disp,
            "checkout_url": whop_url,
        }

    stripe_key = (os.getenv("STRIPE_SECRET_KEY") or "").strip()
    if not stripe_key:
        raise HTTPException(503, "Stripe checkout is enabled (CF2_PAYWALL_MODE=stripe) but STRIPE_SECRET_KEY is not set.")

    origin = (os.getenv("CF2_PUBLIC_ORIGIN") or "http://127.0.0.1:8790").rstrip("/")
    order = ServiceOrder(
        case_id=case.id,
        service_kind="binder_artifact",
        station_id="S15",
        status="pending",
        provider="stripe",
        amount_cents=cents,
    )
    db.add(order)
    db.flush()

    resp = httpx.post(
        "https://api.stripe.com/v1/checkout/sessions",
        auth=(stripe_key, ""),
        data={
            "mode": "payment",
            "success_url": f"{origin}/?binder_paid=1&case_id={case.id}",
            "cancel_url": f"{origin}/?binder_cancelled=1&case_id={case.id}",
            "client_reference_id": order.id,
            "metadata[order_id]": order.id,
            "metadata[case_id]": case.id,
            "line_items[0][quantity]": "1",
            "line_items[0][price_data][currency]": "usd",
            "line_items[0][price_data][unit_amount]": str(cents),
            "line_items[0][price_data][product_data][name]": "CourtForge TX — Interactive Case & Trial Binder PDF",
            "line_items[0][price_data][product_data][description]": "Bates-stamped, hyperlinked Texas Case Binder compiled from your confirmed record.",
        },
        timeout=20.0,
    )
    if resp.status_code >= 400:
        db.rollback()
        raise HTTPException(502, "Could not initialize Stripe Checkout session.")

    sess = resp.json()
    order.external_ref = str(sess.get("id") or "")
    db.commit()
    return {
        "order_id": order.id,
        "status": "pending",
        "unlocked": False,
        "price_display": binder_price_display(),
        "checkout_url": sess.get("url", ""),
    }


@router.post("/billing/stripe-webhook")
async def stripe_webhook(request: Request, db: Session = Depends(get_db)):
    """Receive Stripe checkout.session.completed events to unlock the Compiled Case Binder artifact."""
    import hashlib
    import hmac
    import json

    raw = await request.body()
    mode = (os.getenv("CF2_PAYWALL_MODE") or "beta_earned").strip().lower()
    auth_on = (os.getenv("CF2_AUTH_REQUIRED") or "off").strip().lower() in ("on", "true", "1", "yes")
    wh_secret = (os.getenv("STRIPE_WEBHOOK_SECRET") or "").strip()
    if mode == "stripe" and auth_on and not wh_secret:
        raise HTTPException(503, "Stripe webhook secret is not configured.")
    if wh_secret:
        sig_hdr = (request.headers.get("stripe-signature") or "").strip()
        parts = dict(p.split("=", 1) for p in sig_hdr.split(",") if "=" in p)
        ts = parts.get("t", "").strip()
        v1 = parts.get("v1", "").strip()
        if not ts or not v1:
            raise HTTPException(401, "Missing Stripe webhook signature.")
        signed_payload = f"{ts}.{raw.decode('utf-8', errors='replace')}".encode("utf-8")
        expected = hmac.new(wh_secret.encode("utf-8"), signed_payload, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(v1, expected):
            raise HTTPException(401, "Invalid Stripe webhook signature.")

    payload = json.loads(raw.decode("utf-8") or "{}")
    evt_type = str(payload.get("type") or "")
    if evt_type == "checkout.session.completed":
        obj = (payload.get("data") or {}).get("object") or {}
        order_id = str(obj.get("client_reference_id") or (obj.get("metadata") or {}).get("order_id") or "")
        if order_id:
            order = db.get(ServiceOrder, order_id)
            if order and order.status != "completed":
                order.status = "completed"
                order.completed_at = datetime.utcnow()
                db.commit()
    return {"received": True}
