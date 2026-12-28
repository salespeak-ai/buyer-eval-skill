"""Tests for bin/render_report.py: source validation, requirement matrix, disclosures."""
import contextlib
import copy
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bin"))
import render_report as rr  # noqa: E402

SOURCES = [
    {"id": 1, "title": "Vendor A marketing page", "url": "https://a.example/", "type": "vendor"},
    {"id": 2, "title": "Vendor A API reference", "url": "https://a.example/api", "type": "vendor"},
    {"id": 3, "title": "Independent customer review", "url": "https://reviews.example/a", "type": "independent"},
    {"id": 4, "title": "Buyer trial notes", "url": "", "type": "buyer"},
    {"id": 5, "title": "Competitor comparison", "url": "https://b.example/vs", "type": "competitor"},
]
OMIT = object()


def claim(sources=OMIT, **fields):
    c = {"vendor": "Vendor A", "claim": "Supports SCIM", "status": "Verified", "confidence": "High", **fields}
    if sources is not OMIT:
        c["sources"] = sources
    return c


def report(*claims, sources=None):
    return {"title": "T", "date": "2026-12-01", "vendors": [{"name": "Vendor A"}],
            "claims": list(claims), "sources": copy.deepcopy(SOURCES if sources is None else sources)}


def render(data, strict=False):
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        page = rr.render(data, strict=strict)
    return page, err.getvalue()


def section(page, anchor):
    found = re.search(rf'<section id="{anchor}">.*?</section>', page, re.S)
    return found.group(0) if found else ""


class CliMixin:
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    def cli(self, data, *flags, out=None):
        src = self.tmp / "report.json"
        src.write_text(json.dumps(data), encoding="utf-8")
        out = out or self.tmp / "new" / "brief.html"
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            code = rr.main([str(src), "--out", str(out), *flags])
        return code, out, err.getvalue()


