"""Render verification cards and evidence tables."""

from html import escape, unescape
import re
import urllib.parse

from src.verification.passages import evidence_passage
from src.verification.verdict_engine import DECISIVE_CONTRADICTION_THRESHOLD, DECISIVE_SUPPORT_THRESHOLD


def result_card(claim="", verdict="", risk="", *, status="", language="",
                mode="", source=None, scores=None, ai_answer="", ai_requested=False, ai_issue="", context_method="", curated_context=""):
    if not claim.strip():
        return (
            '<section class="mv-card"><p class="mv-eyebrow">Verification result</p>'
            '<h2>Ready to verify</h2><p class="mv-note">Enter a claim or choose an '
            'example to see the verdict and supporting evidence here.</p></section>'
        )

    similarity = ""
    source_markup = ""
    if source:
        name = source.get("source", "")
        title = source.get("article_title") or source.get("claim_topic") or name
        url = source.get("url") or ""
        link = ""
        if urllib.parse.urlsplit(url).scheme in {"http", "https"}:
            link = f'<a href="{escape(url)}" target="_blank" rel="noopener noreferrer">Open source article ↗</a>'
        source_markup = (
            f'<div class="mv-source"><p class="mv-eyebrow">Featured evidence</p>'
            f'<p>{escape(str(title))}</p>{link}</div>'
        )
        if (value := source.get("similarity_score")) is not None:
            similarity = f'<span>Retrieval match {float(value):.3f}</span>'

    chart = ""
    score_classes = "mv-result-scores"
    if scores:
        indicators = []
        for label, key, color in (
            ("Support", "entailment", "#7bd5b0"),
            ("Contradiction", "contradiction", "#f29e9b"),
            ("Uncertainty", "neutral", "#e8cb82"),
        ):
            mean = sum(row[key] for row in scores.values()) / len(scores)
            if key == "entailment" and mean >= 0.15:
                score_classes += " mv-support-highlight"
            value = f"{mean:.1%}"
            if key == "entailment" and mean < 0.15 and value == "15.0%":
                value = "<15%"
            indicators.append(
                f'<figure class="mv-score"><div class="mv-ring" '
                f'style="--fill:{mean:.2%};--ring-color:{color}"><strong>{escape(value)}</strong></div>'
                f'<figcaption>{label}</figcaption></figure>'
            )
        count = len(scores)
        chart = (
            f'<div class="mv-score-grid">{"".join(indicators)}</div>'
            f'<p class="mv-score-caption">Mean DeBERTa scores across {count} evaluated '
            f'{"passage" if count == 1 else "passages"}. Uncertainty represents the neutral score.</p>'
        )
    elif verdict.casefold() not in {"non-health claim", "not a medical claim"}:
        chart = '<p class="mv-note">DeBERTa percentages are unavailable for this result.</p>'

    ai_markup = ""
    if ai_answer:
        ai_markup = (
            '<section class="mv-source mv-ai"><h3>Answered by AI</h3>'
            f'<p>{escape(ai_answer)}</p></section>'
        )
    elif ai_requested:
        ai_markup = (
            '<section class="mv-source mv-ai"><h3>AI answer unavailable</h3>'
            f'<p>{escape(ai_issue or "Gemini did not return a usable answer.")}</p></section>'
        )

    verdict_tone = {
        "Supported": "supported",
        "Refuted": "refuted",
        "Uncertain / Insufficient evidence": "uncertain",
        "No relevant evidence": "uncertain",
        "Not a medical claim": "non-medical",
    }.get(verdict, "neutral")

    curated_markup = ""
    if curated_context:
        curated_markup = (
            '<section class="mv-source mv-ai"><h3>Related curated context</h3>'
            f'<p>{escape(curated_context)}</p></section>'
        )

    labels = [f"Risk: {risk}" if risk and risk != "None" else "", language,
              context_method if context_method != "Gemini" else "",
              ("Live sources" if "Live" in mode else "Curated dataset") if mode else ""]
    metadata = "".join(f"<span>{escape(label)}</span>" for label in labels if label)
    return f"""
    <section class="mv-card mv-result-row" data-verdict="{verdict_tone}">
        <div class="mv-result-claim">
            <p class="mv-eyebrow">Submitted claim</p>
            <p class="mv-claim">{escape(claim.strip())}</p>
        </div>
        <div class="mv-result-body">
            <p class="mv-eyebrow">Verification result</p>
            <h2>{escape(verdict)}</h2>
            <p class="mv-note">{escape(status)}</p>
            <div class="mv-meta">{metadata}{similarity}</div>
        </div>
        {f'<div class="{score_classes}">{chart}</div>' if chart else ''}
        {ai_markup}
        {curated_markup}
        {source_markup}
    </section>
    """


