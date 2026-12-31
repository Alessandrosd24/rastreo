# Rastreo

Rastreo gives your AI agent access to the whole internet, in many languages. Universal: it can be used for any purpose and any topic. It runs in agents that support `SKILL.md`. It combines general search with relevant official, specialist, and community sources, then reopens the cited pages to check its quotes and reports dates, coverage, and gaps.

![rastreo demo: doctor, clock and a result in low mode, then called FAST](assets/demo-v3.gif)

*Doctor and clock output are real runs; the result screen summarizes [eval case 4](evals/README.md#case-4-wi-fi-6-versus-wi-fi-6e).*

## Install

Audit before you install: see [SECURITY.md](SECURITY.md) for exactly what each file reads, writes and runs. For a fixed version, clone a tagged release: `git clone --branch v1.2.0 https://github.com/Alessandrosd24/rastreo`.

Requires Python 3.9 or newer; no third-party Python packages. From this repository root, install for one client:

| Client | Command | User skill directory |
|---|---|---|
| Claude Code | `python install.py claude` | `~/.claude/skills/rastreo/` |
| Codex | `python install.py codex` | `~/.agents/skills/rastreo/` |
| OpenCode | `python install.py opencode` | `~/.agents/skills/rastreo/` |
| Antigravity | `python install.py antigravity` | `~/.gemini/config/skills/rastreo/` |
| Cursor | `python install.py cursor` | `~/.cursor/skills/rastreo/` |
| Gemini CLI | `python install.py gemini` | `~/.gemini/skills/rastreo/` |
| Several at once | `python install.py agents` | `~/.agents/skills/rastreo/`, read by Codex, OpenCode, Cursor and Antigravity |

On Windows, use `py -3 install.py <client>`; on macOS or Linux, use `python3 install.py <client>`. The installer adds `SKILL.md`, the `rastreo_*.py` scripts, and two references the agent reads on demand: `sources.md` (source recipes) and `hosts.md` (search limits of each agent). It preserves an existing installation if any file differs. To upgrade, add `--update`: it replaces changed files and keeps each old one as `.bak`. Restart or reload the client if the skill does not appear.

The client paths follow their current skill documentation: [Claude Code](https://code.claude.com/docs/en/skills), [Codex](https://developers.openai.com/codex/skills), [OpenCode](https://opencode.ai/docs/skills/), [Antigravity](https://antigravity.google/docs/customization-discovery?tab=cli), [Cursor](https://cursor.com/docs/skills), and [Gemini CLI](https://geminicli.com/docs/cli/skills/). OpenCode also discovers the shared `.agents/skills` directory.

## Use

Ask the agent for `rastreo low`, `rastreo medium`, or `rastreo full` followed by a topic. If you do not name a mode, it asks you which one you want. Before a full run it shows you a plan and waits for your approval. The skill checks the local date/time and defaults to a rolling 30-day window. To change that window or use historical sources, run `python <skill-folder>/rastreo_clock.py --days N` or `--unlimited`; from this checkout, use `python install.py clock --days N` or `python install.py clock --unlimited`.

The clock may read `~/.rastreo.json` for `country` and `language`; otherwise it uses local OS, locale, and timezone signals. It does not need network access. Search itself requires web search in the active client. Optional integrations and tools are listed by `python install.py doctor`; none are required.

## Search many languages at once

```
python rastreo_search.py "en:AI basic act" "ko:인공지능 기본법" "pt-BR:marco legal da IA" --days 30
```

One call queries public sources in parallel, with no API keys or accounts, and prints one short dated line per result. News and Wikipedia work in any language they publish in. `--topic` picks the sources: general, tech, ai, security, science, health, law, finance, shopping, travel, culture, games or apps, combined with commas. `--forum discuss.python.org` adds any Discourse forum and `--stack cooking` any Stack Exchange site. A source that fails is reported and does not stop the rest.

## Read only what matters

```
python rastreo_read.py https://docs.python.org/3/library/stdtypes.html https://peps.python.org/pep-0468/ --find "insertion order, guaranteed"
```

It opens the pages in parallel and prints the publication date it finds and the passages that contain your words, as exact text. An agent spends far fewer tokens than by loading whole pages.

When a page needs JavaScript, it is opened in your installed browser with an empty temporary profile. When a site refuses programs, the public Wayback Machine copy is read and labelled with its date. Rastreo does not solve CAPTCHAs or go around paywalls, so some sites stay closed.

## Videos and social networks

```
python rastreo_read.py https://www.youtube.com/watch?v=jNQXAC9IVRw --find "elephants"
python rastreo_watch.py https://www.youtube.com/watch?v=jNQXAC9IVRw --listen
python rastreo_search.py "en:budget wireless mouse" --sources reddit,x,youtube
python rastreo_social.py replies https://x.com/user/status/123
```

The first reads the captions, the second transcribes the audio on your computer, and `--frames 6` saves images of the video. Network searches cover Reddit, X, YouTube, TikTok, Instagram, LinkedIn, Zhihu and others through public search engines, so results can be incomplete. These need the optional tools listed below.

## Check the citations

Research agents sometimes cite pages that do not exist or do not say what they claim. Rastreo keeps a ledger of key claims, one JSON object per line, and `rastreo_verify.py` reopens each page to look for the exact quote:

```
{"claim": "Dicts keep insertion order", "url": "https://docs.python.org/3/library/stdtypes.html", "quote": "Dictionary order is guaranteed to be insertion order"}
```

```
python rastreo_verify.py ledger.jsonl
```

It separates quotes that are missing (`NOT_FOUND`), pages that do not exist (`DEAD_LINK`) and pages it could not read (`UNCHECKED`: blocked, JavaScript-only, or a PDF without pdfminer.six installed). It also points out numbers that are in the claim but not in the quote, and identical text on several sites. The exit code is 1 if a citation failed. You can use it on any ledger, with or without the skill.

It checks that the words are on the page. It cannot tell whether they support the claim or whether the page is right.

Run the tests with `python -m unittest discover tests`.

See [evals](evals/) for reference topics and the comparison protocol.

## What rastreo can use

Only your client's native web search is required. Everything below is optional: rastreo picks what fits the topic and mode, skips what is missing, and records the gap in its coverage report. Run `python install.py doctor` to see what you have.

| Tool or skill | What you gain |
|---|---|
| Parallel Search / You.com MCP | A second independent search engine, so key claims are cross-checked |
| Context7 MCP | Current library and API documentation |
| [OpenCLI](https://github.com/jackwener/OpenCLI) | Read-only access to Reddit, X, Hacker News, Zhihu, Bilibili, V2EX and more through your browser |
| [rsrc](https://github.com/SamuelZ12/research-sources) | Replies on X without an account, and live Reddit with an account you choose to connect. Automated use can get that account limited |
| [Agent Reach (MIT)](https://github.com/Panniantong/Agent-Reach) | YouTube and Bilibili transcripts, RSS and community sources |
| `gh` (GitHub CLI) | Issues, code and repository search |
| [yt-dlp](https://github.com/yt-dlp/yt-dlp) | Video captions, and the audio and images of a video |
| `rastreo-listen` (in `listen/`, built on [TinyASR](https://github.com/dkaraush/tinyasr)) and ffmpeg | Listening to videos and podcasts without captions, on your computer, with about 100 MB of memory |
| [faster-whisper](https://github.com/SYSTRAN/faster-whisper) | The same without building anything, but slower and with more memory |
| Chrome, Edge, Chromium or Brave | Pages that need JavaScript, opened in an empty temporary profile |
| [ddgs](https://github.com/deedy5/ddgs) | General web search inside `rastreo_search.py`, in many regions, with no API key |
| [pdfminer.six](https://github.com/pdfminer/pdfminer.six) | Reading PDFs and checking quotes inside them |
| [Docling](https://github.com/docling-project/docling) | Scans and documents with complex tables |
| [Crawl4AI](https://github.com/unclecode/crawl4ai) | JavaScript-heavy pages and bounded site crawls |
| [Scrapling](https://github.com/D4Vinci/Scrapling) | Pages behind anti-bot protection (public content only) |
| Playwright MCP | An isolated browser as the last reading route |
| Wayback Machine | Deleted pages and older versions (no install) |

## License

MIT. See [LICENSE](LICENSE).
