"""Search public, keyless sources in several languages at once and print one short line per result.

Write each query in its own language, prefixed with a language code:
  rastreo_search.py "en:AI basic act" "ko:인공지능 기본법" "pt-BR:marco legal da IA" --days 30
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import html
import http.client
import json
import re
import sys
from threading import Lock
import time
import urllib.error
from urllib.parse import parse_qs, quote_plus, urlsplit
import xml.etree.ElementTree as ET

from rastreo_verify import fetch


WORKERS = 12
TITLE_CHARS = 140
MAX_WAIT = 12
DEVFORUM = Lock()  # the forum answers 429 to parallel searches
# Main news edition for each language; a region in the query (es-PE) replaces it.
EDITIONS = {
    "ar": "EG", "bn": "BD", "cs": "CZ", "da": "DK", "de": "DE", "el": "GR", "en": "US", "es": "MX", "fa": "IR", "fr": "FR",
    "he": "IL", "hi": "IN", "hu": "HU", "id": "ID", "it": "IT", "ja": "JP", "ko": "KR", "ms": "MY", "nl": "NL", "no": "NO",
    "pl": "PL", "pt": "BR", "ro": "RO", "ru": "RU", "sv": "SE", "sw": "KE", "ta": "IN", "th": "TH", "tl": "PH", "tr": "TR",
    "uk": "UA", "ur": "PK", "vi": "VN", "zh": "CN",
}


def news_url(query, language, region, days):
    recent = f" when:{days}d" if days else ""
    if language == "zh":
        locale, edition = ("zh-TW", "zh-Hant") if region in ("TW", "HK") else ("zh-CN", "zh-Hans")
    elif language == "es" and region != "ES":
        locale = edition = "es-419"
    else:
        locale = edition = language
    return f"https://news.google.com/rss/search?q={quote_plus(query + recent)}&hl={locale}&gl={region}&ceid={region}:{edition}"


def news_items(text):
    """Name the publisher only: the feed's own links are redirects that readers cannot follow."""
    for item in ET.fromstring(text).iter("item"):
        source = item.find("source")
        site = urlsplit(source.get("url") or "").hostname if source is not None else None
        yield item.findtext("title"), f"no article link, site:{site}" if site else item.findtext("link"), item.findtext("pubDate")


def bing_url(query, language, region):
    return f"https://www.bing.com/news/search?q={quote_plus(query)}&format=rss&setlang={language}&cc={region}"


def bing_items(text):
    """Bing wraps news links; the article's address is in the url parameter."""
    for item in ET.fromstring(text).iter("item"):
        link = item.findtext("link") or ""
        yield item.findtext("title"), parse_qs(urlsplit(link).query).get("url", [link])[0], item.findtext("pubDate")


def github_url(kind, query, days, field):
    since = f" {field}:>={datetime.now(timezone.utc) - timedelta(days=days):%Y-%m-%d}" if days else ""
    return f"https://api.github.com/search/{kind}?q={quote_plus(query + since)}&per_page=20"


def devforum_url(query, days, scope=""):
    after = f" after:{datetime.now(timezone.utc) - timedelta(days=days):%Y-%m-%d}" if days else ""
    return f"https://devforum.roblox.com/search.json?q={quote_plus(query + scope + after)}"


def devforum_items(text):
    for topic in json.loads(text).get("topics", []):
        yield topic["title"], f"https://devforum.roblox.com/t/{topic['id']}", topic["created_at"]


def rss_items(text):
    for item in ET.fromstring(text).iter("item"):
        yield item.findtext("title"), (item.findtext("link") or "").split("?")[0], item.findtext("pubDate")


def web_region(language, region):
    special = {"ko": "kr-kr", "ja": "jp-jp", "zh": "tw-tzh" if region in ("TW", "HK") else "cn-zh"}
    return special.get(language, f"{region.lower()}-{language}")


