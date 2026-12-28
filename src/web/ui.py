"""Build the Gradio interface and wire its callbacks."""

from base64 import b64encode
from pathlib import Path

import gradio as gr

from .auth import (
    DEMO_PASSWORD,
    DEMO_USERNAME,
    auth_error_html,
    demo_credentials_html,
)
from .accounts import configured_store
from .library import account_actions, require_login, open_report, reset_report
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
        auth_state = gr.State(None)
        store = configured_store()
        handle_login, handle_logout, register, check, remove, clear = account_actions(
            store, curated, verify_for_website, refresh_verification
        )
        gr.HTML(
            '<div id="mv-glass-transition" class="mv-glass-transition" aria-hidden="true">'
            '<div class="mv-glass-sheen"></div></div>',
            elem_id="mv-glass-overlay-host",
        )

        with gr.Column(visible=True, elem_id="mv-auth-view") as auth_view:
            with gr.Column(elem_id="mv-auth-shell"):
                gr.HTML("""
                    <div class="mv-auth-brand">
                        <span class="mv-mark" aria-hidden="true">✚</span>
                        <div>
                            <strong>MedVerify AI</strong>
                            <span>EN · HI · HINGLISH</span>
                        </div>
                    </div>
                """, elem_id="mv-auth-brand-host")
                with gr.Column(elem_id="mv-auth-card") as login_view:
                    gr.Markdown("## Sign in to MedVerify\nEvidence-grounded multilingual medical claim verification.")
                    username_input = gr.Textbox(
                        label="Email",
                        placeholder=DEMO_USERNAME,
                        elem_id="mv-auth-user",
                    )
                    password_input = gr.Textbox(
                        label="Password",
                        type="password",
                        placeholder="Enter password",
                        elem_id="mv-auth-pass",
                    )
                    auth_feedback = gr.HTML("", elem_id="mv-auth-feedback")
                    with gr.Row(elem_id="mv-auth-actions"):
                        fill_demo_btn = gr.Button("Fill demo credentials", elem_id="mv-fill-demo")
                        login_btn = gr.Button("Sign in", variant="primary", elem_id="mv-login-submit")
                    signup_link = gr.Button("Create an account", elem_id="mv-join")
                demo_card = gr.HTML(demo_credentials_html(), elem_id="mv-demo-creds")
                with gr.Column(visible=False, elem_id="mv-register") as register_view:
                    gr.Markdown("## Create your account\nSign in later to reopen saved searches and their sources.")
                    reg_email = gr.Textbox(label="Email", placeholder="you@example.com")
                    reg_password = gr.Textbox(label="New password", type="password", placeholder="At least 10 characters")
                    reg_confirm = gr.Textbox(label="Confirm password", type="password")
                    place = "Supabase" if store.cloud else "this server’s local database"
                    gr.Markdown(f"Your latest 20 saved claims, scores and evidence are stored in {place}. "
                                "Turn off saving for private searches. Avoid entering identifying details.")
                    reg_message = gr.HTML()
                    register_btn = gr.Button("Create account", variant="primary", elem_id="mv-register-submit")
                    back_btn = gr.Button("Back to sign in")


        with gr.Column(visible=False, elem_id="mv-main-view") as main_view:
            with gr.Row(elem_id="mv-header"):
                gr.HTML("""
                    <nav class="mv-nav" aria-label="Site navigation">
                        <a class="mv-brand" href="#mv-hero-shell"><span class="mv-mark" aria-hidden="true">✚</span>MedVerify AI</a>
                        <div class="mv-nav-links">
                            <a href="#verifier">Verify a claim</a>
                            <a href="#mv-details">Evidence</a>
                            <a href="#how-it-works">How it works</a>
                        </div>
                    </nav>
                """, elem_id="mv-nav-html")
                logout_btn = gr.Button("Sign out", elem_id="mv-logout-btn")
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
                    save_search = gr.Checkbox(False, label="Save claims and evidence to my account", visible=False)
                    with gr.Row(elem_id="mv-actions"):
                        refresh_btn = gr.Button("Refresh evidence", elem_id="mv-refresh")
                        verify_btn = gr.Button("Verify claim", variant="primary", elem_id="mv-submit")

                with gr.Row(elem_id="mv-saved-row"):
                    saved_status = gr.HTML("")
                    delete_btn = gr.Button("Delete this search", visible=False, elem_id="mv-delete-one")
                verdict_banner = gr.HTML(result_card(), elem_id="mv-result")
                lang_output = gr.Textbox(visible=False)
                health_output = gr.Textbox(visible=False)
                verdict_output = gr.Textbox(visible=False)
                risk_output = gr.Textbox(visible=False)
                with gr.Tabs(elem_id="mv-details", selected="evidence") as details:
                    with gr.Tab("Retrieved evidence", id="evidence"):
                        evidence_output = gr.Markdown(elem_id="mv-evidence")
                    with gr.Tab("Clinical summary"):
                        explanation_output = gr.Markdown()
                    with gr.Tab("Gemini chatbot"):
                        gr.Markdown("Ask a follow-up about the last verified claim or its evidence.")
                        claim_chat = gr.Chatbot(label="Claim conversation", height=320)
                        followup_input = gr.Textbox(label="Follow-up question", placeholder="What evidence supports this result?")
                        followup_button = gr.Button("Ask Gemini")
                    with gr.Tab("Search history", elem_id="mv-history-tab"):
                        account_info = gr.HTML("")
                        with gr.Row(elem_id="mv-history-controls"):
                            history_picker = gr.Dropdown(choices=[], value=None, label="Find a previous search",
                                                         filterable=True, interactive=True, elem_id="mv-history-picker")
                            clear_history_btn = gr.Button("Clear history", elem_id="mv-clear-history")
                        with gr.Row(visible=False) as confirmation:
                            confirm_btn = gr.Button("Delete all my searches", variant="stop")
                            cancel_btn = gr.Button("Cancel")
                        empty_history = gr.HTML('<div class="mv-history-empty">Your results will appear here. '
                                                'Select any search to reopen its report and sources.</div>')
                        history_list = gr.Radio(choices=[],value=None,interactive=True,visible=False,
                                                label="Open a report", elem_id="mv-history-list-host")
                history_state = gr.State([])
                current_entry = gr.State(None)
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

        def fill_demo_credentials():
            return DEMO_USERNAME, DEMO_PASSWORD, ""

        play_glass_transition = """() => {
            const mainView = document.getElementById("mv-main-view");
            const overlay = document.getElementById("mv-glass-transition");
            if (!mainView || mainView.classList.contains("hidden") || getComputedStyle(mainView).display === "none") {
                return;
            }
            window.scrollTo({ top: 0, behavior: "instant" });
            if (overlay) {
                overlay.classList.remove("mv-glass-active");
                void overlay.offsetWidth;
                overlay.classList.add("mv-glass-active");
                window.setTimeout(() => overlay.classList.remove("mv-glass-active"), 950);
            }
            mainView.classList.remove("mv-glass-entering");
            void mainView.offsetWidth;
            mainView.classList.add("mv-glass-entering");
            window.setTimeout(() => mainView.classList.remove("mv-glass-entering"), 950);
        }"""

        play_glass_to_auth = """() => {
            const authView = document.getElementById("mv-auth-view");
            const overlay = document.getElementById("mv-glass-transition");
            if (!authView || authView.classList.contains("hidden") || getComputedStyle(authView).display === "none") {
                return;
            }
            window.scrollTo({ top: 0, behavior: "instant" });
            if (overlay) {
                overlay.classList.remove("mv-glass-active");
                void overlay.offsetWidth;
                overlay.classList.add("mv-glass-active");
                window.setTimeout(() => overlay.classList.remove("mv-glass-active"), 950);
            }
            authView.classList.remove("mv-glass-entering");
            void authView.offsetWidth;
            authView.classList.add("mv-glass-entering");
            window.setTimeout(() => authView.classList.remove("mv-glass-entering"), 950);
        }"""

        verify_outputs = [
            verdict_banner, lang_output, health_output, verdict_output, risk_output,
            explanation_output, evidence_output, disclaimer_output, chat_context, claim_chat, verification_snapshot,
        ]
        history_outputs = [history_state, history_picker, history_list, empty_history]
        page_outputs = [*verify_outputs, claim_input, mode_selector, details, followup_input,
                        examples_input, saved_status, current_entry, delete_btn]
        auth_outputs = [auth_state, auth_view, main_view, auth_feedback, password_input,
                        account_info, save_search, *history_outputs, *page_outputs, google_key_input, gemini_key_input]
        locked = dict(concurrency_id="verification", concurrency_limit=1, api_name=False, show_progress="hidden")
        fill_demo_btn.click(fill_demo_credentials, None, [username_input, password_input, auth_feedback],
                            queue=False, api_name=False)
        def toggle_form(registering):
            return (gr.update(visible=not registering), gr.update(visible=not registering),
                    gr.update(visible=registering), "", "", "", "", "", "")

        forms = [login_view, demo_card, register_view, reg_message, reg_email, reg_password,
                 reg_confirm, password_input, auth_feedback]
        signup_link.click(lambda: toggle_form(True),None,forms,queue=False,api_name=False)
        back_btn.click(lambda: toggle_form(False),None,forms,queue=False,api_name=False)

        for trigger in (register_btn.click, reg_confirm.submit):
            trigger(register,[reg_email,reg_password,reg_confirm],
                    [login_view,register_view,username_input,reg_password,reg_confirm,reg_message,auth_feedback,demo_card],
                    **locked)
        for trigger in (login_btn.click, username_input.submit, password_input.submit):
            auth_event = trigger(handle_login,[username_input,password_input],auth_outputs,**locked)
            auth_event.then(fn=None, js=play_glass_transition, queue=False, api_name=False)

        def sign_out():
            return (*handle_logout(),"","",gr.update(visible=False))

        logout_event = logout_btn.click(sign_out,None,[*auth_outputs,username_input,reg_email,confirmation],**locked)
        logout_event.then(fn=None, js=play_glass_to_auth, queue=False, api_name=False)

        examples_input.input(choose_example, examples_input, [claim_input, mode_selector], queue=False)
        verify_inputs = [auth_state,history_state,save_search,claim_input,mode_selector,
                         google_key_input,gemini_key_input,verification_snapshot]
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
        jump_to_result = """() => {
            requestAnimationFrame(() => document.getElementById("mv-result")?.scrollIntoView({behavior:"smooth", block:"start"}));
        }"""
        for selector in (history_picker,history_list):
            selector.input(open_report,[auth_state,history_state,selector],
                           [*page_outputs,history_picker,history_list],**locked).success(
                               fn=None,js=jump_to_result,queue=False,api_name=False)

        def clear_view():
            return (*reset_report(),"",curated,gr.update(selected="evidence"),"",None,"",None,
                    gr.update(visible=False),gr.update(visible=False))

        def delete_one(user,entries,current):
            return (*remove(user,entries,current),*clear_view())

        def delete_all(user):
            return (*clear(user),*clear_view())

        delete_outputs = [*history_outputs,*page_outputs,confirmation]
        delete_btn.click(delete_one,[auth_state,history_state,current_entry],delete_outputs,**locked)
        clear_history_btn.click(lambda:gr.update(visible=True),None,confirmation,queue=False,api_name=False)
        cancel_btn.click(lambda:gr.update(visible=False),None,confirmation,queue=False,api_name=False)
        confirm_btn.click(delete_all,auth_state,delete_outputs,**locked)

        def refresh_check(user,items,save,claim,mode,google,gemini,cache):
            return check(user,items,save,claim,mode,google,gemini,cache,force=True)

        for trigger, callback in ((verify_btn.click,check),(claim_input.submit,check),(refresh_btn.click,refresh_check)):
            event = trigger(callback,verify_inputs,[*verify_outputs,*history_outputs,details,followup_input,
                            saved_status,current_entry,delete_btn],js=start_trace,trigger_mode="once",**locked)
            event.then(fn=None, js=stop_trace, queue=False, api_name=False)

        def ask(user,question,history,context,key):
            require_login(user)
            return chat_about_claim(question,history,context,key)

        for trigger in (followup_button.click,followup_input.submit):
            trigger(ask,[auth_state,followup_input,claim_chat,chat_context,gemini_key_input],
                    [claim_chat,followup_input],**locked)

    return demo
