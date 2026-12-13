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
from cf2.models import Case

router = APIRouter(prefix="/api/v2/cases/{case_id}")
transcribe_router = APIRouter(prefix="/api/v2")

ASSISTANT_SYSTEM = (
    "You are CourtForge's Texas Civil Procedure Guide (Tex. Gov't Code § 81.101(c)). "
    "You explain Texas Rules of Civil Procedure (TRCP), Texas Rules of Evidence (TRE), and court workflows "
    "in clear, plain English for self-represented Texans. You organize ONLY facts provided by the user, "
    "explain neutral procedural options, and help polish the user's own factual wording. "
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
