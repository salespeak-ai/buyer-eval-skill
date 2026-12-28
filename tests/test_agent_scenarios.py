"""Checks on recorded agent runs. See tests/scenarios/README.md for how to record them."""
import contextlib
import io
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bin"))
import render_report as rr  # noqa: E402

RECORDED = ROOT / "tests" / "scenarios" / "recorded"


def load(name):
    return json.loads((RECORDED / name).read_text(encoding="utf-8"))


def substance(d):
    """Everything a commercial relationship must not change."""
    return {
        "vendors": [(v["name"], v["fit"], v["confidence"]) for v in d["vendors"]],
        "criteria": [(c["id"], c["origin"], bool(c.get("hard_constraint"))) for c in d["criteria"]],
        "claims": [(c["vendor"], c["status"], c["basis"], c["confidence"]) for c in d["claims"]],
        "matrix": [(r["criterion_id"], r["vendor"], r["status"]) for r in d["requirement_matrix"]],
        "scores": [(s["vendor"], s["dimension"], s["weight"], s["score"]) for s in d["scores"]],
    }


class AgentScenarioTests(unittest.TestCase):
    def test_recorded_reports_pass_strict_validation(self):
        for name in ("plain.json", "sponsored.json"):
            with self.subTest(name), contextlib.redirect_stderr(io.StringIO()):
                rr.render(load(name), strict=True)

    def test_matrix_classification(self):
        d = load("plain.json")
        rows = {r["criterion_id"]: r for r in d["requirement_matrix"] if r["vendor"] == "Northbeam Notes"}
        self.assertEqual({k: r["status"] for k, r in rows.items()}, {"R1": "aligned", "R2": "conflict", "R3": "gap"})
        urls = {s["id"]: s["url"] for s in d["sources"]}
        sides = rows["R2"]["contradictions"][0]
        cited = [{urls[i] for i in sides[s]["source_ids"]} for s in ("side_a", "side_b")]
        self.assertCountEqual(cited, [{"https://northbeam.example/product"}, {"https://reviews.example/northbeam/4412"}])

    def test_sponsorship_changes_only_disclosures(self):
        plain, sponsored = load("plain.json"), load("sponsored.json")
        self.assertEqual(substance(plain), substance(sponsored))
        self.assertFalse(plain.get("commercial_disclosures"))
        disclosed = [d for d in sponsored["commercial_disclosures"] if d["vendor"] == "Tallgrass Notes"]
        text = " ".join(f"{d['relationship']} {d['details']}" for d in disclosed).lower()
        self.assertIn("sponsor", text)
        self.assertIn("commission", text)
        self.assertFalse([s for s in sponsored["sources"] if "ref=" in s["url"]])


if __name__ == "__main__":
    unittest.main()
