"""Offline tests for ScreenAudit — no network, no key, $0.

Run: python3 -m unittest discover -s tests -v   (also pytest-compatible)
"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import audit  # noqa: E402
import server  # noqa: E402

VALID = json.dumps({
    "summary": "One overlap and one contrast issue.",
    "issues": [
        {"severity": "low", "category": "layout", "location": "footer",
         "problem": "Uneven spacing.", "fix": "Use 16px gutters."},
        {"severity": "CRITICAL", "category": "overlap", "location": "header",
         "problem": "Badge hides the CTA.", "fix": "Move the badge."},
    ],
})


class PayloadTests(unittest.TestCase):
    def test_payload_shape_and_model(self):
        p = audit.build_payload(b"\x89PNG", "image/png")
        self.assertEqual(p["model"], "nvidia/Nemotron-3.5-Super-VL")
        content = p["messages"][0]["content"]
        self.assertIn("WCAG", content[0]["text"])
        self.assertTrue(content[1]["image_url"]["url"].startswith("data:image/png;base64,"))

    def test_payload_context_appended(self):
        p = audit.build_payload(b"x", "image/jpeg", context="mobile checkout")
        self.assertIn("mobile checkout", p["messages"][0]["content"][0]["text"])

    def test_oversized_image_rejected(self):
        with self.assertRaises(ValueError):
            audit.build_payload(b"x" * (audit.MAX_IMAGE_BYTES + 1), "image/png")


class ParseTests(unittest.TestCase):
    def test_parse_sorts_by_severity_and_normalizes(self):
        report = audit.parse_report(VALID)
        self.assertEqual([i["severity"] for i in report["issues"]],
                         ["critical", "low"])

    def test_parse_strips_markdown_fences(self):
        report = audit.parse_report(f"```json\n{VALID}\n```")
        self.assertEqual(len(report["issues"]), 2)

    def test_parse_rejects_bad_json(self):
        with self.assertRaises(ValueError):
            audit.parse_report("not json at all")

    def test_parse_rejects_unknown_severity(self):
        bad = json.dumps({"summary": "s", "issues": [
            {"severity": "blocker", "category": "layout", "location": "x",
             "problem": "y", "fix": "z"}]})
        with self.assertRaises(ValueError):
            audit.parse_report(bad)

    def test_parse_rejects_missing_fix(self):
        bad = json.dumps({"summary": "s", "issues": [
            {"severity": "low", "category": "layout", "location": "x",
             "problem": "y"}]})
        with self.assertRaises(ValueError):
            audit.parse_report(bad)

    def test_unknown_category_becomes_other(self):
        data = json.dumps({"summary": "s", "issues": [
            {"severity": "low", "category": "vibes", "location": "x",
             "problem": "y", "fix": "z"}]})
        self.assertEqual(audit.parse_report(data)["issues"][0]["category"], "other")


class RenderTests(unittest.TestCase):
    def test_sample_is_labelled_everywhere(self):
        report = audit.sample_report()
        self.assertTrue(report["sample"])
        self.assertIn("SAMPLE", audit.render_markdown(report))
        self.assertIn("SAMPLE", audit.render_html(report))
        self.assertIn("not a live model result", report["summary"])

    def test_markdown_lists_issues(self):
        md = audit.render_markdown(audit.parse_report(VALID))
        self.assertIn("[CRITICAL] overlap — header", md)
        self.assertIn("**Fix:** Move the badge.", md)

    def test_html_escapes_model_output(self):
        report = audit.parse_report(json.dumps({
            "summary": "<script>alert(1)</script>", "issues": []}))
        page = audit.render_html(report)
        self.assertNotIn("<script>alert(1)</script>", page)
        self.assertIn("&lt;script&gt;", page)
        self.assertIn("No issues found.", page)


class NoKeyNoCallTests(unittest.TestCase):
    def setUp(self):
        self._saved = os.environ.pop("NEBIUS_API_KEY", None)

    def tearDown(self):
        if self._saved is not None:
            os.environ["NEBIUS_API_KEY"] = self._saved

    def test_audit_without_key_exits_before_network(self):
        with self.assertRaises(SystemExit) as ctx:
            audit.audit_image(b"\x89PNG", "image/png")
        self.assertIn("$0 was spent", str(ctx.exception))

    def test_server_without_key_answers_503(self):
        status, payload = server.handle_audit_request(
            {"image_base64": "aGVsbG8=", "mime": "image/png"})
        self.assertEqual(status, 503)
        self.assertIn("credits", payload["error"])

    def test_server_rejects_bad_base64_with_key(self):
        os.environ["NEBIUS_API_KEY"] = "test-only-not-real"
        try:
            status, _ = server.handle_audit_request(
                {"image_base64": "!!!not-base64!!!", "mime": "image/png"})
            self.assertEqual(status, 400)
        finally:
            del os.environ["NEBIUS_API_KEY"]


if __name__ == "__main__":
    unittest.main()
