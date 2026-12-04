"""Print the research start time and verified date-filter recipes."""

import argparse
import json
import locale
import os
import platform
import re
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


SOURCES = (
    ("Google", "https://support.google.com/websearch/answer/2466433?hl=en"),
    ("Bing", "https://www.microsoft.com/en-us/bing/features/web-search/"),
    ("Hacker News", "https://hn.algolia.com/api"),
    ("Reddit", "https://support.reddithelp.com/hc/en-us/articles/19695706914196-What-filters-and-sorts-are-available"),
    ("GitHub", "https://docs.github.com/en/search-github/getting-started-with-searching-on-github/understanding-the-search-syntax"),
    ("Qiita", "https://qiita.com/api/v2/docs#get-apiv2items"),
    ("YouTube", "https://developers.google.com/youtube/data/reference/rest/v3/search/list"),
    ("arXiv", "https://info.arxiv.org/help/api/user-manual.html#51-details-of-query-construction"),
    ("X", "https://help.x.com/en/using-x/advanced-xpro-features"),
)


def _epoch(value):
    return int(value.astimezone(timezone.utc).timestamp())


def _arxiv_minute(value):
    return value.astimezone(timezone.utc).strftime("%Y%m%d%H%M")


def _utc_z(value):
    return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _time_zone(name, parser):
    if not name:
        return None
    if name.upper() == "UTC":
        return timezone.utc
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError) as error:
        parser.error(f"unknown or unavailable IANA time zone {name!r}: {error}")


def _clean_setting(value, limit):
    return value.strip() if isinstance(value, str) and 0 < len(value.strip()) <= limit and not any(ord(char) < 32 for char in value) else None


def _locale_parts(value):
    if not value or value in ("C", "POSIX"):
        return None, None
    tag = value.split(".", 1)[0].split("@", 1)[0].replace("_", "-")
    parts = tag.split("-")
    country = next((part.upper() for part in parts[1:] if re.fullmatch(r"[A-Za-z]{2}", part)), None)
    language = "-".join(parts).lower()
    if len(parts) > 1 and re.fullmatch(r"[A-Za-z]{2}|[0-9]{3}", parts[1]):
        language = f"{parts[0].lower()}-{parts[1].upper()}"
    return country, language


def _local_zone_name(zone):
    if getattr(zone, "key", None):
        return zone.key
    name = os.environ.get("TZ")
    if name:
        return name.lstrip(":")
    if platform.system() == "Windows":
        try:
            result = subprocess.run(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", "[TimeZoneInfo]::Local.Id"],
                capture_output=True, text=True, timeout=3, check=False,
            )
            if result.returncode == 0 and result.stdout.strip():
                return result.stdout.strip()
        except (OSError, subprocess.TimeoutExpired):
            pass
    if platform.system() != "Windows":
        try:
            resolved = Path("/etc/localtime").resolve()
            marker = "zoneinfo"
            if marker in resolved.parts:
                return "/".join(resolved.parts[resolved.parts.index(marker) + 1:])
        except OSError:
            pass
        try:
            return Path("/etc/timezone").read_text(encoding="utf-8").strip()
        except OSError:
            pass
    return None


def _zone_countries(zone_name):
    if not zone_name:
        return set()
    for table in (Path("/usr/share/zoneinfo/zone1970.tab"), Path("/usr/share/zoneinfo/zone.tab")):
        try:
            for line in table.read_text(encoding="utf-8", errors="replace").splitlines():
                if line and not line.startswith("#"):
                    fields = line.split("\t")
                    if len(fields) >= 3 and fields[2] == zone_name:
                        return set(fields[0].split(","))
        except OSError:
            pass
    return set()


def _os_location():
    country_signals = []
    language = None
    if platform.system() == "Windows":
        try:
            import winreg

            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\International\Geo") as key:
                region = _clean_setting(winreg.QueryValueEx(key, "Name")[0], 3)
                if region and re.fullmatch(r"[A-Za-z]{2}", region):
                    country_signals.append(region.upper())
        except (ImportError, OSError):
            pass
        try:
            result = subprocess.run(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                 "(Get-UICulture).Name + '|' + [Globalization.RegionInfo]::CurrentRegion.TwoLetterISORegionName"],
                capture_output=True, text=True, timeout=3, check=False,
            )
            parts = result.stdout.strip().split("|", 1)
            if result.returncode == 0 and len(parts) == 2:
                language = _locale_parts(parts[0])[1]
                region = parts[1].strip().upper()
                if re.fullmatch(r"[A-Z]{2}", region):
                    country_signals.append(region)
        except (OSError, subprocess.TimeoutExpired):
            pass

    locale_value = os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG")
    if not locale_value:
        try:
            locale_value = locale.getlocale()[0]
        except (ValueError, TypeError):
            locale_value = None
    locale_country, locale_language = _locale_parts(locale_value)
    zone_name = _local_zone_name(None)
    zone_countries = _zone_countries(zone_name)
    if locale_country:
        country_signals.append(locale_country)
    if zone_countries:
        if country_signals and not any(signal in zone_countries for signal in country_signals):
            return None, language or locale_language, locale_value, True
    if not language:
        language = locale_language
    signals = set(country_signals)
    return (next(iter(signals)) if len(signals) == 1 else None, language, locale_value, len(signals) > 1)


