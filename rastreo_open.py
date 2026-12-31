"""Other public ways to read a page when a normal request is not enough.

- Page that needs JavaScript: render it with the Chrome, Edge, Chromium or Brave already installed, in an
  empty temporary profile without the user's sessions.
- Page that refuses programs or is down: read the latest public copy in the Wayback Machine.
- Video: read its description and captions with yt-dlp, when installed.

It never solves CAPTCHAs, signs in or hides that it is automated.
"""
import http.client
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import threading
import urllib.error
import urllib.parse
import zlib

from rastreo_verify import ascii_url, fetch, normalize, page_text, read_page, require_public


THIN_PAGE = 500
CHALLENGE_PAGE = 1500
RENDER_BUDGET_MS = 8000
RENDER_TIMEOUT = 25
VIDEO_TIMEOUT = 45
CAPTION_LINE = 400
BROWSERS = threading.Semaphore(2)
ARCHIVE = threading.Lock()
READ_ERRORS = (OSError, ValueError, http.client.HTTPException, zlib.error)
VIDEO = r"https?://(?:(?:www\.|m\.)?youtube\.com/(?:watch|shorts/|live/)|youtu\.be/|(?:www\.)?vimeo\.com/\d|(?:www\.)?dailymotion\.com/video/)"
CHALLENGE = r"captcha|prove your humanity|verify (?:that )?you are (?:a )?human|just a moment|unusual traffic|are you a robot|security check|access denied|enable javascript and cookies"
LOCAL_HOSTS = ("localhost", "*.localhost", "*.local", "127.*", "10.*", "192.168.*", "169.254.*", "0.0.0.0", "[*]", *(f"172.{part}.*" for part in range(16, 32)))
COMMANDS = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge", "brave-browser", "chrome", "msedge")
WINDOWS_PATHS = (r"Google\Chrome\Application\chrome.exe", r"Microsoft\Edge\Application\msedge.exe", r"BraveSoftware\Brave-Browser\Application\brave.exe")
MAC_APPS = ("Google Chrome", "Microsoft Edge", "Chromium", "Brave Browser")


def find_browser():
    roots = [os.environ.get(name) for name in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
    paths = [Path(root) / path for root in roots if root for path in WINDOWS_PATHS]
    paths += [Path(f"/Applications/{app}.app/Contents/MacOS/{app}") for app in MAC_APPS]
    return next((str(path) for path in paths if path.is_file()), None) or next(filter(None, map(shutil.which, COMMANDS)), None)


def is_challenge(text):
    return len(text) < CHALLENGE_PAGE and re.search(CHALLENGE, text, re.IGNORECASE) is not None


def is_thin(page):
    status, _, text, raw = page
    return status is None and "<" in raw[:500] and len(normalize(text)) < THIN_PAGE


def render(url):
    """Return the page as an installed browser builds it, or None."""
    browser = find_browser()
    if not browser:
        return None
    with BROWSERS, tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        command = [
            browser, "--headless=new", "--disable-gpu", "--no-first-run", "--disable-extensions", "--disable-sync", "--mute-audio",
            # Without these two, the Windows browser relaunches itself and its output is lost.
            "--do-not-de-elevate", "--edge-skip-compat-layer-relaunch",
            "--host-resolver-rules=" + ",".join(f"MAP {host} ~NOTFOUND" for host in LOCAL_HOSTS),
            f"--user-data-dir={profile}", f"--virtual-time-budget={RENDER_BUDGET_MS}", "--dump-dom", url,
        ]
        try:
            result = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, timeout=RENDER_TIMEOUT)
        except (OSError, subprocess.TimeoutExpired):
            return None
    raw = result.stdout.decode("utf-8", "replace")
    text = page_text("text/html", raw)
    if 'id="main-frame-error"' in raw or not normalize(text) or is_challenge(text):
        return None
    return None, "rendered in a browser", text, raw


def archived(url, timeout, date="", fetcher=fetch):
    """Return the public Wayback Machine copy closest to a date (the latest by default), or None."""
    query = urllib.parse.urlencode({"url": url, "timestamp": date.replace("-", "")})
    try:
        with ARCHIVE:
            _, body, _ = fetcher(f"https://archive.org/wayback/available?{query}", timeout)
            copy = json.loads(body)["archived_snapshots"].get("closest") or {}
            stamp = copy.get("timestamp", "")
            if copy.get("status") != "200" or not re.fullmatch(r"\d{14}", stamp):
                return None
            kind, raw, _ = fetcher(f"https://web.archive.org/web/{stamp}id_/{url}", timeout * 2)
    except (*READ_ERRORS, KeyError, AttributeError):
        return None
    text = page_text(kind, raw)
    if is_challenge(text) or not normalize(text):
        return None
    return None, f"archived copy from {stamp[:4]}-{stamp[4:6]}-{stamp[6:8]}, not the live page", text, raw


