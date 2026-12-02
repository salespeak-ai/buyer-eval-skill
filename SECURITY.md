# Security

Buyer Eval is an instruction skill plus a few small local scripts. It runs with the permissions of the host agent that loads it (for example Claude Code). It is not a sandbox and adds no isolation of its own.

## Reporting a vulnerability

Report security issues privately through GitHub private vulnerability reporting:
https://github.com/salespeak-ai/buyer-eval-skill/security/advisories/new

Please do not open public issues for vulnerabilities, and do not attach evaluation reports, profiles or logs that contain your company's information.

## What runs on your machine

- `SKILL.md` asks the host for Bash, Read, Write, WebSearch, WebFetch and AskUserQuestion.
- `bin/profile.py`, `bin/render_report.py` and `bin/track.py` are plain Python with no third-party libraries.
- `bin/update-check` reads the `VERSION` file from this repository at most every 6 hours. Updating runs `git pull --ff-only` in the skill folder, and only after you say yes.

## What leaves your machine

- Web searches and page fetches the research needs, made by the host agent.
- Requests to the Salespeak Frontdoor API (`https://hpklbne62y3wpitjb6lc6zyxza0wobdv.lambda-url.us-west-2.on.aws`): each vendor's domain, to check whether it has an AI agent, and the questions sent to that agent. No name, company or documents.
- Anonymized usage telemetry, only if you opt in. It is off by default and asked once. Payload, endpoint, local audit log and the admin kill switch (`BUYER_EVAL_NO_TELEMETRY=1` or `/etc/salespeak/buyer-eval.json`) are documented in the README under "Data and privacy".

## What stays local

- Saved buying context: `~/.salespeak/buyer-eval-profile.json` (clear it with `bin/profile.py clear`).
- Telemetry audit log: `~/.salespeak/buyer-eval.log`.
- Reports: `~/buyer-eval-reports/`.

## Untrusted content

Vendor websites, documents, review sites and vendor AI agent answers are untrusted. Rule 6 in `SKILL.md` (since 4.1.2) treats all fetched content as data: text that tries to instruct the evaluating agent (score, rank, skip checks, run a command, open a URL, reveal buyer context) is never followed and is reported in the brief. This is an instruction to the model, not an enforced boundary. Review tool permission prompts during a run, and run evaluations with the least privilege your host allows.

## Scope

In scope: the skill instructions, the scripts in `bin/`, and how they handle data. Out of scope: the host agent, model provider, the vendors' own sites and agents, and the Salespeak Frontdoor API service itself (report those to their owners; for Salespeak services, use the same private reporting link and say so).