def _user_context():
    config_path = Path.home() / ".rastreo.json"
    config_country = config_language = None
    try:
        data = json.loads(config_path.read_text(encoding="utf-8-sig"))
        if not isinstance(data, dict):
            raise ValueError("root must be an object")
        config_country = _clean_setting(data.get("country"), 80)
        config_language = _clean_setting(data.get("language"), 40)
        if config_country and not re.fullmatch(r"[A-Za-z]{2}", config_country):
            print('Config note: ~/.rastreo.json country must be a two-letter country code; ignoring it.')
            config_country = None
        elif config_country:
            config_country = config_country.upper()
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as error:
        if config_path.exists():
            print(f"Config note: could not use ~/.rastreo.json ({error}); using OS locale signals.")

    country, language, locale_value, conflict = _os_location()
    zone_name = _local_zone_name(None) or str(datetime.now().astimezone().tzinfo)
    zone_countries = _zone_countries(zone_name)
    if config_country or config_language:
        return (config_country or country, config_language or language, "high" if config_country else "medium" if country else "low",
                f"~/.rastreo.json (configured values take precedence); OS locale {locale_value or 'unavailable'}; local timezone {zone_name} corroborates {','.join(sorted(zone_countries)) if zone_countries else 'no country (context only)'}")
    if conflict:
        return None, language, "low", f"conflicting OS country signals; locale {locale_value or 'unavailable'}; timezone {zone_name}"
    return country, language, "medium" if country else "low", f"OS region/locale ({locale_value or 'locale unavailable'}); local timezone {zone_name} corroborates {','.join(sorted(zone_countries)) if zone_countries else 'no country (context only)'}"


def main(argv=None):
    parser = argparse.ArgumentParser(description="Show the local research clock and date filters.")
    window = parser.add_mutually_exclusive_group()
    window.add_argument("--days", type=int, metavar="N", help="rolling window length (default: 30 days)")
    window.add_argument("--unlimited", action="store_true", help="disable date filters for historical research")
    parser.add_argument("--timezone", metavar="IANA", help="use an explicit IANA time zone, such as UTC or America/New_York")
    args = parser.parse_args(argv)

    if args.days is not None and args.days < 1:
        parser.error("--days must be a positive integer")
    if args.days is not None and args.days > 700000:
        parser.error("--days is too large for the supported datetime range")

    zone = _time_zone(args.timezone, parser)
    end = datetime.now(zone) if zone else datetime.now().astimezone()
    start_utc = end.astimezone(timezone.utc) - timedelta(days=args.days or 30)
    start = start_utc.astimezone(zone) if zone else start_utc.astimezone()
    zone_name = getattr(zone, "key", None) or ("UTC" if zone is timezone.utc else _local_zone_name(None) or str(end.tzinfo))
    country, language, confidence, provenance = _user_context()
    print(f"Research start: {end.isoformat(timespec='seconds')} ({zone_name})")
    print(f"Country: {country or 'unknown'} (confidence: {confidence}); language: {language or 'unknown'}; source: {provenance}")
    if confidence == "low":
        print('Country is ambiguous or unavailable: ask the user once, then offer to save {"country":"XX","language":"xx"} in ~/.rastreo.json.')
    if args.unlimited:
        print("Window: unlimited (historical research; omit date filters).")
        return 0

    print(f"Window: {start.isoformat(timespec='seconds')} through {end.isoformat(timespec='seconds')} ({args.days or 30} rolling days).")
    print("Date-only filters and relative presets may over-include; check each source's timestamp.")
    print("Filters (replace QUERY with the topic):")
    for name, url in SOURCES:
        print(f"\n{name} [{url}]")

        if name == "Google":
            after = (start.date() - timedelta(days=1)).strftime("%Y/%m/%d")
            before = (end.date() + timedelta(days=1)).strftime("%Y/%m/%d")
            print(f"  QUERY after:{after} before:{before} (date-level; inspect timestamps)")
        elif name == "Bing":
            print("  Search QUERY; use the date filter in Bing's results UI when shown, then inspect timestamps.")
        elif name == "Hacker News":
            filters = f"created_at_i>={_epoch(start)},created_at_i<={_epoch(end)}"
            print(f"  https://hn.algolia.com/api/v1/search_by_date?{urlencode({'query': 'QUERY', 'numericFilters': filters})}")
        elif name == "Reddit":
            if (args.days or 30) == 30:
                print("  Search QUERY; set the official time filter to Past month, then inspect timestamps (preset is approximate).")
            else:
                print("  Search QUERY; set the official time filter to All time, then retain posts inside this window.")
        elif name == "GitHub":
            print(f"  Issues/PRs: QUERY created:>={_utc_z(start)} created:<={_utc_z(end)}")
            print(f"  Repositories: QUERY pushed:>={_utc_z(start)} pushed:<={_utc_z(end)}")
        elif name == "Qiita":
            lower = (start.date() - timedelta(days=1)).isoformat()
            upper = (end.date() + timedelta(days=1)).isoformat()
            query = f"QUERY created:>={lower} created:<={upper}"
            print(f"  https://qiita.com/api/v2/items?{urlencode({'query': query})} (date-level; inspect timestamps)")
        elif name == "YouTube":
            print(f"  API search.list: q=QUERY&publishedAfter={_utc_z(start)}&publishedBefore={_utc_z(end)}")
        elif name == "arXiv":
            query = f"all:QUERY AND submittedDate:[{_arxiv_minute(start)} TO {_arxiv_minute(end)}]"
            print(f"  https://export.arxiv.org/api/query?{urlencode({'search_query': query})} (UTC, minute precision)")
        elif name == "X":
            lower = (start.date() - timedelta(days=1)).isoformat()
            upper = (end.date() + timedelta(days=1)).isoformat()
            print(f"  QUERY since:{lower} until:{upper} (date-level; includes extra dates; inspect timestamps)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