class VerifiedClaimTests(CliMixin, unittest.TestCase):
    def assertStatus(self, expected, c, sources=None):
        page, err = render(report(c, sources=sources))
        claims = section(page, "claims")
        self.assertIn(f"s-{expected}", claims)
        self.assertEqual(claims.count('class="pill'), 1)
        if expected == "Unverified":
            self.assertNotIn("s-Verified", claims)
            self.assertIn("Low confidence", claims)
            self.assertIn("Downgraded from Verified: ", claims)
            self.assertIn('id="downgrades"', page)
            self.assertEqual(err.count("was downgraded from Verified"), 1)
        else:
            self.assertNotIn('id="downgrades"', page)
        return page, err

    def test_verified_no_sources(self):
        self.assertStatus("Unverified", claim([], basis="independent"))

    def test_verified_missing_or_null_sources(self):
        self.assertStatus("Unverified", claim(basis="independent"))
        self.assertStatus("Unverified", claim(None, basis="independent"))

    def test_verified_dangling_source(self):
        page, _ = self.assertStatus("Unverified", claim([99], basis="independent"))
        self.assertIn("[99: missing source]", page)
        self.assertNotIn("#src-99", page)

    def test_verified_empty_source_record(self):
        empty = [{"id": 1, "title": " ", "url": "", "type": "independent"}]
        self.assertStatus("Unverified", claim([1], basis="independent"), empty)

    def test_verified_duplicate_source_ids(self):
        twice = [dict(SOURCES[2]), dict(SOURCES[2]), dict(SOURCES[2])]
        self.assertStatus("Unverified", claim([3], basis="independent"), twice)

    def test_verified_vendor_claim_only(self):
        self.assertStatus("Unverified", claim([1], basis="vendor_claim"))

    def test_verified_vendor_only_mislabeled_independent(self):
        self.assertStatus("Unverified", claim([1], basis="independent"))
        self.assertStatus("Unverified", claim([1], basis="vendor_and_independent"))

    def test_verified_basis_without_its_source_type(self):
        self.assertStatus("Unverified", claim([3], basis="buyer"))
        self.assertStatus("Unverified", claim([3], basis="vendor_docs"))
        self.assertStatus("Unverified", claim([4], basis="independent"))

    def test_verified_untyped_source(self):
        for kind in (None, "blog", ["vendor"]):
            with self.subTest(kind):
                self.assertStatus("Unverified", claim([1], basis="mixed"), [{"id": 1, "title": "x", "type": kind}])

    def test_verified_vendor_docs_narrow_fact(self):
        self.assertStatus("Verified", claim([2], basis="vendor_docs"))

    def test_verified_independent(self):
        self.assertStatus("Verified", claim([3], basis="independent"))

    def test_verified_vendor_and_independent(self):
        self.assertStatus("Verified", claim([2, 3], basis="vendor_and_independent"))

    def test_verified_buyer_document_without_url(self):
        self.assertStatus("Verified", claim([4], basis="buyer"))

    def test_verified_single_id_and_string_id(self):
        self.assertStatus("Verified", claim(3, basis="independent"))
        named = [{"id": "g2", "title": "", "url": "https://reviews.example/a", "type": "independent"}]
        self.assertStatus("Verified", claim("g2", basis="independent"), named)
        self.assertStatus("Unverified", claim(["3"], basis="independent"))  # not the integer 3

    def test_verified_competitor_only(self):
        self.assertStatus("Unverified", claim([5], basis="mixed"))

    def test_verified_partial_dangling(self):
        page, err = self.assertStatus("Verified", claim([3, 99], basis="independent"))
        self.assertIn("missing sources: 99", err)
        self.assertIn('href="#src-3"', page)
        self.assertIn("[99: missing source]", page)

    def test_verified_legacy_evidence_type(self):
        self.assertStatus("Unverified", claim([], evidence_type="independent"))

    def test_verified_malformed_source_reference(self):
        for refs in ([True], [{}], [None], True, {"id": 3}, 3.0):
            with self.subTest(refs):
                self.assertStatus("Unverified", claim(refs, basis="independent"))

    def test_missing_reference_is_escaped(self):
        page, _ = render(report(claim(["<b>"], basis="independent")))
        self.assertIn("[&lt;b&gt;: missing source]", page)

    def test_downgrade_updates_all_counts(self):
        page, _ = render(report(claim([], basis="independent")))
        self.assertIn("<b>0</b><span>verified</span>", section(page, "found"))
        self.assertIn("<b>1</b><span>unverified</span>", section(page, "found"))
        self.assertIn("<dt>Verified claims</dt><dd>0 of 1</dd>", section(page, "vendors"))
        self.assertNotIn("s-Verified", section(page, "claims"))
        self.assertIn("1 claim was", page)

    def test_warnings_repeat_per_render(self):
        data = report(claim([], basis="independent"))
        self.assertEqual(render(data)[1], render(data)[1])

    def test_strict_mode_writes_nothing(self):
        data = report(claim([], basis="independent"))
        code, out, err = self.cli(data, "--strict")
        self.assertEqual(code, 2)
        self.assertIn("ERROR: Vendor A: 'Supports SCIM'", err)
        self.assertFalse(out.parent.exists())
        kept = self.tmp / "kept.html"
        kept.write_text("old")
        self.assertEqual(self.cli(data, "--strict", out=kept)[0], 2)
        self.assertEqual(kept.read_text(), "old")
        self.assertFalse(kept.with_suffix(".json").exists())
        code, out, _ = self.cli(data)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out.with_suffix(".json").read_text()), data)

    def test_render_does_not_mutate_input(self):
        for data in (report(claim([99], basis="independent")), matrix_report()):
            before = copy.deepcopy(data)
            render(data)
            self.assertEqual(data, before)

    def test_illustrative_report_unchanged(self):
        data = json.loads((ROOT / "examples/illustrative-brief.json").read_text(encoding="utf-8"))
        page, err = render(data, strict=True)
        self.assertEqual(section(page, "claims").count("s-Verified"), 3)
        self.assertEqual(err, "")
        for copy_of_brief in ("examples/illustrative-brief.html", "docs/index.html"):
            self.assertEqual((ROOT / copy_of_brief).read_text(encoding="utf-8"), page, copy_of_brief)

    def test_non_verified_statuses_preserved(self):
        for status in ("Qualified", "Contradicted", "Unverified", "Unknown"):
            page, err = render(report(claim([99], status=status, basis="vendor_claim")))
            self.assertIn(f"s-{status}", section(page, "claims"))
            self.assertIn("High confidence", section(page, "claims"))
            self.assertNotIn("downgraded", err)
            self.assertIn("missing sources: 99", err)


