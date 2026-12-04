import argparse
import importlib.util
import platform
from pathlib import Path
import shutil
import sys


TOOLS = (
    ("OpenCLI", ("opencli",), (), "Runs read-only site adapters and browser reads through your logged-in browser.", "https://github.com/jackwener/OpenCLI#quick-start"),
    ("Agent Reach", ("agent-reach",), (), "Adds read-only access to community and media sources.", "https://github.com/Panniantong/Agent-Reach/blob/main/docs/install.md"),
    ("yt-dlp", ("yt-dlp",), ("yt_dlp",), "Reads video metadata and subtitles from supported sites.", "https://github.com/yt-dlp/yt-dlp/wiki/Installation"),
    ("Crawl4AI", ("crwl", "crawl4ai", "crawl4ai-doctor"), ("crawl4ai",), "Renders JavaScript pages and extracts Markdown.", "https://docs.crawl4ai.com/core/installation/"),
    ("Docling", ("docling",), ("docling",), "Converts PDFs and office documents to structured Markdown.", "https://docling-project.github.io/docling/getting_started/installation/"),
    ("Scrapling", ("scrapling", "scrapling-mcp"), ("scrapling",), "Adds adaptive parsing and browser-backed crawling.", "https://scrapling.readthedocs.io/en/latest/"),
)


def installed(commands, modules):
    return any(shutil.which(command) for command in commands) or any(
        importlib.util.find_spec(module) is not None for module in modules
    )


def print_doctor(session_mcps=None):
    system = platform.system()
    windows = system == "Windows"
    python = "py -3 -m pip" if windows else "python3 -m pip"
    print("Rastreo doctor (display only; no installs or config reads).")
    print("Native search in your AI client is enough for every mode.")
    for name, commands, modules, benefit, docs in TOOLS:
        print(f"\n{'Available' if installed(commands, modules) else 'Missing'}: {name} - {benefit}")
        if name == "OpenCLI":
            print("  Requires Node.js 20.18.1 or newer. Check with node --version.")
            print("  Install: npm install -g @jackwener/opencli")
            print("  For browser-backed reads, add the Browser Bridge extension from the guide.")
        elif name == "Agent Reach":
            if not shutil.which("uv"):
                uv_recipe = (
                    'powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"'
                    if windows else "curl -LsSf https://astral.sh/uv/install.sh | sh"
                )
                print(f"  Install uv first: {uv_recipe}")
                print("  uv guide: https://docs.astral.sh/uv/getting-started/installation/")
                print("  Open a new terminal after installing uv.")
            print("  Install: uv tool install https://github.com/Panniantong/Agent-Reach/releases/latest/download/agent-reach.zip")
            print("  If agent-reach is missing from PATH, run uv tool update-shell and open a new terminal.")
            print("  Set up the skill and default channels: agent-reach setup")
        elif name == "yt-dlp":
            print(f'  Install: {python} install -U "yt-dlp[default]"')
        elif name == "Crawl4AI":
            print(f"  Install: {python} install -U crawl4ai")
            print("  Set up browser dependencies: crawl4ai-setup")
        elif name == "Docling":
            if system == "Darwin" and platform.machine() == "x86_64":
                print('  With Python 3.12: python3 -m pip install "docling[mac_intel]"')
            else:
                print(f"  Install: {python} install docling")
        else:
            print(f'  Install: {python} install "scrapling[all]"')
            print("  For browser fetchers, add browser dependencies: scrapling install")
        print(f"  Official: {docs}")

    print("\nSearch MCPs (visible to the active client session, not local CLI programs):")
    if session_mcps is None:
        print("  Unknown here. Check the MCP/tool list in your active client session.")
    else:
        observed = {name.lower().replace(".", "").replace("-", "").replace("_", "") for name in session_mcps}
        for label, aliases in (("Parallel", ("parallel", "parallelmcp", "parallelsearch")), ("You.com", ("you", "youdotcom", "youcom", "yousearch"))):
            visible = any(alias in observed for alias in aliases)
            print(f"  {'Visible' if visible else 'Not listed'}: {label}")
    print("  Parallel in Claude Code: claude mcp add --transport http parallel https://mcp.parallel.ai/mcp")
    print("  Parallel in Codex: codex mcp add parallel --url https://mcp.parallel.ai/mcp")
    print("  Parallel guide: https://docs.parallel.ai/integrations/mcp/quickstart")
    print("  You.com free MCP in Claude Code: claude mcp add --transport http you-com https://api.you.com/mcp/free")
    print("  You.com free MCP in Codex: set [mcp_servers.you-com] in config.toml with url = \"https://api.you.com/mcp/free\"")
    print("  You.com MCP guide: https://you.com/docs/agents/mcp-server")
    print("  You.com plugin in a Claude Code session (alternative to direct MCP):")
    print("    /plugin marketplace add youdotcom-oss/agent-skills")
    print("    /plugin install you@you-com")
    print("  Claude Code guide: https://you.com/docs/agents/agent-harnesses/claude-code")
    print("  You.com plugin from a terminal for Codex (alternative to direct MCP):")
    print("    codex plugin marketplace add youdotcom-oss/agent-skills --sparse .agents/plugins")
    print("    codex plugin add you@you-com")
    print("  Codex guide: https://you.com/docs/agents/agent-harnesses/codex-cli")


def main():
    parser = argparse.ArgumentParser(
        description="Install the Rastreo skill.",
        epilog="Use 'clock --help' to print a local research window and source filters.",
    )
    if len(sys.argv) > 1 and sys.argv[1] == "clock":
        from rastreo_clock import main as clock_main

        return clock_main(sys.argv[2:])

    parser.add_argument("client", choices=("claude", "codex", "opencode", "antigravity", "cursor", "gemini", "doctor", "clock"))
    parser.add_argument("--session-mcps", nargs="*", help="Complete list of MCP server names visible in the active session")
    args = parser.parse_args()
    client = args.client

    if client == "doctor":
        print_doctor(args.session_mcps)
        return

    skill_roots = {
        "claude": Path.home() / ".claude" / "skills",
        "codex": Path.home() / ".agents" / "skills",
        "opencode": Path.home() / ".agents" / "skills",
        "antigravity": Path.home() / ".gemini" / "config" / "skills",
        "cursor": Path.home() / ".cursor" / "skills",
        "gemini": Path.home() / ".gemini" / "skills",
    }
    skill_dir = skill_roots[client] / "rastreo"
    source_dir = Path(__file__).parent
    files = {name: (source_dir / name).read_bytes() for name in ("SKILL.md", "rastreo_clock.py")}
    targets = {name: skill_dir / name for name in files}

    for name, target in targets.items():
        if target.exists() and target.read_bytes() != files[name]:
            parser.exit(1, f"Existing {name} differs and was preserved: {target}\n")

    skill_dir.mkdir(parents=True, exist_ok=True)
    for name, target in targets.items():
        if not target.exists():
            try:
                with target.open("xb") as destination:
                    destination.write(files[name])
            except FileExistsError:
                if target.read_bytes() != files[name]:
                    parser.exit(1, f"Existing {name} differs and was preserved: {target}\n")
        print(f"Installed: {target}")


if __name__ == "__main__":
    main()
