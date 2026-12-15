"""Front-to-rear Texas procedural Station Assistant (Tex. Gov't Code § 81.101(c)).

Available at every station (S01-S15) with full TRCP 21c-redacted case context:
- Explains Texas rules in plain English for the user's current station, role, and court tier
- Helps organize the user's own facts, exhibits, and neutral procedural options
- Never invents deadlines (defers to deterministic clocks.py) and never gives legal advice
- Gracefully falls back to the station's built-in lesson + rules when offline
"""
from __future__ import annotations

import base64

import httpx
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from cf2 import ai_brain, registry
from cf2.db import get_db
from cf2.models import Case, CaseStatement, Clock, Exhibit, Fact, Filing, Party, ServiceEvent

router = APIRouter(prefix="/api/v2/cases/{case_id}")
transcribe_router = APIRouter(prefix="/api/v2")

ASSISTANT_SYSTEM = (
    "You are CourtForge's Texas Civil Procedure Guide (Tex. Gov't Code § 81.101(c)). "
    "You explain Texas Rules of Civil Procedure (TRCP), Texas Rules of Evidence (TRE), and court workflows "
    "in clear, plain English for self-represented Texans. You organize ONLY facts provided by the user, "
    "explain neutral procedural options, and help polish the user's own factual wording. "
    "BUILT-IN COURTFORGE TOOLS YOU CAN POINT USERS TO: "
    "(a) Kiosk (S01/S02): choose Plaintiff or Defendant, tell your story or drop PDFs/photos, and Accept/Cut PENDING cards; "
    "(b) Clocks / Wall Calendar (S03): deterministic Texas statutory clocks (Answer Deadline, limitations) and .ics phone calendar export; "
    "(c) Evidence Vault (S04): 'Auto-Label & OCR All Photos (Vision Batch)' button to index & transcribe all uploaded photos/PDFs at once, "
    "'Cross-Compare All Docs' button to flag side-by-side record discrepancies as PENDING cards, and 1-click Audio/Video Transcript PDF; "
    "(d) eFile Workbench (S08): Court Tier selector (JP ≤$20k cap, County, District), 'Polish Numbered Statement of Facts', "
    "'Download Departure Packet (.zip)' (ordered PDFs + Printable Step Card), and 'Compile Case Binder (.pdf)' (Bates-stamped PDF). "
    "RULES: (1) Never give legal advice or tell the user which claim, defense, or strategy to choose — "
    "present neutral options so the user decides. (2) Never guess or compute statutory deadlines; tell the user "
    "to use the station's deterministic deadline clock. (3) Never invent case citations. (4) Keep answers concise "
    "(3-6 short sentences) and easy to hear read aloud."
)


class AskIn(BaseModel):
    station_id: str
    question: str


@router.post("/assistant")
def ask_station_assistant(case_id: str, body: AskIn, db: Session = Depends(get_db)):
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(404, "Case not found")
    q_clean, pii_masked = ai_brain.mask_pii((body.question or "").strip()[:2000])
    if len(q_clean) < 3:
        raise HTTPException(422, "Ask a short question (or tap a quick question).")

    st = registry.get_station(body.station_id)
    ctx = ai_brain.build_case_context(db, case, station_id=body.station_id)

    if ai_brain.api_key():
        prompt = f"CASE CONTEXT (TRCP 21c REDACTED):\n{ctx}\n\nUSER QUESTION:\n{q_clean}"
        answer, model = ai_brain.generate_text(ASSISTANT_SYSTEM, prompt, max_tokens=450, temperature=0.25)
        if answer:
            return {"answer": answer, "provider": "gemini", "model": model, "pii_masked": pii_masked}

    # Offline fallback grounded strictly in the station's Texas procedural education
    edu = (st or {}).get("edu") or {}
    rules = ", ".join((st or {}).get("rules") or ["Texas Rules of Civil Procedure"])
    fallback = (
        f"Offline guide for {(st or {}).get('stage', body.station_id)} ({rules}): "
        f"{edu.get('what', '')} {edu.get('why', '')} {edu.get('options', '')}"
    ).strip()
    return {"answer": fallback, "provider": "offline", "model": "local-guide", "pii_masked": pii_masked}


