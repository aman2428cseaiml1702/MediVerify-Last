"""Manage verification snapshots and the website's chat callbacks."""

from hashlib import sha256
from html import escape

import gradio as gr

from src.config import effective_gemini_key
from src.intake.claim_context import claim_proposition, match_claim_locally, match_claim_meaning
from src.verification.ai_review import answer_followup
from .verification import verify_claim


def verify_for_website(claim, mode, google_api_key="", gemini_api_key="", previous=None, *, refresh=False):
    claim_text = (claim or "").strip()
    gemini_key = effective_gemini_key(gemini_api_key)
    settings = (
        mode,
        sha256((google_api_key or "").strip().encode()).hexdigest(),
        sha256(gemini_key.encode()).hexdigest(),
    )
    previous = previous or {}
    entries = list(previous.get("entries", []))
    candidates = [entry for entry in entries if entry["settings"] == settings]
    matched = next((entry for entry in candidates if claim_text in entry["aliases"]), None)
    if matched is None and claim_text:
        comparable = [
            entry for entry in candidates
            if entry["verification"].get("scores") and len(entry["claim"]) <= 2000
        ]
        references = [{"id": index, "claim": entry["claim"]} for index, entry in enumerate(comparable)]
        index = match_claim_meaning(claim_text, references, gemini_key=gemini_key)
        if index is None:
            index = match_claim_locally(
                claim_proposition(claim_text),
                [entry["verification"].get("hypothesis", "") for entry in comparable],
            )
        if index is not None:
            matched = comparable[index]

    reused = matched is not None and not refresh
    verification = dict(matched["verification"]) if reused else {}
    keep_chat = reused and previous.get("active") == (settings, matched["claim"])
    context = {}
    result = verify_claim(
        claim, mode, google_api_key, gemini_key,
        chat_context=context, verification=verification,
    )

    active = None
    if matched is not None:
        entries.remove(matched)
    if verification:
        reference = matched["claim"] if matched is not None else claim_text
        prior_aliases = matched["aliases"] if matched is not None else ()
        aliases = tuple(dict.fromkeys((reference, claim_text, *prior_aliases)))[:8]
        entries.append({
            "settings": settings, "claim": reference, "aliases": aliases,
            "verification": verification,
        })
        active = (settings, reference)
    snapshot = {"entries": entries[-8:], "active": active}
    return (*result, context, gr.update() if keep_chat else [], snapshot)


def refresh_verification(claim, mode, google_api_key="", gemini_api_key="", previous=None):
    return verify_for_website(claim, mode, google_api_key, gemini_api_key, previous, refresh=True)


def chat_about_claim(question, history, context, gemini_api_key):
    question = (question or "").strip()
    transcript = []
    for item in history or []:
        role, content = item.get("role"), item.get("content")
        if role not in {"user", "assistant"}:
            continue
        if isinstance(content, list):
            content = " ".join(
                part["text"] for part in content
                if isinstance(part, dict) and isinstance(part.get("text"), str)
            )
        if isinstance(content, str) and content:
            transcript.append({"role": role, "content": content[:1600]})
    history = transcript
    if not question:
        return history, ""

    key = effective_gemini_key(gemini_api_key)
    if not key:
        reply = "Enter your Gemini API key above to ask a follow-up."
    elif not context:
        reply = "Verify a health claim first to give Gemini evidence to discuss."
    else:
        diagnostics = []
        response = answer_followup(question, context, history, gemini_key=key, diagnostics=diagnostics)
        reply = f"**Answered by AI**\n\n{escape(response)}" if response else next(
            iter(diagnostics), "Gemini did not return a usable answer."
        )
    return [*history, {"role": "user", "content": question[:1200]},
            {"role": "assistant", "content": reply}], ""
