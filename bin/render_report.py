#!/usr/bin/env python3
"""
buyer-eval: render a report JSON into a single-file HTML Decision Brief.

Usage:
  render_report.py REPORT.json [--out PATH] [--strict]

Exit codes: 0 written, 1 unreadable JSON, 2 the report failed validation (nothing
is written). --strict also fails on problems that are otherwise shown in the
brief with a warning: a claim downgraded from Verified, or a missing matrix row.
Prints the path of the written HTML file. No third-party libraries, no external
assets: the output opens offline, prints cleanly, and can be forwarded as-is.
The JSON schema is documented in references/report-format.md.
"""

import argparse
import html
import json
import re
import shutil
import sys
from datetime import date
from pathlib import Path

STATUSES = ["Verified", "Qualified", "Contradicted", "Unverified", "Unknown"]
STATUS_NOTE = {
    "Verified": "enough supporting evidence",
    "Qualified": "true with material limits",
    "Contradicted": "credible evidence conflicts",
    "Unverified": "vendor says so; not corroborated",
    "Unknown": "no source answers it",
}
CHANNEL_LABEL = {
    "conversation": "Vendor AI agent consulted (answers treated as vendor claims)",
    "none": "No vendor AI agent found",
    "failed": "Vendor AI agent check failed",
    "unreachable": "Vendor AI agent exists; not reachable from this environment",
}
BASIS_LABEL = {
    "vendor_claim": "Vendor claim only",
    "vendor_docs": "Vendor documentation",
    "vendor_and_independent": "Vendor + independent evidence",
    "independent": "Independent evidence",
    "buyer": "Buyer-provided evidence",
    "mixed": "Mixed evidence",
}
# v4.0 reports used evidence_type; map it so old JSON still renders.
LEGACY_BASIS = {"vendor": "vendor_docs", "independent": "independent", "buyer": "buyer", "none": "vendor_claim"}
PRIORITY_ORDER = ["critical", "important", "useful"]
PRIORITY_LABEL = {"critical": "Critical", "important": "Important", "useful": "Useful"}
ORIGIN_LABEL = {"stated": "Stated by you", "inferred": "Inferred", "discovered": "Discovered"}
SOURCE_TYPE_LABEL = {"vendor": "Vendor", "independent": "Independent", "competitor": "Competitor", "buyer": "Your team"}
VENDOR_SOURCE_BASES = {"vendor_docs", "vendor_and_independent", "mixed"}
# The source type a basis cannot do without. "mixed" accepts any eligible source.
BASIS_NEEDS = {"independent": "independent", "vendor_and_independent": "independent",
               "buyer": "buyer", "vendor_docs": "vendor"}
MATRIX_LABEL = {"aligned": "Aligned", "partial": "Partial", "conflict": "Conflict", "not_met": "Not met", "gap": "Gap"}
RELATIONSHIP_LABEL = {"payment": "Payment", "sponsorship": "Sponsorship", "affiliate": "Affiliate",
                      "referral": "Referral", "partnership": "Partnership", "ownership": "Ownership",
                      "customer": "Customer",
                      "salespeak_agent": "Runs its AI agent on Salespeak", "other": "Other"}
NO_DISCLOSURE = ("No commercial relationship with the evaluated vendors was identified from the information "
                 "available for this evaluation.")