def web_search(query, days, limit, timeout):
    """General web search through the optional ddgs package."""
    language, region, words = query
    try:
        from ddgs import DDGS
    except ImportError:
        return [], "not installed (optional: pip install ddgs)"
    window = next((code for most, code in ((1, "d"), (7, "w"), (31, "m"), (366, "y")) if 0 < days <= most), None)
    try:
        found = DDGS(timeout=timeout).text(words, region=web_region(language, region), timelimit=window, max_results=limit)
    except Exception as error:  # the package raises its own types for blocks, timeouts and empty answers
        return [], f"unavailable ({clean(str(error))[:80]})"
    return [("undated", clean(x["title"]), x["href"]) for x in found[:limit]], f"{min(len(found), limit)} shown"


def crossref_date(item):
    parts = (item.get("published", {}).get("date-parts") or [[]])[0]
    return "-".join(f"{part:02d}" for part in parts if part)


# name: (languages it serves or None for all, URL builder, result reader)
SOURCES = {
    "web": (None, None, None),
    "bingnews": (None, lambda q, l, r, d: bing_url(q, l, r), bing_items),
    "news": (None, news_url, news_items),
    "wikipedia": (None, lambda q, l, r, d: f"https://{l}.wikipedia.org/w/api.php?action=query&list=search&srsearch={quote_plus(q)}&srlimit=10&format=json",
                  lambda t, l: ((x["title"], f"https://{l}.wikipedia.org/?curid={x['pageid']}", None) for x in json.loads(t)["query"]["search"])),
    "hackernews": ({"en"}, lambda q, l, r, d: f"https://hn.algolia.com/api/v1/search?query={quote_plus(q)}&tags=story&hitsPerPage=20" + (f"&numericFilters=created_at_i%3E{int(datetime.now(timezone.utc).timestamp()) - d * 86400}" if d else ""),
                   lambda t: ((f"{x['title']} ({x['points']} points)", f"https://news.ycombinator.com/item?id={x['objectID']}", x["created_at"]) for x in json.loads(t)["hits"])),
    "github": (None, lambda q, l, r, d: github_url("repositories", q, d, "pushed"),
               lambda t: ((f"{x['full_name']} ({x['stargazers_count']} stars) {x['description'] or ''}", x["html_url"], x["pushed_at"]) for x in json.loads(t)["items"])),
    "githubissues": ({"en"}, lambda q, l, r, d: github_url("issues", q + " is:issue", d, "updated"),
                     lambda t: ((f"[{x['state']}] {x['title']}", x["html_url"], x["updated_at"]) for x in json.loads(t)["items"])),
    "stackoverflow": ({"en"}, lambda q, l, r, d: f"https://api.stackexchange.com/2.3/search/advanced?q={quote_plus(q)}&site=stackoverflow&sort=relevance&pagesize=20",
                      lambda t: ((x["title"], x["link"], x["last_activity_date"]) for x in json.loads(t)["items"])),
    "bluesky": (None, lambda q, l, r, d: f"https://api.bsky.app/xrpc/app.bsky.feed.searchPosts?q={quote_plus(q)}&lang={l}&limit=20&sort=top",
                lambda t: ((x["record"]["text"], f"https://bsky.app/profile/{x['author']['handle']}/post/{x['uri'].rsplit('/', 1)[1]}", x["record"]["createdAt"]) for x in json.loads(t)["posts"])),
    "lemmy": ({"en", "de", "fr"}, lambda q, l, r, d: f"https://lemmy.world/api/v3/search?q={quote_plus(q)}&type_=Posts&sort=TopAll&limit=20",
              lambda t: ((x["post"]["name"], x["post"]["ap_id"], x["post"]["published"]) for x in json.loads(t)["posts"])),
    "v2ex": ({"zh"}, lambda q, l, r, d: f"https://www.sov2ex.com/api/search?q={quote_plus(q)}&size=20",
             lambda t: ((x["_source"]["title"], f"https://www.v2ex.com/t/{x['_source']['id']}", x["_source"]["created"]) for x in json.loads(t)["hits"])),
    "csdn": ({"zh"}, lambda q, l, r, d: f"https://so.csdn.net/api/v3/search?q={quote_plus(q)}&t=blog&p=1",
             lambda t: ((x["title"], x["url"].split("?")[0], x.get("create_time_str")) for x in json.loads(t)["result_vos"])),
    "juejin": ({"zh"}, lambda q, l, r, d: f"https://api.juejin.cn/search_api/v1/search?aid=2608&query={quote_plus(q)}&id_type=2&cursor=0&limit=20&search_type=0&sort_type=0",
               lambda t: ((x["result_model"]["article_info"]["title"], f"https://juejin.cn/post/{x['result_model']['article_id']}", int(x["result_model"]["article_info"]["ctime"])) for x in json.loads(t)["data"])),
    "habr": ({"ru"}, lambda q, l, r, d: f"https://habr.com/ru/rss/search/?q={quote_plus(q)}&target_type=posts&order=relevance", rss_items),
    "qiita": ({"ja"}, lambda q, l, r, d: f"https://qiita.com/api/v2/items?query={quote_plus(q)}&per_page=20",
              lambda t: ((x["title"], x["url"], x["created_at"]) for x in json.loads(t))),
    "zenn": ({"ja"}, lambda q, l, r, d: f"https://zenn.dev/api/search?q={quote_plus(q)}&source=articles",
             lambda t: ((x["title"], "https://zenn.dev" + x["path"], x["published_at"]) for x in json.loads(t)["articles"])),
    "crossref": (None, lambda q, l, r, d: f"https://api.crossref.org/works?query={quote_plus(q)}&rows=20&select=title,URL,published",
                 lambda t: (((x.get("title") or [""])[0], x["URL"], crossref_date(x)) for x in json.loads(t)["message"]["items"])),
    "europepmc": ({"en"}, lambda q, l, r, d: f"https://www.ebi.ac.uk/europepmc/webservices/rest/search?query={quote_plus(q)}&format=json&pageSize=20",
                  lambda t: ((x["title"], f"https://europepmc.org/article/{x['source']}/{x['id']}", x.get("firstPublicationDate")) for x in json.loads(t)["resultList"]["result"])),
    "robloxnews": ({"en"}, lambda q, l, r, d: devforum_url(q, d, " #updates:announcements order:latest"), devforum_items),
    "roblox": ({"en"}, lambda q, l, r, d: devforum_url(q, d), devforum_items),
}
TOPICS = {
    "general": ("web", "bingnews", "news", "wikipedia"),
    "tech": ("web", "bingnews", "news", "github", "githubissues", "hackernews", "stackoverflow", "lemmy", "bluesky", "v2ex", "csdn", "juejin", "habr", "qiita", "zenn"),
    "science": ("europepmc", "crossref", "wikipedia", "news"),
    "roblox": ("robloxnews", "roblox", "web", "bingnews"),
}


