"""Automated Deadline Alerts (Resend Email + Twilio SMS + $0 Sandbox Mode).

Strictly Non-UPL: sends clerical date reminders for user-computed court clocks
at 14 days, 7 days, 48 hours (2 days), and Day-Of. Stores preferences inside
case.m6_state["alert_prefs"] so DELETE /api/v2/cases/{id} wipes everything cleanly.
"""
from __future__ import annotations

import os
from datetime import date, datetime, timezone
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from cf2 import clocks
from cf2.models import Case, Clock, DeadlineOverride, Party, User

DEFAULT_CADENCE = [14, 7, 2, 0]


def alert_channels_mode() -> dict[str, str]:
    email_live = bool((os.environ.get("RESEND_API_KEY") or "").strip())
    sms_live = all(
        bool((os.environ.get(k) or "").strip())
        for k in ("TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_FROM_NUMBER")
    )
    return {
        "email": "live" if email_live else "sandbox",
        "sms": "live" if sms_live else "sandbox",
    }


def collect_upcoming_deadlines(db: Session, case: Case) -> list[dict[str, Any]]:
    """Collect all computed Clock rows, DeadlineOverrides, and back-wing dates with days_until."""
    today = clocks.today_tx()
    rows: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()

    for clk in db.scalars(select(Clock).where(Clock.case_id == case.id)).all():
        if not clk.due_date:
            continue
        iso = clk.due_date.isoformat()
        key = (clk.kind or clk.label, iso)
        if key in seen:
            continue
        seen.add(key)
        rows.append({
            "key": f"clk:{clk.kind or clk.id}",
            "label": clk.label or clk.kind,
            "due_date": iso,
            "days_until": (clk.due_date - today).days,
            "rule_cite": clk.rule_cite or "",
        })

    for ov in db.scalars(select(DeadlineOverride).where(DeadlineOverride.case_id == case.id)).all():
        if not ov.due_date:
            continue
        iso = ov.due_date.isoformat()
        key = (ov.kind or ov.label, iso)
        if key in seen:
            continue
        seen.add(key)
        rows.append({
            "key": f"ov:{ov.kind or ov.id}",
            "label": ov.label or ov.kind,
            "due_date": iso,
            "days_until": (ov.due_date - today).days,
            "rule_cite": ov.rule_cite or "",
        })

    bw = dict(case.back_wing_dates or {})
    for field, lbl in (("trial_on", "Trial Date"), ("msj_hearing_on", "Summary Judgment Hearing")):
        raw = str(bw.get(field) or "")[:10]
        if raw:
            try:
                d = date.fromisoformat(raw)
                key = (field, raw)
                if key not in seen:
                    seen.add(key)
                    rows.append({
                        "key": f"bw:{field}",
                        "label": lbl,
                        "due_date": raw,
                        "days_until": (d - today).days,
                        "rule_cite": "Court Setting",
                    })
            except ValueError:
                pass

    rows.sort(key=lambda r: r["due_date"])
    return rows


def _default_user_email(db: Session, case: Case) -> str:
    parties = list(db.scalars(select(Party).where(Party.case_id == case.id)).all())
    me = next((p for p in parties if p.is_user and p.email), None)
    if me and me.email:
        return me.email.strip()
    if case.user_id:
        u = db.get(User, case.user_id)
        if u and u.email:
            return u.email.strip()
    return ""


def get_alert_state(db: Session, case: Case) -> dict[str, Any]:
    m6 = dict(case.m6_state or {})
    prefs = dict(m6.get("alert_prefs") or {})
    parties = list(db.scalars(select(Party).where(Party.case_id == case.id)).all())
    me = next((p for p in parties if p.is_user), None)

    return {
        "channels": alert_channels_mode(),
        "email": prefs.get("email") or _default_user_email(db, case),
        "phone": prefs.get("phone") or (me.phone if me else ""),
        "email_opt_in": bool(prefs.get("email_opt_in", False)),
        "sms_opt_in": bool(prefs.get("sms_opt_in", False)),
        "cadence_days": list(prefs.get("cadence_days") or DEFAULT_CADENCE),
        "upcoming": collect_upcoming_deadlines(db, case),
        "recent_deliveries": list(prefs.get("sent_log") or [])[-12:],
    }


def save_alert_prefs(
    db: Session,
    case: Case,
    email: str | None = None,
    phone: str | None = None,
    email_opt_in: bool | None = None,
    sms_opt_in: bool | None = None,
    cadence_days: list[int] | None = None,
) -> dict[str, Any]:
    m6 = dict(case.m6_state or {})
    prefs = dict(m6.get("alert_prefs") or {})
    if email is not None:
        prefs["email"] = email.strip()[:160]
    if phone is not None:
        prefs["phone"] = phone.strip()[:32]
    if email_opt_in is not None:
        prefs["email_opt_in"] = bool(email_opt_in)
    if sms_opt_in is not None:
        prefs["sms_opt_in"] = bool(sms_opt_in)
    if cadence_days is not None:
        clean_cad = sorted({int(d) for d in cadence_days if 0 <= int(d) <= 60}, reverse=True)
        prefs["cadence_days"] = clean_cad or DEFAULT_CADENCE
    m6["alert_prefs"] = prefs
    case.m6_state = m6
    db.commit()
    return get_alert_state(db, case)


