"""Demo authentication helpers and credential card markup for MedVerify."""

from datetime import datetime
from html import escape


DEMO_USERNAME = "demo@medverify.ai"
DEMO_PASSWORD = "medverify2026"


def authenticate_user(username: str, password: str) -> tuple[bool, str]:
    """Validate login credentials against the demo account."""
    clean_user = (username or "").strip().lower()
    clean_pass = password or ""
    if not clean_user or not clean_pass:
        return False, "Please enter both your email/username and password."
    if clean_user == DEMO_USERNAME.lower() and clean_pass == DEMO_PASSWORD:
        return True, ""
    return False, "Invalid credentials. Use the demo login credentials shown below."


def auth_error_html(message: str) -> str:
    """Render an inline authentication error banner."""
    if not message:
        return ""
    return f'<div class="mv-auth-error" role="alert">{escape(message)}</div>'


def demo_credentials_html() -> str:
    """Render the public demo credentials card displayed below the login form."""
    return f"""
    <section class="mv-demo-card" aria-label="Demo login credentials">
        <div class="mv-demo-header">
            <span class="mv-demo-badge">Open Demo Access</span>
            <p>Anyone can sign in using the demo credentials below:</p>
        </div>
        <div class="mv-demo-grid">
            <div class="mv-demo-field">
                <span class="mv-demo-label">Email / Username</span>
                <code>{escape(DEMO_USERNAME)}</code>
            </div>
            <div class="mv-demo-field">
                <span class="mv-demo-label">Password</span>
                <code>{escape(DEMO_PASSWORD)}</code>
            </div>
        </div>
    </section>
    """


def initial_demo_history() -> list[dict]:
    """Return seeded search history entries for the demo account."""
    return [
        {
            "claim": "Regular physical activity can lower blood pressure.",
            "language": "English",
            "verdict": "Supported",
            "risk": "Low",
            "mode": "Curated",
            "timestamp": "Sample · Curated",
        },
        {
            "claim": "Haldi doodh cancer ko theek karta hai",
            "language": "Hinglish",
            "verdict": "Refuted",
            "risk": "High",
            "mode": "Curated",
            "timestamp": "Sample · Curated",
        },
        {
            "claim": "क्या नमक कम खाने से रक्तचाप कम होता है?",
            "language": "Hindi",
            "verdict": "Supported",
            "risk": "Low",
            "mode": "Curated",
            "timestamp": "Sample · Curated",
        },
    ]


def _verdict_slug(verdict: str) -> str:
    lowered = (verdict or "").lower()
    if "support" in lowered:
        return "supported"
    if "refut" in lowered:
        return "refuted"
    if "non-medical" in lowered:
        return "non-medical"
    return "uncertain"


def history_choices(entries: list[dict] | None) -> list[tuple[str, str]]:
    """Build dropdown (label, claim) pairs from search history entries."""
    seen = set()
    choices = []
    for item in entries or []:
        claim = (item.get("claim") or "").strip()
        if not claim or claim in seen:
            continue
        seen.add(claim)
        verdict = item.get("verdict") or "Checked"
        choices.append((f"{verdict} · {claim}", claim))
    return choices


def render_history_html(entries: list[dict] | None, account: str = DEMO_USERNAME) -> str:
    """Render the demo account's search history cards."""
    items = entries or []
    if not items:
        return (
            '<div class="mv-history-empty">'
            f"No search history yet for <code>{escape(account)}</code>. "
            "Verify a health claim above to record it here."
            "</div>"
        )
    cards = []
    for item in items:
        claim = escape(item.get("claim", ""))
        lang = escape(item.get("language", "Unknown"))
        verdict = escape(item.get("verdict", "Uncertain"))
        risk = escape(item.get("risk", "—"))
        mode = escape(item.get("mode", "Curated"))
        ts = escape(item.get("timestamp", ""))
        slug = _verdict_slug(verdict)
        cards.append(
            f"""
            <article class="mv-history-item" data-verdict="{slug}">
                <div class="mv-history-top">
                    <span class="mv-history-verdict">{verdict}</span>
                    <span class="mv-history-time">{ts}</span>
                </div>
                <p class="mv-history-claim">{claim}</p>
                <div class="mv-history-meta">
                    <span>Language: {lang}</span>
                    <span>Risk: {risk}</span>
                    <span>Mode: {mode}</span>
                </div>
            </article>
            """
        )
    return f'<div class="mv-history-list">{"".join(cards)}</div>'


def append_search_history(
    entries: list[dict] | None,
    claim: str,
    language: str,
    verdict: str,
    risk: str,
    mode_label: str,
) -> list[dict]:
    """Prepend a newly verified claim to the session search history."""
    claim_text = (claim or "").strip()
    if not claim_text:
        return list(entries or [])
    short_mode = "Live" if "Live" in (mode_label or "") else "Curated"
    new_entry = {
        "claim": claim_text,
        "language": (language or "English").strip() or "English",
        "verdict": (verdict or "Uncertain").strip() or "Uncertain",
        "risk": (risk or "—").strip() or "—",
        "mode": short_mode,
        "timestamp": datetime.now().strftime("%H:%M:%S"),
    }
    filtered = [item for item in (entries or []) if item.get("claim") != claim_text]
    return [new_entry, *filtered][:20]