def parse_query(text):
    match = re.match(r"([a-z]{2})(?:-([A-Za-z]{2}))?:\s*(.+)", text, re.S)
    if not match:
        raise argparse.ArgumentTypeError(f'start with a language code, for example "en:{text}"')
    language, region, query = match.groups()
    return language, (region or EDITIONS.get(language, "US")).upper(), query.strip()


def parse_date(value):
    if not value:
        return None
    if isinstance(value, (int, float)):
        try:
            return datetime.fromtimestamp(value, timezone.utc)
        except (OSError, OverflowError, ValueError):
            return None
    try:
        found = datetime.fromisoformat(re.sub(r"\.\d+", "", value).replace("Z", "+00:00"))
    except ValueError:
        try:
            found = parsedate_to_datetime(value)
        except (TypeError, ValueError):
            return None
    return found if found.tzinfo else found.replace(tzinfo=timezone.utc)


def clean(title):
    text = re.sub(r"<[^>]+>", "", html.unescape(title or ""))
    text = " ".join("".join(char if char.isprintable() else " " for char in text).split())
    return text if len(text) <= TITLE_CHARS else text[:TITLE_CHARS - 3] + "..."


def fetch_politely(name, url, timeout, fetcher):
    """Query the forum one search at a time and, if it asks for a short wait, wait once."""
    if not name.startswith("roblox"):
        return fetcher(url, timeout)
    with DEVFORUM:
        try:
            return fetcher(url, timeout)
        except urllib.error.HTTPError as error:
            wait = (error.headers or {}).get("Retry-After") or ""
            if error.code != 429 or not wait.isdecimal() or int(wait) > MAX_WAIT:
                raise
            time.sleep(int(wait) + 1)
            return fetcher(url, timeout)


