"""Unit tests for the MedVerify authorization module and UI wiring."""

import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.web.auth import (
    DEMO_PASSWORD,
    DEMO_USERNAME,
    append_search_history,
    auth_error_html,
    authenticate_user,
    demo_credentials_html,
    history_choices,
    initial_demo_history,
    render_history_html,
)
from src.web.ui import build_demo


class TestDemoAuth(unittest.TestCase):
    def test_valid_demo_credentials(self):
        ok, err = authenticate_user(DEMO_USERNAME, DEMO_PASSWORD)
        self.assertTrue(ok)
        self.assertEqual(err, "")

    def test_valid_demo_credentials_case_insensitive_username(self):
        ok, err = authenticate_user(f"  {DEMO_USERNAME.upper()}  ", DEMO_PASSWORD)
        self.assertTrue(ok)
        self.assertEqual(err, "")

    def test_missing_fields_rejected(self):
        ok, err = authenticate_user("", DEMO_PASSWORD)
        self.assertFalse(ok)
        self.assertIn("Please enter", err)

        ok, err = authenticate_user(DEMO_USERNAME, "")
        self.assertFalse(ok)
        self.assertIn("Please enter", err)

    def test_wrong_password_rejected(self):
        ok, err = authenticate_user(DEMO_USERNAME, "wrong-pass")
        self.assertFalse(ok)
        self.assertIn("Invalid credentials", err)

    def test_demo_credentials_markup_contains_credentials(self):
        markup = demo_credentials_html()
        self.assertIn(DEMO_USERNAME, markup)
        self.assertIn(DEMO_PASSWORD, markup)

    def test_auth_error_html_escapes_markup(self):
        self.assertEqual(auth_error_html(""), "")
        rendered = auth_error_html("<script>alert(1)</script>")
        self.assertNotIn("<script>", rendered)
        self.assertIn("&lt;script&gt;", rendered)

    def test_gradio_demo_builds_with_auth_and_main_views(self):
        noop = lambda *args, **kwargs: None
        demo = build_demo(noop, noop, noop)
        elem_ids = {getattr(comp, "elem_id", None) for comp in demo.blocks.values()}
        self.assertIn("mv-auth-view", elem_ids)
        self.assertIn("mv-main-view", elem_ids)
        self.assertIn("mv-demo-creds", elem_ids)
        self.assertIn("mv-glass-overlay-host", elem_ids)
        self.assertIn("mv-logout-btn", elem_ids)
        self.assertIn("mv-history-tab", elem_ids)
        self.assertIn("mv-history-picker", elem_ids)

    def test_demo_history_helpers(self):
        seeded = initial_demo_history()
        self.assertGreaterEqual(len(seeded), 3)
        self.assertIn("Haldi doodh", render_history_html(seeded))

        updated = append_search_history(seeded, "Test claim", "English", "Supported", "Low", "Live biomedical sources")
        self.assertEqual(updated[0]["claim"], "Test claim")
        self.assertEqual(updated[0]["mode"], "Live")
        self.assertEqual(history_choices(updated)[0], ("Supported · Test claim", "Test claim"))
        self.assertIn("No search history yet", render_history_html([]))


if __name__ == "__main__":
    unittest.main()