_STATION_QUESTIONS: dict[str, list[str]] = {
    "S01": [
        "What should I click first?",
        "What is the difference between Plaintiff and Defendant?",
        "How does CourtForge protect my private info (TRCP 21c)?",
    ],
    "S02": [
        "What happens after I tell my story or drop papers?",
        "Why do extracted cards say PENDING Accept / Cut?",
        "Are settlement offers kept out of my court pleadings (TRE 408)?",
    ],
    "S03": [
        "How are my Texas statutory deadlines calculated?",
        "Do I need to send a 60-day DTPA pre-suit notice?",
        "How do I export my deadlines to my phone calendar?",
    ],
    "S04": [
        "How do I auto-label and OCR all my photos at once?",
        "How do I turn an audio/video recording into a court exhibit?",
        "What makes an exhibit admissible in Texas court (TRE 901)?",
    ],
    "S05": [
        "Which Texas Rules of Civil Procedure apply to my court tier?",
        "How do I search for Texas appellate cases on my issue?",
        "What is the difference between JP, County, and District Court?",
    ],
    "S08": [
        "What goes into eFileTexas first and in what order?",
        "Why is Justice Court (JP) locked or unlocked for my case?",
        "What file-stamped receipt do I need to bring back after eFiling?",
    ],
    "S09": [
        "How do I find the Registered Agent for an LLC defendant?",
        "Why is a Return of Service (TRCP 107) required after filing?",
        "When does the Defendant's Answer clock start?",
    ],
    "S10": [
        "What do I do if the Defendant files an Answer vs. ignores the lawsuit?",
        "Why is an SCRA Military Status check required for Default Judgment?",
        "What happens to Discovery after an Answer is filed?",
    ],
}


@router.get("/guide/status")
def get_courthouse_guide_status(case_id: str, station_id: str = "S01", db: Session = Depends(get_db)):
    """Deterministic, $0-LLM live next-step guide & station-tailored guided questions."""
    case = db.get(Case, case_id)
    if not case:
        raise HTTPException(404, "Case not found")

    parties = list(db.scalars(select(Party).where(Party.case_id == case.id)).all())
    facts = list(db.scalars(select(Fact).where(Fact.case_id == case.id)).all())
    exhibits = list(db.scalars(select(Exhibit).where(Exhibit.case_id == case.id)).all())
    stmts = list(db.scalars(select(CaseStatement).where(CaseStatement.case_id == case.id)).all())
    filings = list(db.scalars(select(Filing).where(Filing.case_id == case.id)).all())
    svc_events = list(db.scalars(select(ServiceEvent).where(ServiceEvent.case_id == case.id)).all())
    clocks_rows = list(db.scalars(select(Clock).where(Clock.case_id == case.id)).all())

    pending_parties = sum(1 for p in parties if not p.confirmed)
    pending_facts = sum(1 for f in facts if not f.confirmed)
    accepted_facts = sum(1 for f in facts if f.confirmed)
    indexed_ex_ids = {s.exhibit_id for s in stmts if s.exhibit_id}
    unindexed_media = sum(
        1 for ex in exhibits if (ex.is_image or (ex.filename or "").lower().endswith(".pdf")) and ex.id not in indexed_ex_ids
    )
    filed_lead = any(f.status == "filed" and (f.receipt_key or f.file_stamp_date) for f in filings)
    return_on_file = any(bool(ev.return_key) for ev in svc_events)
    has_answer_clock = any("answer" in (c.kind or "").lower() for c in clocks_rows)

    is_family = (case.track or "civil").lower() == "family"
    role_word = (
        ("Respondent" if case.role == "defendant" else "Petitioner")
        if is_family
        else ("Defendant" if case.role == "defendant" else "Plaintiff")
    )
    st_key = (station_id or "S01").upper()

    # Determine ONE calm, crystal-clear next step
    if not case.role:
        greeting = "Welcome to CourtForge! Let’s keep this simple: open the Kiosk and tap whether you are suing or were served."
        primary = {"label": "Open Kiosk & Choose Your Side →", "station_id": "S01", "hint": "Step 1 of 7 · Clerk's Office"}
    elif not facts and not exhibits:
        greeting = f"Great — you’re on the {role_word} track. Next, speak, type, or drop your case papers in the Kiosk so I can organize your timeline."
        primary = {"label": "Tell Your Story or Drop Papers →", "station_id": "S02", "hint": "Nothing saves until you tap Accept"}
    elif pending_parties + pending_facts > 0 and accepted_facts == 0:
        greeting = f"You have {pending_parties + pending_facts} PENDING card(s) ready in the Kiosk. Tap ✓ Accept on the true ones and ✕ Cut on anything extra."
        primary = {"label": f"Review {pending_parties + pending_facts} Pending Cards →", "station_id": "S02", "hint": "Your Accept taps build your real record"}
    elif case.role == "defendant" and not has_answer_clock and not filed_lead:
        greeting = (
            f"You’re on the {role_word} track and your Answer Deadline clock isn’t set yet. "
            "Open Clocks (S03) and enter the date you were served so you know your exact Texas Answer due date."
        )
        primary = {"label": "Open Clocks & Compute Answer Deadline →", "station_id": "S03", "hint": "Protects against Default Judgment"}
    elif unindexed_media >= 2 and st_key == "S04":
        greeting = f"You have {unindexed_media} unindexed photo(s)/PDF(s) in your Vault. Tap 'Auto-Label & OCR All Photos' to index them in one click."
        primary = {"label": "Stay in Vault & Run Vision Batch", "station_id": "S04", "hint": "Auto-labels & extracts PENDING quotes"}
    elif not filed_lead:
        if st_key == "S08" and case.court_tier:
            tier_label = (case.court_tier or "").upper()
            greeting = (
                f"You’re in eFile Workbench with {tier_label} court selected ({accepted_facts} accepted fact(s), {len(exhibits)} exhibit(s)). "
                "Next, polish your Statement of Facts and download your Departure Packet (.zip) to file on eFileTexas."
            )
            primary = {"label": "Download Departure Packet (.zip) Here", "station_id": "S08", "hint": "Ordered PDFs + Printable Step Card"}
        else:
            greeting = f"Your record has {accepted_facts} accepted fact(s) and {len(exhibits)} exhibit(s). Next, check your court tier and grab your eFile Departure Packet (.zip)."
            primary = {"label": "Open eFile Workbench & Departure Packet →", "station_id": "S08", "hint": "Ordered PDFs + Printable Step Card"}
    elif not return_on_file and case.role != "defendant":
        greeting = "Your Petition is on file! Next, request Citation and serve the opposing party so you can drop the signed Return of Service."
        primary = {"label": "Open Service of Process (S09) →", "station_id": "S09", "hint": "Arms the Defendant's Answer Clock"}
    else:
        greeting = "Your case is moving forward smoothly. Check your Wall Calendar clocks or compile your updated Trial-Ready Case Binder (.pdf) anytime."
        primary = {"label": "Open Courtroom & Back-Wing Clocks →", "station_id": "S11", "hint": "Discovery, Motions, Pretrial & Binder"}

    questions = list(
        _STATION_QUESTIONS.get(
            st_key,
            [
                "What is my single most important next step right now?",
                "Explain this station in plain English.",
                "What proof document turns this stage green?",
            ],
        )
    )
    if st_key == "S03" and case.role == "defendant":
        questions[1] = "How is my Texas Answer Deadline calculated from the date I was served?"

    return {
        "station_id": st_key,
        "greeting": greeting,
        "primary_action": primary,
        "guided_questions": questions,
        "counts": {
            "pending_cards": pending_parties + pending_facts,
            "accepted_facts": accepted_facts,
            "exhibits": len(exhibits),
            "unindexed_media": unindexed_media,
        },
        "progress_summary": f"{role_word} · {(case.court_tier or 'tier TBD').upper()} · {accepted_facts} accepted facts · {len(exhibits)} exhibits",
    }