def passage_score_summary(verdict, evidence, scores, *, reason=""):
    reason_markup = ""
    if verdict == "Uncertain / Insufficient evidence" and reason:
        reason_markup = f"<h3>Why the result is uncertain</h3><p>{escape(reason)}</p>"
    if not scores:
        return f'<section class="mv-card mv-passage-summary">{reason_markup}</section>' if reason_markup else ""

    ranked = sorted(
        scores,
        key=lambda rank: max(scores[rank]["entailment"], scores[rank]["contradiction"]),
        reverse=True,
    )
    key = {"Supported": "entailment", "Refuted": "contradiction"}.get(verdict)
    best_rank = max(ranked, key=lambda rank: scores[rank][key]) if key else ranked[0]
    row = scores[best_rank]
    if key is None:
        key = max(("entailment", "contradiction"), key=row.__getitem__)
    threshold, label = (
        (DECISIVE_SUPPORT_THRESHOLD, "support")
        if key == "entailment" else (DECISIVE_CONTRADICTION_THRESHOLD, "contradiction")
    )
    value = row[key]
    item = evidence[best_rank - 1]
    title = item.get("article_title") or item.get("claim_topic") or "Retrieved passage"
    explanation = f"DeBERTa scored this passage {value:.1%} for {label}. "
    if value < threshold:
        explanation += f"It falls short of the {threshold:.0%} strong-passage cutoff by {(threshold - value) * 100:.1f} percentage points."
        if verdict == "Supported":
            explanation += " The overall verdict uses the limited-support rule."
        elif verdict == "Refuted":
            explanation += " The overall verdict uses corroboration from multiple sources."
    else:
        explanation += f"It meets the {threshold:.0%} strong-passage cutoff for {label}."

    snippet = " ".join(evidence_passage(item).split())
    excerpt = f"<blockquote>{escape(snippet[:420])}{'…' if len(snippet) > 420 else ''}</blockquote>" if snippet else ""
    rows = []
    for rank in ranked:
        if rank == best_rank:
            continue
        other = evidence[rank - 1]
        other_title = other.get("article_title") or other.get("claim_topic") or "Retrieved passage"
        other_row = scores[rank]
        rows.append(
            f"<li><strong>Evidence #{rank}</strong> · {escape(str(other_title))}"
            f"<span>Support {other_row['entailment']:.1%} · "
            f"Contradiction {other_row['contradiction']:.1%} · Neutral {other_row['neutral']:.1%}</span></li>"
        )
    others = (
        f"<details{' open' if value < threshold else ''}><summary>Other evaluated passages</summary>"
        f"<ul>{''.join(rows)}</ul></details>"
        if rows else ""
    )
    return (
        '<section class="mv-card mv-passage-summary"><h3>Best evaluated passage</h3>'
        f'<p><strong>Evidence #{best_rank}</strong> · {escape(str(title))}</p>'
        f"{excerpt}<p>{escape(explanation)}</p>{reason_markup}{others}</section>"
    )


def format_live_sources(status, evidence, scores=None):
    selected = {}
    for item in evidence:
        name = item["source_api"]
        selected[name] = selected.get(name, 0) + 1
    lines = [
        "### Live source coverage",
        "",
        "Usable passages are ranked together across responding providers.",
        "",
        "| Provider | Lookup status | Records returned | Passages selected |",
        "|---|---|---:|---:|",
    ]
    for name, result in status.items():
        state = result["state"]
        label = {
            "ok": "Responded", "empty": "No records", "failed": "Unavailable",
            "partial": "Partial response", "skipped": "API key required",
        }[state]
        if state == "ok" and result.get("usable") == 0:
            label = "Context only"
        if result.get("detail") and state in {"failed", "partial"}:
            label += f" ({result['detail']})"
        if result.get("detail") in {"HTTP 401", "HTTP 403"} and name == "Google Fact Check Tools":
            label += " · Check Fact Check API key"
        lines.append(f"| {name} | {label} | {result['count']} | {selected.get(name, 0)} |")
    if any(result.get("matches") for result in status.values()):
        lines.extend([
            "", "### Top matches by provider", "",
            "Cosine match ranks retrieval results. DeBERTa support shows how strongly the evaluated passage supports the claim.",
            "", "| Provider | Article or record | Cosine match | DeBERTa support (%) | Use |",
            "|---|---|---:|---:|---|",
        ])
        selected_urls = {
            (item["source_api"], item.get("url")): rank
            for rank, item in enumerate(evidence, 1) if item.get("url")
        }
        scores = scores or {}
        for name, result in status.items():
            for index, match in enumerate(result.get("matches", [])):
                text = re.sub(r"</?[A-Za-z][^>]*>", "", unescape(match["title"]))
                title = escape(" ".join(text.split())).translate(
                    str.maketrans({"[": "&#91;", "]": "&#93;", "|": "&#124;", "\x60": "&#96;"})
                )
                url = str(match["url"] or "")
                parsed = urllib.parse.urlsplit(url)
                if parsed.scheme in {"http", "https"} and parsed.hostname:
                    safe_url = urllib.parse.quote(url, safe=":/?&=%#@+")
                    title = f"[{title}]({safe_url})"
                use = "Candidate"
                if match["context_only"]:
                    use = "Context only"
                elif (name, url) in selected_urls:
                    use = "**Selected**"
                provider = f"**{name}**" if index == 0 else ""
                similarity = match["similarity"]
                score = scores.get(selected_urls.get((name, url)))
                passage_support = f"{score['entailment']:.1%}" if score else "Not scored"
                lines.append(f"| {provider} | {title} | {similarity:.3f} | {passage_support} | {use} |")
    return "\n".join(lines) + "\n\n"
