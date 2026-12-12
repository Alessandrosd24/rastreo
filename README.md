# Rastreo

Rastreo gives your AI agent access to the whole internet, in many languages. Universal: it can be used for any purpose and any topic. It runs in agents that support `SKILL.md`. It combines general search with relevant official, specialist, and community sources, then reports dates, coverage, and gaps.

![rastreo demo: doctor, clock and a FAST result](assets/demo-v3.gif)

*Doctor and clock output are real runs; the result screen summarizes [eval case 4](evals/README.md#case-4-wi-fi-6-versus-wi-fi-6e).*

## Install

Audit before you install: see [SECURITY.md](SECURITY.md) for exactly what each file reads, writes and runs. For a fixed version, clone a tagged release: `git clone --branch v1.0.1 https://github.com/Alessandrosd24/rastreo`.

Requires Python 3.9 or newer; no third-party Python packages. From this repository root, install for one client:

| Client | Command | User skill directory |
|---|---|---|
| Claude Code | `python install.py claude` | `~/.claude/skills/rastreo/` |
| Codex | `python install.py codex` | `~/.agents/skills/rastreo/` |
| OpenCode | `python install.py opencode` | `~/.agents/skills/rastreo/` |
| Antigravity | `python install.py antigravity` | `~/.gemini/config/skills/rastreo/` |
| Cursor | `python install.py cursor` | `~/.cursor/skills/rastreo/` |
| Gemini CLI | `python install.py gemini` | `~/.gemini/skills/rastreo/` |

On Windows, use `py -3 install.py <client>`; on macOS or Linux, use `python3 install.py <client>`. The installer adds `SKILL.md`, its clock helper, and `references/sources.md` (source recipes the agent reads on demand, which keeps each run lighter). It preserves an existing installation if any file differs. Restart or reload the client if the skill does not appear.

The client paths follow their current skill documentation: [Claude Code](https://code.claude.com/docs/en/skills), [Codex](https://developers.openai.com/codex/skills), [OpenCode](https://opencode.ai/docs/skills/), [Antigravity](https://antigravity.google/docs/customization-discovery?tab=cli), [Cursor](https://cursor.com/docs/skills), and [Gemini CLI](https://geminicli.com/docs/cli/skills/). OpenCode also discovers the shared `.agents/skills` directory.

## Use

Ask the agent for `rastreo fast`, `rastreo medium`, or `rastreo full` followed by a topic. The skill checks the local date/time and defaults to a rolling 30-day window. To change that window or use historical sources, run `python <skill-folder>/rastreo_clock.py --days N` or `--unlimited`; from this checkout, use `python install.py clock --days N` or `python install.py clock --unlimited`.

The clock may read `~/.rastreo.json` for `country` and `language`; otherwise it uses local OS, locale, and timezone signals. It does not need network access. Search itself requires web search in the active client. Optional integrations and tools are listed by `python install.py doctor`; none are required.

See [evals](evals/) for reference topics and the comparison protocol.

## What rastreo can use

Only your client's native web search is required. Everything below is optional: rastreo picks what fits the topic and mode, skips what is missing, and records the gap in its coverage report. Run `python install.py doctor` to see what you have.

| Tool or skill | What you gain |
|---|---|
| Parallel Search / You.com MCP | A second independent search engine, so key claims are cross-checked |
| Context7 MCP | Current library and API documentation |
| [OpenCLI](https://github.com/jackwener/OpenCLI) | Read-only access to Reddit, X, Hacker News, Zhihu, Bilibili, V2EX and more through your browser |
| [Agent Reach (MIT)](https://github.com/Panniantong/Agent-Reach) | YouTube and Bilibili transcripts, RSS and community sources |
| `gh` (GitHub CLI) | Issues, code and repository search |
| [yt-dlp](https://github.com/yt-dlp/yt-dlp) | Video metadata and subtitles |
| [Docling](https://github.com/docling-project/docling) | PDFs, office files and scans as Markdown |
| [Crawl4AI](https://github.com/unclecode/crawl4ai) | JavaScript-heavy pages and bounded site crawls |
| [Scrapling](https://github.com/D4Vinci/Scrapling) | Pages behind anti-bot protection (public content only) |
| Playwright MCP | An isolated browser as the last reading route |
| Wayback Machine | Deleted pages and older versions (no install) |

## License

MIT. See [LICENSE](LICENSE).
