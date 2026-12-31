"""Reopen every cited page and check that the quoted evidence is really there.

Input is JSON Lines, one object per line: {"claim": "...", "url": "...", "quote": "..."}
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from html.parser import HTMLParser
import http.client
import io
import ipaddress
import json
from pathlib import Path
import re
import socket
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import zlib


MAX_BYTES = 5_000_000
MAX_PDF_BYTES = 25_000_000
MIN_QUOTE_CHARS = 12
MIN_PAGE_CHARS = 200
MIN_PIECE_CHARS = 8
MAX_GAP = 1000
NAT64 = ipaddress.ip_network("64:ff9b::/96")
WORKERS = 8
NUMBER = r"\d+(?:[.,]\d+)*"
GONE = {404, 410}
FAILURES = {"NOT_FOUND", "DEAD_LINK", "INVALID"}
# Pages that block readers or need JavaScript, and the public address their owner offers for programs.
PUBLIC_APIS = (
    (r"https://pypi\.org/project/([\w.-]+)/?$", r"https://pypi.org/pypi/\1/json"),
    (r"https://www\.npmjs\.com/package/((?:@[\w.-]+/)?[\w.-]+)/?$", r"https://registry.npmjs.org/\1/latest"),
    (r"https://pubmed\.ncbi\.nlm\.nih\.gov/(\d+)/?$", r"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pubmed&id=\1&rettype=abstract&retmode=text"),
    (r"https://bsky\.app/profile/([\w.:-]+)/post/(\w+)/?$", r"https://public.api.bsky.app/xrpc/app.bsky.feed.getPostThread?uri=at://\1/app.bsky.feed.post/\2"),
    (r"https://(?:www\.)?(?:x|twitter)\.com/(\w+)/status/(\d+)/?$", r"https://publish.twitter.com/oembed?url=https://twitter.com/\1/status/\2"),
    (r"https://www\.tiktok\.com/(@[\w.-]+)/video/(\d+)/?$", r"https://www.tiktok.com/oembed?url=https://www.tiktok.com/\1/video/\2"),
)
NEXT_STEP = {
    "NOT_FOUND": "the page opened but does not contain the quote: reread it, then fix the quote or drop the claim",
    "DEAD_LINK": "the page does not exist: find the real URL or drop the claim",
    "INVALID": "fix this ledger line",
    "UNCHECKED": "the page could not be read here: confirm it with another reader or label the claim unverified",
}


class TextExtractor(HTMLParser):
    SKIPPED = {"script", "style", "noscript", "template"}
    INLINE = {"a", "abbr", "b", "bdi", "cite", "code", "em", "font", "i", "mark", "q", "s", "small", "span", "strong", "sub", "sup", "u", "wbr"}
    NEVER_HIDDEN = {"html", "body", "br", "hr", "img", "input", "link", "meta", "source", "wbr", "area", "base", "col", "embed", "track"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.skipping = None
        self.depth = 0

    def hidden(self, tag, attrs):
        style = re.sub(r"\s", "", dict(attrs).get("style") or "").lower()
        return tag not in self.NEVER_HIDDEN and "display:none" in style

    def handle_starttag(self, tag, attrs):
        if tag == self.skipping:
            self.depth += 1
        elif self.skipping is None and (tag in self.SKIPPED or self.hidden(tag, attrs)):
            self.skipping, self.depth = tag, 1
        if tag not in self.INLINE:
            self.parts.append("\n")
        if tag == "meta":
            meta = dict(attrs)
            if "description" in (meta.get("name") or meta.get("property") or ""):
                self.parts.append(meta.get("content") or "")

    def handle_endtag(self, tag):
        if tag not in self.INLINE:
            self.parts.append("\n")
        if tag == self.skipping:
            self.depth -= 1
            if not self.depth:
                self.skipping = None

    def handle_data(self, data):
        if self.skipping is None:
            self.parts.append(re.sub(r"\s+", " ", data))


@lru_cache(maxsize=64)
def normalize(text):
    """Drop spacing, punctuation and footnote marks. Keep currency, percent and minus signs, and keep
    numbers whole so 5 never matches inside 15."""
    folded = re.sub(r"\[\d+\]", "", unicodedata.normalize("NFKC", text).casefold())
    folded = re.sub(r"(?<!\w)[-\u2212](?=[^\w\s]?\d)", "\0", folded)
    pieces = re.split(rf"({NUMBER})", folded)
    return "".join(
        f"<{piece}>" if index % 2 else "".join(char for char in piece if unicodedata.category(char)[0] in "LMN" or char in "%\0" or unicodedata.category(char) == "Sc")
        for index, piece in enumerate(pieces)
    )


def strength(quote):
    """Length of a quote in Latin-letter equivalents: one CJK character carries about three."""
    return sum(3 if ord(char) >= 0x2E80 else 1 for char in normalize(quote))


def quote_in_page(quote, page):
    """Exact words, or the parts around an ellipsis if each is long enough and they sit close together."""
    haystack = normalize(page)
    if normalize(quote) in haystack:
        return True
    pieces = [piece for piece in re.split(r"\[?(?:\.\.\.|\u2026)\]?", quote) if normalize(piece)]
    if len(pieces) < 2 or any(strength(piece) < MIN_PIECE_CHARS for piece in pieces):
        return False
    first, *rest = map(normalize, pieces)
    start = haystack.find(first)
    while start >= 0:
        end = start + len(first)
        for needle in rest:
            found = haystack.find(needle, end, end + MAX_GAP + len(needle))
            if found < 0:
                break
            end = found + len(needle)
        else:
            return True
        start = haystack.find(first, start + 1)
    return False


def same_number(text):
    """Write 1,000 and 1.000 as 1000, and 1,5 as 1.5, so that only equal numbers compare equal."""
    if re.fullmatch(r"[1-9]\d{0,2}(?:([.,])\d{3})(?:\1\d{3})*", text):
        return re.sub(r"[.,]", "", text)
    return text.replace(",", ".") if len(re.findall(r"[.,]", text)) == 1 else text


def missing_numbers(claim, quote):
    """Numbers stated in the claim that its own quote does not contain."""
    claimed, quoted = (
        {same_number(number): number for number in re.findall(NUMBER, unicodedata.normalize("NFKC", text))}
        for text in (claim, quote)
    )
    return [number for digits, number in claimed.items() if digits not in quoted]


def require_public(url):
    parts = urllib.parse.urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ValueError("only http and https URLs are allowed")
    port = parts.port or (443 if parts.scheme == "https" else 80)
    for info in socket.getaddrinfo(parts.hostname, port, type=socket.SOCK_STREAM):
        address = ipaddress.ip_address(info[4][0].split("%")[0])
        if address.version == 6 and address in NAT64:
            address = ipaddress.ip_address(int(address) & 0xFFFFFFFF)
        if not (getattr(address, "ipv4_mapped", None) or address).is_global:
            raise ValueError("private or local address refused")


class PublicRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        require_public(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def ascii_url(url):
    parts = urllib.parse.urlsplit(url.strip())
    host = parts.netloc if parts.netloc.isascii() else parts.netloc.encode("idna").decode("ascii")
    quoted = [urllib.parse.quote(part, safe="/%:=&?~#+!$,;'@()*[]") for part in (parts.path, parts.query)]
    return urllib.parse.urlunsplit((parts.scheme, host, *quoted, ""))


def pdf_text(body):
    """Read a PDF with the optional markitdown package."""
    try:
        from markitdown import MarkItDown
    except ImportError:
        raise ValueError("PDF: install markitdown[pdf] to check it") from None
    try:
        return MarkItDown().convert_stream(io.BytesIO(body), file_extension=".pdf").text_content
    except Exception as error:  # the converter raises many library-specific types
        raise ValueError(f"PDF could not be read ({type(error).__name__})") from error


def read_body(response, limit, timeout):
    """Read up to the limit, and give up when a page keeps dripping data past the time allowed."""
    deadline = time.monotonic() + timeout
    chunks, size = [], 0
    while size < limit:
        chunk = response.read1(min(65536, limit - size))
        if not chunk:
            break
        chunks.append(chunk)
        size += len(chunk)
        if time.monotonic() > deadline:
            raise TimeoutError("page took too long")
    return b"".join(chunks)


def fetch(url, timeout):
    """Return (content type, page text, truncated). Anything that is not text raises ValueError."""
    require_public(url)
    opener = urllib.request.build_opener(PublicRedirects)
    request = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (compatible; rastreo-verify)",
        "Accept": "text/html,text/plain,application/json;q=0.9,*/*;q=0.5",
        "Accept-Encoding": "gzip, identity;q=0.5",
    })
    with opener.open(request, timeout=timeout) as response:
        kind = response.headers.get_content_type()
        if kind == "application/pdf":
            body = read_body(response, MAX_PDF_BYTES + 1, timeout * 2)
            if len(body) > MAX_PDF_BYTES:
                raise ValueError("PDF is too large")
            return "text/plain", pdf_text(body), False
        if not (kind.startswith("text/") or kind.endswith(("json", "xml"))):
            raise ValueError(f"{kind} is not a text page")
        body = read_body(response, MAX_BYTES + 1, timeout)
        truncated = len(body) > MAX_BYTES
        if response.headers.get("Content-Encoding") == "gzip":
            unzip = zlib.decompressobj(16 + zlib.MAX_WBITS)
            body = unzip.decompress(body, MAX_BYTES)
            truncated = truncated or bool(unzip.unconsumed_tail)
        charset = response.headers.get_content_charset()
    if not charset:
        declared = re.search(rb"charset=[\"']?([\w-]+)", body[:4096])
        charset = declared.group(1).decode("ascii") if declared else "utf-8"
    try:
        text = body.decode(charset, "replace")
    except LookupError:
        text = body.decode("utf-8", "replace")
    return kind, text, truncated


def json_lines(value, key=""):
    """One readable "key: value" line per value."""
    if isinstance(value, (dict, list)):
        for name, item in value.items() if isinstance(value, dict) else ((key, item) for item in value):
            yield from json_lines(item, name)
    else:
        shown = page_text("text/html", value) if key == "html" and isinstance(value, str) else value
        yield f"{key}: {shown}" if key else str(shown)


def page_text(kind, raw):
    if kind.endswith("json"):
        try:
            return "\n".join(json_lines(json.loads(raw)))
        except (ValueError, RecursionError):
            return raw
    if "html" not in kind:
        return raw
    parser = TextExtractor()
    parser.feed(raw)
    parser.close()
    return "".join(parser.parts)


def public_api(url):
    for pattern, address in PUBLIC_APIS:
        if re.match(pattern, url):
            return re.sub(pattern, address, url)
    return url


def read_page(url, timeout, fetcher=fetch):
    """Return (status, detail, visible text, raw source). Status is None when the page was read."""
    try:
        kind, raw, truncated = fetcher(public_api(ascii_url(url)), timeout)
    except urllib.error.HTTPError as error:
        return ("DEAD_LINK" if error.code in GONE else "UNCHECKED"), f"HTTP {error.code}", "", ""
    except (OSError, ValueError, http.client.HTTPException, zlib.error) as error:
        return "UNCHECKED", str(getattr(error, "reason", error)) or type(error).__name__, "", ""
    return None, "page too large, read in part" if truncated else "", page_text(kind, raw), raw


def judge(entry, page):
    status, detail, text, raw = page
    if status:
        return status, detail
    if quote_in_page(entry["quote"], text):
        return "VERIFIED", ""
    if detail:
        return "UNCHECKED", detail
    in_source = normalize(entry["quote"]) in normalize(raw)
    if in_source and raw.lstrip()[:1] in ("{", "["):
        return "VERIFIED", ""
    if public_api(entry["url"]) != entry["url"]:
        return "UNCHECKED", "not in the site's public API; the page itself blocks readers"
    if in_source:
        return "UNCHECKED", "quote is only in the page source, not in its visible text"
    if len(normalize(text)) < MIN_PAGE_CHARS:
        return "UNCHECKED", "almost no text without JavaScript"
    return "NOT_FOUND", ""


def load_ledger(lines):
    entries = []
    for number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        entry = {"line": number, "claim": "", "url": "", "quote": ""}
        try:
            data = json.loads(line)
            entry.update({key: str(data.get(key) or "") for key in ("claim", "url", "quote")})
        except (ValueError, AttributeError):
            entry["problem"] = "not a JSON object"
        else:
            if not all(entry[key].strip() for key in ("claim", "url", "quote")):
                entry["problem"] = "claim, url and quote are required"
            elif strength(entry["quote"]) < MIN_QUOTE_CHARS:
                entry["problem"] = "quote is too short to prove anything"
        entries.append(entry)
    return entries


def second_look(results, route):
    """Try another public route for quotes the normal request did not confirm. It can only confirm a quote."""
    pending = list(dict.fromkeys(item["url"] for item in results if item["status"] in ("NOT_FOUND", "UNCHECKED")))
    with ThreadPoolExecutor(WORKERS) as pool:
        pages = dict(zip(pending, pool.map(route, pending)))
    return [
        {**item, "status": "VERIFIED", "detail": pages[item["url"]][1]}
        if pages.get(item["url"]) and item["status"] != "INVALID" and quote_in_page(item["quote"], pages[item["url"]][2])
        else item
        for item in results
    ]


def verify(entries, timeout=12, fetcher=fetch):
    urls = list(dict.fromkeys(entry["url"] for entry in entries if "problem" not in entry))
    with ThreadPoolExecutor(WORKERS) as pool:
        pages = dict(zip(urls, pool.map(lambda url: read_page(url, timeout, fetcher), urls)))
    results = []
    for entry in entries:
        status, detail = ("INVALID", entry["problem"]) if "problem" in entry else judge(entry, pages[entry["url"]])
        results.append({**entry, "status": status, "detail": detail, "missing_numbers": missing_numbers(entry["claim"], entry["quote"])})
    return results


def shared_quotes(results):
    """Quotes that appear word for word on several sites: probably one source republished."""
    hosts = {}
    for item in results:
        if item["status"] != "INVALID":
            hosts.setdefault(normalize(item["quote"]), set()).add(urllib.parse.urlsplit(item["url"]).hostname or "")
    return [sorted(group) for group in hosts.values() if len(group) > 1]


def dominant_site(results):
    """The site behind more than half of the usable claims, when there are at least three."""
    hosts = [urllib.parse.urlsplit(item["url"]).hostname for item in results if item["status"] != "INVALID"]
    top = max(set(hosts), key=hosts.count, default=None)
    return (top, hosts.count(top), len(hosts)) if len(hosts) >= 3 and hosts.count(top) * 2 > len(hosts) else None


def plain(text):
    """One line without control characters, so that page or ledger text cannot imitate this tool's output."""
    return " ".join("".join(char if char.isprintable() else " " for char in text).split())