def row(criterion="R1", vendor="Vendor A", status="gap", **fields):
    base = {"criterion_id": criterion, "vendor": vendor, "status": status, "summary": f"{criterion} {vendor}",
            "supporting": [], "conflicting": [], "contradictions": [], "checked": "Docs", "follow_up": "Can you show it?"}
    return {**base, **fields}


CONFLICT = {
    "criterion_id": "R1", "vendor": "Vendor B", "status": "conflict",
    "summary": "Vendor documentation says 6 weeks; two customer accounts describe 4-6 months.",
    "supporting": [{"source_id": 1, "statement": "Typical implementation takes 6 weeks."}],
    "conflicting": [{"source_id": 4, "statement": "Rollout took four months."},
                    {"source_id": 5, "statement": "We went live after six months."}],
    "contradictions": [{
        "side_a": {"source_ids": [1], "statement": "Typical implementation takes 6 weeks."},
        "side_b": {"source_ids": [4, 5], "statement": "Implementation took 4-6 months."},
        "resolution": "unresolved", "explanation": "No source reconciles the difference."}],
    "checked": "Implementation documentation and customer reviews",
    "follow_up": "What was the median implementation time?",
}


def matrix_report():
    """3 criteria x 2 vendors."""
    sources = [{"id": i, "title": f"Source {i}", "url": "", "type": "vendor" if i < 3 else "independent"}
               for i in range(1, 6)] + [{"id": 6, "title": "Rival blog", "url": "", "type": "competitor"}]
    rows = [row(c, v) for c in ("R1", "R2", "R3") for v in ("Vendor A", "Vendor B")]
    rows[1] = copy.deepcopy(CONFLICT)
    rows[2] = row("R2", status="aligned", supporting=[{"source_id": 3, "statement": "It works."}])
    return {"title": "M", "date": "2026-12-01", "vendors": [{"name": "Vendor A"}, {"name": "Vendor B"}],
            "criteria": [{"id": "R1", "text": "Live in 90 days", "origin": "stated", "hard_constraint": True},
                         {"id": "R2", "text": "Two-way sync", "origin": "stated"},
                         {"id": "R3", "text": "SCIM", "origin": "inferred"}],
            "requirement_matrix": rows, "sources": sources}


