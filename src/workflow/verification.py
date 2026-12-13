"""Orchestrate intake, retrieval, scoring, and verdict selection."""

from concurrent.futures import ThreadPoolExecutor
from html import escape
import urllib.parse

from src.config import effective_gemini_key
from src.intake.claim_context import understand_claim
from src.intake.health_classifier import health_keyword_decision, is_health_related
from src.intake.language_detector import detect_language
from src.intake.preprocessing import preprocess_text
from src.retrieval.engines import get_live_rag_engine, get_rag_engine
from src.verification.ai_review import synthesize_evidence
from src.verification.nli import verify_evidence
from src.verification.passages import evidence_passage, ranked_passages
from src.verification.verdict_engine import (
    MODERATE_SIMILARITY_THRESHOLD, assess_verdict_and_risk, generate_explanation, reconcile_gemini_review,
)
from src.web.report import render_verdict_report
from src.web.result_views import format_live_sources, passage_score_summary, result_card


def get_curated_context(query):
    """Return related local passages for context after an empty live lookup."""
    try:
        candidates = get_rag_engine().retrieve_evidence(query, top_k=2)
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"Curated context unavailable ({type(exc).__name__})")
        return []
    return [
        item for item in candidates
        if item.get("similarity_score", 0) >= 0.35 and evidence_passage(item)
    ]


