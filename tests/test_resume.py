"""Regression cases for resume."""

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

import seqledgerfolio as tool

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def load(name="resume"):
    return json.loads((EXAMPLES / (name + ".json")).read_text(encoding="utf8"))


def check(**changes):
    return tool.analyze({**load(), **changes}, EXAMPLES)


class ResumeTest(unittest.TestCase):
    def test_example_and_cli(self):
        payload = load()
        expected = load("resume.report")
        self.assertEqual(tool.analyze(payload, EXAMPLES), expected)
        self.assertEqual(payload, load())
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(tool.main([str(EXAMPLES / "resume.json"), "--json"]), 1)
        self.assertEqual(json.loads(output.getvalue()), expected)

    def test_unrepresentable_input(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "input.json"
            for invalid in ("1e999", "[" * 10000 + "0" + "]" * 10000):
                path.write_text(
                    json.dumps(load())[:-1] + ', "extra":' + invalid + "}", encoding="utf8"
                )
                stderr, stdout = io.StringIO(), io.StringIO()
                with redirect_stdout(stdout), redirect_stderr(stderr):
                    self.assertEqual(tool.main([str(path), "--json"]), 2)
                self.assertFalse(stdout.getvalue())
                self.assertIn("input error:", stderr.getvalue())

    def test_different_reasons(self):
        s, t = check()["details"]["checkpoints"]
        self.assertEqual(
            (s["contiguous_through"], s["resume_at"], s["reason"]), (None, 1, "conflict")
        )
        self.assertEqual((t["contiguous_through"], t["resume_at"], t["reason"]), (0, 1, "missing"))

    def test_complete_but_reordered(self):
        result = check(**load("clean"), reject_reordering=True)
        self.assertFalse(result["ok"])
        self.assertEqual(result["summary"]["contiguous_events"], 3)
        self.assertIsNone(result["details"]["checkpoints"][0]["resume_at"])

    def test_earlier_gap_wins(self):
        rows = [{"stream": "x", "seq": 3, "payload": i} for i in (1, 2)]
        result = check(ranges={"x": [0, 10**12]}, events=rows)
        self.assertEqual(result["details"]["checkpoints"][0]["reason"], "missing")
        self.assertEqual(result["summary"]["missing_events"], 10**12)

    def test_empty_stream_and_invalid_flag(self):
        result = check(events=[])
        self.assertEqual(result["summary"]["contiguous_events"], 0)
        with self.assertRaises(ValueError):
            check(checkpoints=1)
