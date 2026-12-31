import argparse
import importlib.util
import platform
from pathlib import Path
import shutil
import sys

from rastreo_open import find_browser


TOOLS = (
    ("OpenCLI", ("opencli",), (), "Runs read-only site adapters and browser reads through your logged-in browser.", "https://github.com/jackwener/OpenCLI#quick-start"),
    ("rsrc", ("rsrc",), (), "Lets rastreo_social.py read replies on X without an account, and live Reddit with yours.", "https://github.com/SamuelZ12/research-sources"),
    ("Agent Reach", ("agent-reach",), (), "Adds read-only access to community and media sources.", "https://github.com/Panniantong/Agent-Reach/blob/main/docs/install.md"),
    ("yt-dlp", ("yt-dlp",), ("yt_dlp",), "Lets rastreo read video captions, and listen to or look at a video.", "https://github.com/yt-dlp/yt-dlp/wiki/Installation"),
    ("rastreo-listen", ("rastreo-listen",), (), "Lets rastreo_watch.py transcribe 75 languages with about 100 MB of memory (also needs ffmpeg).", "https://github.com/dkaraush/tinyasr"),
    ("faster-whisper", (), ("faster_whisper",), "Heavier transcriber, used when rastreo-listen is missing (also needs ffmpeg).", "https://github.com/SYSTRAN/faster-whisper"),
    ("Crawl4AI", ("crwl", "crawl4ai", "crawl4ai-doctor"), ("crawl4ai",), "Renders JavaScript pages and extracts Markdown.", "https://docs.crawl4ai.com/core/installation/"),
    ("ddgs", ("ddgs",), ("ddgs",), "Adds general web search, with no API key, to rastreo_search.py.", "https://github.com/deedy5/ddgs"),
    ("MarkItDown", ("markitdown",), ("markitdown",), "Lets rastreo_verify.py check quotes inside PDFs; also converts office files.", "https://github.com/microsoft/markitdown"),
    ("Docling", ("docling",), ("docling",), "Heavier document converter with OCR for scans and complex tables.", "https://docling-project.github.io/docling/getting_started/installation/"),
    ("Scrapling", ("scrapling", "scrapling-mcp"), ("scrapling",), "Adds adaptive parsing and browser-backed crawling.", "https://scrapling.readthedocs.io/en/latest/"),
)


FILES = ("SKILL.md", "rastreo_clock.py", "rastreo_open.py", "rastreo_read.py", "rastreo_search.py", "rastreo_social.py", "rastreo_verify.py", "rastreo_watch.py", "references/hosts.md", "references/sources.md")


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
    browser = find_browser()
    print(f"\n{'Available' if browser else 'Missing'}: Chrome, Edge, Chromium or Brave - Lets rastreo_read.py read pages that need JavaScript.")
    for name, commands, modules, benefit, docs in TOOLS:
        print(f"\n{'Available' if installed(commands, modules) else 'Missing'}: {name} - {benefit}")
        if name == "OpenCLI":
            print("  Requires Node.js 20.18.1 or newer. Check with node --version.")
            print("  Install: npm install -g @jackwener/opencli")
            print("  For browser-backed reads, add the Browser Bridge extension from the guide.")
        elif name == "rsrc":
            print("  Install with uv: uv tool install research-sources")
            print("  For Reddit, sign in once: python <skill-folder>/rastreo_social.py connect")
        elif name == "Agent Reach":
            if not shutil.which("uv"):
                uv_recipe = "winget install --id=astral-sh.uv -e" if windows else (
                    "brew install uv" if system == "Darwin" else f"{python} install uv"
                )
                print(f"  Install uv first: {uv_recipe}")
                print("  Other uv install methods: https://docs.astral.sh/uv/getting-started/installation/")
                print("  Open a new terminal after installing uv.")
            print("  Install: uv tool install https://github.com/Panniantong/Agent-Reach/releases/download/v1.6.3/agent-reach.zip")
            print("  If agent-reach is missing from PATH, run uv tool update-shell and open a new terminal.")
            print("  Set up the skill and default channels: agent-reach setup")
        elif name == "yt-dlp":
            print(f'  Install: {python} install -U "yt-dlp[default]"')
        elif name == "rastreo-listen":
            print("  Needs Rust (https://rustup.rs). From this checkout: cargo install --locked --path listen")
        elif name == "faster-whisper":
            print(f"  Install: {python} install -U faster-whisper")
            print("  ffmpeg: https://ffmpeg.org/download.html")
        elif name == "Crawl4AI":
            print(f"  Install: {python} install -U crawl4ai")
            print("  Set up browser dependencies: crawl4ai-setup")
        elif name == "ddgs":
            print(f"  Install: {python} install -U ddgs")
        elif name == "MarkItDown":
            print(f'  Install: {python} install -U "markitdown[pdf]"')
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

    parser.add_argument("client", choices=("claude", "codex", "opencode", "antigravity", "cursor", "gemini", "agents", "doctor", "clock"), help="agents = shared ~/.agents/skills folder read by Codex, OpenCode, Cursor and Antigravity")
    parser.add_argument("--update", action="store_true", help="Replace files that differ, keeping each old one as <name>.bak")
    parser.add_argument("--session-mcps", nargs="*", help="Complete list of MCP server names visible in the active session")
    args = parser.parse_args()
    client = args.client

    if client == "doctor":
        print_doctor(args.session_mcps)
        return

    skill_roots = {
        "claude": Path.home() / ".claude" / "skills",
        "agents": Path.home() / ".agents" / "skills",
        "codex": Path.home() / ".agents" / "skills",
        "opencode": Path.home() / ".agents" / "skills",
        "antigravity": Path.home() / ".gemini" / "config" / "skills",
        "cursor": Path.home() / ".cursor" / "skills",
        "gemini": Path.home() / ".gemini" / "skills",
    }
    skill_dir = skill_roots[client] / "rastreo"
    source_dir = Path(__file__).parent
    files = {name: (source_dir / name).read_bytes() for name in FILES}
    targets = {name: skill_dir / name for name in files}
    backups = []

    for name, target in targets.items():
        if target.exists() and target.read_bytes() != files[name]:
            if not args.update:
                parser.exit(1, f"Existing {name} differs and was preserved: {target}\nRun again with --update to replace it and keep a .bak copy.\n")
            backup = target.with_name(target.name + ".bak")
            if backup.exists():
                parser.exit(1, f"Backup already exists, move it first: {backup}\n")
            backups.append((target, backup))

    for target, backup in backups:
        target.rename(backup)
        print(f"Backed up: {backup}")

    for name, target in targets.items():
        target.parent.mkdir(parents=True, exist_ok=True)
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