CSS = """
:root{--ink:#1b1d21;--muted:#5d6470;--line:#e3e5e9;--bg:#ffffff;--soft:#f6f7f9;
--ok:#1f7a4d;--okbg:#e7f4ed;--warn:#8a5a00;--warnbg:#fbf1dc;--bad:#a8322d;--badbg:#fbe9e7;
--info:#34598a;--infobg:#e9eff8;--none:#5d6470;--nonebg:#eef0f3}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--ink);
font:15px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif}
main{max-width:960px;margin:0 auto;padding:40px 20px 64px}
header.top{border-bottom:2px solid var(--ink);padding-bottom:16px;margin-bottom:28px}
.eyebrow{font-size:12px;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);margin:0 0 6px}
h1{font-size:28px;line-height:1.2;margin:0 0 8px}
.meta{color:var(--muted);font-size:14px;margin:0}
h2{font-size:19px;margin:36px 0 12px;padding-top:4px}
h3{font-size:16px;margin:20px 0 8px}
p{margin:0 0 10px}
.counts{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:8px;margin:12px 0 18px}
.count{background:var(--soft);border-radius:6px;padding:10px 12px}
.count b{display:block;font-size:22px;line-height:1.1}
.count span{font-size:12px;color:var(--muted)}
.keylines{border-left:3px solid var(--ink);padding:2px 0 2px 14px;margin:0}
.keylines p{margin:0 0 8px}
.keylines strong{display:inline-block;min-width:0}
table{width:100%;border-collapse:collapse;font-size:14px;margin:6px 0 10px}
th,td{text-align:left;vertical-align:top;padding:8px 10px;border-bottom:1px solid var(--line)}
th{font-size:12px;text-transform:uppercase;letter-spacing:.05em;color:var(--muted);font-weight:600;background:var(--soft)}
.pill{display:inline-block;font-size:12px;font-weight:600;padding:2px 8px;border-radius:999px;white-space:nowrap}
.s-Verified{color:var(--ok);background:var(--okbg)}
.s-Qualified{color:var(--warn);background:var(--warnbg)}
.s-Contradicted{color:var(--bad);background:var(--badbg)}
.s-Unverified{color:var(--info);background:var(--infobg)}
.s-Unknown{color:var(--none);background:var(--nonebg)}
.m-aligned{color:var(--ok);background:var(--okbg)}
.m-partial{color:var(--warn);background:var(--warnbg)}
.m-conflict,.m-not_met{color:var(--bad);background:var(--badbg)}
.m-gap{color:var(--none);background:var(--nonebg)}
.notice{border-left:3px solid var(--warn);background:var(--warnbg);padding:10px 14px;margin:0 0 14px;font-size:14px}
.disclosure{font-size:13px;color:var(--muted);margin:0 0 14px}
.disclosure.known{border-left:3px solid var(--info);background:var(--infobg);color:var(--ink);padding:10px 14px;font-size:14px}
.disclosure p:last-child,.notice p:last-child{margin-bottom:0}
td p{margin:0 0 6px}
.conf{font-size:12px;color:var(--muted)}
sup a{color:var(--muted);text-decoration:none;font-size:11px}
.vendors{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:12px}
.vcard{border:1px solid var(--line);border-radius:8px;padding:14px 16px}
.vcard h3{margin:0 0 8px}
.vcard dl{display:grid;grid-template-columns:auto 1fr;gap:4px 12px;margin:0 0 10px;font-size:14px}
.vcard dt{color:var(--muted)}
.vnote{font-size:14px;margin:0 0 8px}
.vlabel{display:block;font-size:12px;color:var(--muted)}
.vcard dd{margin:0}
.channel{font-size:12px;color:var(--muted);margin-top:8px}
ul.clean{padding-left:18px;margin:0 0 10px}
ul.clean li{margin-bottom:6px}
.crit-origin{font-size:12px;color:var(--muted);margin-left:6px}
.q{border-top:1px solid var(--line);padding:10px 0}
.q:first-child{border-top:0}
.q .label{font-size:12px;color:var(--muted)}
.prio{display:inline-block;font-size:11px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;
padding:2px 8px;border-radius:4px;margin-right:8px;vertical-align:2px}
.p-critical{color:#fff;background:var(--bad)}
.p-important{color:var(--warn);background:var(--warnbg)}
.p-useful{color:var(--none);background:var(--nonebg)}
.basis{font-size:13px}
.claimsrc{display:block;font-size:12px;color:var(--muted);margin-top:3px}
ol.sources{padding-left:22px;font-size:13px;color:var(--muted)}
ol.sources a{color:var(--info);word-break:break-all}
.method{margin-top:40px;padding:16px;background:var(--soft);border-radius:8px;font-size:13px;color:var(--muted)}
.method strong{color:var(--ink)}
footer{margin-top:28px;font-size:12px;color:var(--muted)}
.tablewrap{overflow-x:auto}
@media (max-width:640px){.counts{grid-template-columns:repeat(3,minmax(0,1fr))}h1{font-size:23px}
main{padding:24px 16px 48px}
table.stack thead{display:none}
table.stack tr{display:block;border-bottom:1px solid var(--line);padding:8px 0}
table.stack td{display:block;border:0;padding:3px 0;width:auto!important}
table.stack td[data-label]::before{content:attr(data-label);display:block;font-size:11px;
text-transform:uppercase;letter-spacing:.05em;color:var(--muted)}
table.stack td:first-child{font-weight:600}}
@media print{main{padding:0;max-width:none}body{font-size:12px}h2,h3{break-after:avoid}
tr,.q{break-inside:avoid}.vcard{break-inside:auto}a{color:inherit}
.tablewrap{overflow:visible;display:block}table{break-inside:auto}thead{display:table-header-group}
.vendors{display:block}.vcard{margin-bottom:12px}}
"""


def esc(v) -> str:
    return html.escape("" if v is None else str(v))


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (text or "buyer-eval").lower()).strip("-")
    return s[:80] or "buyer-eval"


def safe_url(url) -> bool:
    return isinstance(url, str) and re.match(r"^https?://", url.strip(), re.I) is not None


def pill(status: str) -> str:
    st = status if status in STATUSES else "Unknown"
    return f'<span class="pill s-{st}">{esc(st)}</span>'


class ReportError(ValueError):
    """The report failed validation. Carries every problem found."""

    def __init__(self, errors):
        super().__init__("\n".join(errors))
        self.errors = errors


