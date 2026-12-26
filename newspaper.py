"""Daily newspaper from newsletter emails.

Gmail (read-only) -> 4 platform agents in parallel -> editor agent -> edition in Redis.
Models get no tools: code does all fetching, and article text is only ever handled as data.

    uv run newspaper.py             full run
    uv run newspaper.py --dry-run   read mail and fetch articles, no Nemotron, nothing saved
"""

from agent.orchestrator import main

if __name__ == "__main__":
    main()
