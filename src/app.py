"""Launch MedVerify's Gradio application."""

from pathlib import Path
import os
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import effective_gemini_key
from src.retrieval.engines import get_live_rag_engine, get_rag_engine
from src.workflow.verification import verify_claim
from src.workflow.session import chat_about_claim, refresh_verification, verify_for_website
from src.web.ui import build_demo

import gradio as gr


def create_demo():
    return build_demo(verify_for_website, refresh_verification, chat_about_claim)


if __name__ == "__main__":
    demo = create_demo()
    css = (Path(__file__).with_name("web") / "medverify.css").read_text(encoding="utf-8")
    appearance = {"css": css, "footer_links": ["api"]} if int(gr.__version__.split(".")[0]) >= 6 else {}
    demo.launch(
        server_name="0.0.0.0" if os.getenv("SPACE_ID") or os.getenv("RENDER") else "127.0.0.1",
        server_port=int(os.getenv("PORT", "7860")) if os.getenv("RENDER") else 7860,
        share=False,
        **appearance,
    )
