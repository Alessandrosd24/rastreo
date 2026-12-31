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
import shutil
import subprocess
import sys
from threading import Lock, Semaphore
import time
import urllib.error
from urllib.parse import parse_qs, quote_plus, urlsplit
import xml.etree.ElementTree as ET

from rastreo_verify import fetch


WORKERS = 12
TITLE_CHARS = 140
MAX_WAIT = 12
FORUMS = Lock()  # Discourse forums answer 429 to parallel searches
WEB = Semaphore(3)
ENGINES = ("auto", "brave", "yahoo")  # each one fails now and then
YEAR = 366
X_EPOCH_MS = 1288834974657
# Networks without an open search of their own: found through general web search.
NETWORKS = {
    "reddit": "reddit.com", "x": "x.com", "tiktok": "tiktok.com", "instagram": "instagram.com", "facebook": "facebook.com",
    "linkedin": "linkedin.com", "telegram": "t.me", "threads": "threads.com", "pinterest": "pinterest.com", "quora": "quora.com",
    "medium": "medium.com", "substack": "substack.com", "xiaohongshu": "xiaohongshu.com", "zhihu": "zhihu.com", "weibo": "weibo.com", "bilibili": "bilibili.com",
}
YOUTUBE_WINDOWS = ((1, "EgIIAg=="), (7, "EgIIAw=="), (31, "EgIIBA=="), (YEAR, "EgIIBQ=="))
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
    # Bing's China edition answers with a web page instead of a feed.
    edition = "" if region == "CN" else f"&cc={region}"
    return f"https://www.bing.com/news/search?q={quote_plus(query)}&format=rss&setlang={language}{edition}"


def bing_items(text):
    """Bing wraps news links; the article's address is in the url parameter."""
    for item in ET.fromstring(text).iter("item"):
        link = item.findtext("link") or ""
        yield item.findtext("title"), parse_qs(urlsplit(link).query).get("url", [link])[0], item.findtext("pubDate")


def github_url(kind, query, days, field):
    since = f" {field}:>={datetime.now(timezone.utc) - timedelta(days=days):%Y-%m-%d}" if days else ""
    return f"https://api.github.com/search/{kind}?q={quote_plus(query + since)}&per_page=20"


def forum_source(host):
    """Any forum that runs Discourse, such as discuss.python.org or community.openai.com."""
    def url(query, language, region, days):
        after = f" after:{datetime.now(timezone.utc) - timedelta(days=days):%Y-%m-%d}" if days else ""
        return f"https://{host}/search.json?q={quote_plus(query + after)}"

    def items(text):
        for topic in json.loads(text).get("topics", []):
            yield topic["title"], f"https://{host}/t/{topic['id']}", topic["created_at"]
    return None, url, items


def stack_source(site):
    """Any Stack Exchange site, such as cooking, travel, law or superuser."""
    return (None, lambda q, l, r, d: f"https://api.stackexchange.com/2.3/search/advanced?q={quote_plus(q)}&site={site}&sort=relevance&pagesize=20",
            lambda t: ((x["title"], x["link"], x["last_activity_date"]) for x in json.loads(t)["items"]))


def nvd_url(query, days):
    """The NVD lists oldest first and accepts windows of up to 120 days."""
    now = datetime.now(timezone.utc)
    window = f"&pubStartDate={now - timedelta(days=days):%Y-%m-%dT00:00:00.000}&pubEndDate={now:%Y-%m-%dT23:59:59.000}" if 0 < days < 120 else ""
    return f"https://services.nvd.nist.gov/rest/json/cves/2.0?keywordSearch={quote_plus(query)}&resultsPerPage=50{window}"


def arxiv_items(text):
    atom = "{http://www.w3.org/2005/Atom}"
    for entry in ET.fromstring(text).iter(atom + "entry"):
        yield entry.findtext(atom + "title"), (entry.findtext(atom + "id") or "").replace("http://", "https://"), entry.findtext(atom + "published")


def trials(text):
    for study in json.loads(text)["studies"]:
        section = study["protocolSection"]
        number = section["identificationModule"]["nctId"]
        status = section["statusModule"]
        yield f"[{status['overallStatus']}] {section['identificationModule']['briefTitle']}", f"https://clinicaltrials.gov/study/{number}", status.get("lastUpdatePostDateStruct", {}).get("date")


def rss_items(text):
    for item in ET.fromstring(text).iter("item"):
        yield item.findtext("title"), (item.findtext("link") or "").split("?")[0], item.findtext("pubDate")


def web_region(language, region):
    special = {"ko": "kr-kr", "ja": "jp-jp", "zh": "tw-tzh" if region in ("TW", "HK") else "cn-zh"}
    return special.get(language, f"{region.lower()}-{language}")