def caption_lines(words):
    """Join words into lines of readable length."""
    lines = [""]
    for word in words:
        if len(lines[-1]) > CAPTION_LINE:
            lines.append("")
        lines[-1] = f"{lines[-1]} {word}".strip()
    return "\n".join(lines)


def caption_text(kind, raw):
    if kind.endswith("json"):
        words = " ".join("".join(part.get("utf8", "") for part in event.get("segs", ())) for event in json.loads(raw).get("events", ())).split()
    else:
        lines = (line for line in raw.splitlines() if "-->" not in line and not re.match(r"WEBVTT|Kind:|Language:|\d+$", line))
        words = re.sub(r"<[^>]+>", "", " ".join(lines)).split()
    return caption_lines(words)


def pick_captions(info):
    """Return (label, url): captions written by people first, then automatic ones in the spoken language."""
    spoken = info.get("language") or ""
    written = {lang: files for lang, files in (info.get("subtitles") or {}).items() if lang != "live_chat"}
    automatic = info.get("automatic_captions") or {}
    # Dubbed videos mark every dubbed track "-orig", so the spoken language decides.
    base = spoken.split("-")[0]
    original = [lang for lang in automatic if lang.endswith("-orig")]
    choices = [("captions", written, lang) for lang in (spoken, base, *written)]
    choices += [("automatic captions", automatic, lang) for lang in (f"{spoken}-orig", f"{base}-orig", spoken, base, *original)]
    for label, source, lang in choices:
        by_format = {file.get("ext"): file.get("url") for file in source.get(lang) or ()}
        address = by_format.get("json3") or by_format.get("vtt")
        if address:
            return f"{label} in {lang}", address
    return "no captions", None


def video(url, timeout, fetcher=fetch):
    """Return a video's title, description and captions, or None without yt-dlp."""
    program = shutil.which("yt-dlp")
    if not program:
        return None
    command = [program, "--ignore-config", "--no-update", "--no-warnings", "--no-playlist", "--skip-download", "--dump-single-json", "--", url]
    try:
        result = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, timeout=VIDEO_TIMEOUT)
        info = json.loads(result.stdout)
        label, address = pick_captions(info)
    except (OSError, ValueError, AttributeError, subprocess.TimeoutExpired):
        return None
    day = info.get("upload_date") or ""
    published = f"{day[:4]}-{day[4:6]}-{day[6:]}" if len(day) == 8 else "unknown"
    text = "\n".join([info.get("title") or "", f"Channel: {info.get('channel') or info.get('uploader') or ''}", info.get("description") or ""])
    if address:
        try:
            kind, raw, _ = fetcher(address, timeout)
            text += "\n" + caption_text(kind, raw)
        except (*READ_ERRORS, AttributeError):
            label = "captions could not be read"
    return None, f"video, {label}", text, f'"datePublished":"{published}"'


def other_route(url, timeout, page):
    """Try the public route that fits why this page fell short. Return a page like read_page, or None."""
    try:
        url = ascii_url(url)
        require_public(url)
    except READ_ERRORS:
        return None
    if page[0] is None:
        rendered = render(url)
        readable = not is_thin(page) and not is_challenge(page[2])
        if readable or (rendered and not is_thin(rendered)):
            return rendered
        return archived(url, timeout) or rendered
    return archived(url, timeout)


def confirm_route(url, timeout):
    """The route the verifier tries after a normal request did not confirm a quote."""
    if re.match(VIDEO, url):
        return video(url, timeout)
    return other_route(url, timeout, read_page(url, timeout))


def open_page(url, timeout, date=""):
    """Read a page by the first public route that works. Same result as read_page."""
    if date:
        return archived(ascii_url(url), timeout, date) or ("UNCHECKED", "no public archived copy", "", "")
    if re.match(VIDEO, url):
        watched = video(url, timeout)
        if watched:
            return watched
    page = read_page(url, timeout)
    if page[0] or is_thin(page) or is_challenge(page[2]):
        other = other_route(url, timeout, page)
        if not other and not page[0] and is_challenge(page[2]):
            return "UNCHECKED", "the site asks for proof of being human", "", ""
        return other or page
    return page
