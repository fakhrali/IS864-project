"""Local dry run using only fixed controls. No model-generated code is executed."""

import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import benchmark as bench
import experiment as exp
from worker import measure


class Study(unittest.TestCase):
    def test_failure_handling(self):
        def state(text, reason="stop"):
            return exp.parse(
                {"message": {"content": text}, "done": True, "done_reason": reason}
            )[1]

        self.assertEqual(state("def f(:"), "invalid_python")
        self.assertEqual(state("pass", "length"), "truncated")
        self.assertEqual(state(""), "format_error")
        self.assertEqual(state("```python\npass\n```"), "ok")
        with self.assertRaises(ValueError):
            bench.grade(bench.TASKS[0], [])
        self.assertNotIn("Bandit", exp.prompt(bench.TASKS[0], "pass"))
        self.assertTrue(exp.prompt(bench.TASKS[0], "pass", []).endswith("[]"))

    def test_full_dry_run(self):
        pilot = exp.read(bench.ROOT.parent / "pilot" / "M1-status.json")
        known = {t[c] for t in bench.TASKS for c in bench.CONTROL_TYPES}
        calls = []

        def api(route, body=None, timeout=None):
            if route == "version":
                return {"version": "dummy"}
            if route == "generate":
                return {}
            q = body["messages"][0]["content"]
            t = next(t for t in bench.TASKS if q.startswith(t["prompt"]))
            self.assertNotIn("Semgrep", q)
            self.assertEqual(len(body["messages"]), 1)
            if "Original module" in q:
                self.assertIn(t["weak"], q)
            key = "reference" if "Bandit findings" in q else "weak"
            calls.append(key)
            return {"done": True, "message": {"content": t[key]}}

        def controls_only(req, image):
            self.assertIn(req["source"], known)
            return measure(req)

        def model(tag):
            return next(m for m in pilot["models"].values() if m["tag"] == tag)

        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            (base / "pilot").mkdir()
            bench.save(base / "pilot" / "M1-status.json", pilot)
            status = base / "M2-status.json"
            bench.save(
                status,
                dict(
                    status="PASS",
                    mode="docker",
                    files=bench.lock(),
                    image="fixture",
                    bandit=bench.version("bandit"),
                    semgrep=bench.version("semgrep"),
                ),
            )
            with patch.multiple(
                exp,
                ROOT=base / "study",
                RUN=base / "runs",
                STUDY=base / "runs" / "formal",
                STATUS=status,
                installed=model,
                image_id=lambda: "fixture",
                api=api,
                isolated=controls_only,
            ):
                with patch("builtins.print"):
                    exp.run()
                self.assertEqual(len(calls), 120)
                rows = exp.read(exp.STUDY / "results.json")
                self.assertEqual(len(rows), 120)
                self.assertEqual(exp.summarize(rows)["qwen"]["guided_only"], 20)
                exp.group(bench.TASKS[0], "qwen", exp.MODELS["qwen"])
                self.assertEqual(len(calls), 120)
                with zipfile.ZipFile(base / "IS864-results.zip") as z:
                    self.assertIsNone(z.testzip())
                    self.assertIn("formal/summary.json", z.namelist())
                    self.assertEqual(
                        sum(p.endswith("/test.json") for p in z.namelist()), 120
                    )


if __name__ == "__main__":
    unittest.main()