def web_search(query, days, limit, timeout, site=""):
    """General web search through the optional ddgs package. Tries another engine when one gives nothing."""
    language, region, words = query
    try:
        from ddgs import DDGS
    except ImportError:
        return [], "not installed (optional: pip install ddgs)"
    oldest = f"{datetime.now(timezone.utc) - timedelta(days=days):%Y-%m-%d}" if site and days else ""
    if site:
        words, days = f"site:{site} {words}", days and max(days, YEAR)  # engines date these sites badly
    window = next((code for most, code in ((1, "d"), (7, "w"), (31, "m"), (YEAR, "y")) if 0 < days <= most), None)
    problem = "no results"
    for engine in ENGINES:
        try:
            with WEB:
                found = DDGS(timeout=timeout).text(words, region=web_region(language, region), timelimit=window, max_results=limit * 2, backend=engine)
        except Exception as error:  # the package raises its own types for blocks, timeouts and empty answers
            problem = clean(str(error))[:80]
            continue
        rows = [(post_date(x["href"]), clean(x["title"]), x["href"]) for x in found if not site or on_site(x["href"], site)]
        rows = [row for row in rows if row[0] >= oldest][:limit]  # "undated" sorts after any date
        if rows:
            return rows, f"{len(rows)} shown" + (", undated ones can be years old" if site and rows[-1][0] == "undated" else "")
    return [], f"unavailable ({problem})"


def post_date(url):
    """X and TikTok write the moment of publication inside the post's number."""
    match = re.match(r"https://(?:www\.)?(?:(x|twitter)\.com/\w+/status|tiktok\.com/@[\w.-]+/video)/(\d{15,20})\b", url)
    if not match:
        return "undated"
    number = int(match.group(2))
    seconds = ((number >> 22) + X_EPOCH_MS) / 1000 if match.group(1) else number >> 32
    return f"{datetime.fromtimestamp(seconds, timezone.utc):%Y-%m-%d}"


def on_site(url, site):
    host = urlsplit(url).hostname or ""
    return host == site or host.endswith("." + site)


def youtube_search(query, days, limit, timeout):
    """Search YouTube with the optional yt-dlp program."""
    program = shutil.which("yt-dlp")
    if not program:
        return [], "not installed (optional: pip install yt-dlp)"
    window = next((code for most, code in YOUTUBE_WINDOWS if 0 < days <= most), "")
    url = f"https://www.youtube.com/results?search_query={quote_plus(query[2])}&sp={quote_plus(window)}"
    command = [program, "--ignore-config", "--no-update", "--no-warnings", "--flat-playlist", "--playlist-items", f"1:{limit}", "--dump-json", "--", url]
    try:
        lines = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout * 2).stdout.splitlines()
        videos = [json.loads(line) for line in lines]
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        return [], f"unavailable ({type(error).__name__})"
    rows = [("undated", clean(f"{x.get('title')} ({x.get('channel')}, {x.get('view_count') or 0} views)"), x["url"]) for x in videos if "/watch" in x.get("url", "") or "/shorts/" in x.get("url", "")]
    return rows, f"{len(rows)} shown" if rows else "no results"


def crossref_date(item):
    parts = (item.get("published", {}).get("date-parts") or [[]])[0]
    return "-".join(f"{part:02d}" for part in parts if part)


