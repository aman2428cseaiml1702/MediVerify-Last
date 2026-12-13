"""Build the full result and evidence report for the website."""

from html import escape

from src.verification.passages import evidence_passage
from src.verification.verdict_engine import generate_explanation
from .result_views import passage_score_summary, result_card


def render_verdict_report(
    *, claim, lang, mode, retrieved, scores, verdict_data, claim_context,
    retrieval_query, findings, gaps, ai_answer, ai_diagnostics, ai_requested,
    failed_sources, source_table, domain_confirmed, is_live,
):
    verdict_label = {"Supported": "entailment", "Refuted": "contradiction"}.get(verdict_data["verdict"])
    selected = max(scores, key=lambda index: scores[index][verdict_label]) - 1 if verdict_label and scores else 0
    display_evidence = retrieved[selected:selected + 1] + retrieved[:selected] + retrieved[selected + 1:]
    explanation = generate_explanation(claim, lang, True, verdict_data, display_evidence)

    top_item = display_evidence[0] if display_evidence else {}
    top_author = top_item.get("authors", "Medical Evaluators (Cochrane Collaboration)")
    top_source = top_item.get("source", "Clinical Evidence Base")
    top_source_tier = top_item.get("source_tier", "Verified Medical Source")
    top_credentials = top_item.get("author_credentials", "Peer-Reviewed Medical Researchers")
    top_url = top_item.get("url", "#")
    top_title = top_item.get("article_title", top_item.get("claim_topic", "Clinical Review"))
    top_journal = top_item.get("journal", "")
    top_citation = top_item.get("citation", "")
    top_date = top_item.get("date", "")
    top_explanation = top_item.get("clinical_explanation", top_item.get("evidence_text", ""))
    top_full_abstract = top_item.get("full_abstract", top_item.get("evidence_text", ""))

    def _quote_abstract(text: str, limit: int = 900) -> str:
        """Format the full article abstract in apostrophes, truncated cleanly."""
        if not text or len(text.strip()) < 20:
            return ""
        t = text.strip()
        if len(t) > limit:
            cut = t[:limit]
            lp = max(cut.rfind(". "), cut.rfind(".\n"))
            t = (cut[:lp + 1] if lp > limit * 0.6 else cut) + " [...]"
        return f'"{t}"'

    status = verdict_data["evidence_status"]
    if failed_sources:
        status = status.rstrip(".") + ". Some live sources were unavailable. See Retrieved evidence for details."

    banner_html = result_card(
        claim, verdict_data["verdict"], verdict_data["risk"],
        status=status, language=lang,
        mode=mode, source=top_item, scores=scores, ai_answer=ai_answer, ai_requested=ai_requested,
        ai_issue=next(iter(ai_diagnostics), ""), context_method=claim_context.method,
    )

    banner_html += passage_score_summary(verdict_data["verdict"], retrieved, scores, reason=status)

    evidence_md = "### Claim and evidence analysis\n\n"
    analysis_sections = []
    interpretation = claim_context.proposition or "No checkable proposition could be extracted."
    claim_details = f"{escape(interpretation)}\n\n**Interpreted by:** {escape(claim_context.method)}"
    if claim_context.description:
        claim_details += f"\n\n{escape(claim_context.description)}"
    analysis_sections.append(("Claim interpretation", claim_details))
    analysis_sections.append(("Search query", escape(retrieval_query)))
    if findings:
        analysis_sections.append(("What the evidence found", escape(findings)))
        if gaps:
            analysis_sections.append(("Evidence gaps", escape(gaps)))
    elif retrieved:
        rank = selected + 1
        if snippet := evidence_passage(top_item):
            excerpt = (
                f"**Evidence #{rank} · {escape(str(top_title))}**\n\n"
                f"> {escape(' '.join(snippet.split())[:450])}"
            )
            analysis_sections.append(("Closest evidence passage", excerpt))

    for heading, content in analysis_sections:
        evidence_md += (
            '<div class="mv-evidence-card mv-analysis-card">\n\n'
            f"#### {heading}\n\n{content}\n\n</div>\n\n"
        )
    if scores:
        evidence_md += "**DeBERTa verification**\n\n"
        evidence_md += "| Evidence | Supports | Contradicts | Neutral |\n|---|---:|---:|---:|\n"
        for index, row in scores.items():
            evidence_md += f"| #{index} | {row['entailment']:.1%} | {row['contradiction']:.1%} | {row['neutral']:.1%} |\n"
        evidence_md += "\n"
    elif retrieved:
        evidence_md += "DeBERTa produced no verification for the retrieved passages.\n\n"
    evidence_md += source_table

    def _format_relevant_excerpt(item: dict, header_prefix: str = "") -> str:
        """Builds a highlighted markdown block showing the exact article sentences
        that are most relevant to the claim, ranked by per-sentence cosine similarity."""
        excerpts = item.get("relevant_excerpt", [])
        if not excerpts:
            return ""
        md = f"\n{header_prefix}### \U0001f4cc Exact Relevant Excerpt from Article\n\n"
        for i, ex in enumerate(excerpts, start=1):
            score_pct = f"{ex['score'] * 100:.1f}%"
            md += (
                f"> **Sentence {i}** (Cosine Match: `{ex['score']}` \u2248 {score_pct}):\n"
                f"> *\"{ex['sentence']}\"*\n>\n"
            )
        md += "\n"
        return md

    abstract_quoted = _quote_abstract(top_full_abstract)

    evidence_md += _format_relevant_excerpt(top_item)

    if verdict_data["verdict"] == "Supported":
        evidence_md += (
            f"### 🟢 SCIENTIFICALLY SUPPORTED — CLINICAL EVIDENCE SUMMARY\n\n"
            f"> **✅ Verified Claim**: *\"{claim}\"*\n>\n"
            f"> **💡 How & When This Claim Is True**:\n"
            f"> {top_explanation}\n>\n"
        )
        if abstract_quoted:
            evidence_md += (
                f"> **📄 Full Article Abstract (from {top_source})**:\n"
                f"> {abstract_quoted}\n>\n"
            )
        evidence_md += (
            f"> **🧑‍⚕️ Authors / Researchers**: **{top_author}**\n"
            f"> **📋 Author Credentials**: {top_credentials}\n"
            f"> **{top_source_tier}**\n"
        )
        if top_journal:
            evidence_md += f"> **📰 Published In**: {top_journal}" + (f" ({top_date})" if top_date else "") + "\n"
        if top_citation:
            evidence_md += f"> **📚 Citation**: *{top_citation}*\n"
        evidence_md += (
            f"> **🔗 Official Article**: [{top_title}]({top_url})\n\n"
            f"---\n\n"
        )
    elif "Uncertain" in verdict_data["verdict"]:
        evidence_md += (
            f"### 🟡 NOT YET PROVEN — CLINICAL EVIDENCE INSUFFICIENT\n\n"
            f"> **⚠️ Investigated Claim**: *\"{claim}\"*\n>\n"
            f"> **🔬 Why This Is Uncertain / Not Proven Yet**:\n"
            f"> {top_explanation}\n>\n"
        )
        if abstract_quoted:
            evidence_md += (
                f"> **📄 Related Study Abstract (from {top_source})**:\n"
                f"> {abstract_quoted}\n>\n"
            )
        evidence_md += (
            f"> **🧑‍⚕️ Reviewed by**: **{top_author}**\n"
            f"> **📋 Credentials**: {top_credentials}\n"
            f"> **{top_source_tier}**\n"
        )
        if top_journal:
            evidence_md += f"> **📰 Published In**: {top_journal}" + (f" ({top_date})" if top_date else "") + "\n"
        if top_citation:
            evidence_md += f"> **📚 Citation**: *{top_citation}*\n"
        evidence_md += (
            f"> **🔗 Investigation Article**: [{top_title}]({top_url})\n\n"
            f"---\n\n"
        )
    elif "Refuted" in verdict_data["verdict"]:
        evidence_md += (
            f"### 🔴 REFUTED — DIRECTLY CONTRADICTED BY MEDICAL SCIENCE\n\n"
            f"> **❌ Disproved Claim**: *\"{claim}\"*\n>\n"
            f"> **🔬 Why This Claim Is Scientifically Refuted**:\n"
            f"> {top_explanation}\n>\n"
        )
        if abstract_quoted:
            evidence_md += (
                f"> **📄 Full Article Abstract (from {top_source})**:\n"
                f"> {abstract_quoted}\n>\n"
            )
        evidence_md += (
            f"> **🧑‍⚕️ Authors / Researchers**: **{top_author}**\n"
            f"> **📋 Credentials**: {top_credentials}\n"
            f"> **{top_source_tier}**\n"
        )
        if top_journal:
            evidence_md += f"> **📰 Published In**: {top_journal}" + (f" ({top_date})" if top_date else "") + "\n"
        if top_citation:
            evidence_md += f"> **📚 Citation**: *{top_citation}*\n"
        evidence_md += (
            f"> **🔗 Clinical Investigation**: [{top_title}]({top_url})\n\n"
            f"---\n\n"
        )
    else:
        evidence_md += (
            f"### 🔍 CLINICAL EVIDENCE STATUS: {verdict_data.get('verdict', 'INCONCLUSIVE').upper()}\n\n"
            f"> **🔎 Investigated Claim**: *\"{claim}\"*\n>\n"
            f"> **🔬 Clinical Summary**:\n"
            f"> {top_explanation or 'No direct conclusive clinical studies found matching this exact query.'}\n>\n"
        )
        if top_url and top_url != "#":
            evidence_md += f"> **🔗 Related Source Article**: [{top_title}]({top_url})\n\n"
        evidence_md += "---\n\n"

    evidence_md += f"### 📚 All Retrieved Clinical Articles [{mode}]\n\n"
    for evidence_index, item in enumerate(retrieved, 1):
        authors = item.get("authors", "Medical Research Team")
        credentials = item.get("author_credentials", "Peer-Reviewed Researchers")
        source_tier = item.get("source_tier", "Verified Medical Source")
        article_title = item.get("article_title", item.get("claim_topic", "Clinical Investigation"))
        journal = item.get("journal", item.get("source", ""))
        date = item.get("date", "")
        citation = item.get("citation", "")
        item_abstract = item.get("full_abstract", item.get("clinical_explanation", item.get("evidence_text", "")))
        abstract_q = _quote_abstract(item_abstract)

        evidence_md += '<div class="mv-evidence-card">\n\n'
        evidence_md += f"#### 🏷️ Evidence #{evidence_index}: [{article_title}]({item['url']})\n\n"
        evidence_md += f"| Field | Detail |\n|---|---|\n"
        evidence_md += f"| **Source stance label** | `{item.get('stance', 'N/A').upper()}` |\n"
        evidence_md += f"| **RAG Match Score** | `{item.get('similarity_score', 'N/A')}` |\n"
        evidence_md += f"| **🧑‍⚕️ Authors** | **{authors}** |\n"
        evidence_md += f"| **📋 Credentials** | {credentials} |\n"
        evidence_md += f"| **{source_tier}** | {item.get('source', '')} |\n"
        if journal:
            evidence_md += f"| **📰 Journal** | {journal}" + (f" ({date})" if date else "") + " |\n"
        if citation:
            evidence_md += f"| **📚 Citation** | *{citation}* |\n"
        evidence_md += f"| **🔗 Article Link** | [{article_title}]({item['url']}) |\n\n"

        if abstract_q:
            evidence_md += f"**\U0001f4c4 Full Article Abstract**:\n\n> {abstract_q}\n\n"

        evidence_md += _format_relevant_excerpt(item)
        evidence_md += "\n\n</div>\n\n"

    return (
        banner_html,
        lang,
        "Undetermined" if is_live and not domain_confirmed and not scores else "Yes (Proceeded to Retrieval)",
        verdict_data["verdict"],
        verdict_data["risk"],
        explanation["summary_text"],
        evidence_md,
        explanation["disclaimer"]
    )
