# Newspaper agent

Reads newsletter emails (Medium, Substack, dev.to, TechGig) and publishes one newspaper a day.

    Gmail (read-only) -> clean links -> 4 platform agents in parallel -> editor agent -> Redis -> website (newspaper-web repo)

## Use

    cp .env.example .env               # then fill it in
    uv run newspaper.py --dry-run      # check mail and fetching, uses no Nemotron credit
    uv run newspaper.py                # full run: normally 5 Nemotron calls, never more than 8
    uv run pytest                      # offline tests

## Schedule

`.github/workflows/daily.yml` runs it every day at 9:00 AM IST. GitHub can delay or skip
scheduled jobs, so three later backup times run only if there is no edition for the day yet.
Start one by hand from the Actions tab or with `gh workflow run daily.yml`. It needs these repository
secrets: NVIDIA_API_KEY, TINY_FISH_API_KEY, GMAIL_ADDRESS, GMAIL_APP_PASSWORD, REDIS_URI.

The logs are public when the repo is, so never log story titles, links or email content.
GitHub turns off schedules in public repos after 60 days without repo activity.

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
- `newspaper:state` in Redis remembers the last email and the links already covered. Delete it to start
  again from the last 24 hours.
- Each edition is saved as JSON in Redis under `newspaper:edition:YYYY-MM-DD` for 7 days, then it is gone.
  The website reads it, so a change to `Edition` in `agent/models.py` needs the same change there.
- Finished summaries are also kept in Redis during a run, so a crashed run can resume.
- Article text is untrusted: the models have no tools, code in articles is never executed, and
  any summary or bullet with a number that is not in the source is dropped.