def verify_claim(claim: str, mode: str = "Curated Medical & Hinglish Dataset (6,694 Clinical Records)", google_api_key: str = "", gemini_api_key: str = "", *, chat_context=None, verification=None):
    """
    Orchestrates the 10-step verification workflow with dual-mode support:
    1. Local Curated Dataset (6,694 Clinical Records)
    2. Live Real-Time Retrieval (PubMed Central & Medical Consensus APIs)
    """
    if not claim or not claim.strip():
        placeholder_banner = result_card()
        return (
            placeholder_banner,
            "N/A",
            "N/A",
            "Please enter a claim to verify.",
            "N/A",
            "No claim submitted.",
            "",
            ""
        )

    cleaned_claim = preprocess_text(claim)

    lang = detect_language(claim)

    if verification is None:
        verification = {}
    gemini_key = effective_gemini_key(gemini_api_key)
    claim_context = verification.get("claim_context")
    if claim_context is None:
        claim_context = understand_claim(claim, gemini_key=gemini_key)
    retrieval_query = preprocess_text(claim_context.search_text) or cleaned_claim
    hypothesis = claim_context.hypothesis

    is_live = "Live" in mode
    live_status = verification.get("live_status", {})
    domain_confirmed = True
    if is_live:
        domain_signals = (health_keyword_decision(cleaned_claim), health_keyword_decision(retrieval_query))
        domain_confirmed = True in domain_signals
        health_flag = domain_confirmed or False not in domain_signals
    else:
        engine = get_rag_engine() if "retrieved" not in verification else None
        health_flag = verification.get("health_flag")
        if health_flag is None:
            health_flag = is_health_related(cleaned_claim) or is_health_related(retrieval_query, rag_engine=engine)
    verification["health_flag"] = health_flag

    if not health_flag:
        verdict_data = {
            "verdict": "Non-Health Claim",
            "evidence_status": "Filtered before retrieval",
            "risk": "None",
            "confidence": 0.0,
            "stance": "none"
        }
        explanation = generate_explanation(claim, lang, False, verdict_data, [])
        banner_html = result_card(claim, "Not a medical claim", status="This verifier checks claims about health or medicine.", language=lang)
        return (
            banner_html,
            lang,
            "No (Filtered Out)",
            "Non-Health Claim",
            "None",
            explanation["summary_text"],
            "No retrieval performed for non-health query.",
            explanation["disclaimer"]
        )

    ai_diagnostics = []
    fresh_ai_summary = None
    if "retrieved" in verification:
        retrieved = verification["retrieved"]
        scores = verification["scores"]
    else:
        if is_live:
            live_status = {}
            retrieved = get_live_rag_engine().retrieve_live_evidence(
                retrieval_query,
                top_k=4,
                google_api_key=google_api_key,
                language_code=lang, source_status=live_status,
            )
        else:
            retrieved = engine.retrieve_evidence(retrieval_query, top_k=3)

        if gemini_key and retrieved and hypothesis:
            review = {}
            with ThreadPoolExecutor(max_workers=1) as pool:
                ai_result = pool.submit(
                    synthesize_evidence, claim, claim_context.proposition, retrieved,
                    gemini_key=gemini_key, diagnostics=ai_diagnostics, review=review,
                )
                scores = verify_evidence(hypothesis, retrieved, MODERATE_SIMILARITY_THRESHOLD)
                fresh_ai_summary = (*ai_result.result(), review)
        else:
            scores = verify_evidence(hypothesis, retrieved, MODERATE_SIMILARITY_THRESHOLD) if hypothesis else {}
        if hypothesis or not gemini_key:
            verification.update(
                claim_context=claim_context, hypothesis=hypothesis, retrieved=retrieved, scores=scores,
                live_status=live_status,
            )
        else:
            verification.clear()

    source_table = format_live_sources(live_status, retrieved, scores) if is_live else ""
    failed_sources = [name for name, detail in live_status.items() if detail["state"] in {"failed", "partial"}]
    if is_live and not retrieved:
        responded = any(detail["state"] in {"ok", "empty", "partial"} for detail in live_status.values())
        verdict = "Uncertain / Insufficient evidence"
        if failed_sources:
            reason = "Live retrieval incomplete." if responded else "Live sources unavailable."
            status = f"{reason} No usable evidence was returned. Try Refresh evidence or Curated mode."
            verification.clear()
        else:
            status = "No relevant evidence was found in live sources for this claim."
        context_items = get_curated_context(retrieval_query) if domain_confirmed else []
        context_answer = ""
        if context_items:
            source_table += "### Related curated context\n\nThese passages were retrieved from the local dataset after the live search. The Live verdict remains unchanged.\n\n"
            for index, item in enumerate(context_items, 1):
                title = escape(str(item.get("article_title") or item.get("claim_topic") or "Curated record"))
                title = title.replace("[", "&#91;").replace("]", "&#93;").replace("\n", " ")
                url = str(item.get("url") or "")
                parts = urllib.parse.urlsplit(url)
                if parts.scheme in {"http", "https"} and parts.hostname:
                    title = f"[{title}]({urllib.parse.quote(url, safe=':/?&=%#@+')})"
                passage = " ".join(evidence_passage(item).split())[:600]
                source_table += f"**Evidence #{index}** · {title}\n\n> {escape(passage)}\n\n"
            if gemini_key:
                findings, _, answer = synthesize_evidence(
                    claim, claim_context.proposition, context_items, gemini_key=gemini_key,
                )
                context_answer = answer or findings
            if not context_answer:
                context_answer = "Related passages from the curated dataset are available under Retrieved evidence."
        banner = result_card(claim, verdict, status=status, language=lang, mode=mode, context_method=claim_context.method,
                             curated_context=context_answer, ai_requested=bool(gemini_key) and not context_items,
                             ai_issue="The live search returned no usable passages for Gemini to review.")
        banner += passage_score_summary(verdict, [], {}, reason=status)
        return (banner, lang, "Yes (Health related)" if domain_confirmed else "Undetermined",
                verdict, "None", status, source_table,
                "This tool is for educational purposes only and does not constitute medical advice.")

    verdict_data = verification.get("verdict")
    if verdict_data is None:
        verdict_data = assess_verdict_and_risk(cleaned_claim, retrieved, nli_scores=scores)
        if not hypothesis:
            verdict_data["evidence_status"] = "The question could not be converted locally. Enter one checkable statement or enable Gemini."
        if verification:
            verification["verdict"] = verdict_data
    if "ai_summary" in verification:
        findings, gaps, ai_answer, review = verification["ai_summary"]
    elif fresh_ai_summary is not None:
        findings, gaps, ai_answer, review = fresh_ai_summary
        if verification and ai_answer:
            verification["ai_summary"] = fresh_ai_summary
    elif gemini_key:
        review = {}
        findings, gaps, ai_answer = synthesize_evidence(
            claim, claim_context.proposition, retrieved, gemini_key=gemini_key, diagnostics=ai_diagnostics, review=review,
        )
        if verification and ai_answer:
            verification["ai_summary"] = (findings, gaps, ai_answer, review)
    else:
        findings, gaps, ai_answer = "", "", ""
        review = {}

    if gemini_key:
        verdict_data = reconcile_gemini_review(verdict_data, review)

    if chat_context is not None:
        chat_context.update(claim=claim[:2000], evidence=ranked_passages(retrieved))

    return render_verdict_report(
        claim=claim, lang=lang, mode=mode, retrieved=retrieved, scores=scores,
        verdict_data=verdict_data, claim_context=claim_context, retrieval_query=retrieval_query,
        findings=findings, gaps=gaps, ai_answer=ai_answer, ai_diagnostics=ai_diagnostics,
        ai_requested=bool(gemini_key), failed_sources=failed_sources, source_table=source_table,
        domain_confirmed=domain_confirmed, is_live=is_live,
    )