def print_report(results):
    counts = {}
    for item in results:
        counts[item["status"]] = counts.get(item["status"], 0) + 1
        print(f"{item['status']}: line {item['line']} {plain(item['url'])}" + (f" ({plain(item['detail'])})" if item["detail"] else ""))
        if item["status"] != "VERIFIED":
            print(f"  claim: {plain(item['claim'])[:160]}")
            print(f"  next: {NEXT_STEP[item['status']]}")
        if item["missing_numbers"] and item["status"] != "INVALID":
            print(f"  check: the claim says {', '.join(item['missing_numbers'])}, the quote does not")
    for group in shared_quotes(results):
        print(f"SAME TEXT on {', '.join(group)}: count as one source")
    dominant = dominant_site(results)
    if dominant:
        print("ONE SITE: {} supports {} of {} claims".format(*dominant))
    print("Total: " + ", ".join(f"{count} {status}" for status, count in sorted(counts.items())))
    print("VERIFIED means the words are on the page. Whether they support the claim is still your judgment.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("ledger", help="JSON Lines file, or - for standard input")
    parser.add_argument("--timeout", type=float, default=12, help="seconds to wait for each page (default 12)")
    parser.add_argument("--json", action="store_true", help="print results as JSON")
    args = parser.parse_args(argv)
    for stream in (sys.stdin, sys.stdout):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    try:
        text = sys.stdin.read() if args.ledger == "-" else Path(args.ledger).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as error:
        parser.error(f"cannot read the ledger: {error}")
    entries = load_ledger(text.splitlines())
    if not entries:
        parser.error("the ledger is empty")
    from rastreo_open import confirm_route  # imported here because rastreo_open builds on this module

    results = second_look(verify(entries, args.timeout), lambda url: confirm_route(url, args.timeout))
    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        print_report(results)
    statuses = {item["status"] for item in results}
    return 1 if statuses & FAILURES or "VERIFIED" not in statuses else 0


if __name__ == "__main__":
    sys.exit(main())
