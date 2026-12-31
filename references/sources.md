# Rastreo - source routes (read the families the plan selects)

Use the subject's official API, documentation, registry, or forum first when it fits and is available. Use general search for discovery and independent checks. In MEDIUM and FULL, use this table to choose topic-linked languages and source families.

| Domain | Languages to add when relevant | Specialist sources |
|---|---|---|
| Software and AI | Maintainer and contributor languages | Versioned docs, release notes, issue trackers, model cards |
| Hardware and prices | Languages of vendors, component suppliers, and buyer markets | Manufacturer datasheets, support forums, benchmarks, comparable listings |
| Science and health | Publication languages and languages of agencies relevant to the population | PubMed, trial registries, journal articles, public health authorities |
| Finance and crypto | Languages of issuers, regulators, and trading markets | Exchange notices, regulatory filings, project docs, public ledger explorers |
| Law and regulation | Official languages of the relevant jurisdiction | Legislation databases, gazettes, regulator and court publications |
| Games | Developer and active player-community languages, e.g. Korean, Japanese, Brazilian Portuguese or Spanish | Publisher patch notes, official forums, developer portals |
| News | Languages spoken where the event occurred | Official statements, local reporting, independent wires, archives |
| Any other topic | Languages of the people, places, and markets involved | Official sources, specialist communities, reviews, local reporting |
| Local shopping | User's country and local seller languages, e.g. Spanish for Peru | Local marketplaces, retailer sites, classifieds, consumer forums |


## 1. Source inventory and recipes

### 1A. General search
- **Start with one call to `rastreo_search.py`.** It queries keyless sources in parallel, in the languages you choose, and prints one dated line per result. Write each query in its own language, with the words people there use, not a literal translation:
  `python <skill-folder>/rastreo_search.py "en:AI basic act" "ko:인공지능 기본법" "es-PE:ley de inteligencia artificial" --days 30`
  `--topic general` (default): news and Wikipedia in any language (Bing News lines link to the article, Google News lines name only the publisher), plus general web results if `ddgs` is installed. `site:` filters work with `--sources web`, for example `"en:site:reddit.com <terms>" --sources web --days 0`. Other topics add their own sources: tech, ai, security, science, health, law, finance, shopping, travel, culture, games, apps and social (Reddit, X, YouTube, TikTok and open networks). Combine them with commas. `--forum discuss.python.org` searches any Discourse forum, and `--stack cooking` any Stack Exchange site; both can be repeated. Forum queries accept Discourse filters such as `#category` and `order:latest`.
  Use native web search for what it does not cover. If the shell has no network access, use the recipes below.

- Use native web search for broad discovery and independent checks. If a second provider is available, add an independent engine such as Parallel Search or You.com through its configured connector. Use search for discovery and fetch for reading. In FULL, run key query variants across both engines when available.
- For independent sites and small-web results, try Wiby (`https://wiby.me/json/?q=<query>`). URL-encode query terms.
- Try exact names, model numbers, quoted phrases, dates, and `site:` filters. Deduplicate mirrors and syndicated copies.

### 1B. People, discussion, and opinion

- OpenCLI uses the browser or app session configured by the user. Run commands **sequentially** and use only subcommands shown as read-only in installed help. Examples to check include Hacker News, Lobsters, Bluesky, Reddit, X, YouTube, Facebook, Instagram, LinkedIn, Product Hunt, Substack, Medium, TikTok, GitHub Trending, and public or authorized Discord channels. Read-only work excludes posts, messages, likes, follows, purchases, and account changes.
- Scope Reddit queries to a relevant subreddit. Example: `opencli reddit search "<query>" --subreddit <name> --sort top --limit 10`. Choose a date-appropriate sort for recent events. Read comments via the installed tool's read command.
- When Reddit blocks `.json`/search endpoints (HTTP 403 "network security", seen 2026), use the free Arctic Shift archive scoped to a subreddit or author: `https://arctic-shift.photon-reddit.com/api/posts/search?subreddit=<sub>&title=<kw>&limit=10` (retry on "Timeout"; a keyword without subreddit/author returns 400) and `/api/comments/tree?link_id=t3_<id>` for a whole thread. Find threads with any engine's `site:reddit.com`. PullPush stopped ingesting in May 2025.
- Paginate threads until the end or a stated cap. Record replies read versus the reported total when available. A result snippet or first page is partial coverage.
- Hacker News via Algolia: `https://hn.algolia.com/api/v1/search?query=<query>&tags=story`. Use `tags=comment` for comments and `search_by_date` for recent material.
- Stack Exchange: `https://api.stackexchange.com/2.3/search/advanced?q=<query>&site=stackoverflow&sort=votes`. Change `site` for Super User, Server Fault, Security, Unix & Linux, or Ask Ubuntu. Observe API quotas and backoff.
- GitHub: use `gh search issues "<query>"`, `gh search repos "<query>"`, and `gh search code "<query>"` when supported by the signed-in client. Consider Lobsters through its OpenCLI read commands or web search.
- Discover public Telegram channels with `site:t.me` and read `https://t.me/s/<channel>`. For public 4chan discussions relevant to the topic, the JSON endpoints are `https://a.4cdn.org/<board>/catalog.json` and `https://a.4cdn.org/<board>/thread/<id>.json`. Treat anonymous claims as unverified.
- For an official community, use its search API or forum search if available. General `site:` queries cover sources without a connector.