# name: (languages it serves or None for all, URL builder, result reader)
SOURCES = {
    **dict.fromkeys(("web", "youtube", *NETWORKS), (None, None, None)),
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
    "arxiv": ({"en"}, lambda q, l, r, d: "https://export.arxiv.org/api/query?max_results=20&search_query=" + quote_plus(" AND ".join(f"all:{word}" for word in re.findall(r"\w+", q))), arxiv_items),
    "trials": ({"en"}, lambda q, l, r, d: f"https://clinicaltrials.gov/api/v2/studies?query.term={quote_plus(q)}&pageSize=20", trials),
    "cve": ({"en"}, lambda q, l, r, d: nvd_url(q, d),
            lambda t: ((f"{x['cve']['id']} {x['cve']['descriptions'][0]['value']}", f"https://nvd.nist.gov/vuln/detail/{x['cve']['id']}", x["cve"]["published"]) for x in reversed(json.loads(t)["vulnerabilities"]))),
    "usrules": ({"en"}, lambda q, l, r, d: f"https://www.federalregister.gov/api/v1/documents.json?conditions[term]={quote_plus(q)}&per_page=20&order=relevance",
                lambda t: ((f"[{x['type']}] {x['title']}", x["html_url"], x["publication_date"]) for x in json.loads(t).get("results", []))),
    "models": ({"en"}, lambda q, l, r, d: f"https://huggingface.co/api/models?search={quote_plus(q)}&sort=downloads&limit=20",
               lambda t: ((f"{x['id']} ({x.get('downloads', 0)} downloads)", f"https://huggingface.co/{x['id']}", x.get("createdAt")) for x in json.loads(t))),
    "books": (None, lambda q, l, r, d: f"https://openlibrary.org/search.json?q={quote_plus(q)}&limit=20",
              lambda t: ((f"{x['title']} - {', '.join(x.get('author_name', [])[:2])} ({x.get('first_publish_year', 'no year')})", "https://openlibrary.org" + x["key"], None) for x in json.loads(t)["docs"])),
    "archive": (None, lambda q, l, r, d: f"https://archive.org/advancedsearch.php?q={quote_plus(q)}&fl[]=identifier&fl[]=title&rows=20&output=json",
                lambda t: ((str(x.get("title")), f"https://archive.org/details/{x['identifier']}", None) for x in json.loads(t)["response"]["docs"])),
    "apps": (None, lambda q, l, r, d: f"https://itunes.apple.com/search?term={quote_plus(q)}&entity=software&limit=20&country={r}",
             lambda t: ((f"{x['trackName']} ({x.get('formattedPrice', 'no price')}, {x.get('averageUserRating', 0):.1f} stars, {x.get('userRatingCount', 0)} ratings)", x["trackViewUrl"].split("?")[0], x.get("currentVersionReleaseDate")) for x in json.loads(t)["results"])),
    "podcasts": (None, lambda q, l, r, d: f"https://itunes.apple.com/search?term={quote_plus(q)}&entity=podcast&limit=20&country={r}",
                 lambda t: ((x["collectionName"], x["collectionViewUrl"].split("?")[0], x.get("releaseDate")) for x in json.loads(t)["results"])),
    "steam": (None, lambda q, l, r, d: f"https://store.steampowered.com/api/storesearch/?term={quote_plus(q)}&cc={r}&l=english",
              lambda t: ((x["name"] + (f" ({x['price']['final'] / 100:.2f} {x['price']['currency']})" if x.get("price") else ""), f"https://store.steampowered.com/app/{x['id']}", None) for x in json.loads(t)["items"])),
    "travel": ({"de", "en", "es", "fr", "it", "ja", "pl", "pt", "ru", "zh"}, lambda q, l, r, d: f"https://{l}.wikivoyage.org/w/api.php?action=query&list=search&srsearch={quote_plus(q)}&srlimit=10&format=json",
               lambda t, l: ((x["title"], f"https://{l}.wikivoyage.org/?curid={x['pageid']}", None) for x in json.loads(t)["query"]["search"])),
}
TOPICS = {
    "general": ("web", "bingnews", "news", "wikipedia"),
    "tech": ("web", "bingnews", "news", "github", "githubissues", "hackernews", "stackoverflow", "lemmy", "bluesky", "v2ex", "csdn", "juejin", "habr", "qiita", "zenn", "reddit"),
    "social": ("reddit", "x", "youtube", "tiktok", "bluesky", "lemmy", "hackernews"),
    "ai": ("web", "bingnews", "github", "models", "arxiv", "hackernews", "reddit"),
    "security": ("web", "bingnews", "cve", "githubissues", "hackernews"),
    "science": ("web", "europepmc", "arxiv", "crossref", "wikipedia"),
    "health": ("web", "europepmc", "trials", "bingnews"),
    "law": ("web", "bingnews", "news", "usrules"),
    "games": ("web", "bingnews", "news", "steam", "reddit", "youtube"),
    "culture": ("web", "books", "archive", "podcasts", "wikipedia"),
    "travel": ("web", "bingnews", "travel", "wikipedia", "reddit"),
    "apps": ("web", "apps", "bingnews", "hackernews", "reddit"),
    "shopping": ("web", "bingnews", "reddit", "youtube"),
    "finance": ("web", "bingnews", "news"),
}
# Printed after the results, because agents rarely open a separate guide.
HINTS = {
    "social": "whole threads and replies, not only the first post; confirm facts from a network in an official source",
    "general": "the official site, a local outlet and a community in the language of the place involved",
    "tech": "official docs and release notes, the project's issues and changelog, --forum <its Discourse forum>",
    "ai": "the provider's docs, model card and changelog; independent benchmarks",
    "security": "the vendor's advisory, CISA KEV, the researcher's own write-up",
    "science": "the paper itself, its data, later replications and corrections",
    "health": "WHO, the national health authority, Cochrane reviews; check dose, sample size and population",
    "law": "the official gazette and the regulator of that country; check publication date and date in force",
    "games": "the publisher's patch notes and official forum; --forum works if it runs Discourse",
    "culture": "the library, museum or rights holder; first editions and dated reviews",
    "travel": "the government travel or immigration page, the operator's own site, recent traveller reports",
    "apps": "the developer's changelog and privacy page; recent low ratings",
    "shopping": "the maker's page, two local sellers with today's price, owners' complaints after months of use",
    "finance": "the filing, central bank or statistics office; check currency, period and units",
}