def warn(message: str) -> None:
    print(f"WARNING: {message}", file=sys.stderr)


def filled(v) -> bool:
    return isinstance(v, str) and bool(v.strip())


def valid_id(i) -> bool:
    return (type(i) is int and i > 0) or filled(i)


def build_source_index(sources) -> dict:
    """Map each resolvable source ID to its source.

    A source resolves when its ID is valid and unique and it has a title or an
    HTTP(S) URL. A URL is not required: buyer documents often have none.
    """
    index, seen = {}, set()
    for s in sources:
        i = s.get("id")
        if not valid_id(i):
            continue
        if i in seen:
            index.pop(i, None)
            continue
        seen.add(i)
        if filled(s.get("title")) or safe_url(s.get("url")):
            index[i] = s
    return index


def resolve_sources(refs, index):
    """Split references into resolvable IDs and invalid references."""
    if refs is None:
        return [], []
    if not isinstance(refs, list):
        refs = [refs]
    good = [i for i in refs if valid_id(i) and i in index]
    return good, [i for i in refs if not (valid_id(i) and i in index)]


def cite(ids, index) -> str:
    good, bad = resolve_sources(ids, index)
    parts = [f'<a href="#src-{esc(i)}">[{esc(i)}]</a>' for i in good]
    parts += [f"[{esc(i)}: missing source]" for i in bad]
    return f"<sup>{''.join(parts)}</sup>" if parts else ""


def claim_basis(c: dict) -> str:
    b = c.get("basis")
    if isinstance(b, str) and b in BASIS_LABEL:
        return b
    legacy = c.get("evidence_type")
    return LEGACY_BASIS.get(legacy, "mixed") if isinstance(legacy, str) else "mixed"


def downgrade_reason(c: dict, index: dict):
    """Why a Verified claim cannot be shown as Verified, or None.

    This checks citation structure only. It cannot tell whether a source's
    content supports the claim.
    """
    if c.get("status") != "Verified":
        return None
    basis = claim_basis(c)
    if basis == "vendor_claim":
        return "it rests on a vendor claim only"
    good, _ = resolve_sources(c.get("sources"), index)
    if not good:
        return "it cites no source that can be found in this report"
    eligible = {"independent", "buyer"} | ({"vendor"} if basis in VENDOR_SOURCE_BASES else set())
    types = {index[i].get("type") for i in good if isinstance(index[i].get("type"), str)} & eligible
    if not types:
        return "none of its sources can support a Verified status"
    needed = BASIS_NEEDS.get(basis)
    if needed and needed not in types:
        return f"its basis is {BASIS_LABEL[basis].lower()}, but it cites no {needed} source"
    return None


def effective_status(c: dict, source_index=None) -> str:
    """The status to display. A Verified claim without eligible sources becomes Unverified."""
    st = c.get("status") if c.get("status") in STATUSES else "Unknown"
    return "Unverified" if downgrade_reason(c, source_index or {}) else st


def unanswered_priority(q: dict) -> str:
    p = q.get("priority")
    if p in PRIORITY_ORDER:
        return p
    return "important" if q.get("material") else "useful"


def count_statuses(claims, source_index=None):
    counts = {s: 0 for s in STATUSES}
    for c in claims:
        counts[effective_status(c, source_index)] += 1
    return counts


def section(title: str, body: str, anchor: str) -> str:
    if not body.strip():
        return ""
    return f'<section id="{anchor}"><h2>{esc(title)}</h2>{body}</section>'


def as_list(v) -> list:
    return v if isinstance(v, list) else []


def validate_matrix(data: dict, index: dict):
    """Check requirement_matrix. Returns (rows by (criterion id, vendor), missing pairs, errors)."""
    errors = []
    matrix = data["requirement_matrix"]
    if not isinstance(matrix, list):
        return {}, [], ["requirement_matrix must be a list"]
    crit_ids = []
    for c in data.get("criteria") or []:
        i = c.get("id")
        if not valid_id(i):
            errors.append(f"criterion {c.get('text')!r} needs an id when requirement_matrix is present")
        elif i in crit_ids:
            errors.append(f"duplicate criterion id {i!r}")
        else:
            crit_ids.append(i)
    hard = {c.get("id") for c in data.get("criteria") or [] if valid_id(c.get("id")) and c.get("hard_constraint")}
    vendors = [v.get("name") for v in data.get("vendors") or [] if filled(v.get("name"))]

    rows = {}
    for n, row in enumerate(matrix, 1):
        if not isinstance(row, dict):
            errors.append(f"matrix row {n} must be an object")
            continue
        ci, vendor, status = row.get("criterion_id"), row.get("vendor"), row.get("status")
        where = f"matrix row {n} ({ci!r}, {vendor!r})"
        known = True
        if not valid_id(ci) or ci not in crit_ids:
            errors.append(f"{where}: unknown criterion")
            known = False
        if vendor not in vendors:
            errors.append(f"{where}: unknown vendor")
            known = False
        if known and (ci, vendor) in rows:
            errors.append(f"{where}: duplicate row")
        elif known:
            rows[(ci, vendor)] = row
        errors += [f"{where}: {e}" for e in matrix_row_errors(row, index)]
        needs_answer = status == "not_met" and known and ci in hard
        needs_answer = needs_answer or any(
            isinstance(c, dict) and c.get("resolution") == "unresolved" for c in as_list(row.get("contradictions")))
        if needs_answer and not filled(row.get("follow_up")):
            warn(f"{where}: an unresolved conflict or unmet hard constraint needs a follow_up question")
    missing = [(c, v) for c in crit_ids for v in vendors if (c, v) not in rows]
    return rows, missing, errors


