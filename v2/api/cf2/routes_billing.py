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
from sqlalchemy import select
from sqlalchemy.orm import Session

from cf2.db import get_db
from cf2.models import Case, ServiceOrder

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


def is_binder_unlocked(db: Session, case_id: str) -> bool:
    mode = (os.getenv("CF2_PAYWALL_MODE") or "off").strip().lower()
    if mode == "off":
        return True
    paid = db.scalars(
        select(ServiceOrder).where(
            ServiceOrder.case_id == case_id,
            ServiceOrder.service_kind == "binder_artifact",
            ServiceOrder.status == "completed",
        )
    ).first()
    return bool(paid)


@router.post("/cases/{case_id}/billing/checkout")
def start_binder_checkout(case_id: str, db: Session = Depends(get_db)):
    """Create a transparent price-shown-first checkout order for the Compiled Interactive Case Binder PDF."""
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(404, "Case not found")

    cents = binder_price_cents()
    mode = (os.getenv("CF2_PAYWALL_MODE") or "off").strip().lower()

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
    payload = await request.json()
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
