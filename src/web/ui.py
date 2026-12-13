"""Build the Gradio interface and wire its callbacks."""

from base64 import b64encode
from pathlib import Path

import gradio as gr

from .result_views import result_card


def build_demo(verify_for_website, refresh_verification, chat_about_claim):
    """Build the responsive MedVerify interface."""
    curated = "Curated Medical & Hinglish Dataset (6,694 Clinical Records)"
    live = "Live Real-Time External APIs (Google Fact Check, PubMed, Europe PMC, ClinicalTrials, WHO)"
    curated_examples = {
        "Regular physical activity can lower blood pressure.": "Supported",
        "HPV vaccination reduces the risk of abnormal tissue changes on the cervix.": "Supported",
        "Regular intake of selenium supplements prevents cancer.": "Refuted",
        "Green tea reduces the risk of dying from cancer.": "Refuted",
        "Face masks reduce coronavirus infections when many people wear them.": "Uncertain",
        "Regular vitamin C intake prevents common colds.": "Uncertain",
    }
    examples = [
        "Can masks reduce corona infections when worn by a large proportion of the population?",
        "Sugar khane se diabetes hota hai",
        "Kya turmeric se cancer theek ho sakta hai",
        "Can vinegar help prevent COVID-19?",
        "Pineapple reduces acidity",
        "Antibiotics cure the common cold.",
        "Vitamin C prevents all colds.",
        "The measles vaccine causes autism.",
        "Walking regularly can help lower blood pressure.",
        "Honey can help relieve a cough in children older than one year.",
        "Kya coffee peene se blood pressure badhta hai?",
        "Roz walk karne se diabetes ka risk kam hota hai.",
        "Kya antibiotics se viral cold theek hota hai?",
        "Haldi lagane se baal jhadna band ho jata hai.",
        "क्या नमक कम खाने से रक्तचाप कम होता है?",
        "क्या शहद से खांसी में राहत मिलती है?",
        "क्या व्यायाम से नींद बेहतर होती है?",
    ]

    example_choices = [
        (f"Curated {verdict} · {claim}", claim) for claim, verdict in curated_examples.items()
    ] + [(claim, claim) for claim in examples]

    def choose_example(value):
        return value or gr.update(), curated if value in curated_examples else gr.update()

    art_path = Path(__file__).with_name("medverify-heart.png")
    art = ""
    if art_path.is_file():
        art_data = b64encode(art_path.read_bytes()).decode("ascii")
        art = f'<img class="mv-heart" src="data:image/png;base64,{art_data}" alt="" aria-hidden="true">'
    css = Path(__file__).with_name("medverify.css").read_text(encoding="utf-8")
    legacy_css = {"css": css} if int(gr.__version__.split(".")[0]) < 6 else {}

    with gr.Blocks(title="MedVerify AI | Health Claim Verification", **legacy_css) as demo:
        gr.HTML("""
            <nav class="mv-nav" aria-label="Site navigation">
                <a class="mv-brand" href="#mv-hero-shell"><span class="mv-mark" aria-hidden="true">✚</span>MedVerify AI</a>
                <div class="mv-nav-links">
                    <a href="#verifier">Verify a claim</a>
                    <a href="#mv-details">Evidence</a>
                    <a href="#how-it-works">How it works</a>
                </div>
            </nav>
        """, elem_id="mv-header")
        gr.HTML(f"""
            <section class="mv-hero">
                <h1>MEDVERIFY</h1>
                <div class="mv-hero-meta">
                    <p>Evidence-grounded medical claim verification</p>
                    <span>EN · HI · HINGLISH</span>
                </div>
                <div class="mv-hero-figure">
                    <div class="mv-hero-art">{art}</div>
                    <a class="mv-cta" href="#verifier">Verify a Claim ↓</a>
                </div>
                <div class="mv-hero-stat">
                    <strong>6,694</strong>
                    <span>Curated records</span>
                    <p>Curated and live retrieval with local mDeBERTa-v3 verification.</p>
                </div>
            </section>
        """, elem_id="mv-hero-shell")

        with gr.Column(elem_id="verifier"):
            with gr.Column(elem_id="mv-controls"):
                gr.Markdown("## Check a health claim")
                with gr.Row(elem_id="mv-input-row"):
                    with gr.Column(scale=3, min_width=270):
                        claim_input = gr.Textbox(
                            label="Health claim",
                            placeholder="Enter a claim in English, Hindi, or Hinglish",
                            lines=4,
                        )
                    with gr.Column(scale=2, min_width=225):
                        examples_input = gr.Dropdown(
                            choices=example_choices, value=None, label="Example claims",
                            info="Verdict labels were checked in curated mode with Gemini off.",
                            filterable=False, elem_id="mv-examples",
                        )
                    with gr.Column(scale=2, min_width=210):
                        mode_selector = gr.Radio(
                            choices=[("Curated medical dataset", curated), ("Live biomedical sources", live)],
                            value=curated, label="Retrieval mode", elem_id="mv-mode",
                        )
                        gemini_key_input = gr.Textbox(label="Gemini API key", type="password", visible=False)
                        with gr.Accordion("Optional Google Fact Check API key", open=False):
                            google_key_input = gr.Textbox(label="Google Fact Check API key", type="password")
                gr.HTML(
                    '<div class="mv-health-line" aria-hidden="true">'
                    '<span class="mv-health-trace"></span></div>'
                    '<div class="mv-verification-status" role="status"></div>',
                    elem_id="mv-health-line",
                )
                with gr.Row(elem_id="mv-actions"):
                    refresh_btn = gr.Button("Refresh evidence", elem_id="mv-refresh")
                    verify_btn = gr.Button("Verify claim", variant="primary", elem_id="mv-submit")

            verdict_banner = gr.HTML(result_card(), elem_id="mv-result")
            lang_output = gr.Textbox(visible=False)
            health_output = gr.Textbox(visible=False)
            verdict_output = gr.Textbox(visible=False)
            risk_output = gr.Textbox(visible=False)
            with gr.Tabs(elem_id="mv-details"):
                with gr.Tab("Retrieved evidence"):
                    evidence_output = gr.Markdown(elem_id="mv-evidence")
                with gr.Tab("Clinical summary"):
                    explanation_output = gr.Markdown()
                with gr.Tab("Gemini chatbot"):
                    gr.Markdown("Ask a follow-up about the last verified claim or its evidence.")
                    claim_chat = gr.Chatbot(label="Claim conversation", height=320)
                    followup_input = gr.Textbox(label="Follow-up question", placeholder="What evidence supports this result?")
                    followup_button = gr.Button("Ask Gemini")
            chat_context = gr.State({})
            verification_snapshot = gr.State({})
            disclaimer_output = gr.Markdown(elem_id="mv-disclaimer")

        gr.HTML("""
            <section class="mv-flow" aria-labelledby="mv-flow-title">
                <div class="mv-flow-header">
                    <div>
                        <h2 id="mv-flow-title">How the multilingual API works</h2>
                        <p>Follow a claim from the text you enter to the evidence and verdict you see.</p>
                    </div>
                </div>
                <input class="mv-flow-toggle" type="checkbox" id="mv-flow-pause">
                <label class="mv-flow-play" for="mv-flow-pause">Pause animation</label>
                <ol class="mv-flow-steps">
                    <li>
                        <span class="mv-flow-index" aria-hidden="true">01</span>
                        <h3>Understand the claim</h3>
                        <p>The API cleans the text, detects English, Hindi, or Hinglish, and checks that the claim is health-related. Gemini can help interpret the wording when enabled.</p>
                        <p class="mv-flow-detail">Input · Health claim</p>
                    </li>
                    <li>
                        <span class="mv-flow-index" aria-hidden="true">02</span>
                        <h3>Retrieve evidence</h3>
                        <p>Multilingual embeddings rank passages by meaning. Curated mode reuses a cached index of 6,694 records. Live mode searches external biomedical sources.</p>
                        <p class="mv-flow-detail">Optimization · Cached embeddings</p>
                    </li>
                    <li>
                        <span class="mv-flow-index" aria-hidden="true">03</span>
                        <h3>Verify with DeBERTa</h3>
                        <p>Local mDeBERTa compares the claim with relevant passages in a batch and scores support, contradiction, and neutrality. The verdict can remain uncertain.</p>
                        <p class="mv-flow-detail">Optimization · Batched inference</p>
                    </li>
                    <li>
                        <span class="mv-flow-index" aria-hidden="true">04</span>
                        <h3>Return the result</h3>
                        <p>The API returns a verdict, scores, and sources. With a Gemini key, it also shows an AI answer and lets you ask follow-up questions about the evidence.</p>
                        <p class="mv-flow-detail">Output · Verdict and sources</p>
                    </li>
                </ol>
            </section>
        """, elem_id="how-it-works")

        examples_input.change(choose_example, examples_input, [claim_input, mode_selector], queue=False)
        verify_inputs = [claim_input, mode_selector, google_key_input, gemini_key_input, verification_snapshot]
        verify_outputs = [
            verdict_banner, lang_output, health_output, verdict_output, risk_output,
            explanation_output, evidence_output, disclaimer_output, chat_context, claim_chat, verification_snapshot,
        ]
        start_trace = """(...values) => {
            const trace = document.getElementById("mv-health-line");
            if (trace) {
                trace.dataset.pending = String(Number(trace.dataset.pending || 0) + 1);
                trace.classList.add("mv-verifying");
                const status = trace.querySelector(".mv-verification-status");
                if (status) status.textContent = "Verifying claim…";
            }
            return values;
        }"""
        stop_trace = """() => {
            const trace = document.getElementById("mv-health-line");
            if (trace) {
                const pending = Math.max(0, Number(trace.dataset.pending || 0) - 1);
                trace.dataset.pending = String(pending);
                trace.classList.toggle("mv-verifying", pending > 0);
                const status = trace.querySelector(".mv-verification-status");
                if (status && !pending) status.textContent = "";
            }
        }"""
        for trigger, callback, api_name in (
            (verify_btn.click, verify_for_website, "verify_claim"),
            (claim_input.submit, verify_for_website, False),
            (refresh_btn.click, refresh_verification, "refresh_evidence"),
        ):
            event = trigger(callback, verify_inputs, verify_outputs, api_name=api_name,
                            concurrency_id="verification", js=start_trace, show_progress="hidden",
                            trigger_mode="once")
            event.then(fn=None, js=stop_trace, queue=False, api_name=False)
        chat_inputs = [followup_input, claim_chat, chat_context, gemini_key_input]
        chat_outputs = [claim_chat, followup_input]
        followup_button.click(chat_about_claim, chat_inputs, chat_outputs, api_name="chat_about_claim")
        followup_input.submit(chat_about_claim, chat_inputs, chat_outputs, api_name=False)

    return demo