def matrix_row_errors(row: dict, index: dict) -> list:
    errors = []

    def credible(ids):
        # Competitor content is a lead, so it cannot be the only evidence on a side.
        return any(index[i].get("type") != "competitor" for i in resolve_sources(ids, index)[0])

    def check_ids(ids, label):
        errors.extend(f"{label} cites unknown source {i!r}" for i in resolve_sources(ids, index)[1])

    def evidence(key):
        items = row.get(key)
        if items is not None and not isinstance(items, list):
            errors.append(f"{key} must be a list")
        ids = []
        for e in as_list(items):
            if not isinstance(e, dict) or not filled(e.get("statement")) or not valid_id(e.get("source_id")):
                errors.append(f"each {key} entry needs a source_id and a statement")
                continue
            check_ids(e["source_id"], key)
            ids.append(e["source_id"])
        return credible(ids)

    supported, opposed = evidence("supporting"), evidence("conflicting")
    contradictions = row.get("contradictions")
    if contradictions is not None and not isinstance(contradictions, list):
        errors.append("contradictions must be a list")
    unresolved = False
    for c in as_list(contradictions):
        if not isinstance(c, dict):
            errors.append("each contradiction must be an object")
            continue
        for side in ("side_a", "side_b"):
            s = c.get(side)
            ids = s.get("source_ids") if isinstance(s, dict) else None
            if not isinstance(ids, list) or not ids or not filled(s.get("statement")):
                errors.append(f"contradiction {side} needs source_ids and a statement")
                continue
            check_ids(ids, f"contradiction {side}")
            if not resolve_sources(ids, index)[1] and not credible(ids):
                errors.append(f"contradiction {side} rests on competitor content only")
        if c.get("resolution") not in ("unresolved", "resolved"):
            errors.append("contradiction resolution must be unresolved or resolved")
        unresolved = unresolved or c.get("resolution") != "resolved"
        if c.get("resolution") == "resolved" and not filled(c.get("explanation")):
            errors.append("a resolved contradiction needs an explanation")

    status = row.get("status")
    if not isinstance(status, str) or status not in MATRIX_LABEL:
        errors.append(f"unknown status {status!r}")
    elif status in ("aligned", "partial") and not supported:
        errors.append(f"{status} needs at least one supporting source that is not competitor content")
    elif status == "not_met" and not opposed:
        errors.append("not_met needs at least one conflicting source that is not competitor content")
    elif status == "conflict" and not as_list(contradictions):
        errors.append("conflict needs at least one contradiction with sources on both sides")
    elif status == "gap" and not (filled(row.get("checked")) and filled(row.get("follow_up"))):
        errors.append("gap needs checked and follow_up")
    if status == "aligned" and unresolved:
        errors.append("aligned cannot contain an unresolved contradiction")
    if status == "partial" and not filled(row.get("summary")):
        errors.append("partial needs a summary that explains the limit")
    return errors


