# Report Format

Every evaluation produces two things with the same content order:

1. A **chat brief** (markdown) for the person who ran it.
2. An **HTML Decision Brief** for the people they forward it to, rendered from a
   JSON file by `bin/render_report.py`.

Write for a buying committee: a CFO, a security lead, and a VP who did not run
the eval. Plain language, no marketing voice, no hype words, no emoji. Every
factual sentence either cites a source or is phrased as the buyer's stated input.

---

## Order (chat and HTML)

Open with the title, then the **commercial disclosure** (`evidence-model.md`
section 7): every known relationship, or the sentence "No commercial relationship
with the evaluated vendors was identified from the information available for this
evaluation." If any claim was downgraded from Verified, say how many right after
it. Then:

1. **What we found.** Counts of material claims investigated, verified,
   qualified, contradicted, unverified, unknown. Then three lines:
   - Most important finding
   - Most important remaining unknown
   - Most important question to ask next
2. **Evaluation criteria.** Each marked stated, inferred, or discovered.
3. **Requirements vs. evidence.** The requirement matrix (`evidence-model.md`
   section 6). One row per criterion and vendor, in criterion order, then vendor
   order. Columns: **Requirement** (mark hard constraints and inferred criteria)
   | **Vendor** | **Result** | **Supporting evidence** | **Conflicting evidence**
   | **Explanation and follow-up**. Show each contradiction as two cited
   statements: "6 weeks [1] **vs.** 4-6 months [4][5] (unresolved)". The full
   matrix is required in chat too; shorten cells to one sentence.
4. **Claims vs. Evidence.** The central table. Grouped by vendor for multi-vendor
   runs. Columns: **Claim** (with where the vendor made it) | **Status** (with
   confidence) | **Evidence basis** | **What the evidence says**. Keep each cell
   to one or two sentences. In chat, use the same four columns.
5. **Vendor assessment.** Heading: "Where each vendor appears strongest" when
   there are several vendors, "Vendor assessment" when there is one. Per
   vendor: fit, evidence confidence, counts of contradictions and unknowns,
   strongest fit (single vendor: "Key strength"), biggest concern (single
   vendor: "Key concern"), and two or three sentences relative to the buyer's
   criteria. No comparative wording ("stronger than", "wins") in a
   single-vendor report. No sweeping statements without evidence.
