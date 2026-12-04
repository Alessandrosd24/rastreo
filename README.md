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

See [evals](evals/) for reference topics and the comparison protocol. Optional upstreams: [Agent Reach (MIT)](https://github.com/Panniantong/Agent-Reach), [Academic Research Skills (CC BY-NC 4.0)](https://github.com/Imbad0202/academic-research-skills), [Competitive Intel (MIT)](https://github.com/alirezarezvani/claude-skills), and [CN Ecommerce Search](https://github.com/luokai0/ai-agent-skills-by-luo-kai) (license noted in its skill metadata).

## License

MIT. See [LICENSE](LICENSE).