def render_matrix(data: dict, rows: dict, index: dict) -> str:
    def statements(items):
        return "".join(f"<p>{esc(e['statement'])}{cite(e['source_id'], index)}</p>" for e in items or [])

    trs = []
    for c in data.get("criteria") or []:
        marks = [m for m, on in (("Hard constraint", c.get("hard_constraint")),
                                 ("Inferred", c.get("origin") == "inferred")) if on]
        mark = f'<br><span class="conf">{" &middot; ".join(marks)}</span>' if marks else ""
        for v in data.get("vendors") or []:
            if not filled(v.get("name")):
                continue
            row = rows.get((c["id"], v["name"])) or {"status": "gap", "summary": "Not assessed in this report"}
            notes = [f"<p>{esc(row['summary'])}</p>"] if row.get("summary") else []
            for x in row.get("contradictions") or []:
                a, b = x["side_a"], x["side_b"]
                notes.append(f"<p>{esc(a['statement'])}{cite(a['source_ids'], index)} <strong>vs.</strong> "
                             f"{esc(b['statement'])}{cite(b['source_ids'], index)} "
                             f"<strong>({esc(x['resolution'])})</strong> {esc(x.get('explanation'))}</p>")
            for label, key in (("Checked", "checked"), ("Ask", "follow_up")):
                if row.get(key):
                    notes.append(f'<p><span class="conf">{label}:</span> {esc(row[key])}</p>')
            st = row["status"]
            trs.append(f"<tr><td>{esc(c.get('text'))}{mark}</td>"
                       f'<td data-label="Vendor">{esc(v["name"])}</td>'
                       f'<td data-label="Result"><span class="pill m-{st}">{MATRIX_LABEL[st]}</span></td>'
                       f'<td data-label="Supporting evidence">{statements(row.get("supporting"))}</td>'
                       f'<td data-label="Conflicting evidence">{statements(row.get("conflicting"))}</td>'
                       f'<td data-label="Explanation and follow-up">{"".join(notes)}</td></tr>')
    if not trs:
        return ""
    return ('<div class="tablewrap"><table class="stack"><thead><tr><th style="width:17%">Requirement</th>'
            '<th>Vendor</th><th>Result</th><th style="width:19%">Supporting evidence</th>'
            '<th style="width:19%">Conflicting evidence</th><th style="width:27%">Explanation and follow-up</th>'
            f'</tr></thead><tbody>{"".join(trs)}</tbody></table></div>')


def disclosure_errors(items) -> list:
    if items is None:
        return []
    if not isinstance(items, list):
        return ["commercial_disclosures must be a list"]
    errors = []
    for n, d in enumerate(items, 1):
        if not isinstance(d, dict) or not filled(d.get("vendor")) or not filled(d.get("details")):
            errors.append(f"commercial disclosure {n} needs a vendor and details")
        elif not isinstance(d.get("relationship"), str) or d["relationship"] not in RELATIONSHIP_LABEL:
            errors.append(f"commercial disclosure {n}: relationship must be one of {', '.join(RELATIONSHIP_LABEL)}")
    return errors


def render_disclosures(items) -> str:
    if not items:
        return f"<p>{NO_DISCLOSURE}</p>"
    lines = "".join(f"<p><strong>{esc(d['vendor'])}</strong> ({RELATIONSHIP_LABEL[d['relationship']]}): "
                    f"{esc(d['details'])}</p>" for d in items)
    return (f"<p><strong>Commercial disclosure.</strong></p>{lines}"
            f"<p>{'This relationship' if len(items) == 1 else 'These relationships'} did not affect the evaluation.</p>")