def send_email_alert(to_email: str, subject: str, body_text: str) -> dict[str, Any]:
    api_key = (os.environ.get("RESEND_API_KEY") or "").strip()
    from_addr = (os.environ.get("RESEND_FROM_EMAIL") or "CourtForge Alerts <alerts@courtforge.app>").strip()
    if not api_key:
        return {"channel": "email", "mode": "sandbox", "to": to_email, "status": "sandbox_sent", "subject": subject}
    with httpx.Client(timeout=15.0) as client:
        resp = client.post(
            "https://api.resend.com/emails",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={"from": from_addr, "to": [to_email], "subject": subject, "text": body_text},
        )
    if resp.status_code in (200, 201):
        data = resp.json()
        return {"channel": "email", "mode": "live", "to": to_email, "status": "sent", "provider_id": data.get("id", "")}
    return {"channel": "email", "mode": "live", "to": to_email, "status": f"error_{resp.status_code}"}


def send_sms_alert(to_phone: str, body_text: str) -> dict[str, Any]:
    sid = (os.environ.get("TWILIO_ACCOUNT_SID") or "").strip()
    token = (os.environ.get("TWILIO_AUTH_TOKEN") or "").strip()
    from_num = (os.environ.get("TWILIO_FROM_NUMBER") or "").strip()
    full_msg = f"{body_text} Reply STOP to opt out."
    if not (sid and token and from_num):
        return {"channel": "sms", "mode": "sandbox", "to": to_phone, "status": "sandbox_sent", "body": full_msg[:160]}
    with httpx.Client(timeout=15.0) as client:
        resp = client.post(
            f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
            auth=(sid, token),
            data={"From": from_num, "To": to_phone, "Body": full_msg},
        )
    if resp.status_code in (200, 201):
        data = resp.json()
        return {"channel": "sms", "mode": "live", "to": to_phone, "status": "sent", "provider_id": data.get("sid", "")}
    return {"channel": "sms", "mode": "live", "to": to_phone, "status": f"error_{resp.status_code}"}


def dispatch_due_alerts_for_case(db: Session, case: Case, force_test: bool = False) -> dict[str, Any]:
    """Dispatch due (or test) email/SMS reminders with strict deduplication."""
    m6 = dict(case.m6_state or {})
    prefs = dict(m6.get("alert_prefs") or {})
    email = str(prefs.get("email") or "").strip() or _default_user_email(db, case)
    phone = str(prefs.get("phone") or "").strip()
    email_on = bool(prefs.get("email_opt_in", False))
    sms_on = bool(prefs.get("sms_opt_in", False))
    cadence = set(prefs.get("cadence_days") or DEFAULT_CADENCE)
    sent_log: list[dict[str, Any]] = list(prefs.get("sent_log") or [])
    already_keys = {str(item.get("dedupe_key") or "") for item in sent_log}

    deliveries: list[dict[str, Any]] = []
    now_iso = datetime.now(timezone.utc).isoformat()
    jur = (case.jurisdiction or "TX").upper()
    app_label = "CourtForge BC" if jur == "BC" else "CourtForge TX"

    if force_test:
        upcoming = collect_upcoming_deadlines(db, case)
        sample = upcoming[0] if upcoming else {"label": "Sample Court Deadline", "due_date": clocks.today_tx().isoformat(), "days_until": 7, "rule_cite": "Clerical Test"}
        msg = f"[{app_label} Test Alert] Upcoming: {sample['label']} due {sample['due_date']} ({sample['rule_cite']}). Non-UPL reminder."
        if email_on and email:
            res = send_email_alert(email, f"{app_label}: Test Deadline Reminder", msg)
            res["sent_at"] = now_iso
            res["dedupe_key"] = f"test:email:{now_iso}"
            deliveries.append(res)
            sent_log.append(res)
        if sms_on and phone:
            res = send_sms_alert(phone, msg)
            res["sent_at"] = now_iso
            res["dedupe_key"] = f"test:sms:{now_iso}"
            deliveries.append(res)
            sent_log.append(res)
    else:
        for item in collect_upcoming_deadlines(db, case):
            days_left = int(item["days_until"])
            if days_left not in cadence:
                continue
            when_str = "TODAY" if days_left == 0 else f"in {days_left} day(s)"
            msg = f"[{app_label} Reminder] {item['label']} is due {when_str} ({item['due_date']}). Rule: {item['rule_cite']}."
            if email_on and email:
                dk = f"email:{item['key']}:{item['due_date']}:{days_left}"
                if dk not in already_keys:
                    res = send_email_alert(email, f"{app_label} Deadline Alert: {item['label']}", msg)
                    res["sent_at"] = now_iso
                    res["dedupe_key"] = dk
                    deliveries.append(res)
                    sent_log.append(res)
                    already_keys.add(dk)
            if sms_on and phone:
                dk = f"sms:{item['key']}:{item['due_date']}:{days_left}"
                if dk not in already_keys:
                    res = send_sms_alert(phone, msg)
                    res["sent_at"] = now_iso
                    res["dedupe_key"] = dk
                    deliveries.append(res)
                    sent_log.append(res)
                    already_keys.add(dk)

    prefs["sent_log"] = sent_log[-40:]
    m6["alert_prefs"] = prefs
    case.m6_state = m6
    db.commit()
    return {"sent_count": len(deliveries), "deliveries": deliveries, "state": get_alert_state(db, case)}