6. **What could change the evaluation.** Specific unresolved facts and how each
   would move the picture. ("If Vendor A shows custom-object sync works
   bidirectionally without professional services, its fit on the Salesforce
   criterion moves from Moderate to Strong.")
7. **What you need to get answered before you buy.** Ordered by decision
   impact, highest first:
   - **Critical:** the answer could decide whether the vendor is viable
     (a required capability, integration behavior, data residency, contract or
     pricing condition).
   - **Important:** the answer could materially change cost, implementation,
     risk, or fit.
   - **Useful:** worth clarifying; unlikely to change the decision alone.
   For each: the question, why it matters, what was checked, which vendor
   should answer, and its priority. Include only questions that matter to the
   decision; an empty section is better than a padded one.
8. **Questions for the next demo.** Per vendor, 3-5 questions derived from
   unverified claims, contradictions, and unknowns, each with what to listen for.
9. **What changed during review** (only if the challenge pass or expansion
   research changed or sharpened a finding).
10. **Deep Eval only:** risk signals, dimension scores, per-vendor detail.
11. **Sources.** Numbered, each typed as vendor, independent, or buyer.
12. **Method note.** Rendered automatically in HTML, where it repeats the commercial
    disclosure. In chat, repeat the disclosure in one line at the end.

In chat, sections 1-8 carry the value. You may shorten sources in chat to the
ones cited in the table and point to the HTML for the full list.

Do not open with a recommendation that outruns the evidence. If one vendor is
clearly the better fit on verified evidence, say so in "Most important finding".
If not, say what would decide it.

---

## Report JSON (input to `bin/render_report.py`)

Write valid JSON (UTF-8). Unknown keys are ignored; missing optional keys hide
their section. Counts in "What we found" are computed by the renderer from
`claims`, so do not supply them.

```json
{
  "title": "Vendor A vs Vendor B Buyer Evaluation",
  "buyer": "Acme Corp",
  "date": "2026-09-28",
  "mode": "quick",
  "category": "Customer success platforms",
  "findings": {
    "key_finding": "Vendor A is the stronger verified fit on Salesforce depth; Vendor B's implementation claim is contradicted.",
    "key_unknown": "Whether either vendor includes SCIM in the plan you would buy.",
    "next_question": "Ask Vendor B for two references your size who went live in under 8 weeks."
  },
  "criteria": [
    {"id": "R1", "text": "Implementation under 90 days", "origin": "stated", "hard_constraint": false},
    {"id": "R2", "text": "Bidirectional Salesforce sync incl. custom objects", "origin": "inferred", "hard_constraint": false}
  ],
  "requirement_matrix": [
    {
      "criterion_id": "R1",
      "vendor": "Vendor A",
      "status": "conflict",
      "summary": "Vendor documentation says 6 weeks; two customer accounts describe 4-6 months.",
      "supporting": [{"source_id": 3, "statement": "Typical implementation takes 6 weeks."}],
      "conflicting": [
        {"source_id": 7, "statement": "Rollout took four months."},
        {"source_id": 8, "statement": "We went live after six months."}
      ],
      "contradictions": [
        {
          "side_a": {"source_ids": [3], "statement": "Typical implementation takes 6 weeks."},
          "side_b": {"source_ids": [7, 8], "statement": "Implementation took 4-6 months."},
          "resolution": "unresolved",
          "explanation": "The accounts cover companies of similar size; no source reconciles the difference."
        }
      ],
      "checked": "Implementation documentation and customer reviews",
      "follow_up": "What was the median implementation time for your last five customers of our size?"
    },
    {
      "criterion_id": "R2",
      "vendor": "Vendor A",
      "status": "gap",
      "summary": "No source says whether custom objects sync both ways.",
      "supporting": [],
      "conflicting": [],
      "contradictions": [],
      "checked": "Integration docs, pricing page, G2",
      "follow_up": "Show a custom object syncing both ways."
    }
  ],
  "commercial_disclosures": [
    {
      "vendor": "Vendor A",
      "relationship": "affiliate",
      "details": "The organization running this evaluation receives a referral commission if a buyer purchases Vendor A through its links."
    }
  ],
  "vendors": [
    {
      "name": "Vendor A",
      "domain": "vendora.com",
      "fit": "Strong",
      "confidence": "Medium",
      "strongest": "Salesforce integration depth",
      "concern": "Pricing is not public; typical packaging unclear",
      "summary": "Two or three sentences relative to the buyer's criteria.",
      "agent_channel": "none"
    }
  ],
  "claims": [
    {
      "vendor": "Vendor A",
      "claim": "Typical implementation takes 6 weeks",
      "claim_source": "Vendor website (implementation page)",
      "evidence": "Two customer accounts describe 4-6 months.",
      "basis": "independent",
      "status": "Contradicted",
      "confidence": "Medium",
      "sources": [7, 8]
    }
  ],
  "could_change": [
    "If Vendor A shows custom-object sync without professional services, its Salesforce fit moves from Moderate to Strong."
  ],
  "unanswered": [
    {
      "question": "Is SCIM included in the Enterprise plan?",
      "why": "Your security team requires automated deprovisioning.",
      "checked": "Pricing page, docs, vendor AI agent, G2",
      "vendor": "Vendor A",
      "priority": "critical"
    }
  ],
  "demo_questions": [
    {"vendor": "Vendor A", "question": "Show a custom object syncing both ways live.", "listen_for": "Whether it needs a middleware or services engagement."}
  ],
  "review_changes": ["Vendor B's implementation claim moved to Contradicted after two customer accounts described 4-6 months."],
  "risks": [
    {"vendor": "Vendor B", "signal": "Acquired in 2025; roadmap integration announced", "source": 9}
  ],
  "scores": [
    {"vendor": "Vendor A", "dimension": "Product Fit", "weight": 25, "score": 4, "note": "One-line reason"}
  ],
  "sources": [
    {"id": 3, "title": "Vendor A implementation page", "url": "https://...", "type": "vendor"},
    {"id": 7, "title": "G2 review, mid-market user, Jun 2026", "url": "https://...", "type": "independent"},
    {"id": 8, "title": "Community thread, customer rollout account, May 2026", "url": "https://...", "type": "independent"}
  ]
}
```

Field values:

- `mode`: `quick` | `deep`
- `criteria[].origin`: `stated` | `inferred` | `discovered`
- `criteria[].id`: stable and unique (`R1`, `R2`, ...). `criteria[].hard_constraint`: `true` only if failing it disqualifies a vendor.
- `requirement_matrix`: required in every new report, one row per criterion and vendor. `status`: `aligned` | `partial` | `conflict` | `not_met` | `gap`; what each one needs is in `evidence-model.md` section 6. `resolution`: `unresolved` | `resolved`.
- `commercial_disclosures`: every known relationship; leave it out or empty when none is known. `relationship`: `payment` | `sponsorship` | `affiliate` | `referral` | `partnership` | `ownership` | `customer` | `salespeak_agent` | `other`. Use `salespeak_agent` for a vendor found through Frontdoor (`evidence-model.md` section 7).
- `vendors[].fit`: `Strong` | `Moderate` | `Weak` | `Unclear`
- `vendors[].confidence`, `claims[].confidence`: `High` | `Medium` | `Low`
- `vendors[].agent_channel`: `conversation` | `none` | `failed` | `unreachable`
- `claims[].status`: `Verified` | `Qualified` | `Contradicted` | `Unverified` | `Unknown`
- `claims[].basis`: what the status rests on (`evidence-model.md` section 3a): `vendor_claim` | `vendor_docs` | `vendor_and_independent` | `independent` | `buyer` | `mixed`. It must match the types of the cited sources (see Validation).
- `claims[].sources`: IDs from the top-level `sources` list. Every Verified claim needs at least one eligible source.
- `sources[].id`: a unique positive integer or non-empty string. Each source needs a `title` or an HTTP(S) `url`; buyer and local documents may leave `url` empty.
- `unanswered[].priority`: `critical` | `important` | `useful`. The renderer sorts by it.
- `claims[].claim_source`: free text naming the first-party source, for example "Vendor website", "Vendor AI agent", "Vendor docs", "Proposal (buyer-provided)"
- `sources[].type`: `vendor` (vendor claims and vendor evidence, including the vendor AI agent) | `independent` | `competitor` | `buyer`
- `unanswered[].vendor`: a vendor name, `Both` / `All vendors`, or `Your team` for questions only the buyer can answer
- `risks`: anything found (`source` may be one id or a list of ids); in Quick Eval the HTML adds a note that the full risk scan was not run
- If no vendor has an AI agent, say so in one line in chat ("No vendor AI agents were found; claims come from vendor sites, docs and independent sources")
- `scores`: Deep Eval only, 1-5 integers; use `null` for GAP
- `buyer`: company name, or a descriptor such as "120-person B2B SaaS company" if no name was given. Never a person's name.

Render:

```bash
python3 "$_BEVAL_DIR/bin/render_report.py" report.json            # -> ~/buyer-eval-reports/<slug>-<date>.html
python3 "$_BEVAL_DIR/bin/render_report.py" report.json --out x.html
python3 "$_BEVAL_DIR/bin/render_report.py" report.json --strict   # fail instead of downgrading
```

The renderer copies the JSON next to the HTML so a later Deep Eval or update
can start from it.

## Validation

**Shown with a warning** (`--strict` turns the first two into errors):

- A Verified claim without an eligible source (`evidence-model.md` section 3) is
  displayed as **Unverified** with **Low** confidence and the reason. The brief
  opens with the number of downgraded claims, and all counts use the displayed
  status. The JSON is not changed.
- A criterion and vendor pair with no matrix row is displayed as a gap: "Not
  assessed in this report".
- A claim that cites an ID not in `sources` shows it as "missing source".
- A report with no `requirement_matrix` (made before the field existed) renders
  with a notice.

**Rejected with exit code 2, nothing written:** duplicate criterion ids; a matrix
row with an unknown criterion, vendor, status or source id; duplicate rows; a
contradiction missing either side or resting only on competitor content; an
`aligned` row with an unresolved contradiction; a row without the evidence its
status needs; an incomplete commercial disclosure.

The renderer checks citation structure only. It cannot tell whether a source's
content supports the claim. That is your job, and the brief says so.

Apply the same rules to the chat brief before you deliver it: same statuses, same
matrix, same disclosures as the HTML.