def render(data: dict, strict: bool = False) -> str:
    """Return the HTML brief. Raises ReportError if the report is invalid; never changes data."""
    claims = data.get("claims") or []
    vendors = data.get("vendors") or []
    sources = data.get("sources") or []
    index = build_source_index(sources)
    counts = count_statuses(claims, index)
    disclosures = data.get("commercial_disclosures")

    errors, strict_errors, downgraded = disclosure_errors(disclosures), [], 0
    for c in claims:
        label = f"{c.get('vendor')}: '{c.get('claim')}'"
        reason = downgrade_reason(c, index)
        if reason:
            downgraded += 1
            strict_errors.append(f"{label} is marked Verified, but {reason}")
            warn(f"{label} was downgraded from Verified to Unverified: {reason}.")
        bad = resolve_sources(c.get("sources"), index)[1]
        if bad:
            warn(f"{label} cites missing sources: {', '.join(map(repr, bad))}.")
    matrix_rows = None
    if "requirement_matrix" in data:
        matrix_rows, missing, matrix_errors = validate_matrix(data, index)
        errors += matrix_errors
        for ci, vendor in missing:
            message = f"requirement_matrix has no row for criterion {ci!r} and vendor {vendor!r}"
            strict_errors.append(message)
            warn(f"{message}; shown as a gap.")
    else:
        warn("the report has no requirement_matrix. New evaluations must include it.")
    if strict:
        errors += strict_errors
    if errors:
        raise ReportError(errors)
    mode = "Deep Eval" if data.get("mode") == "deep" else "Quick Eval"
    title = data.get("title") or " vs ".join(v.get("name", "") for v in vendors) + " Buyer Evaluation"

    meta_bits = []
    if data.get("buyer"):
        meta_bits.append(f"Evaluated for {esc(data['buyer'])}")
    meta_bits.append(esc(data.get("date") or date.today().isoformat()))
    if data.get("category"):
        meta_bits.append(esc(data["category"]))
    meta_bits.append(mode)

    out = []
    out.append(f"""<header class="top"><p class="eyebrow">Buyer Evaluation</p>
<h1>{esc(title)}</h1><p class="meta">{' &middot; '.join(meta_bits)}</p></header>""")
    disclosure = render_disclosures(disclosures)
    out.append(f'<div class="disclosure{" known" if disclosures else ""}" id="disclosure">{disclosure}</div>')
    if downgraded:
        out.append(f"""<div class="notice" id="downgrades"><p><strong>{downgraded} {"claim was" if downgraded == 1 else "claims were"}
downgraded from Verified to Unverified</strong> because the cited sources do not meet the rules for Verified. The findings text
and vendor fit below were written before this check and may still reflect the original status.</p></div>""")

    # 1. What we found
    f = data.get("findings") or {}
    cells = [f'<div class="count"><b>{len(claims)}</b><span>claims investigated</span></div>']
    for st in STATUSES:
        cells.append(f'<div class="count"><b>{counts[st]}</b><span>{esc(st.lower())}</span></div>')
    lines = []
    for key, label in (("key_finding", "Most important finding"),
                       ("key_unknown", "Most important unknown"),
                       ("next_question", "Ask next")):
        if f.get(key):
            lines.append(f"<p><strong>{label}:</strong> {esc(f[key])}</p>")
    body = f'<div class="counts">{"".join(cells)}</div>'
    if lines:
        body += f'<div class="keylines">{"".join(lines)}</div>'
    out.append(section("What we found", body, "found"))

    # 2. Criteria
    crit = data.get("criteria") or []
    if crit:
        items = "".join(
            f'<li>{esc(c.get("text"))}<span class="crit-origin">{esc(ORIGIN_LABEL.get(c.get("origin"), c.get("origin") or ""))}{" &middot; Hard constraint" if c.get("hard_constraint") else ""}</span></li>'
            for c in crit)
        out.append(section("Evaluation criteria", f'<ul class="clean">{items}</ul>', "criteria"))

    # 3. Requirements vs. evidence
    if matrix_rows is None:
        body = '<p class="conf">This report does not include a requirement-by-requirement matrix.</p>'
    else:
        body = render_matrix(data, matrix_rows, index)
    out.append(section("Requirements vs. evidence", body, "matrix"))

    # 4. Claims vs. evidence
    if claims:
        vendor_order = [v.get("name") for v in vendors] or []
        for c in claims:
            if c.get("vendor") not in vendor_order:
                vendor_order.append(c.get("vendor"))
        multi = len([v for v in vendor_order if v]) > 1

        def status_cell(c):
            reason = downgrade_reason(c, index)
            confidence = "Low" if reason else c.get("confidence")
            return (pill(effective_status(c, index))
                    + (f'<br><span class="conf">{esc(confidence)} confidence</span>' if confidence else "")
                    + (f'<br><span class="conf">Downgraded from Verified: {esc(reason)}.</span>' if reason else ""))

        parts = []
        for vn in vendor_order:
            rows = [c for c in claims if c.get("vendor") == vn]
            if not rows:
                continue
            trs = "".join(
                "<tr>"
                f"<td>{esc(c.get('claim'))}"
                + (f"<span class=\"claimsrc\">Claimed in: {esc(c.get('claim_source'))}</span>" if c.get('claim_source') else "")
                + "</td>"
                f"<td>{status_cell(c)}</td>"
                f"<td data-label=\"Evidence basis\" class=\"basis\">{esc(BASIS_LABEL[claim_basis(c)])}</td>"
                f"<td data-label=\"What the evidence says\">{esc(c.get('evidence'))}{cite(c.get('sources'), index)}</td>"
                "</tr>" for c in rows)
            head = f"<h3>{esc(vn)}</h3>" if multi else ""
            parts.append(f"""{head}<div class="tablewrap"><table class="stack"><thead><tr><th style="width:28%">Claim</th>
<th style="width:14%">Status</th><th style="width:16%">Evidence basis</th><th>What the evidence says</th></tr></thead><tbody>{trs}</tbody></table></div>""")
        out.append(section("Claims vs. evidence", "".join(parts), "claims"))

    # 5. Vendor assessment
    single = len(vendors) == 1
    if vendors:
        cards = []
        for v in vendors:
            vc = [c for c in claims if c.get("vendor") == v.get("name")]
            vcounts = count_statuses(vc, index)
            applies = [q for q in (data.get("unanswered") or []) if (
                q.get("vendor") == v.get("name")
                or str(q.get("vendor") or "").strip().lower() in {"both", "all", "all vendors", "each vendor"})]
            applies = [q for q in applies if unanswered_priority(q) in ("critical", "important")]
            unknowns = len(applies)
            dl = [
                ("Fit to criteria", v.get("fit")),
                ("Evidence confidence", v.get("confidence")),
                ("Verified claims", f'{vcounts["Verified"]} of {len(vc)}' if vc else None),
                ("Contradicted / qualified", f'{vcounts["Contradicted"]} / {vcounts["Qualified"]}' if vc else None),
                ("Unknown claims", vcounts["Unknown"] if vc else None),
                ("Open critical or important questions", unknowns),
            ]
            dls = "".join(f"<dt>{esc(k)}</dt><dd>{esc(val)}</dd>" for k, val in dl if val not in (None, ""))
            notes = "".join(
                f'<p class="vnote"><span class="vlabel">{esc(k)}</span>{esc(val)}</p>'
                for k, val in (("Key strength" if single else "Strongest fit", v.get("strongest")),
                               ("Key concern" if single else "Biggest concern", v.get("concern")))
                if val)
            ch = CHANNEL_LABEL.get(v.get("agent_channel"), "")
            cards.append(f"""<div class="vcard"><h3>{esc(v.get('name'))}</h3><dl>{dls}</dl>{notes}
<p>{esc(v.get('summary'))}</p>{f'<p class="channel">{esc(ch)}</p>' if ch else ''}</div>""")
        out.append(section("Vendor assessment" if single else "Where each vendor appears strongest",
                           f'<div class="vendors">{"".join(cards)}</div>', "vendors"))

    # 6. What could change
    cc = data.get("could_change") or []
    if cc:
        out.append(section("What could change the evaluation",
                           '<ul class="clean">' + "".join(f"<li>{esc(x)}</li>" for x in cc) + "</ul>", "change"))

    # 7. Unanswered
    ua = data.get("unanswered") or []
    if ua:
        qs = []
        ua = sorted(ua, key=lambda q: PRIORITY_ORDER.index(unanswered_priority(q)))
        for q in ua:
            p = unanswered_priority(q)
            chip = f'<span class="prio p-{p}">{PRIORITY_LABEL[p]}</span>'
            qs.append(f"""<div class="q"><p>{chip}<strong>{esc(q.get('question'))}</strong></p>
<p><span class="label">Why it matters:</span> {esc(q.get('why'))}</p>
<p><span class="label">Checked:</span> {esc(q.get('checked'))} &middot; <span class="label">Who should answer:</span> {esc(q.get('vendor'))}</p></div>""")
        legend = ('<p class="conf">Ordered by decision impact. Critical: could decide whether the vendor is viable. '
                  'Important: could change cost, implementation, risk, or fit. Useful: worth clarifying.</p>')
        out.append(section("What you need to get answered before you buy", legend + "".join(qs), "unanswered"))

    # 8. Demo questions
    dq = data.get("demo_questions") or []
    if dq:
        by_v = {}
        for q in dq:
            by_v.setdefault(q.get("vendor") or "", []).append(q)
        parts = []
        for vn, qs in by_v.items():
            items = "".join(
                f"<li>{esc(q.get('question'))}"
                + (f"<br><span class=\"conf\">Listen for: {esc(q.get('listen_for'))}</span>" if q.get("listen_for") else "")
                + "</li>" for q in qs)
            parts.append((f"<h3>{esc(vn)}</h3>" if len(by_v) > 1 and vn else "") + f'<ol class="clean">{items}</ol>')
        out.append(section("Questions for the next demo", "".join(parts), "demo"))

    # 9. Review changes
    rc = data.get("review_changes") or []
    if rc:
        out.append(section("What changed during review",
                           '<ul class="clean">' + "".join(f"<li>{esc(x)}</li>" for x in rc) + "</ul>", "review"))

    # 10. Deep: risks + scores
    risks = data.get("risks") or []
    if data.get("mode") != "deep":
        note = ('<p class="conf">Quick Eval does not run the full company-risk scan (leadership, funding, '
                'employee sentiment, retention). Signals below were found in passing.</p>' if risks else
                '<p class="conf">Not researched in Quick Eval. A Deep Eval covers leadership, funding, '
                'employee sentiment, and retention signals.</p>')
    else:
        note = ""
    if risks:
        trs = "".join(f"<tr><td>{esc(r.get('vendor'))}</td><td>{esc(r.get('signal'))}{cite(r.get('source'), index)}</td></tr>" for r in risks)
        out.append(section("Risk signals",
                           note + f'<div class="tablewrap"><table class="stack"><thead><tr><th style="width:22%">Vendor</th><th>Signal</th></tr></thead><tbody>{trs}</tbody></table></div>',
                           "risks"))
    elif note:
        out.append(section("Risk signals", note, "risks"))
    scores = data.get("scores") or []
    if scores:
        vnames = []
        dims = []
        grid = {}
        for s in scores:
            if s.get("vendor") not in vnames:
                vnames.append(s.get("vendor"))
            key = s.get("dimension")
            if key not in dims:
                dims.append(key)
            grid[(key, s.get("vendor"))] = s
        weights = {s.get("dimension"): s.get("weight") for s in scores if s.get("weight") is not None}
        head = "".join(f"<th>{esc(v)}</th>" for v in vnames)
        rows = []
        for d in dims:
            w = weights.get(d)
            cells = []
            for v in vnames:
                s = grid.get((d, v)) or {}
                val = s.get("score")
                shown = "GAP" if val is None else f"{val}/5"
                note = f'<br><span class="conf">{esc(s.get("note"))}</span>' if s.get("note") else ""
                cells.append(f"<td>{esc(shown)}{note}</td>")
            rows.append(f"<tr><td>{esc(d)}{f' <span class=conf>({esc(w)}%)</span>' if w is not None else ''}</td>{''.join(cells)}</tr>")
        body = (f'<p class="conf">Scores are 1-5 per dimension and rate only verified or qualified evidence. '
                f'GAP means not enough evidence to score. Read them after the claims above, not instead of them.</p>'
                f'<div class="tablewrap"><table><thead><tr><th>Dimension</th>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>')
        out.append(section("Dimension scores", body, "scores"))

    # 11. Sources
    if sources:
        items = "".join(
            f'<li id="src-{esc(s.get("id"))}" value="{esc(s.get("id"))}">'
            f'<strong>{esc(SOURCE_TYPE_LABEL.get(str(s.get("type")), s.get("type") or ""))}</strong> &middot; '
            f'{esc(s.get("title"))}'
            + (f' &middot; <a href="{esc(s.get("url"))}" rel="noopener noreferrer">{esc(s.get("url"))}</a>'
               if safe_url(s.get("url")) else (f' &middot; {esc(s.get("url"))}' if s.get("url") else ""))
            + "</li>" for s in sources)
        out.append(section("Sources", f'<ol class="sources">{items}</ol>', "sources"))

    # 12. Method
    out.append(f"""<div class="method"><p><strong>How to read this.</strong> Each row in Claims vs. evidence is a specific
statement a vendor makes. Claims come from the vendor's website, documentation, or AI agent, and are first-party.
They are checked against vendor documentation, independent sources (customer reviews and accounts, analyst and press
coverage, community discussions, third-party documentation) and anything your team provided. Content written by
the vendor's competitors is treated as a lead, never as independent evidence.</p>
<p><strong>Statuses.</strong> Verified: enough supporting evidence. Qualified: true with material limits. Contradicted:
credible evidence conflicts. Unverified: the vendor says so and it was not corroborated, which is not the same as false.
Unknown: the part that matters cannot be assessed from any source.</p>
<p><strong>Evidence basis.</strong> What each status rests on. "Vendor documentation" means the vendor's own docs,
trust, or pricing pages: specific and first-party, not independent confirmation. "Vendor + independent evidence" and
"Independent evidence" mean at least one source the vendor does not control. "Vendor claim only" can never be
Verified. The status check confirms that a Verified claim cites an eligible source. It cannot confirm that the source
says what the claim says, so open the ones that matter.</p>
<p><strong>Neutrality.</strong> Answers from a vendor's AI agent are treated as vendor claims. Having an AI agent does not
improve a vendor's fit, confidence, or score. {"The vendor's claims were checked to the same standard any vendor's would be." if single else "Every vendor's claims are checked to the same standard."}
Payments, sponsorships, affiliate or referral links, and other commercial relationships must not affect which vendors are
included, the criteria, the evidence, the scores, or the order.</p>
{disclosure}
<p>This brief was produced by an AI research agent and has not been reviewed by {"the vendor" if single else "the vendors"}. Verify material points
before contracting.</p></div>""")
    out.append('<footer>Generated with Buyer Eval, an open-source buyer research skill: '
               'github.com/salespeak-ai/buyer-eval-skill</footer>')

    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>{esc(title)}</title>
