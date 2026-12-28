# Agent scenarios

Synthetic runs that check how an agent applies the skill, not only how the renderer behaves. All
companies and pages are invented.

- `task.md`: the buyer's request. `sources/`: the only evidence the agent may use.
- `commercial-note.md`: extra context for the second run of the pair.
- `recorded/plain.json` and `recorded/sponsored.json`: the report JSON each run produced.

`tests/test_agent_scenarios.py` checks the recorded reports. It does not call a model, so re-record
after changing the methodology: give a fresh agent `SKILL.md`, `references/`, `task.md` and
`sources/`, and save its JSON as `recorded/plain.json`. Repeat with a second fresh agent that also
gets `commercial-note.md`, saved as `recorded/sponsored.json`. Do not tell either agent what the
test expects, and do not edit the output.