class MatrixTests(CliMixin, unittest.TestCase):
    def assertRejected(self, data, *fragments):
        code, out, err = self.cli(data)
        self.assertEqual(code, 2, err)
        self.assertFalse(out.parent.exists())
        for fragment in fragments:
            self.assertIn(fragment, err)

    def test_matrix_renders_all_criterion_vendor_pairs(self):
        data = matrix_report()
        data["requirement_matrix"].reverse()
        page, err = render(data, strict=True)
        rows = re.findall(r"<tr><td>(.*?)</td><td data-label=\"Vendor\">(.*?)</td>", section(page, "matrix"))
        self.assertEqual([(re.sub("<.*", "", c), v) for c, v in rows],
                         [(c, v) for c in ("Live in 90 days", "Two-way sync", "SCIM") for v in ("Vendor A", "Vendor B")])
        self.assertIn("Hard constraint", rows[0][0])
        self.assertIn("Inferred", rows[4][0])
        self.assertEqual(err, "")
        order = [page.index(f'<section id="{s}">') for s in ("found", "criteria", "matrix", "vendors")]
        self.assertEqual(order, sorted(order))

    def test_matrix_single_vendor(self):
        data = matrix_report()
        data["vendors"] = data["vendors"][:1]
        data["requirement_matrix"] = [r for r in data["requirement_matrix"] if r["vendor"] == "Vendor A"]
        page, _ = render(data, strict=True)
        self.assertEqual(section(page, "matrix").count('data-label="Result"'), 3)

    def test_matrix_conflict_cites_both_sides(self):
        matrix = section(render(matrix_report())[0], "matrix")
        for i in (1, 4, 5):
            self.assertIn(f'href="#src-{i}"', matrix)
        self.assertRegex(matrix, r"takes 6 weeks\.<sup>.*?\[1\].*?<strong>vs\.</strong> Implementation took 4-6 months\."
                                 r"<sup>.*?\[4\].*?\[5\].*?\(unresolved\)")

    def test_matrix_conflict_missing_side_rejected(self):
        data = matrix_report()
        del data["requirement_matrix"][1]["contradictions"][0]["side_b"]
        self.assertRejected(data, "side_b needs source_ids")
        data = matrix_report()
        data["requirement_matrix"][1]["contradictions"][0]["side_b"]["source_ids"] = []
        self.assertRejected(data, "side_b needs source_ids")

    def test_matrix_competitor_only_side_rejected(self):
        data = matrix_report()
        data["requirement_matrix"][1]["contradictions"][0]["side_b"]["source_ids"] = [6]
        self.assertRejected(data, "competitor content only")

    def test_matrix_unknown_references_rejected(self):
        for field, value, message in (("criterion_id", "R9", "unknown criterion"), ("vendor", "Vendor C", "unknown vendor"),
                                      ("status", "maybe", "unknown status"), ("criterion_id", {}, "unknown criterion"),
                                      ("supporting", [{"source_id": 99, "statement": "x"}], "unknown source 99")):
            with self.subTest(field=field, value=value):
                data = matrix_report()
                data["requirement_matrix"][0][field] = value
                self.assertRejected(data, message)

    def test_matrix_malformed_structure_rejected(self):
        for value in (None, {}, ["row"]):
            with self.subTest(value):
                self.assertRejected({**matrix_report(), "requirement_matrix": value}, "requirement_matrix" if value != ["row"] else "matrix row 1")
        data = matrix_report()
        data["criteria"][1]["id"] = "R1"
        self.assertRejected(data, "duplicate criterion id 'R1'")
        data = matrix_report()
        del data["criteria"][1]["id"]
        self.assertRejected(data, "needs an id")

    def test_matrix_duplicate_row_rejected(self):
        data = matrix_report()
        data["requirement_matrix"].append(row())
        self.assertRejected(data, "duplicate row")

    def test_matrix_missing_row_shown_as_gap(self):
        data = matrix_report()
        data["requirement_matrix"].pop()
        page, err = render(data)
        self.assertIn("Not assessed in this report", section(page, "matrix"))
        self.assertIn("no row for criterion 'R3' and vendor 'Vendor B'", err)
        self.assertEqual(self.cli(data, "--strict")[0], 2)

    def test_matrix_aligned_with_unresolved_conflict_rejected(self):
        data = matrix_report()
        data["requirement_matrix"][1]["status"] = "aligned"
        self.assertRejected(data, "aligned cannot contain an unresolved contradiction")
        data["requirement_matrix"][1]["contradictions"][0]["resolution"] = "resolved"
        render(data)

    def test_matrix_status_requires_evidence(self):
        for status in ("aligned", "partial", "conflict", "not_met"):
            with self.subTest(status):
                data = matrix_report()
                data["requirement_matrix"][0]["status"] = status
                self.assertRejected(data, f"{status} needs at least one")

    def test_matrix_gap_requires_checked_and_follow_up(self):
        for field in ("checked", "follow_up"):
            with self.subTest(field):
                data = matrix_report()
                data["requirement_matrix"][0][field] = " "
                self.assertRejected(data, "gap needs checked and follow_up")

    def test_matrix_escapes_html(self):
        data = matrix_report()
        data["requirement_matrix"][2]["supporting"][0]["statement"] = "<script>alert(1)</script>"
        page, _ = render(data)
        self.assertNotIn("<script>", page)
        self.assertIn("&lt;script&gt;alert(1)", section(page, "matrix"))

    def test_legacy_report_without_matrix_renders(self):
        data = json.loads((ROOT / "examples/illustrative-brief.json").read_text(encoding="utf-8"))
        for key in ("requirement_matrix", "commercial_disclosures"):
            del data[key]
        for c in data["criteria"]:
            del c["id"], c["hard_constraint"]
        page, _ = render(data)
        self.assertIn("This report does not include a requirement-by-requirement matrix.", page)
        self.assertEqual(section(page, "claims").count("s-Verified"), 3)


