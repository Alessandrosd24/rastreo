# Rastreo - what your agent already does, and where it falls short

Read only the row for the agent you are running in. Checked 2026-12-31. These limits change, so trust the tool descriptions in your session over this table.

| Agent | Built in | Limit that affects research | What to do |
|---|---|---|---|
| Claude Code | `WebSearch`, `WebFetch`, `/deep-research` | [`WebFetch` usually returns another model's answer about the page, not the page](https://code.claude.com/docs/en/tools-reference). Searches are limited to 200 per interactive session, shared with subagents, and since v2.1.290 refill at about 100 per hour. `rastreo_search.py` does not use them. | Ask the fetch for exact sentences, then run the verifier. Never present a fetch summary as a quote. |
| Codex | `web_search`, subagents | [Search is `cached` by default](https://developers.openai.com/codex/web-search) and may miss recent pages. Full-access sessions default to `live`. | For recent topics, ask the user to start with `codex --search` or set `web_search = "live"`. If the mode is unknown, say so under coverage. |
| Antigravity (`agy`) | Web search and URL reading | No published search limits were found. | Check dates on the opened page, not in the search result. |
| OpenCode | `webfetch`, `websearch` | [The first search asks for permission and a provider](https://opencode.ai/docs/websearch). | If search is missing, use the direct API recipes in `sources.md`. |
| Cursor, Gemini CLI, others | Varies | Unknown | List the search and read tools you can see before planning. |

The scripts need Python 3.9+ and network access from the shell. Some sandboxes, including Codex by default, block network access, file writes or Python itself. Ask for permission through the agent's normal prompt. If it is refused, keep the ledger in your reply, search with the native tool, reopen the page of each key claim yourself and report `verifier not run`.