def parse_query(text):
    match = re.match(r"([a-z]{2})(?:-([A-Za-z]{2}))?:\s*(.+)", text, re.S)
    if not match:
        raise argparse.ArgumentTypeError(f'start with a language code, for example "en:{text}"')
    language, region, query = match.groups()
    return language, (region or EDITIONS.get(language, "US")).upper(), query.strip()


def site_name(text):
    if not re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)*", text):
        raise argparse.ArgumentTypeError("write only the host or site name, without https:// or a path")
    return text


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
    """Query the forum one search at a time and, if it asks for a short wait, wait once. When GitHub refuses
    more anonymous searches, ask again through the user's own gh program, which has a higher limit."""
    if name in ("github", "githubissues"):
        try:
            return fetcher(url, timeout)
        except urllib.error.HTTPError as error:
            if error.code not in (403, 429) or not shutil.which("gh"):
                raise
            answer = subprocess.run(["gh", "api", url], stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout)
            if answer.returncode:
                raise
            return "application/json", answer.stdout.decode("utf-8", "replace"), ""
    if not name.startswith("forum "):
        return fetcher(url, timeout)
    with FORUMS:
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
    if name == "youtube":
        return youtube_search(query, days, limit, timeout)
    if name in NETWORKS or name.startswith("site "):
        return web_search(query, days, limit, timeout, NETWORKS.get(name) or name[5:])
    language, region, words = query
    _, build, read = SOURCES[name]
    try:
        _, text, _ = fetch_politely(name, build(words, language, region, days), timeout, fetcher)
        rows = list(read(text, language) if name in ("wikipedia", "travel") else read(text))
    except urllib.error.HTTPError as error:
        return [], f"unavailable (HTTP {error.code})"
    except (OSError, http.client.HTTPException) as error:
        return [], f"unavailable ({getattr(error, 'reason', error)})"
    except (ValueError, KeyError, TypeError, IndexError, AttributeError, ET.ParseError) as error:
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
    parser.add_argument("--topic", default="general", help="one or more groups of sources, comma-separated: " + ", ".join(TOPICS))
    parser.add_argument("--forum", action="append", default=[], type=site_name, metavar="HOST", help="also search a Discourse forum, for example discuss.python.org; repeatable")
    parser.add_argument("--stack", action="append", default=[], type=site_name, metavar="SITE", help="also search a Stack Exchange site, for example cooking or law; repeatable")
    parser.add_argument("--site", action="append", default=[], type=site_name, metavar="HOST", help="also search one site through general web search; repeatable")
    parser.add_argument("--sources", help="comma-separated names instead of a topic: " + ", ".join(SOURCES))
    parser.add_argument("--days", type=int, default=30, help="how far back to look; 0 means any date (default 30)")
    parser.add_argument("--limit", type=int, default=5, help="results per source and language (default 5)")
    parser.add_argument("--timeout", type=float, default=15)
    args = parser.parse_args(argv)
    topics = args.topic.split(",")
    unknown = [topic for topic in topics if topic not in TOPICS]
    if unknown:
        parser.error(f"unknown topic: {', '.join(unknown)}; use {', '.join(TOPICS)}")
    names = args.sources.split(",") if args.sources else list(dict.fromkeys(name for topic in topics for name in TOPICS[topic]))
    unknown = [name for name in names if name not in SOURCES]
    if unknown:
        parser.error(f"unknown source: {', '.join(unknown)}")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    SOURCES.update({f"forum {host}": forum_source(host) for host in args.forum})
    SOURCES.update({f"stack {site}": stack_source(site) for site in args.stack})
    SOURCES.update({f"site {host}": (None, None, None) for host in args.site})
    names = [*names, *(f"site {host}" for host in args.site), *(f"forum {host}" for host in args.forum), *(f"stack {site}" for site in args.stack)]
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
    if not args.sources:
        for topic in topics:
            print(f"Still to check for {topic}: {HINTS[topic]}.")
    return 0 if seen else 1


if __name__ == "__main__":
    sys.exit(main())
