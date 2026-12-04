# Rastreo

Rastreo is a multilingual research skill for agents that support `SKILL.md`. It combines general search with relevant official, specialist, and community sources, then reports dates, coverage, and gaps.

![rastreo demo: doctor, clock and a RAPIDO result](assets/demo.gif)

*Doctor and clock output are real runs; the result screen summarizes [eval case 4](evals/README.md#case-4-wi-fi-6-versus-wi-fi-6e).*

## Install

Requires Python 3.9 or newer; no third-party Python packages. From this repository root, install for one client:

| Client | Command | User skill directory |
|---|---|---|
| Claude Code | `python install.py claude` | `~/.claude/skills/rastreo/` |
| Codex | `python install.py codex` | `~/.agents/skills/rastreo/` |
| OpenCode | `python install.py opencode` | `~/.agents/skills/rastreo/` |
| Antigravity | `python install.py antigravity` | `~/.gemini/config/skills/rastreo/` |
| Cursor | `python install.py cursor` | `~/.cursor/skills/rastreo/` |
| Gemini CLI | `python install.py gemini` | `~/.gemini/skills/rastreo/` |

On Windows, use `py -3 install.py <client>`; on macOS or Linux, use `python3 install.py <client>`. The installer adds both `SKILL.md` and its clock helper. It preserves an existing installation if either file differs. Restart or reload the client if the skill does not appear.

The client paths follow their current skill documentation: [Claude Code](https://code.claude.com/docs/en/skills), [Codex](https://developers.openai.com/codex/skills), [OpenCode](https://opencode.ai/docs/skills/), [Antigravity](https://antigravity.google/docs/customization-discovery?tab=cli), [Cursor](https://cursor.com/docs/skills), and [Gemini CLI](https://geminicli.com/docs/cli/skills/). OpenCode also discovers the shared `.agents/skills` directory.

## Use

Ask the agent for `rastreo rapido`, `rastreo medio`, or `rastreo completo` followed by a topic. The skill checks the local date/time and defaults to a rolling 30-day window. To change that window or use historical sources, run `python <skill-folder>/rastreo_clock.py --days N` or `--unlimited`; from this checkout, use `python install.py clock --days N` or `python install.py clock --unlimited`.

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
| [Academic Research Skills (CC BY-NC 4.0)](https://github.com/Imbad0202/academic-research-skills) | `deep-research` skill for papers and literature |
| [Competitive Intel (MIT)](https://github.com/alirezarezvani/claude-skills) | `competitive-intel` skill for competitor comparisons |
| [CN Ecommerce Search](https://github.com/luokai0/ai-agent-skills-by-luo-kai) | `cn-ecommerce-search` skill for Taobao, JD, 1688, AliExpress prices (license in its skill metadata) |

## License

MIT. See [LICENSE](LICENSE).