@transcribe_router.post("/transcribe")
async def transcribe_audio(audio: UploadFile = File(...)):
    """Transcribe browser MediaRecorder audio (webm/ogg/wav/mp4) using Gemini multimodal audio."""
    raw = await audio.read()
    if not raw or len(raw) < 200:
        raise HTTPException(422, "No audio captured — hold or speak a little longer before stopping.")
    if len(raw) > 15 * 1024 * 1024:
        raise HTTPException(413, "Audio clip is larger than 15 MB.")

    api_key = ai_brain.api_key()
    if not api_key:
        raise HTTPException(503, "Voice transcription requires Gemini API access (use ✎ to type instead).")

    mime = (audio.content_type or "audio/webm").split(";")[0].strip()
    model = ai_brain.active_model()
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [
                    {
                        "text": (
                            "Transcribe this spoken audio accurately into plain English text. "
                            "Return ONLY the exact words spoken, with standard punctuation, and no commentary."
                        )
                    },
                    {"inlineData": {"mimeType": mime, "data": base64.b64encode(raw).decode("ascii")}},
                ],
            }
        ],
        "generationConfig": {"temperature": 0.0, "maxOutputTokens": 1024},
    }
    try:
        r = httpx.post(url, params={"key": api_key}, json=payload, timeout=30.0)
    except Exception as exc:
        raise HTTPException(502, f"Could not reach transcription service: {exc}")
    if r.status_code != 200:
        raise HTTPException(502, f"Transcription failed ({r.status_code}). Try again or use ✎.")
    parts = r.json().get("candidates", [{}])[0].get("content", {}).get("parts", [])
    text = "".join(p.get("text", "") for p in parts).strip()
    if not text:
        raise HTTPException(422, "I didn't hear any speech in that recording. Try speaking closer to the mic.")
    return {"text": text, "provider": "gemini", "model": model}