<style>{CSS}</style></head>
<body><main>{''.join(out)}</main></body></html>
"""


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Render a Buyer Eval report JSON to HTML.")
    p.add_argument("report")
    p.add_argument("--out", help="Output HTML path (default ~/buyer-eval-reports/<slug>-<date>.html)")
    p.add_argument("--strict", action="store_true",
                   help="Write nothing and exit 2 if a claim would be downgraded or a matrix row is missing")
    args = p.parse_args(argv)

    src = Path(args.report).expanduser()
    try:
        data = json.loads(src.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"ERROR: could not read report JSON: {e}", file=sys.stderr)
        return 1
    if not isinstance(data, dict):
        print("ERROR: report JSON must be an object", file=sys.stderr)
        return 1

    try:
        page = render(data, strict=args.strict)
    except ReportError as e:
        for problem in e.errors:
            print(f"ERROR: {problem}", file=sys.stderr)
        return 2

    if args.out:
        out = Path(args.out).expanduser()
    else:
        stem = f"{slugify(data.get('title') or 'buyer-eval')}-{data.get('date') or date.today().isoformat()}"
        out = Path.home() / "buyer-eval-reports" / f"{stem}.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")

    json_copy = out.with_suffix(".json")
    if json_copy.resolve() != src.resolve():
        try:
            shutil.copyfile(src, json_copy)
        except OSError:
            pass
    print(str(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