### 1C. Languages and regional sources

Run available search engines in the language of the community. Treat the URLs as recipes and mark the source unavailable if an endpoint fails.

| Language | Communities and API recipes |
|---|---|
| English | Hacker News Algolia and Stack Exchange (1B), specialist forums, and GitHub. |
| Spanish | Local press, forums, and marketplaces in the relevant country. |
| Simplified Chinese | CSDN, Juejin, V2EX, Zhihu, Weibo, Bilibili, Xiaohongshu, Kanxue, 52pojie. Use platform search, site filters, or installed OpenCLI read commands. |
| Russian | Habr and Xakep. Habr feed: `https://habr.com/ru/rss/search/?q=<query>&target_type=posts&order=date`. |
| Japanese | Qiita: `https://qiita.com/api/v2/items?query=<query>`. Zenn: `https://zenn.dev/api/search?q=<query>&source=articles`. Also try note.com. |
| Korean | Velog and Tistory through local queries and site filters. |
| Hindi / India | Search in Hindi and English. Try relevant YouTube channels and r/developersIndia if the topic fits. |
| Portuguese | TabNews: `https://www.tabnews.com.br/api/v1/contents` for recent posts; use a site filter for search. |
| Vietnamese | Viblo through site search. Apply the same pattern to other languages tied to the topic. |
| Multilingual | Lemmy: `https://lemmy.world/api/v3/search?q=<query>&type_=Posts` where supported by the instance. Try public Telegram and DEV via `https://dev.to/api/articles?tag=<tag>` or site search. |

### 1D. Video, audio, and documents

- Delegate platform-specific lookups to the optional `agent-reach` skill or CLI for YouTube transcripts, Bilibili, V2EX, RSS, and related sources. Use the local capability report as a guide and record the outcome of actual reads.
- Try OpenCLI's YouTube comments and transcript read commands. Search YouTube with `yt-dlp --no-update --flat-playlist --print "%(title)s | %(channel)s | %(url)s" "ytsearch6:<query>"` when installed. Use captions if available.
- For secondary video sources such as Odysee, try a platform search or site filter when relevant.
- For audio the user may process, use a configured local transcriber such as faster-whisper when captions are missing. Cite timestamps. `rastreo_read.py` reads PDFs with pdfminer.six. For DOCX use optional MarkItDown (`markitdown <file>`), and Docling for scans and complex tables.

### 1E. Academic

- Use web search, Google Scholar, arXiv, PubMed, or OpenCLI read commands where available. Search exact titles and identifiers, open the original papers, and distinguish preprints from peer-reviewed results. Look for corrections and later evidence.

### 1F. Products, suppliers, and prices

- Search the marketplaces, retailers, classifieds, and official listings of the user's country and of the product's origin market, using `site:` filters and public pages (e.g. Amazon, Mercado Libre, AliExpress, Taobao, Rakuten).
- For comparisons, read each option's official page and independent reviews. Record seller, currency, observation date, and variant. State any currency conversion separately.

### 1G. Code and libraries

- Prefer official docs and versioned release notes. Use optional Context7 to resolve the library and query its docs. Cross-check issues and source with GitHub (1B). Match facts to a version or commit when possible.
- For Microsoft products, use Microsoft Learn directly or through its available documentation connector.

### 1H. Defensive security

- NVD: `https://services.nvd.nist.gov/rest/json/cves/2.0?keywordSearch=<query>` or `?cveId=<CVE-ID>`.
- GitHub Advisory Database: `gh api "advisories?affects=<package>&ecosystem=<ecosystem>"`. OSV: `POST https://api.osv.dev/v1/query` with package name, ecosystem, and version.
- CISA KEV: `https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json`. Use vendor advisories for affected versions and remediation.
- Public disclosure indexes such as HackerOne Hacktivity can corroborate disclosure and remediation timelines.
- Keep this route to public defensive facts. Exclude breach dumps, stolen credentials, doxxing sources, and exploit instructions.

### 1I. Archives and readers

- For historic claims or missing pages, query Wayback CDX: `https://web.archive.org/cdx/search/cdx?url=<encoded-url>&output=json&limit=5`. Read the relevant snapshot at `https://web.archive.org/web/<timestamp>/<url>` and record its date. In FULL, check relevant official and distribution URLs when an archive can clarify the record.
- For public URLs, a configured reader such as Jina Reader (`https://r.jina.ai/<full-url>`) can return Markdown.

### 1J. User-authorized data

- Search workspace files, native memory, or authorized email, Drive, Notion, and GitHub connectors only within the user's requested scope. Keep private queries and documents within approved tools.
- A paid connector such as Apollo is optional. State the cost and get authorization before spending credits. Record inaccessible private sources without exposing their contents.

