# Rastreo

Rastreo is a research skill for Claude Code and Codex. It follows one topic across search engines, specialist sources, and relevant languages. Its coverage report shows what was read, where access stopped, and which sources were skipped.

## Setup

Download or clone this repository, open a terminal in its root, and run the installer with Python 3. Choose the client you use. Web search must be available in that client. Restart the client after installation if the skill does not appear.

| System | Claude Code | Codex |
|---|---|---|
| Windows (PowerShell) | `py -3 install.py claude` | `py -3 install.py codex` |
| macOS or Linux | `python3 install.py claude` | `python3 install.py codex` |

The installer copies `SKILL.md` into `~/.claude/skills/rastreo/` or into `~/.agents/skills/rastreo/`. It preserves an existing installation with different contents. You can also copy the file to those locations manually.

Native web search is enough for every mode. Run `py -3 install.py doctor` on Windows or `python3 install.py doctor` on macOS or Linux. The doctor shows what each optional tool adds and how to install it on your platform. Run an installation command yourself if you want that tool.

To report search MCP coverage, append `--session-mcps` followed by the complete list of server names visible in your active session, such as `parallel-search you-search`.

## Try it

- `rastreo rapido <topic>` searches English, Chinese, and Russian.
- `rastreo medio <topic>` adds languages and specialist sources based on the topic.
- `rastreo completo <topic>` shows the research plan and estimated cost before the sweep.

Example finding: Wi-Fi 6E extends Wi-Fi 6 to the 6 GHz band. Coverage: Intel (English) and Buffalo (Japanese), both complete for this question. [Intel support](https://www.intel.com/content/www/us/en/support/articles/000099711/wireless.html) and [Buffalo FAQ](https://www.buffalo.jp/support/faq/detail/124155101.html).

## Optional upstream projects

- [Agent Reach](https://github.com/Panniantong/Agent-Reach) (MIT) and [Roblox DevForum MCP](https://github.com/EL4CTEO/roblox-devforum-mcp) (MIT) add community sources.
- [Academic Research Skills](https://github.com/Imbad0202/academic-research-skills) (CC BY-NC 4.0) adds deep-research. [Competitive Intel](https://github.com/alirezarezvani/claude-skills) (MIT) and [CN Ecommerce Search](https://github.com/luokai0/ai-agent-skills-by-luo-kai) (MIT per skill metadata) support market research.

See [evals](evals/) for reference topics and the comparison protocol.

MIT licensed. See [LICENSE](LICENSE).
