# Newspaper agent

Reads newsletter emails (Medium, Substack, dev.to, TechGig) and writes one Markdown newspaper a day.

    Gmail (read-only) -> clean links -> 4 platform agents in parallel -> editor agent -> newspapers/newspaper-YYYY-MM-DD.md

## Use

    cp .env.example .env               # then fill it in
    uv run newspaper.py --dry-run      # check mail and fetching, uses no Nemotron credit
    uv run newspaper.py                # full run: normally 5 Nemotron calls, never more than 8
    uv run pytest                      # offline tests
    ./install_schedule.sh              # run every day at 9:00 (macOS)

## Code

    newspaper.py             entry point
    agent/config.py          settings, limits, senders, link rules
    agent/prompts.py         guardrails and prompts
    agent/models.py          data passed between steps
    agent/agents.py          4 platform agents, editor agent, summary checks
    agent/orchestrator.py    runs the steps in order
    agent/tools/             gmail, links, fetch, writer

## Good to know

- Medium blocks scripts, so its stories come from the email teaser only and say so.
- Each platform gets up to 10 summaries; the rest go under "More links".
- `state.json` remembers the last email and the links already covered. Delete it to start again from the last 24 hours.
- Redis holds finished summaries only during a run, so a crashed run can resume. They expire after 48 hours.
- Article text is untrusted: the models have no tools, code in articles is never executed, and
  any summary or bullet with a number that is not in the source is dropped.