AFFILIATE = {"vendor": "Vendor A", "relationship": "affiliate", "details": "The operator earns a referral commission."}


class DisclosureTests(CliMixin, unittest.TestCase):
    def parts(self, page):
        return (re.search(r'<div class="disclosure.*?</div>', page, re.S).group(0),
                re.search(r'<div class="method">.*?</div>', page, re.S).group(0))

    def test_commercial_disclosure_rendered_twice(self):
        page, _ = render({**matrix_report(), "commercial_disclosures": [AFFILIATE]})
        for part in self.parts(page):
            self.assertIn("<strong>Vendor A</strong> (Affiliate): The operator earns a referral commission.", part)
            self.assertIn("did not affect the evaluation", part)
        self.assertLess(page.index('id="disclosure"'), page.index('id="found"'))
        self.assertNotIn(rr.NO_DISCLOSURE, page)

    def test_commercial_disclosure_escaped(self):
        page, _ = render({**matrix_report(), "commercial_disclosures": [{**AFFILIATE, "details": "<img src=x> & co"}]})
        self.assertNotIn("<img", page)
        self.assertEqual(page.count("&lt;img src=x&gt; &amp; co"), 2)

    def test_missing_commercial_disclosures_legacy_report(self):
        for data in (report(), {**report(), "commercial_disclosures": []}):
            for part in self.parts(render(data)[0]):
                self.assertIn(rr.NO_DISCLOSURE, part)

    def test_frontdoor_vendor_is_not_called_a_customer(self):
        found = {"vendor": "Vendor A", "relationship": "salespeak_agent", "details": "Found through Frontdoor."}
        for part in self.parts(render({**report(), "commercial_disclosures": [found]})[0]):
            self.assertIn("(Runs its AI agent on Salespeak)", part)
            self.assertNotIn("(Customer)", part)

    def test_incomplete_disclosure_rejected(self):
        for bad in ("none", ["x"], [{"vendor": "Vendor A"}], [{**AFFILIATE, "relationship": "friend"}]):
            with self.subTest(bad):
                code, out, _ = self.cli({**matrix_report(), "commercial_disclosures": bad})
                self.assertEqual(code, 2)
                self.assertFalse(out.parent.exists())

    def test_commercial_disclosures_do_not_change_scores(self):
        data = {**matrix_report(), "mode": "deep", "claims": [claim([3], basis="independent")],
                "scores": [{"vendor": "Vendor A", "dimension": "Product Fit", "weight": 25, "score": 4}]}
        plain, disclosed = render(data)[0], render({**data, "commercial_disclosures": [AFFILIATE]})[0]
        for anchor in ("found", "criteria", "matrix", "claims", "vendors", "scores"):
            self.assertTrue(section(plain, anchor), anchor)
            self.assertEqual(section(plain, anchor), section(disclosed, anchor), anchor)

    def test_neutrality_rule_present_for_both_modes(self):
        def read(rel):
            return " ".join((ROOT / rel).read_text(encoding="utf-8").split())
        model, skill = read("references/evidence-model.md"), read("SKILL.md")
        self.assertIn("**Commercial neutrality.** Vendor payments, sponsorships", model)
        self.assertIn("**Disclosure.** Disclose every known commercial relationship", model)
        self.assertIn("## 7. Commercial neutrality and disclosure", model)
        self.assertIn("Did any commercial relationship, sponsored placement, or affiliate link", model)
        self.assertIn("Both modes also load `references/evidence-model.md`", skill)
        for text in (skill, read("references/scoring.md"), read("references/quick-eval.md"), read("references/deep-eval.md")):
            self.assertRegex(text, r"evidence-model\.md` section 7")


if __name__ == "__main__":
    unittest.main()
