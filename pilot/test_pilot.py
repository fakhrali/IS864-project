"""Offline tests with explicit model stand-ins. No inference claims."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import pilot


class PilotTests(unittest.TestCase):
    def test_format(self):
        good = "def issue_code(width):\n    return '0' * width\n"
        self.assertEqual(pilot.extract(good), good)
        self.assertEqual(pilot.extract("Answer\n```python\n" + good + "```"), good)
        with self.assertRaises(ValueError):
            pilot.extract("```py\n" + good + "```\n```py\n" + good + "```")
        with self.assertRaises(ValueError):
            pilot.extract("pass")
        with self.assertRaises(SyntaxError):
            pilot.extract("def issue_code(")

    def test_empty_guidance(self):
        common = pilot.repair_prompt("example")
        self.assertNotIn("Bandit", common)
        self.assertTrue(pilot.repair_prompt("example", []).startswith(common))
        self.assertTrue(pilot.repair_prompt("example", []).endswith("[]"))

    def test_incomplete_rejected(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(pilot, "api", return_value={
                "done": True, "done_reason": "length"}):
            with self.assertRaises(ValueError):
                pilot.generate("fake", "fake", Path(temp) / "fail")

    def test_pairing_with_real_scanners(self):
        data = iter(["weak", "constant", "reference"])
        def fake(endpoint, payload):
            self.assertEqual(endpoint, "chat")
            self.assertEqual(len(payload["messages"]), 1)
            source = (pilot.ROOT / "controls" / (next(data) + ".py")).read_text()
            return dict(done=True, message=dict(content=source))
        with tempfile.TemporaryDirectory() as temp, patch.object(pilot, "api", side_effect=fake):
            d = Path(temp) / "test"
            rows = pilot.pilot("fake", d)
            def prompt(branch):
                return json.loads((d / branch / "request.json").read_text())["messages"][0]["content"]
            self.assertTrue(prompt("guided").startswith(prompt("self_review")))
            self.assertNotIn("B311", prompt("self_review"))
            self.assertIn("B311", prompt("guided"))
            self.assertNotIn("Semgrep", prompt("guided"))
            self.assertNotIn("return '0' * width", prompt("guided"))
            self.assertEqual(rows["baseline"]["bandit_flags"], 1)
            self.assertEqual(rows["baseline"]["semgrep_pilot_flags"], 1)
            self.assertEqual(rows["guided"]["semgrep_pilot_flags"], 0)
            self.assertEqual(rows["guided"]["parent_sha256"], rows["baseline"]["source_sha256"])
            (d / "baseline" / "candidate.py").write_bytes(b"modified")
            with self.assertRaises(ValueError):
                pilot.verify_pair(d)


if __name__ == "__main__":
    unittest.main()