def search(name, query, days, limit, timeout, fetcher=fetch):
    """Return (results, note). A failing source never stops the others."""
    if name == "web":
        return web_search(query, days, limit, timeout)
    language, region, words = query
    _, build, read = SOURCES[name]
    try:
        _, text, _ = fetch_politely(name, build(words, language, region, days), timeout, fetcher)
        rows = list(read(text, language) if name == "wikipedia" else read(text))
    except urllib.error.HTTPError as error:
        return [], f"unavailable (HTTP {error.code})"
    except (OSError, http.client.HTTPException) as error:
        return [], f"unavailable ({getattr(error, 'reason', error)})"
    except (ValueError, KeyError, TypeError, IndexError, ET.ParseError) as error:
        return [], f"unavailable (unexpected answer: {type(error).__name__})"
    oldest = datetime.now(timezone.utc) - timedelta(days=days) if days else None
    results = []
    for title, url, raw_date in rows:
        date = parse_date(raw_date)
        if url and not (oldest and date and date < oldest):
            results.append((date.strftime("%Y-%m-%d") if date else "undated", clean(title), url))
    note = f"{min(len(results), limit)} shown of {len(results)}" if results else ("nothing in the window" if rows else "no results")
    return results[:limit], note


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("queries", nargs="+", type=parse_query, metavar="LANG:QUERY")
    parser.add_argument("--topic", choices=TOPICS, default="general", help="which group of sources to use (default general)")
    parser.add_argument("--sources", help="comma-separated names instead of a topic: " + ", ".join(SOURCES))
    parser.add_argument("--days", type=int, default=30, help="how far back to look; 0 means any date (default 30)")
    parser.add_argument("--limit", type=int, default=5, help="results per source and language (default 5)")
    parser.add_argument("--timeout", type=float, default=15)
    args = parser.parse_args(argv)
    names = args.sources.split(",") if args.sources else TOPICS[args.topic]
    unknown = [name for name in names if name not in SOURCES]
    if unknown:
        parser.error(f"unknown source: {', '.join(unknown)}")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    jobs = [(name, query) for query in args.queries for name in names if SOURCES[name][0] is None or query[0] in SOURCES[name][0]]
    if not jobs:
        parser.error("none of those sources serves the languages requested")
    with ThreadPoolExecutor(WORKERS) as pool:
        found = list(pool.map(lambda job: search(*job, args.days, args.limit, args.timeout), jobs))
    now = datetime.now().astimezone()
    print(f"Local time {now:%Y-%m-%d %H:%M %z}. Window: " + (f"since {now - timedelta(days=args.days):%Y-%m-%d}" if args.days else "any date"))
    seen = set()
    for (name, query), (results, note) in zip(jobs, found):
        print(f"\n[{query[0]}] {name}: {note}")
        for date, title, url in results:
            if (title, url) not in seen:
                seen.add((title, url))
                print(f"- {date} {title} | {url}")
    print("\nThese are leads. Open a page before relying on it. For lines without an article link, search the title.")
    return 0 if seen else 1


if __name__ == "__main__":
    sys.exit(main())
