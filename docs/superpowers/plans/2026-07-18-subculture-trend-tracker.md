# Subculture Trend Tracker (nanodesu) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the `nanodesu` repo's automated pipeline that fetches anime/game news + AniList trending data + Japan magazine/collab-cafe info, computes mention-count trending rankings (7d/30d windows) for Global and Japan, and renders README.md + reports/*.md, wired to a GitHub Actions cron.

**Architecture:** A linear Python pipeline (`fetch_all` → `extract_mentions` → `rank_trends` → `build_events` → `render_reports`), each stage reading/writing dated JSON under `data/`, so every stage is independently testable and re-runnable without hitting live sources. GitHub Actions runs the pipeline Mon/Wed/Fri and commits only if output actually changed.

**Tech Stack:** Python 3.12, `feedparser` (RSS/Atom/RDF), `requests` (HTTP + AniList GraphQL), `beautifulsoup4` (HTML scraping), `PyYAML` (config), `pytest` (tests). No web framework, no database — flat JSON files versioned in git.

## Global Constraints

- Every HTTP request uses a descriptive custom `User-Agent` (`nanodesu-tracker/1.0 ...`) — never a generic/blank UA or one that self-identifies as a known AI bot (several sources block `ClaudeBot`/`GPTBot` by name in robots.txt).
- Every per-source fetch in the orchestrator (`fetch_all.py`) is wrapped in `try/except` — one dead source must never crash the whole run.
- All dates in JSON payloads are ISO `YYYY-MM-DD` strings (or full ISO 8601 timestamps for `generated_at`/`fetched_at` fields) — never locale-formatted strings.
- All file writes use `encoding="utf-8"` and `ensure_ascii=False` (the data is full of Japanese text).
- Sources confirmed dead/blocked during design research (Crunchyroll, Siliconera, GamesIndustry.biz, niconico, Comic Natalie, Famitsu RSS, Walkerplus, コラボカフェ本舗, Dengeki Online sitemap) are **not** included in this iteration's `config/sources.yaml` — do not add stub entries for them.
- Repo root is `D:/Github/nanodesu`. It is already a git repo with one commit (the design spec). Do not force-push or rewrite history.

---

## Deviations from the approved spec (found during implementation planning)

While preparing this plan, live HTML for the candidate scrape targets was fetched and inspected directly (not just described secondhand). Two adjustments from the spec's source list, made for concrete engineering reasons:

1. **Walkerplus and コラボカフェ本舗 dropped from this iteration.** Walkerplus has no stable, discoverable category URL for anime/collab events (its nav only exposes date-based and ad-hoc keyword search pages, no clean `/genre/anime/` path) — anything written against it now would be guesswork, not a tested scraper. コラボカフェ本舗's URL wasn't independently verified this session. コラボカフェ.com alone is well-structured and sufcient for MVP; the other two are documented here as future additions once someone verifies their live structure.
2. **Convention dates (Comiket/AnimeJapan/Jump Festa) become a small manually-maintained `config/conventions.yaml` instead of bespoke HTML scrapers.** Each site announces dates in a different one-off way (meta-tag text, hero image alt text) that changes yearly — a scraper here would be brittle regex-per-site for a fact that changes once or twice a year. A hand-maintained YAML file is more honest and just as useful; `build_events.py` merges it with the scraped collab-cafe events.
3. **Dengeki Online (電撃オンライン) dropped from this iteration.** Its only feed-like mechanism is an XML sitemap of URLs with no titles/dates inline — using it would require a second fetch per URL just to get a title, which is a much heavier crawl than every other source for one outlet. Documented here as a future addition (e.g. via its sitemap + per-article fetch) rather than half-implemented now.

Everything else in the spec (regions, cadence, event calendar, mention-based trending with 7d/30d windows, AniList pass-through, README/Alice design) is unchanged.

---

## Task 1: Repo scaffolding

**Files:**
- Create: `requirements.txt`
- Create: `requirements-dev.txt`
- Create: `pytest.ini`
- Create: `.gitignore`
- Create: `scripts/__init__.py`
- Create: `scripts/fetch/__init__.py`
- Create: `assets/alice_face.png` (copy of `face.png`)
- Create: `assets/alice_upper.png` (copy of `upper.png`)
- Create: `assets/alice_fullbody.png` (copy of `fullbody.png`)
- Test: `tests/test_scaffolding.py`

**Interfaces:**
- Produces: importable `scripts` and `scripts.fetch` packages that every later task's modules live in.

- [ ] **Step 1: Create directories and empty package markers**

```bash
cd "D:/Github/nanodesu"
mkdir -p scripts/fetch tests/fixtures config data/raw data/trends data/events data/mentions reports assets
touch scripts/__init__.py scripts/fetch/__init__.py
```

- [ ] **Step 2: Write `requirements.txt` and `requirements-dev.txt`**

`requirements.txt`:
```
feedparser>=6.0.11
requests>=2.31.0
beautifulsoup4>=4.12.3
PyYAML>=6.0.1
```

`requirements-dev.txt`:
```
-r requirements.txt
pytest>=8.0.0
```

- [ ] **Step 3: Write `pytest.ini`**

```ini
[pytest]
pythonpath = .
testpaths = tests
```

- [ ] **Step 4: Write `.gitignore`**

```
__pycache__/
*.pyc
.pytest_cache/
*.egg-info/
```

- [ ] **Step 5: Copy Alice's character images into `assets/`**

```bash
cd "D:/Github/nanodesu"
cp face.png assets/alice_face.png
cp upper.png assets/alice_upper.png
cp fullbody.png assets/alice_fullbody.png
```

- [ ] **Step 6: Install dependencies**

```bash
cd "D:/Github/nanodesu"
python -m venv .venv
.venv/Scripts/pip install -r requirements-dev.txt
```

Expected: install completes with no errors. (On this Windows environment `.venv/Scripts/python` and `.venv/Scripts/pytest` are the executables to use in every later step — substitute `.venv/bin/...` if run on macOS/Linux.)

- [ ] **Step 7: Write the scaffolding smoke test**

```python
# tests/test_scaffolding.py
import importlib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_scripts_package_importable():
    module = importlib.import_module("scripts")
    assert module is not None


def test_fetch_subpackage_importable():
    module = importlib.import_module("scripts.fetch")
    assert module is not None


def test_alice_assets_present():
    for name in ("alice_face.png", "alice_upper.png", "alice_fullbody.png"):
        assert (REPO_ROOT / "assets" / name).exists(), f"missing {name}"
        assert (REPO_ROOT / "assets" / name).stat().st_size > 0
```

- [ ] **Step 8: Run the test to verify it passes**

Run: `.venv/Scripts/pytest tests/test_scaffolding.py -v`
Expected: 3 passed

- [ ] **Step 9: Commit**

```bash
cd "D:/Github/nanodesu"
git add requirements.txt requirements-dev.txt pytest.ini .gitignore scripts assets tests/test_scaffolding.py tests/fixtures config data reports .venv
git reset .venv 2>/dev/null
git add requirements.txt requirements-dev.txt pytest.ini .gitignore scripts assets tests/test_scaffolding.py
git commit -m "chore: scaffold repo structure, deps, and Alice's asset images"
```

---

## Task 2: `scripts/fetch/common.py` — shared HTTP fetch with retry

**Files:**
- Create: `scripts/fetch/common.py`
- Test: `tests/test_fetch_common.py`

**Interfaces:**
- Produces: `DEFAULT_USER_AGENT: str`, `class FetchError(Exception)`, `fetch_url(url: str, headers: dict | None = None, timeout: int = 15, max_retries: int = 3, backoff_seconds: float = 0) -> str`
- Consumes: `requests` (external library)

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_fetch_common.py
from unittest.mock import patch, MagicMock
import requests
import pytest

from scripts.fetch.common import fetch_url, FetchError, DEFAULT_USER_AGENT


def _mock_response(text, status_ok=True):
    resp = MagicMock()
    resp.text = text
    if status_ok:
        resp.raise_for_status = MagicMock()
    else:
        resp.raise_for_status = MagicMock(side_effect=requests.HTTPError("500"))
    return resp


@patch("scripts.fetch.common.requests.get")
def test_fetch_url_returns_text_on_success(mock_get):
    mock_get.return_value = _mock_response("hello world")
    result = fetch_url("https://example.com/feed")
    assert result == "hello world"


@patch("scripts.fetch.common.requests.get")
def test_fetch_url_sends_default_user_agent(mock_get):
    mock_get.return_value = _mock_response("ok")
    fetch_url("https://example.com/feed")
    _, kwargs = mock_get.call_args
    assert kwargs["headers"]["User-Agent"] == DEFAULT_USER_AGENT


@patch("scripts.fetch.common.requests.get")
def test_fetch_url_merges_extra_headers(mock_get):
    mock_get.return_value = _mock_response("ok")
    fetch_url("https://example.com/feed", headers={"Accept": "application/xml"})
    _, kwargs = mock_get.call_args
    assert kwargs["headers"]["Accept"] == "application/xml"
    assert kwargs["headers"]["User-Agent"] == DEFAULT_USER_AGENT


@patch("scripts.fetch.common.requests.get")
def test_fetch_url_retries_then_succeeds(mock_get):
    mock_get.side_effect = [
        requests.ConnectionError("boom"),
        _mock_response("recovered"),
    ]
    result = fetch_url("https://example.com/feed", max_retries=3, backoff_seconds=0)
    assert result == "recovered"
    assert mock_get.call_count == 2


@patch("scripts.fetch.common.requests.get")
def test_fetch_url_raises_fetch_error_after_exhausting_retries(mock_get):
    mock_get.side_effect = requests.ConnectionError("boom")
    with pytest.raises(FetchError):
        fetch_url("https://example.com/feed", max_retries=2, backoff_seconds=0)
    assert mock_get.call_count == 2
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv/Scripts/pytest tests/test_fetch_common.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'scripts.fetch.common'`

- [ ] **Step 3: Implement `scripts/fetch/common.py`**

```python
# scripts/fetch/common.py
import time

import requests

DEFAULT_USER_AGENT = (
    "nanodesu-tracker/1.0 (+https://github.com/nanodesu; "
    "subculture trend digest, contact via repo issues)"
)


class FetchError(Exception):
    """Raised when a URL could not be fetched after all retries."""


def fetch_url(url, headers=None, timeout=15, max_retries=3, backoff_seconds=5):
    merged_headers = {"User-Agent": DEFAULT_USER_AGENT}
    if headers:
        merged_headers.update(headers)

    last_error = None
    for attempt in range(1, max_retries + 1):
        try:
            response = requests.get(url, headers=merged_headers, timeout=timeout)
            response.raise_for_status()
            return response.text
        except requests.RequestException as exc:
            last_error = exc
            if attempt < max_retries:
                time.sleep(backoff_seconds)

    raise FetchError(f"failed to fetch {url} after {max_retries} attempts: {last_error}")
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/Scripts/pytest tests/test_fetch_common.py -v`
Expected: 5 passed

- [ ] **Step 5: Commit**

```bash
cd "D:/Github/nanodesu"
git add scripts/fetch/common.py tests/test_fetch_common.py
git commit -m "feat: add retrying HTTP fetch helper with a descriptive User-Agent"
```

---

## Task 3: `scripts/fetch/rss.py` — generic RSS/Atom/RDF fetcher

**Files:**
- Create: `scripts/fetch/rss.py`
- Test: `tests/test_fetch_rss.py`

**Interfaces:**
- Consumes: `scripts.fetch.common.fetch_url(url, headers=None) -> str`
- Produces: `parse_feed_text(text: str, source: str, region: str) -> list[dict]` where each dict is `{"title": str, "url": str, "published": str, "source": str, "region": str, "summary": str}`; `fetch_rss(url: str, source: str, region: str, extra_headers: dict | None = None) -> list[dict]`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_fetch_rss.py
from unittest.mock import patch

from scripts.fetch.rss import parse_feed_text, fetch_rss

SAMPLE_RSS_2_0 = """<?xml version="1.0" encoding="utf-8" ?>
<rss version="2.0">
  <channel>
    <title>Anime News Network</title>
    <link>https://www.animenewsnetwork.com/</link>
    <item>
      <title>Jump Magazine Apologizes to Fans Unable to Buy Issue With Blue Box Finale, One Piece Card</title>
      <link>https://www.animenewsnetwork.com/interest/2026-07-17/jump-magazine-apologizes/.239691</link>
      <description>Apologies come after issue sells out in stores</description>
      <pubDate>Fri, 17 Jul 2026 23:59:00 -0400</pubDate>
      <category>Manga</category>
    </item>
    <item>
      <title>An Older Eri Thanks Her Heroes in My Hero Academia Short</title>
      <link>https://www.animenewsnetwork.com/conv/eri-short/.239690</link>
      <description>A new short debuts</description>
      <pubDate>Fri, 17 Jul 2026 20:00:00 -0400</pubDate>
    </item>
  </channel>
</rss>
"""

SAMPLE_ATOM = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>RPG Site</title>
  <entry>
    <title>Wuthering Waves Version 2.5 Detailed</title>
    <link href="https://rpgsite.net/news/wuwa-25" />
    <updated>2026-07-16T10:00:00Z</updated>
    <summary>New banners and a story chapter arrive.</summary>
  </entry>
</feed>
"""


def test_parse_feed_text_extracts_rss_2_0_items():
    items = parse_feed_text(SAMPLE_RSS_2_0, source="ann", region="global")
    assert len(items) == 2
    first = items[0]
    assert first["title"].startswith("Jump Magazine Apologizes")
    assert first["url"] == "https://www.animenewsnetwork.com/interest/2026-07-17/jump-magazine-apologizes/.239691"
    assert first["published"] == "2026-07-17"
    assert first["source"] == "ann"
    assert first["region"] == "global"
    assert "Apologies" in first["summary"]


def test_parse_feed_text_extracts_atom_items():
    items = parse_feed_text(SAMPLE_ATOM, source="rpgsite", region="global")
    assert len(items) == 1
    assert items[0]["title"] == "Wuthering Waves Version 2.5 Detailed"
    assert items[0]["url"] == "https://rpgsite.net/news/wuwa-25"
    assert items[0]["published"] == "2026-07-16"


def test_parse_feed_text_skips_entries_without_link():
    broken = SAMPLE_RSS_2_0.replace(
        "<link>https://www.animenewsnetwork.com/interest/2026-07-17/jump-magazine-apologizes/.239691</link>",
        "",
    )
    items = parse_feed_text(broken, source="ann", region="global")
    assert len(items) == 1


@patch("scripts.fetch.rss.fetch_url")
def test_fetch_rss_calls_fetch_url_and_parses(mock_fetch_url):
    mock_fetch_url.return_value = SAMPLE_RSS_2_0
    items = fetch_rss("https://www.animenewsnetwork.com/all/rss.xml", source="ann", region="global")
    assert len(items) == 2
    mock_fetch_url.assert_called_once()
    args, kwargs = mock_fetch_url.call_args
    assert args[0] == "https://www.animenewsnetwork.com/all/rss.xml"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv/Scripts/pytest tests/test_fetch_rss.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'scripts.fetch.rss'`

- [ ] **Step 3: Implement `scripts/fetch/rss.py`**

```python
# scripts/fetch/rss.py
from datetime import datetime, timezone

import feedparser

from scripts.fetch.common import fetch_url


def parse_feed_text(text, source, region):
    parsed = feedparser.parse(text)
    items = []
    for entry in parsed.entries:
        title = entry.get("title", "").strip()
        link = entry.get("link", "").strip()
        if not title or not link:
            continue

        published = ""
        time_struct = entry.get("published_parsed") or entry.get("updated_parsed")
        if time_struct:
            published = datetime(*time_struct[:6], tzinfo=timezone.utc).strftime("%Y-%m-%d")

        items.append(
            {
                "title": title,
                "url": link,
                "published": published,
                "source": source,
                "region": region,
                "summary": entry.get("summary", "").strip(),
            }
        )
    return items


def fetch_rss(url, source, region, extra_headers=None):
    text = fetch_url(url, headers=extra_headers)
    return parse_feed_text(text, source, region)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/Scripts/pytest tests/test_fetch_rss.py -v`
Expected: 4 passed

- [ ] **Step 5: Commit**

```bash
cd "D:/Github/nanodesu"
git add scripts/fetch/rss.py tests/test_fetch_rss.py
git commit -m "feat: add generic RSS/Atom/RDF feed fetcher"
```

---

## Task 4: `scripts/fetch/anilist.py` — AniList trending GraphQL fetcher

**Files:**
- Create: `scripts/fetch/anilist.py`
- Create: `tests/fixtures/anilist_trending_sample.json`
- Test: `tests/test_fetch_anilist.py`

**Interfaces:**
- Produces: `ANILIST_API_URL: str`, `TRENDING_QUERY: str`, `parse_anilist_response(payload: dict) -> list[dict]` where each dict is `{"title": str, "trending_score": int, "popularity": int, "site_url": str}`; `fetch_trending_anime(per_page: int = 25, timeout: int = 15) -> list[dict]`

- [ ] **Step 1: Write the fixture (real AniList response, captured live)**

```json
{
  "data": {
    "Page": {
      "media": [
        {
          "title": {"romaji": "Tensei Shitara Slime Datta Ken 4th Season", "english": "That Time I Got Reincarnated as a Slime Season 4"},
          "trending": 685,
          "popularity": 116158,
          "siteUrl": "https://anilist.co/anime/182205"
        },
        {
          "title": {"romaji": "Hell Mode: Yarikomi-zuki no Gamer wa Haisettei no Isekai de Musou Suru 2nd Season", "english": null},
          "trending": 269,
          "popularity": 25088,
          "siteUrl": "https://anilist.co/anime/209983"
        },
        {
          "title": {"romaji": "ONE PIECE", "english": "ONE PIECE"},
          "trending": 189,
          "popularity": 730391,
          "siteUrl": "https://anilist.co/anime/21"
        }
      ]
    }
  }
}
```
Save this to `tests/fixtures/anilist_trending_sample.json`.

- [ ] **Step 2: Write the failing tests**

```python
# tests/test_fetch_anilist.py
import json
from pathlib import Path
from unittest.mock import patch, MagicMock

from scripts.fetch.anilist import parse_anilist_response, fetch_trending_anime, ANILIST_API_URL

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "anilist_trending_sample.json"


def test_parse_anilist_response_prefers_english_title():
    payload = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    entries = parse_anilist_response(payload)
    assert entries[0]["title"] == "That Time I Got Reincarnated as a Slime Season 4"
    assert entries[0]["trending_score"] == 685
    assert entries[0]["popularity"] == 116158
    assert entries[0]["site_url"] == "https://anilist.co/anime/182205"


def test_parse_anilist_response_falls_back_to_romaji_when_english_missing():
    payload = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    entries = parse_anilist_response(payload)
    assert entries[1]["title"].startswith("Hell Mode")


def test_parse_anilist_response_handles_empty_media():
    entries = parse_anilist_response({"data": {"Page": {"media": []}}})
    assert entries == []


@patch("scripts.fetch.anilist.requests.post")
def test_fetch_trending_anime_posts_graphql_query(mock_post):
    payload = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    mock_response = MagicMock()
    mock_response.json.return_value = payload
    mock_response.raise_for_status = MagicMock()
    mock_post.return_value = mock_response

    entries = fetch_trending_anime(per_page=3)

    assert len(entries) == 3
    args, kwargs = mock_post.call_args
    assert args[0] == ANILIST_API_URL
    assert kwargs["json"]["variables"]["perPage"] == 3
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `.venv/Scripts/pytest tests/test_fetch_anilist.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'scripts.fetch.anilist'`

- [ ] **Step 4: Implement `scripts/fetch/anilist.py`**

```python
# scripts/fetch/anilist.py
import requests

ANILIST_API_URL = "https://graphql.anilist.co"

TRENDING_QUERY = """
query ($page: Int, $perPage: Int) {
  Page(page: $page, perPage: $perPage) {
    media(sort: TRENDING_DESC, type: ANIME) {
      title { romaji english }
      trending
      popularity
      siteUrl
    }
  }
}
"""


def parse_anilist_response(payload):
    media_list = payload.get("data", {}).get("Page", {}).get("media", [])
    entries = []
    for media in media_list:
        title_obj = media.get("title", {}) or {}
        title = title_obj.get("english") or title_obj.get("romaji") or ""
        if not title:
            continue
        entries.append(
            {
                "title": title,
                "trending_score": media.get("trending", 0),
                "popularity": media.get("popularity", 0),
                "site_url": media.get("siteUrl", ""),
            }
        )
    return entries


def fetch_trending_anime(per_page=25, timeout=15):
    response = requests.post(
        ANILIST_API_URL,
        json={"query": TRENDING_QUERY, "variables": {"page": 1, "perPage": per_page}},
        timeout=timeout,
    )
    response.raise_for_status()
    return parse_anilist_response(response.json())
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `.venv/Scripts/pytest tests/test_fetch_anilist.py -v`
Expected: 4 passed

- [ ] **Step 6: Commit**

```bash
cd "D:/Github/nanodesu"
git add scripts/fetch/anilist.py tests/test_fetch_anilist.py tests/fixtures/anilist_trending_sample.json
git commit -m "feat: add AniList trending GraphQL fetcher"
```

---

## Task 5: `scripts/fetch/steam_news.py` — per-title Steam news RSS

**Files:**
- Create: `scripts/fetch/steam_news.py`
- Test: `tests/test_fetch_steam_news.py`

**Interfaces:**
- Consumes: `scripts.fetch.rss.fetch_rss(url, source, region) -> list[dict]`
- Produces: `steam_news_url(appid: int | str) -> str`; `fetch_steam_news(appid: int | str, title: str, region: str = "global") -> list[dict]`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_fetch_steam_news.py
from unittest.mock import patch

from scripts.fetch.steam_news import steam_news_url, fetch_steam_news


def test_steam_news_url_builds_expected_feed_path():
    assert steam_news_url(4162040) == "https://store.steampowered.com/feeds/news/app/4162040/"


@patch("scripts.fetch.steam_news.fetch_rss")
def test_fetch_steam_news_uses_appid_slug_and_tags_watch_title(mock_fetch_rss):
    mock_fetch_rss.return_value = [
        {"title": "Patch 3.1 notes", "url": "https://x", "published": "2026-07-17", "source": "steam-4162040", "region": "global", "summary": ""}
    ]
    items = fetch_steam_news(4162040, "Zenless Zone Zero")
    assert len(items) == 1
    assert items[0]["watch_title_hint"] == "Zenless Zone Zero"
    mock_fetch_rss.assert_called_once_with(
        "https://store.steampowered.com/feeds/news/app/4162040/",
        source="steam-4162040",
        region="global",
    )
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv/Scripts/pytest tests/test_fetch_steam_news.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'scripts.fetch.steam_news'`

- [ ] **Step 3: Implement `scripts/fetch/steam_news.py`**

```python
# scripts/fetch/steam_news.py
from scripts.fetch.rss import fetch_rss


def steam_news_url(appid):
    return f"https://store.steampowered.com/feeds/news/app/{appid}/"


def fetch_steam_news(appid, title, region="global"):
    url = steam_news_url(appid)
    source = f"steam-{appid}"
    items = fetch_rss(url, source=source, region=region)
    for item in items:
        item["watch_title_hint"] = title
    return items
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/Scripts/pytest tests/test_fetch_steam_news.py -v`
Expected: 2 passed

- [ ] **Step 5: Commit**

```bash
cd "D:/Github/nanodesu"
git add scripts/fetch/steam_news.py tests/test_fetch_steam_news.py
git commit -m "feat: add per-title Steam news RSS fetcher"
```

---

## Task 6: `scripts/fetch/scrape_collabocafe.py` — collab-cafe event scraper

**Files:**
- Create: `scripts/fetch/scrape_collabocafe.py`
- Create: `tests/fixtures/collabocafe_sample.html`
- Test: `tests/test_scrape_collabocafe.py`

**Interfaces:**
- Consumes: `scripts.fetch.common.fetch_url(url) -> str`
- Produces: `parse_event_period(text: str) -> tuple[str | None, str | None]`; `parse_venue(title: str) -> str`; `parse_collabocafe_html(html: str) -> list[dict]` where each dict is `{"title", "url", "venue", "start_date", "end_date", "category", "description", "source_site": "collabocafe"}`; `fetch_collabocafe_events() -> list[dict]`

- [ ] **Step 1: Write the fixture (trimmed real event cards from collabo-cafe.com, captured live)**

```html
<html><body>
<div class="top-post-list">
<article class="post-list event type-event status-publish has-post-thumbnail article cf">
  <a href="https://collabo-cafe.com/events/collabo/sumikko-gurashi-cafe-tower-records-cafe-omotesando2026/" title="すみっコぐらし カフェ in タワレコカフェ表参道 7月23日より開催!" class="cf">
    <figure class="eyecatch"><span class="cat-name cat__name__home">ニュース</span></figure>
    <section class="entry-content remix">
      <h1 class="h2 entry-title">すみっコぐらし カフェ in タワレコカフェ表参道 7月23日より開催!</h1>
      <p class="byline entry-meta vcard">
        <span class="event-date gf">期間 : 2026年7月23日〜8月23日</span>
        <span class="date gf updated">2026/07/18</span>
      </p>
      <div class="description"><p>すみっコぐらしとタワーレコードのコラボカフェが表参道店にて開催。</p></div>
    </section>
  </a>
</article>
<article class="post-list event type-event status-publish has-post-thumbnail article cf">
  <a href="https://collabo-cafe.com/events/collabo/haikyu-challengers-exhibition-tokyo2026-add-info-sdc/" title="ハイキュー!!展 挑戦者たち in 六本木 10月30日より開催!" class="cf">
    <figure class="eyecatch"><span class="cat-name cat__name__home">原画展・展示会</span></figure>
    <section class="entry-content remix">
      <h1 class="h2 entry-title">ハイキュー!!展 挑戦者たち in 六本木 10月30日より開催!</h1>
      <p class="byline entry-meta vcard">
        <span class="event-date gf">期間 : 2026年10月30日〜1月11日</span>
        <span class="date gf updated">2026/07/17</span>
      </p>
      <div class="description"><p>「ハイキュー!!」の原画展が六本木にて開催。</p></div>
    </section>
  </a>
</article>
<article class="post-list event type-event status-publish has-post-thumbnail article cf">
  <a href="https://collabo-cafe.com/events/collabo/chiikawabakery-movie-ningyo2026/" title="ちいかわベーカリー 7月24日よりセイレーンたちのパンが登場!" class="cf">
    <figure class="eyecatch"><span class="cat-name cat__name__home">ニュース</span></figure>
    <section class="entry-content remix">
      <h1 class="h2 entry-title">ちいかわベーカリー 7月24日よりセイレーンたちのパンが登場!</h1>
      <p class="byline entry-meta vcard">
        <span class="event-date gf">期間 : 2026年7月24日〜</span>
        <span class="date gf updated">2026/07/18</span>
      </p>
      <div class="description"><p>ちいかわベーカリーの新商品が登場。</p></div>
    </section>
  </a>
</article>
<article class="post-list event type-event status-publish has-post-thumbnail article cf">
  <a href="https://collabo-cafe.com/events/collabo/umamusume-cinderellagray-race-cypic-anime-store-goods2026/" title="ウマ娘シングレ 熱いレースシーンを再現! 描き下ろしグッズが登場" class="cf">
    <figure class="eyecatch"><span class="cat-name cat__name__home">グッズ</span></figure>
    <section class="entry-content remix">
      <h1 class="h2 entry-title">ウマ娘シングレ 熱いレースシーンを再現! 描き下ろしグッズが登場</h1>
      <p class="byline entry-meta vcard">
        <span class="event-icon gf">～2026年8月8日まで予約受付</span>
        <span class="date gf updated">2026/07/17</span>
      </p>
      <div class="description"><p>アニメ「ウマ娘 シンデレラグレイ」のグッズが発売。</p></div>
    </section>
  </a>
</article>
</div>
</body></html>
```
Save this to `tests/fixtures/collabocafe_sample.html`.

- [ ] **Step 2: Write the failing tests**

```python
# tests/test_scrape_collabocafe.py
from pathlib import Path
from unittest.mock import patch

from scripts.fetch.scrape_collabocafe import (
    parse_event_period,
    parse_venue,
    parse_collabocafe_html,
    fetch_collabocafe_events,
    COLLABOCAFE_URL,
)

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "collabocafe_sample.html"


def test_parse_event_period_normal_range_same_year():
    start, end = parse_event_period("期間 : 2026年7月23日〜8月23日")
    assert start == "2026-07-23"
    assert end == "2026-08-23"


def test_parse_event_period_range_crossing_year_boundary():
    start, end = parse_event_period("期間 : 2026年10月30日〜1月11日")
    assert start == "2026-10-30"
    assert end == "2027-01-11"


def test_parse_event_period_open_ended():
    start, end = parse_event_period("期間 : 2026年7月24日〜")
    assert start == "2026-07-24"
    assert end is None


def test_parse_event_period_deadline_only():
    start, end = parse_event_period("～2026年8月8日まで予約受付")
    assert start is None
    assert end == "2026-08-08"


def test_parse_event_period_no_match_returns_none_none():
    assert parse_event_period("") == (None, None)
    assert parse_event_period("no date here") == (None, None)


def test_parse_venue_extracts_text_after_in():
    assert parse_venue("ハイキュー!!展 挑戦者たち in 六本木 10月30日より開催!") == "六本木"


def test_parse_venue_returns_empty_when_no_in_keyword():
    assert parse_venue("ウマ娘シングレ 熱いレースシーンを再現! 描き下ろしグッズが登場") == ""


def test_parse_collabocafe_html_extracts_all_events():
    html = FIXTURE_PATH.read_text(encoding="utf-8")
    events = parse_collabocafe_html(html)
    assert len(events) == 4

    normal_range = events[0]
    assert normal_range["title"] == "すみっコぐらし カフェ in タワレコカフェ表参道 7月23日より開催!"
    assert normal_range["url"].startswith("https://collabo-cafe.com/events/collabo/sumikko-gurashi")
    assert normal_range["venue"] == "タワレコカフェ表参道"
    assert normal_range["start_date"] == "2026-07-23"
    assert normal_range["end_date"] == "2026-08-23"
    assert normal_range["category"] == "ニュース"
    assert normal_range["source_site"] == "collabocafe"

    deadline_only = events[3]
    assert deadline_only["start_date"] is None
    assert deadline_only["end_date"] == "2026-08-08"


@patch("scripts.fetch.scrape_collabocafe.fetch_url")
def test_fetch_collabocafe_events_calls_fetch_url_with_homepage(mock_fetch_url):
    mock_fetch_url.return_value = FIXTURE_PATH.read_text(encoding="utf-8")
    events = fetch_collabocafe_events()
    assert len(events) == 4
    mock_fetch_url.assert_called_once_with(COLLABOCAFE_URL)
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `.venv/Scripts/pytest tests/test_scrape_collabocafe.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'scripts.fetch.scrape_collabocafe'`

- [ ] **Step 4: Implement `scripts/fetch/scrape_collabocafe.py`**

```python
# scripts/fetch/scrape_collabocafe.py
import re

from bs4 import BeautifulSoup

from scripts.fetch.common import fetch_url

COLLABOCAFE_URL = "https://collabo-cafe.com/"

DATE_RANGE_RE = re.compile(
    r"期間\s*[:：]\s*(\d{4})年(\d{1,2})月(\d{1,2})日\s*[〜~]\s*(?:(\d{4})年)?(\d{1,2})月(\d{1,2})日"
)
DATE_OPEN_RE = re.compile(r"期間\s*[:：]\s*(\d{4})年(\d{1,2})月(\d{1,2})日\s*[〜~]\s*$")
DATE_DEADLINE_RE = re.compile(r"[〜~～]\s*(\d{4})年(\d{1,2})月(\d{1,2})日\s*まで")
VENUE_RE = re.compile(r"\bin\s+(\S+)")


def _iso(year, month, day):
    return f"{int(year):04d}-{int(month):02d}-{int(day):02d}"


def parse_event_period(text):
    if not text:
        return None, None

    match = DATE_RANGE_RE.search(text)
    if match:
        start_year, start_month, start_day, end_year_explicit, end_month, end_day = match.groups()
        start = _iso(start_year, start_month, start_day)
        end_year = end_year_explicit or start_year
        if not end_year_explicit and int(end_month) < int(start_month):
            end_year = str(int(start_year) + 1)
        end = _iso(end_year, end_month, end_day)
        return start, end

    match = DATE_OPEN_RE.search(text)
    if match:
        year, month, day = match.groups()
        return _iso(year, month, day), None

    match = DATE_DEADLINE_RE.search(text)
    if match:
        year, month, day = match.groups()
        return None, _iso(year, month, day)

    return None, None


def parse_venue(title):
    match = VENUE_RE.search(title)
    return match.group(1) if match else ""


def parse_collabocafe_html(html):
    soup = BeautifulSoup(html, "html.parser")
    events = []
    for article in soup.select("article.post-list"):
        link = article.find("a", href=True)
        if not link:
            continue

        title_tag = article.find("h1", class_="entry-title")
        title = title_tag.get_text(strip=True) if title_tag else link.get("title", "").strip()
        if not title:
            continue

        period_tag = article.select_one(".event-date, .event-icon")
        period_text = period_tag.get_text(strip=True) if period_tag else ""
        start_date, end_date = parse_event_period(period_text)

        category_tag = article.select_one(".cat-name")
        description_tag = article.select_one(".description")

        events.append(
            {
                "title": title,
                "url": link["href"],
                "venue": parse_venue(title),
                "start_date": start_date,
                "end_date": end_date,
                "category": category_tag.get_text(strip=True) if category_tag else "",
                "description": description_tag.get_text(strip=True) if description_tag else "",
                "source_site": "collabocafe",
            }
        )
    return events


def fetch_collabocafe_events():
    html = fetch_url(COLLABOCAFE_URL)
    return parse_collabocafe_html(html)
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `.venv/Scripts/pytest tests/test_scrape_collabocafe.py -v`
Expected: 10 passed

- [ ] **Step 6: Commit**

```bash
cd "D:/Github/nanodesu"
git add scripts/fetch/scrape_collabocafe.py tests/test_scrape_collabocafe.py tests/fixtures/collabocafe_sample.html
git commit -m "feat: add collabo-cafe.com event scraper with date-range parsing"
```

---

## Task 7: `scripts/fetch/scrape_magazines.py` — Shonen Jump/Magazine/Sunday news scrapers

**Files:**
- Create: `scripts/fetch/scrape_magazines.py`
- Create: `tests/fixtures/shonenjump_sample.html`
- Create: `tests/fixtures/shonenmagazine_sample.html`
- Create: `tests/fixtures/websunday_sample.html`
- Test: `tests/test_scrape_magazines.py`

**Interfaces:**
- Consumes: `scripts.fetch.common.fetch_url(url) -> str`
- Produces: `parse_shonenjump_html(html) -> list[dict]`, `parse_shonenmagazine_html(html) -> list[dict]`, `parse_websunday_html(html) -> list[dict]` (each item: `{"title", "url", "published", "source", "region": "japan", "summary"}`); `fetch_all_magazines() -> list[dict]`

- [ ] **Step 1: Write the fixtures (trimmed real news-list markup, captured live)**

```html
<!-- tests/fixtures/shonenjump_sample.html -->
<div class="wrapper" id="news">
<section class="jumpNews" id="jumpnews">
<div class="latestNews">
<ul>
<li class="newsList"><a href="https://www.shonenjump.com/j/teikikoudoku/">
  <div class="image"><img src="/j/img/_icon/onepiece4.jpg"></div>
  <p>週刊少年ジャンプ33号の表紙が『ワンピカード』に!! 『ONE PIECE』連載29周年を祝うメモリアルカードだ!!<time>2026/07/13</time></p>
</a></li>
<li class="newsList"><a href="https://onepiece-day.onepiece-base.com/">
  <div class="image"><img src="/j/img/_icon/onepiece9.jpg"></div>
  <p>2026年8月22日(土)プレミア前夜祭&23日(日)『ONE PIECE DAY'26』開催!!<time>2026/07/13</time></p>
</a></li>
</ul>
</div>
</section>
</div>
```

```html
<!-- tests/fixtures/shonenmagazine_sample.html -->
<div class="info--article-main">
<div class="main-content">
<div class="content">
  <a href="https://shonenmagazine.com/info/entry/20260717_gto" class="thumb"><img src="x.jpg" alt="a"></a>
  <div class="title">『GTO』ドラマ化記念！藤沢とおるワールドをイッキ読み！</div>
  <div class="text">7月18日限定で『GTO』13巻まで無料公開の大型フェアを開催！</div>
  <div class="hashes"></div>
</div>
<div class="content">
  <a href="https://shonenmagazine.com/info/entry/20260717_magazine_cp" class="thumb"><img src="y.jpg" alt="b"></a>
  <div class="title">「#マガジンラブシャ」のついている投稿を引用ポストして「マガジンロゴステッカー」をゲットしよう！</div>
  <div class="text">ラブシャ2026に「週刊少年マガジン」がブース出展！</div>
  <div class="hashes"></div>
</div>
</div>
</div>
```

```html
<!-- tests/fixtures/websunday_sample.html -->
<ul>
<li class="news p1s1-list-v__item">
  <a href="/95244/">
    <div class="p1s1-list-v__box01"><div class="p1s1-list-v__img"><img src="a.png"></div></div>
    <div class="p1s1-list-v__box02">
      <p class="p1s1-list-v__box02__label">NEWS</p>
      <p class="p1s1-list-v__box02__date new">2026/07/15</p>
      <p class="p1s1-list-v__box02__title">少年サンデー33号発売中！　デジタル版も同時発売!!</p>
      <p class="p1s1-list-v__box02__text"></p>
    </div>
  </a>
</li>
</ul>
```

- [ ] **Step 2: Write the failing tests**

```python
# tests/test_scrape_magazines.py
from pathlib import Path
from unittest.mock import patch, call

from scripts.fetch.scrape_magazines import (
    parse_shonenjump_html,
    parse_shonenmagazine_html,
    parse_websunday_html,
    fetch_all_magazines,
    SHONENJUMP_URL,
    SHONENMAGAZINE_URL,
    WEBSUNDAY_URL,
)

FIXTURES = Path(__file__).parent / "fixtures"


def test_parse_shonenjump_html_extracts_items_with_dates_stripped_from_title():
    html = (FIXTURES / "shonenjump_sample.html").read_text(encoding="utf-8")
    items = parse_shonenjump_html(html)
    assert len(items) == 2
    first = items[0]
    assert first["published"] == "2026-07-13"
    assert "2026/07/13" not in first["title"]
    assert first["title"].startswith("週刊少年ジャンプ33号の表紙が")
    assert first["url"] == "https://www.shonenjump.com/j/teikikoudoku/"
    assert first["source"] == "shonenjump"
    assert first["region"] == "japan"


def test_parse_shonenmagazine_html_extracts_date_from_entry_url_slug():
    html = (FIXTURES / "shonenmagazine_sample.html").read_text(encoding="utf-8")
    items = parse_shonenmagazine_html(html)
    assert len(items) == 2
    first = items[0]
    assert first["title"] == "『GTO』ドラマ化記念！藤沢とおるワールドをイッキ読み！"
    assert first["published"] == "2026-07-17"
    assert first["summary"].startswith("7月18日限定で")
    assert first["source"] == "shonenmagazine"


def test_parse_websunday_html_extracts_item_with_relative_url_resolved():
    html = (FIXTURES / "websunday_sample.html").read_text(encoding="utf-8")
    items = parse_websunday_html(html)
    assert len(items) == 1
    assert items[0]["title"] == "少年サンデー33号発売中！　デジタル版も同時発売!!"
    assert items[0]["published"] == "2026-07-15"
    assert items[0]["url"] == "https://websunday.net/95244/"
    assert items[0]["source"] == "websunday"


@patch("scripts.fetch.scrape_magazines.fetch_url")
def test_fetch_all_magazines_fetches_all_three_sites(mock_fetch_url):
    mock_fetch_url.side_effect = [
        (FIXTURES / "shonenjump_sample.html").read_text(encoding="utf-8"),
        (FIXTURES / "shonenmagazine_sample.html").read_text(encoding="utf-8"),
        (FIXTURES / "websunday_sample.html").read_text(encoding="utf-8"),
    ]
    items = fetch_all_magazines()
    assert len(items) == 5
    mock_fetch_url.assert_has_calls(
        [call(SHONENJUMP_URL), call(SHONENMAGAZINE_URL), call(WEBSUNDAY_URL)]
    )
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `.venv/Scripts/pytest tests/test_scrape_magazines.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'scripts.fetch.scrape_magazines'`

- [ ] **Step 4: Implement `scripts/fetch/scrape_magazines.py`**

```python
# scripts/fetch/scrape_magazines.py
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from scripts.fetch.common import fetch_url

SHONENJUMP_URL = "https://shonenjump.com/j/news/newsmore_rensai.html"
SHONENMAGAZINE_URL = "https://shonenmagazine.com/info/"
WEBSUNDAY_URL = "https://websunday.net/news/"

ENTRY_DATE_RE = re.compile(r"entry/(\d{4})(\d{2})(\d{2})")


def parse_shonenjump_html(html):
    soup = BeautifulSoup(html, "html.parser")
    items = []
    for li in soup.select("li.newsList"):
        a = li.find("a", href=True)
        p = li.find("p")
        if not a or not p:
            continue

        time_tag = p.find("time")
        published = ""
        if time_tag:
            published = time_tag.get_text(strip=True).replace("/", "-")
            time_tag.extract()

        title = p.get_text(strip=True)
        if not title:
            continue

        items.append(
            {
                "title": title,
                "url": a["href"],
                "published": published,
                "source": "shonenjump",
                "region": "japan",
                "summary": "",
            }
        )
    return items


def parse_shonenmagazine_html(html):
    soup = BeautifulSoup(html, "html.parser")
    items = []
    container = soup.select_one(".info--article-main") or soup
    for block in container.select(".content"):
        a = block.find("a", class_="thumb", href=True)
        title_tag = block.find("div", class_="title")
        if not a or not title_tag:
            continue

        title = title_tag.get_text(strip=True)
        if not title:
            continue

        url = a["href"]
        published = ""
        match = ENTRY_DATE_RE.search(url)
        if match:
            published = f"{match.group(1)}-{match.group(2)}-{match.group(3)}"

        text_tag = block.find("div", class_="text")
        items.append(
            {
                "title": title,
                "url": url,
                "published": published,
                "source": "shonenmagazine",
                "region": "japan",
                "summary": text_tag.get_text(strip=True) if text_tag else "",
            }
        )
    return items


def parse_websunday_html(html):
    soup = BeautifulSoup(html, "html.parser")
    items = []
    for li in soup.select("li.p1s1-list-v__item"):
        a = li.find("a", href=True)
        title_tag = li.select_one(".p1s1-list-v__box02__title")
        date_tag = li.select_one(".p1s1-list-v__box02__date")
        if not a or not title_tag:
            continue

        title = title_tag.get_text(strip=True)
        if not title:
            continue

        published = date_tag.get_text(strip=True).replace("/", "-") if date_tag else ""
        items.append(
            {
                "title": title,
                "url": urljoin(WEBSUNDAY_URL, a["href"]),
                "published": published,
                "source": "websunday",
                "region": "japan",
                "summary": "",
            }
        )
    return items


def fetch_all_magazines():
    results = []
    for url, parser in (
        (SHONENJUMP_URL, parse_shonenjump_html),
        (SHONENMAGAZINE_URL, parse_shonenmagazine_html),
        (WEBSUNDAY_URL, parse_websunday_html),
    ):
        html = fetch_url(url)
        results.extend(parser(html))
    return results
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `.venv/Scripts/pytest tests/test_scrape_magazines.py -v`
Expected: 5 passed

- [ ] **Step 6: Commit**

```bash
cd "D:/Github/nanodesu"
git add scripts/fetch/scrape_magazines.py tests/test_scrape_magazines.py tests/fixtures/shonenjump_sample.html tests/fixtures/shonenmagazine_sample.html tests/fixtures/websunday_sample.html
git commit -m "feat: add Shonen Jump/Magazine/Sunday news scrapers"
```

---

## Task 8: `config/sources.yaml` + `scripts/fetch_all.py` — orchestrator

**Files:**
- Create: `config/sources.yaml`
- Create: `scripts/fetch_all.py`
- Test: `tests/test_fetch_all.py`

**Interfaces:**
- Consumes: `fetch_rss`, `fetch_trending_anime`, `fetch_steam_news`, `fetch_all_magazines`, `fetch_collabocafe_events` (all from Tasks 3–7)
- Produces: `load_config(path) -> dict`, `today_str() -> str`, `write_json(path, payload) -> None`, `run(config=None, date_str=None) -> dict` (a status dict keyed by source slug: `{"ok": bool, "count": int}` or `{"ok": False, "error": str, "optional": bool}`)

- [ ] **Step 1: Write `config/sources.yaml`**

```yaml
sources:
  - slug: ann
    type: rss
    region: global
    url: "https://www.animenewsnetwork.com/all/rss.xml"
  - slug: myanimelist
    type: rss
    region: global
    url: "https://myanimelist.net/rss/news.xml"
  - slug: reddit_anime
    type: rss
    region: global
    url: "https://www.reddit.com/r/anime/.rss"
  - slug: reddit_manga
    type: rss
    region: global
    url: "https://www.reddit.com/r/manga/.rss"
  - slug: reddit_gachagaming
    type: rss
    region: global
    url: "https://www.reddit.com/r/gachagaming/.rss"
    optional: true
  - slug: gematsu
    type: rss
    region: global
    url: "https://www.gematsu.com/feed"
  - slug: animecorner
    type: rss
    region: global
    url: "https://animecorner.me/feed/"
  - slug: automatonwest
    type: rss
    region: global
    url: "https://automaton-media.com/en/feed/"
  - slug: noisypixel
    type: rss
    region: global
    url: "https://noisypixel.net/feed/"
    crawl_delay: 10
  - slug: rpgsite
    type: rss
    region: global
    url: "https://rpgsite.net/feed"
  - slug: fourgamer
    type: rss
    region: japan
    url: "https://www.4gamer.net/rss/index.xml"
  - slug: gamewatch
    type: rss
    region: japan
    url: "https://game.watch.impress.co.jp/data/rss/1.0/gmw/feed.rdf"
  - slug: itmedia_nlab
    type: rss
    region: japan
    url: "https://rss.itmedia.co.jp/rss/2.0/netlab.xml"
  - slug: animeanime
    type: rss
    region: japan
    url: "https://animeanime.jp/rss/index.rdf"
    crawl_delay: 5

steam_titles:
  - appid: 4162040
    title: "Zenless Zone Zero"
  - appid: 3513350
    title: "Wuthering Waves"

anilist:
  enabled: true

magazines:
  enabled: true

events:
  collabocafe:
    enabled: true
```

- [ ] **Step 2: Write the failing tests**

```python
# tests/test_fetch_all.py
import json
from unittest.mock import patch

import pytest

import scripts.fetch_all as fetch_all


SAMPLE_CONFIG = {
    "sources": [
        {"slug": "ann", "type": "rss", "region": "global", "url": "https://example.com/ann.xml"},
        {"slug": "flaky", "type": "rss", "region": "global", "url": "https://example.com/flaky.xml", "optional": True},
    ],
    "steam_titles": [{"appid": 999, "title": "Test Game"}],
    "anilist": {"enabled": True},
    "magazines": {"enabled": True},
    "events": {"collabocafe": {"enabled": True}},
}


@pytest.fixture
def tmp_repo(tmp_path, monkeypatch):
    monkeypatch.setattr(fetch_all, "DATA_RAW_DIR", tmp_path / "data" / "raw")
    monkeypatch.setattr(fetch_all, "DATA_EVENTS_DIR", tmp_path / "data" / "events")
    monkeypatch.setattr(fetch_all, "STATUS_PATH", tmp_path / "data" / "status.json")
    return tmp_path


@patch("scripts.fetch_all.fetch_collabocafe_events")
@patch("scripts.fetch_all.fetch_all_magazines")
@patch("scripts.fetch_all.fetch_steam_news")
@patch("scripts.fetch_all.fetch_trending_anime")
@patch("scripts.fetch_all.fetch_rss")
def test_run_writes_raw_json_per_source_and_status(
    mock_fetch_rss, mock_anilist, mock_steam, mock_magazines, mock_events, tmp_repo
):
    mock_fetch_rss.side_effect = [
        [{"title": "A", "url": "u", "published": "2026-07-18", "source": "ann", "region": "global", "summary": ""}],
        RuntimeError("network down"),
    ]
    mock_anilist.return_value = [{"title": "B", "trending_score": 1, "popularity": 1, "site_url": "u"}]
    mock_steam.return_value = [{"title": "C", "url": "u", "published": "2026-07-18", "source": "steam-999", "region": "global", "summary": ""}]
    mock_magazines.return_value = [{"title": "D", "url": "u", "published": "2026-07-18", "source": "shonenjump", "region": "japan", "summary": ""}]
    mock_events.return_value = [{"title": "E", "url": "u", "venue": "", "start_date": None, "end_date": None, "category": "", "description": "", "source_site": "collabocafe"}]

    status = fetch_all.run(config=SAMPLE_CONFIG, date_str="2026-07-18")

    assert status["ann"]["ok"] is True
    assert status["ann"]["count"] == 1
    assert status["flaky"]["ok"] is False
    assert status["flaky"]["optional"] is True
    assert status["anilist"]["ok"] is True
    assert status["steam-999"]["ok"] is True
    assert status["magazines"]["ok"] is True
    assert status["collabocafe"]["ok"] is True

    ann_file = tmp_repo / "data" / "raw" / "ann" / "2026-07-18.json"
    assert ann_file.exists()
    assert json.loads(ann_file.read_text(encoding="utf-8"))[0]["title"] == "A"

    status_file = tmp_repo / "data" / "status.json"
    assert status_file.exists()


@patch("scripts.fetch_all.fetch_collabocafe_events")
@patch("scripts.fetch_all.fetch_all_magazines")
@patch("scripts.fetch_all.fetch_steam_news")
@patch("scripts.fetch_all.fetch_trending_anime")
@patch("scripts.fetch_all.fetch_rss")
def test_run_never_raises_when_a_required_source_fails(
    mock_fetch_rss, mock_anilist, mock_steam, mock_magazines, mock_events, tmp_repo
):
    mock_fetch_rss.side_effect = RuntimeError("boom")
    mock_anilist.return_value = []
    mock_steam.return_value = []
    mock_magazines.return_value = []
    mock_events.return_value = []

    status = fetch_all.run(config=SAMPLE_CONFIG, date_str="2026-07-18")
    assert status["ann"]["ok"] is False
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `.venv/Scripts/pytest tests/test_fetch_all.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'scripts.fetch_all'`

- [ ] **Step 4: Implement `scripts/fetch_all.py`**

```python
# scripts/fetch_all.py
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import yaml

from scripts.fetch.rss import fetch_rss
from scripts.fetch.anilist import fetch_trending_anime
from scripts.fetch.steam_news import fetch_steam_news
from scripts.fetch.scrape_magazines import fetch_all_magazines
from scripts.fetch.scrape_collabocafe import fetch_collabocafe_events

REPO_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = REPO_ROOT / "config" / "sources.yaml"
DATA_RAW_DIR = REPO_ROOT / "data" / "raw"
DATA_EVENTS_DIR = REPO_ROOT / "data" / "events"
STATUS_PATH = REPO_ROOT / "data" / "status.json"


def load_config(path=CONFIG_PATH):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def today_str():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def write_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


def run(config=None, date_str=None):
    config = config or load_config()
    date_str = date_str or today_str()
    status = {}

    for source in config.get("sources", []):
        slug = source["slug"]
        try:
            items = fetch_rss(source["url"], source=slug, region=source["region"])
            write_json(DATA_RAW_DIR / slug / f"{date_str}.json", items)
            status[slug] = {"ok": True, "count": len(items)}
        except Exception as exc:
            status[slug] = {"ok": False, "error": str(exc), "optional": source.get("optional", False)}
        if source.get("crawl_delay"):
            time.sleep(source["crawl_delay"])

    if config.get("anilist", {}).get("enabled"):
        try:
            entries = fetch_trending_anime()
            write_json(DATA_RAW_DIR / "anilist" / f"{date_str}.json", entries)
            status["anilist"] = {"ok": True, "count": len(entries)}
        except Exception as exc:
            status["anilist"] = {"ok": False, "error": str(exc)}

    for steam_title in config.get("steam_titles", []):
        slug = f"steam-{steam_title['appid']}"
        try:
            items = fetch_steam_news(steam_title["appid"], steam_title["title"])
            write_json(DATA_RAW_DIR / slug / f"{date_str}.json", items)
            status[slug] = {"ok": True, "count": len(items)}
        except Exception as exc:
            status[slug] = {"ok": False, "error": str(exc)}

    if config.get("magazines", {}).get("enabled"):
        try:
            items = fetch_all_magazines()
            write_json(DATA_RAW_DIR / "magazines" / f"{date_str}.json", items)
            status["magazines"] = {"ok": True, "count": len(items)}
        except Exception as exc:
            status["magazines"] = {"ok": False, "error": str(exc)}

    if config.get("events", {}).get("collabocafe", {}).get("enabled"):
        try:
            events = fetch_collabocafe_events()
            write_json(DATA_EVENTS_DIR / "collabocafe" / f"{date_str}.json", events)
            status["collabocafe"] = {"ok": True, "count": len(events)}
        except Exception as exc:
            status["collabocafe"] = {"ok": False, "error": str(exc)}

    write_json(STATUS_PATH, {"generated_at": datetime.now(timezone.utc).isoformat(), "sources": status})
    return status


if __name__ == "__main__":
    result = run()
    failed = [slug for slug, s in result.items() if not s.get("ok") and not s.get("optional")]
    if failed:
        print(f"warning: {len(failed)} required source(s) failed: {failed}", file=sys.stderr)
    sys.exit(0)
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `.venv/Scripts/pytest tests/test_fetch_all.py -v`
Expected: 2 passed

- [ ] **Step 6: Commit**

```bash
cd "D:/Github/nanodesu"
git add config/sources.yaml scripts/fetch_all.py tests/test_fetch_all.py
git commit -m "feat: add source config and fetch_all orchestrator with per-source fault isolation"
```

---

## Task 9: `config/watchlist.yaml` + `scripts/extract_mentions.py`

**Files:**
- Create: `config/watchlist.yaml`
- Create: `scripts/extract_mentions.py`
- Test: `tests/test_extract_mentions.py`

**Interfaces:**
- Produces: `load_watchlist(path) -> list[tuple[str, list[str]]]`, `find_mentions(item_title: str, watchlist) -> list[str]`, `extract_mentions_from_items(items: list[dict], watchlist) -> list[dict]` (each: `{"watch_title", "region", "date", "source", "item_url"}`), `collect_items_for_date(date_str, raw_dir) -> list[dict]`, `run(date_str, watchlist_path=..., raw_dir=..., mentions_dir=...) -> list[dict]`

- [ ] **Step 1: Write `config/watchlist.yaml`**

```yaml
titles:
  - canonical: "ONE PIECE"
    aliases: ["ワンピース", "One Piece"]
  - canonical: "Demon Slayer: Kimetsu no Yaiba"
    aliases: ["鬼滅の刃", "Kimetsu no Yaiba", "Demon Slayer"]
  - canonical: "Jujutsu Kaisen"
    aliases: ["呪術廻戦"]
  - canonical: "That Time I Got Reincarnated as a Slime"
    aliases: ["転生したらスライムだった件", "Tensei Shitara Slime"]
  - canonical: "Umamusume: Pretty Derby"
    aliases: ["ウマ娘", "Umamusume"]
  - canonical: "Genshin Impact"
    aliases: ["原神"]
  - canonical: "Honkai: Star Rail"
    aliases: ["崩壊：スターレイル", "Honkai Star Rail"]
  - canonical: "Zenless Zone Zero"
    aliases: ["絶区零", "ゼンレスゾーンゼロ"]
  - canonical: "Wuthering Waves"
    aliases: ["鳴潮"]
  - canonical: "Blue Archive"
    aliases: ["ブルーアーカイブ"]
  - canonical: "Chainsaw Man"
    aliases: ["チェンソーマン"]
  - canonical: "Spy x Family"
    aliases: ["SPY×FAMILY", "スパイファミリー"]
  - canonical: "Haikyu!!"
    aliases: ["ハイキュー"]
  - canonical: "GTO"
    aliases: ["グレート・ティーチャー・オニヅカ"]
```

- [ ] **Step 2: Write the failing tests**

```python
# tests/test_extract_mentions.py
import json
from pathlib import Path

import pytest

from scripts.extract_mentions import (
    load_watchlist,
    find_mentions,
    extract_mentions_from_items,
    collect_items_for_date,
    run,
)

SAMPLE_WATCHLIST = [
    ("ONE PIECE", ["ONE PIECE", "ワンピース"]),
    ("Haikyu!!", ["Haikyu!!", "ハイキュー"]),
]


def test_load_watchlist_reads_canonical_and_aliases(tmp_path):
    path = tmp_path / "watchlist.yaml"
    path.write_text(
        "titles:\n  - canonical: \"ONE PIECE\"\n    aliases: [\"ワンピース\"]\n",
        encoding="utf-8",
    )
    watchlist = load_watchlist(path)
    assert watchlist == [("ONE PIECE", ["ONE PIECE", "ワンピース"])]


def test_find_mentions_matches_alias_and_canonical():
    assert find_mentions("ハイキュー!!展 挑戦者たち in 六本木", SAMPLE_WATCHLIST) == ["Haikyu!!"]
    assert find_mentions("週刊少年ジャンプ「ONE PIECE」新連載29周年", SAMPLE_WATCHLIST) == ["ONE PIECE"]


def test_find_mentions_returns_empty_when_no_match():
    assert find_mentions("Completely unrelated headline", SAMPLE_WATCHLIST) == []


def test_extract_mentions_from_items_builds_mention_records():
    items = [
        {"title": "ONE PIECE 連載29周年を祝う", "url": "https://x/1", "published": "2026-07-17", "source": "ann", "region": "global"},
        {"title": "unrelated headline", "url": "https://x/2", "published": "2026-07-17", "source": "ann", "region": "global"},
    ]
    mentions = extract_mentions_from_items(items, SAMPLE_WATCHLIST)
    assert len(mentions) == 1
    assert mentions[0] == {
        "watch_title": "ONE PIECE",
        "region": "global",
        "date": "2026-07-17",
        "source": "ann",
        "item_url": "https://x/1",
    }


def test_collect_items_for_date_reads_all_source_files_for_that_date(tmp_path):
    raw_dir = tmp_path / "raw"
    (raw_dir / "ann").mkdir(parents=True)
    (raw_dir / "gematsu").mkdir(parents=True)
    (raw_dir / "ann" / "2026-07-18.json").write_text(
        json.dumps([{"title": "A", "url": "u1", "published": "2026-07-18", "source": "ann", "region": "global"}]),
        encoding="utf-8",
    )
    (raw_dir / "gematsu" / "2026-07-18.json").write_text(
        json.dumps([{"title": "B", "url": "u2", "published": "2026-07-18", "source": "gematsu", "region": "global"}]),
        encoding="utf-8",
    )
    (raw_dir / "ann" / "2026-07-17.json").write_text(
        json.dumps([{"title": "C", "url": "u3", "published": "2026-07-17", "source": "ann", "region": "global"}]),
        encoding="utf-8",
    )
    items = collect_items_for_date("2026-07-18", raw_dir=raw_dir)
    titles = {item["title"] for item in items}
    assert titles == {"A", "B"}


def test_run_writes_mentions_file_for_the_date(tmp_path):
    raw_dir = tmp_path / "raw"
    (raw_dir / "ann").mkdir(parents=True)
    (raw_dir / "ann" / "2026-07-18.json").write_text(
        json.dumps([{"title": "ONE PIECE special", "url": "u1", "published": "2026-07-18", "source": "ann", "region": "global"}]),
        encoding="utf-8",
    )
    watchlist_path = tmp_path / "watchlist.yaml"
    watchlist_path.write_text(
        "titles:\n  - canonical: \"ONE PIECE\"\n    aliases: []\n", encoding="utf-8"
    )
    mentions_dir = tmp_path / "mentions"

    mentions = run("2026-07-18", watchlist_path=watchlist_path, raw_dir=raw_dir, mentions_dir=mentions_dir)

    assert len(mentions) == 1
    out_file = mentions_dir / "2026-07-18.json"
    assert out_file.exists()
    assert json.loads(out_file.read_text(encoding="utf-8")) == mentions
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `.venv/Scripts/pytest tests/test_extract_mentions.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'scripts.extract_mentions'`

- [ ] **Step 4: Implement `scripts/extract_mentions.py`**

```python
# scripts/extract_mentions.py
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
WATCHLIST_PATH = REPO_ROOT / "config" / "watchlist.yaml"
DATA_RAW_DIR = REPO_ROOT / "data" / "raw"
DATA_MENTIONS_DIR = REPO_ROOT / "data" / "mentions"


def load_watchlist(path=WATCHLIST_PATH):
    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    entries = []
    for entry in data.get("titles", []):
        canonical = entry["canonical"]
        names = [canonical] + entry.get("aliases", [])
        entries.append((canonical, names))
    return entries


def find_mentions(item_title, watchlist):
    matches = []
    lowered = item_title.lower()
    for canonical, names in watchlist:
        for name in names:
            if not name:
                continue
            if name in item_title or name.lower() in lowered:
                matches.append(canonical)
                break
    return matches


def extract_mentions_from_items(items, watchlist):
    mentions = []
    for item in items:
        title = item.get("title", "")
        for canonical in find_mentions(title, watchlist):
            mentions.append(
                {
                    "watch_title": canonical,
                    "region": item.get("region", ""),
                    "date": item.get("published", ""),
                    "source": item.get("source", ""),
                    "item_url": item.get("url", ""),
                }
            )
    return mentions


def collect_items_for_date(date_str, raw_dir=DATA_RAW_DIR):
    items = []
    if not raw_dir.exists():
        return items
    for source_dir in sorted(raw_dir.iterdir()):
        if not source_dir.is_dir():
            continue
        file_path = source_dir / f"{date_str}.json"
        if file_path.exists():
            with open(file_path, encoding="utf-8") as f:
                items.extend(json.load(f))
    return items


def run(date_str, watchlist_path=WATCHLIST_PATH, raw_dir=DATA_RAW_DIR, mentions_dir=DATA_MENTIONS_DIR):
    watchlist = load_watchlist(watchlist_path)
    items = collect_items_for_date(date_str, raw_dir=raw_dir)
    mentions = extract_mentions_from_items(items, watchlist)
    mentions_dir.mkdir(parents=True, exist_ok=True)
    with open(mentions_dir / f"{date_str}.json", "w", encoding="utf-8") as f:
        json.dump(mentions, f, ensure_ascii=False, indent=2)
    return mentions


if __name__ == "__main__":
    date_arg = sys.argv[1] if len(sys.argv) > 1 else datetime.now(timezone.utc).strftime("%Y-%m-%d")
    run(date_arg)
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `.venv/Scripts/pytest tests/test_extract_mentions.py -v`
Expected: 6 passed

- [ ] **Step 6: Commit**

```bash
cd "D:/Github/nanodesu"
git add config/watchlist.yaml scripts/extract_mentions.py tests/test_extract_mentions.py
git commit -m "feat: add watchlist config and mention-extraction pipeline stage"
```

---

## Task 10: `scripts/rank_trends.py` — 7d/30d mention-count ranking

**Files:**
- Create: `scripts/rank_trends.py`
- Test: `tests/test_rank_trends.py`

**Interfaces:**
- Produces: `load_mentions_in_window(mentions, reference_date, window_days) -> list[dict]`, `rank_mentions(mentions, region) -> list[dict]` (each: `{"title", "mentions", "sources"}`), `build_trend_report(all_mentions, region, window_days, reference_date) -> dict`, `load_all_mentions(mentions_dir) -> list[dict]`, `run(reference_date=None, mentions_dir=..., out_dir=...) -> None`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_rank_trends.py
import json
from datetime import date

from scripts.rank_trends import (
    load_mentions_in_window,
    rank_mentions,
    build_trend_report,
    load_all_mentions,
    run,
)

SAMPLE_MENTIONS = [
    {"watch_title": "ONE PIECE", "region": "global", "date": "2026-07-18", "source": "ann", "item_url": "u1"},
    {"watch_title": "ONE PIECE", "region": "global", "date": "2026-07-12", "source": "gematsu", "item_url": "u2"},
    {"watch_title": "ONE PIECE", "region": "global", "date": "2026-06-01", "source": "ann", "item_url": "u3"},
    {"watch_title": "Haikyu!!", "region": "global", "date": "2026-07-17", "source": "ann", "item_url": "u4"},
    {"watch_title": "Umamusume: Pretty Derby", "region": "japan", "date": "2026-07-17", "source": "4gamer", "item_url": "u5"},
]


def test_load_mentions_in_window_filters_by_trailing_days():
    reference = date(2026, 7, 18)
    windowed = load_mentions_in_window(SAMPLE_MENTIONS, reference, window_days=7)
    dates = {m["date"] for m in windowed}
    assert dates == {"2026-07-18", "2026-07-12", "2026-07-17"}
    assert "2026-06-01" not in dates


def test_load_mentions_in_window_ignores_entries_missing_date():
    mentions = SAMPLE_MENTIONS + [{"watch_title": "X", "region": "global", "date": "", "source": "y", "item_url": "z"}]
    windowed = load_mentions_in_window(mentions, date(2026, 7, 18), window_days=30)
    assert all(m["date"] for m in windowed)


def test_rank_mentions_counts_and_sorts_descending_within_region():
    ranked = rank_mentions(SAMPLE_MENTIONS, region="global")
    assert ranked[0]["title"] == "ONE PIECE"
    assert ranked[0]["mentions"] == 3
    assert set(ranked[0]["sources"]) == {"ann", "gematsu"}
    assert ranked[1]["title"] == "Haikyu!!"
    assert ranked[1]["mentions"] == 1
    assert all(entry["title"] != "Umamusume: Pretty Derby" for entry in ranked)


def test_build_trend_report_combines_window_and_rank(tmp_path):
    report = build_trend_report(SAMPLE_MENTIONS, region="global", window_days=7, reference_date=date(2026, 7, 18))
    assert report["region"] == "global"
    assert report["window_days"] == 7
    titles = [e["title"] for e in report["entries"]]
    assert "ONE PIECE" in titles
    assert "generated_at" in report


def test_load_all_mentions_reads_every_mentions_file(tmp_path):
    mentions_dir = tmp_path / "mentions"
    mentions_dir.mkdir()
    (mentions_dir / "2026-07-17.json").write_text(json.dumps(SAMPLE_MENTIONS[:2]), encoding="utf-8")
    (mentions_dir / "2026-07-18.json").write_text(json.dumps(SAMPLE_MENTIONS[2:]), encoding="utf-8")
    all_mentions = load_all_mentions(mentions_dir)
    assert len(all_mentions) == len(SAMPLE_MENTIONS)


def test_run_writes_four_trend_files(tmp_path):
    mentions_dir = tmp_path / "mentions"
    mentions_dir.mkdir()
    (mentions_dir / "2026-07-18.json").write_text(json.dumps(SAMPLE_MENTIONS), encoding="utf-8")
    out_dir = tmp_path / "trends"

    run(reference_date=date(2026, 7, 18), mentions_dir=mentions_dir, out_dir=out_dir)

    for name in ("global-7d.json", "global-30d.json", "japan-7d.json", "japan-30d.json"):
        assert (out_dir / name).exists(), f"missing {name}"
    global_7d = json.loads((out_dir / "global-7d.json").read_text(encoding="utf-8"))
    assert global_7d["entries"][0]["title"] == "ONE PIECE"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv/Scripts/pytest tests/test_rank_trends.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'scripts.rank_trends'`

- [ ] **Step 3: Implement `scripts/rank_trends.py`**

```python
# scripts/rank_trends.py
import json
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_MENTIONS_DIR = REPO_ROOT / "data" / "mentions"
DATA_TRENDS_DIR = REPO_ROOT / "data" / "trends"

REGIONS = ("global", "japan")
WINDOWS = (7, 30)


def load_mentions_in_window(mentions, reference_date, window_days):
    cutoff = reference_date - timedelta(days=window_days - 1)
    result = []
    for mention in mentions:
        date_str = mention.get("date")
        if not date_str:
            continue
        try:
            parsed = datetime.strptime(date_str, "%Y-%m-%d").date()
        except ValueError:
            continue
        if cutoff <= parsed <= reference_date:
            result.append(mention)
    return result


def rank_mentions(mentions, region):
    counts = defaultdict(int)
    sources = defaultdict(set)
    for mention in mentions:
        if mention.get("region") != region:
            continue
        title = mention["watch_title"]
        counts[title] += 1
        sources[title].add(mention["source"])

    entries = [
        {"title": title, "mentions": count, "sources": sorted(sources[title])}
        for title, count in counts.items()
    ]
    entries.sort(key=lambda e: (-e["mentions"], e["title"]))
    return entries


def build_trend_report(all_mentions, region, window_days, reference_date):
    windowed = load_mentions_in_window(all_mentions, reference_date, window_days)
    entries = rank_mentions(windowed, region)
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "region": region,
        "window_days": window_days,
        "entries": entries,
    }


def load_all_mentions(mentions_dir=DATA_MENTIONS_DIR):
    all_mentions = []
    if not mentions_dir.exists():
        return all_mentions
    for file_path in sorted(mentions_dir.glob("*.json")):
        with open(file_path, encoding="utf-8") as f:
            all_mentions.extend(json.load(f))
    return all_mentions


def run(reference_date=None, mentions_dir=DATA_MENTIONS_DIR, out_dir=DATA_TRENDS_DIR):
    reference_date = reference_date or datetime.now(timezone.utc).date()
    all_mentions = load_all_mentions(mentions_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for region in REGIONS:
        for window_days in WINDOWS:
            report = build_trend_report(all_mentions, region, window_days, reference_date)
            with open(out_dir / f"{region}-{window_days}d.json", "w", encoding="utf-8") as f:
                json.dump(report, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    run()
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/Scripts/pytest tests/test_rank_trends.py -v`
Expected: 6 passed

- [ ] **Step 5: Commit**

```bash
cd "D:/Github/nanodesu"
git add scripts/rank_trends.py tests/test_rank_trends.py
git commit -m "feat: add 7d/30d mention-count trend ranking stage"
```

---

## Task 11: `config/conventions.yaml` + `scripts/build_events.py`

**Files:**
- Create: `config/conventions.yaml`
- Create: `scripts/build_events.py`
- Test: `tests/test_build_events.py`

**Interfaces:**
- Produces: `load_latest_collabocafe_events(raw_dir) -> list[dict]`, `load_conventions(path) -> list[dict]`, `dedupe_events(events) -> list[dict]`, `drop_past_events(events, today) -> list[dict]`, `sort_events(events) -> list[dict]`, `build_events(collabocafe_events, convention_events, today) -> list[dict]`, `run(today=None) -> list[dict]`

- [ ] **Step 1: Write `config/conventions.yaml`**

```yaml
conventions:
  - title: "コミックマーケット (Comiket)"
    venue: "東京ビッグサイト"
    start_date: null
    end_date: null
    url: "https://www.comiket.co.jp/"
  - title: "ジャンプフェスタ 2026"
    venue: "幕張メッセ"
    start_date: "2025-12-20"
    end_date: "2025-12-21"
    url: "https://www.jumpfesta.com/"
```

- [ ] **Step 2: Write the failing tests**

```python
# tests/test_build_events.py
import json
from datetime import date

from scripts.build_events import (
    load_latest_collabocafe_events,
    load_conventions,
    dedupe_events,
    drop_past_events,
    sort_events,
    build_events,
    run,
)

SAMPLE_COLLABOCAFE_EVENTS = [
    {"title": "Cafe A", "url": "u1", "venue": "Shibuya", "start_date": "2026-07-20", "end_date": "2026-08-01", "category": "cafe", "description": "", "source_site": "collabocafe"},
    {"title": "Cafe B", "url": "u2", "venue": "Ikebukuro", "start_date": "2026-06-01", "end_date": "2026-06-10", "category": "cafe", "description": "", "source_site": "collabocafe"},
]


def test_load_latest_collabocafe_events_reads_most_recent_file(tmp_path):
    raw_dir = tmp_path / "collabocafe"
    raw_dir.mkdir()
    (raw_dir / "2026-07-16.json").write_text(json.dumps([{"title": "Old"}]), encoding="utf-8")
    (raw_dir / "2026-07-18.json").write_text(json.dumps(SAMPLE_COLLABOCAFE_EVENTS), encoding="utf-8")
    events = load_latest_collabocafe_events(raw_dir=raw_dir)
    assert events == SAMPLE_COLLABOCAFE_EVENTS


def test_load_latest_collabocafe_events_returns_empty_when_no_files(tmp_path):
    assert load_latest_collabocafe_events(raw_dir=tmp_path / "missing") == []


def test_load_conventions_reads_yaml(tmp_path):
    path = tmp_path / "conventions.yaml"
    path.write_text(
        "conventions:\n  - title: \"Test Con\"\n    venue: \"Tokyo\"\n    start_date: \"2026-08-01\"\n    end_date: \"2026-08-02\"\n    url: \"https://example.com\"\n",
        encoding="utf-8",
    )
    conventions = load_conventions(path)
    assert conventions == [
        {"title": "Test Con", "venue": "Tokyo", "start_date": "2026-08-01", "end_date": "2026-08-02", "url": "https://example.com", "source_site": "conventions.yaml"}
    ]


def test_dedupe_events_removes_exact_title_venue_start_duplicates():
    events = SAMPLE_COLLABOCAFE_EVENTS + [SAMPLE_COLLABOCAFE_EVENTS[0]]
    assert len(dedupe_events(events)) == 2


def test_drop_past_events_removes_events_whose_end_date_has_passed():
    kept = drop_past_events(SAMPLE_COLLABOCAFE_EVENTS, today=date(2026, 7, 18))
    titles = {e["title"] for e in kept}
    assert titles == {"Cafe A"}


def test_drop_past_events_keeps_events_with_no_end_date():
    events = [{"title": "Ongoing", "end_date": None}]
    assert drop_past_events(events, today=date(2026, 7, 18)) == events


def test_sort_events_orders_by_start_date_ascending_nulls_last():
    events = [
        {"title": "Later", "start_date": "2026-09-01"},
        {"title": "No date", "start_date": None},
        {"title": "Sooner", "start_date": "2026-07-20"},
    ]
    ordered = [e["title"] for e in sort_events(events)]
    assert ordered == ["Sooner", "Later", "No date"]


def test_build_events_combines_dedupes_drops_past_and_sorts():
    convention_events = [
        {"title": "Comiket", "venue": "Tokyo", "start_date": "2026-06-01", "end_date": "2026-06-02", "url": "u", "source_site": "conventions.yaml"},
    ]
    result = build_events(SAMPLE_COLLABOCAFE_EVENTS, convention_events, today=date(2026, 7, 18))
    titles = [e["title"] for e in result]
    assert titles == ["Cafe A"]


def test_run_writes_japan_events_json(tmp_path, monkeypatch):
    import scripts.build_events as build_events_module

    raw_dir = tmp_path / "data" / "events" / "collabocafe"
    raw_dir.mkdir(parents=True)
    (raw_dir / "2026-07-18.json").write_text(json.dumps(SAMPLE_COLLABOCAFE_EVENTS), encoding="utf-8")
    conventions_path = tmp_path / "conventions.yaml"
    conventions_path.write_text("conventions: []\n", encoding="utf-8")
    out_path = tmp_path / "data" / "events" / "japan-events.json"

    monkeypatch.setattr(build_events_module, "DATA_EVENTS_RAW_DIR", raw_dir)
    monkeypatch.setattr(build_events_module, "CONVENTIONS_PATH", conventions_path)
    monkeypatch.setattr(build_events_module, "EVENTS_OUT_PATH", out_path)

    events = run(today=date(2026, 7, 18))
    assert out_path.exists()
    assert json.loads(out_path.read_text(encoding="utf-8")) == events
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `.venv/Scripts/pytest tests/test_build_events.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'scripts.build_events'`

- [ ] **Step 4: Implement `scripts/build_events.py`**

```python
# scripts/build_events.py
import json
from datetime import date, datetime, timezone
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_EVENTS_RAW_DIR = REPO_ROOT / "data" / "events" / "collabocafe"
CONVENTIONS_PATH = REPO_ROOT / "config" / "conventions.yaml"
EVENTS_OUT_PATH = REPO_ROOT / "data" / "events" / "japan-events.json"


def load_latest_collabocafe_events(raw_dir=DATA_EVENTS_RAW_DIR):
    if not raw_dir.exists():
        return []
    files = sorted(raw_dir.glob("*.json"))
    if not files:
        return []
    with open(files[-1], encoding="utf-8") as f:
        return json.load(f)


def load_conventions(path=CONVENTIONS_PATH):
    if not Path(path).exists():
        return []
    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    events = []
    for entry in data.get("conventions", []):
        events.append(
            {
                "title": entry["title"],
                "venue": entry.get("venue", ""),
                "start_date": entry.get("start_date"),
                "end_date": entry.get("end_date"),
                "url": entry.get("url", ""),
                "source_site": "conventions.yaml",
            }
        )
    return events


def dedupe_events(events):
    seen = set()
    result = []
    for event in events:
        key = (event["title"], event.get("venue", ""), event.get("start_date"))
        if key in seen:
            continue
        seen.add(key)
        result.append(event)
    return result


def drop_past_events(events, today):
    kept = []
    for event in events:
        end_date = event.get("end_date")
        if end_date:
            try:
                end = datetime.strptime(end_date, "%Y-%m-%d").date()
                if end < today:
                    continue
            except ValueError:
                pass
        kept.append(event)
    return kept


def sort_events(events):
    def sort_key(event):
        return event.get("start_date") or "9999-99-99"

    return sorted(events, key=sort_key)


def build_events(collabocafe_events, convention_events, today):
    combined = collabocafe_events + convention_events
    combined = dedupe_events(combined)
    combined = drop_past_events(combined, today)
    return sort_events(combined)


def run(today=None):
    today = today or datetime.now(timezone.utc).date()
    collabocafe_events = load_latest_collabocafe_events()
    convention_events = load_conventions()
    events = build_events(collabocafe_events, convention_events, today)
    EVENTS_OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(EVENTS_OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(events, f, ensure_ascii=False, indent=2)
    return events


if __name__ == "__main__":
    run()
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `.venv/Scripts/pytest tests/test_build_events.py -v`
Expected: 9 passed

- [ ] **Step 6: Commit**

```bash
cd "D:/Github/nanodesu"
git add config/conventions.yaml scripts/build_events.py tests/test_build_events.py
git commit -m "feat: add convention config and event-calendar build stage"
```

---

## Task 12: `scripts/render_reports.py` — reports + README marker rendering

**Files:**
- Create: `scripts/render_reports.py`
- Test: `tests/test_render_reports.py`

**Interfaces:**
- Consumes: `data/trends/{global,japan}-{7d,30d}.json`, `data/raw/anilist/*.json`, `data/events/japan-events.json`, `README.md` (marker sections from Task 13)
- Produces: `render_trend_table(entries, limit=None) -> str`, `render_anilist_table(entries, limit=10) -> str`, `render_events_table(events) -> str`, `replace_marker_section(readme_text, name, new_body) -> str`, `render_global_report() -> str`, `render_japan_report() -> str`, `update_readme() -> str`, `run() -> None`

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_render_reports.py
import json
from datetime import date

from scripts.render_reports import (
    render_trend_table,
    render_anilist_table,
    render_events_table,
    replace_marker_section,
    render_global_report,
    render_japan_report,
    update_readme,
)
import scripts.render_reports as render_reports


TREND_ENTRIES = [
    {"title": "ONE PIECE", "mentions": 5, "sources": ["ann", "gematsu"]},
    {"title": "Haikyu!!", "mentions": 2, "sources": ["ann"]},
]

ANILIST_ENTRIES = [
    {"title": "Slime Season 4", "trending_score": 685, "popularity": 116158, "site_url": "https://anilist.co/anime/182205"},
]

EVENT_ENTRIES = [
    {"title": "Cafe A", "venue": "Shibuya", "start_date": "2026-07-20", "end_date": "2026-08-01", "url": "https://x"},
]


def test_render_trend_table_produces_markdown_rows():
    table = render_trend_table(TREND_ENTRIES)
    assert "| 1 | ONE PIECE | 5 | ann, gematsu |" in table
    assert "| 2 | Haikyu!! | 2 | ann |" in table


def test_render_trend_table_respects_limit():
    table = render_trend_table(TREND_ENTRIES, limit=1)
    assert "ONE PIECE" in table
    assert "Haikyu!!" not in table


def test_render_trend_table_handles_empty_entries():
    assert "없습니다" in render_trend_table([])


def test_render_anilist_table_links_title_to_site_url():
    table = render_anilist_table(ANILIST_ENTRIES)
    assert "[Slime Season 4](https://anilist.co/anime/182205)" in table
    assert "685" in table


def test_render_events_table_includes_venue_and_dates():
    table = render_events_table(EVENT_ENTRIES)
    assert "Cafe A" in table
    assert "Shibuya" in table
    assert "2026-07-20" in table
    assert "2026-08-01" in table


def test_render_events_table_handles_empty_events():
    assert "없습니다" in render_events_table([])


def test_replace_marker_section_replaces_existing_content():
    readme = "before\n<!--START_SECTION:demo-->old<!--END_SECTION:demo-->\nafter"
    updated = replace_marker_section(readme, "demo", "new")
    assert "old" not in updated
    assert "<!--START_SECTION:demo-->\nnew\n<!--END_SECTION:demo-->" in updated
    assert updated.startswith("before")
    assert updated.endswith("after")


def test_replace_marker_section_appends_when_markers_absent():
    readme = "just some readme text"
    updated = replace_marker_section(readme, "demo", "new content")
    assert "<!--START_SECTION:demo-->" in updated
    assert "new content" in updated


def test_render_global_report_writes_file_with_sections(tmp_path, monkeypatch):
    trends_dir = tmp_path / "trends"
    trends_dir.mkdir()
    (trends_dir / "global-7d.json").write_text(json.dumps({"entries": TREND_ENTRIES}), encoding="utf-8")
    (trends_dir / "global-30d.json").write_text(json.dumps({"entries": []}), encoding="utf-8")
    raw_dir = tmp_path / "raw"
    (raw_dir / "anilist").mkdir(parents=True)
    (raw_dir / "anilist" / "2026-07-18.json").write_text(json.dumps(ANILIST_ENTRIES), encoding="utf-8")
    reports_dir = tmp_path / "reports"

    monkeypatch.setattr(render_reports, "DATA_TRENDS_DIR", trends_dir)
    monkeypatch.setattr(render_reports, "DATA_RAW_DIR", raw_dir)
    monkeypatch.setattr(render_reports, "REPORTS_DIR", reports_dir)

    content = render_global_report()
    assert "ONE PIECE" in content
    assert "Slime Season 4" in content
    assert (reports_dir / "global.md").exists()


def test_render_japan_report_includes_events_section(tmp_path, monkeypatch):
    trends_dir = tmp_path / "trends"
    trends_dir.mkdir()
    (trends_dir / "japan-7d.json").write_text(json.dumps({"entries": []}), encoding="utf-8")
    (trends_dir / "japan-30d.json").write_text(json.dumps({"entries": []}), encoding="utf-8")
    events_path = tmp_path / "events.json"
    events_path.write_text(json.dumps(EVENT_ENTRIES), encoding="utf-8")
    reports_dir = tmp_path / "reports"

    monkeypatch.setattr(render_reports, "DATA_TRENDS_DIR", trends_dir)
    monkeypatch.setattr(render_reports, "DATA_EVENTS_PATH", events_path)
    monkeypatch.setattr(render_reports, "REPORTS_DIR", reports_dir)

    content = render_japan_report()
    assert "Cafe A" in content
    assert (reports_dir / "japan.md").exists()


def test_update_readme_replaces_markers_and_writes_timestamp(tmp_path, monkeypatch):
    trends_dir = tmp_path / "trends"
    trends_dir.mkdir()
    (trends_dir / "global-7d.json").write_text(json.dumps({"entries": TREND_ENTRIES}), encoding="utf-8")
    (trends_dir / "japan-7d.json").write_text(json.dumps({"entries": []}), encoding="utf-8")
    readme_path = tmp_path / "README.md"
    readme_path.write_text(
        "# nanodesu\n"
        "<!--START_SECTION:global-top5--><!--END_SECTION:global-top5-->\n"
        "<!--START_SECTION:japan-top5--><!--END_SECTION:japan-top5-->\n"
        "<!--START_SECTION:last-updated--><!--END_SECTION:last-updated-->\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(render_reports, "DATA_TRENDS_DIR", trends_dir)
    monkeypatch.setattr(render_reports, "README_PATH", readme_path)

    updated = update_readme()
    assert "ONE PIECE" in updated
    assert "Last updated:" in updated
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv/Scripts/pytest tests/test_render_reports.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'scripts.render_reports'`

- [ ] **Step 3: Implement `scripts/render_reports.py`**

```python
# scripts/render_reports.py
import json
import re
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_TRENDS_DIR = REPO_ROOT / "data" / "trends"
DATA_RAW_DIR = REPO_ROOT / "data" / "raw"
DATA_EVENTS_PATH = REPO_ROOT / "data" / "events" / "japan-events.json"
REPORTS_DIR = REPO_ROOT / "reports"
README_PATH = REPO_ROOT / "README.md"


def load_json(path, default=None):
    path = Path(path)
    if not path.exists():
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def render_trend_table(entries, limit=None):
    rows = entries if limit is None else entries[:limit]
    if not rows:
        return "_아직 집계된 데이터가 없습니다._\n"
    lines = ["| # | Title | Mentions | Sources |", "|---|---|---|---|"]
    for i, entry in enumerate(rows, start=1):
        sources = ", ".join(entry["sources"])
        lines.append(f"| {i} | {entry['title']} | {entry['mentions']} | {sources} |")
    return "\n".join(lines) + "\n"


def render_anilist_table(entries, limit=10):
    rows = entries[:limit]
    if not rows:
        return "_데이터 없음_\n"
    lines = ["| # | Title | Trending | Popularity |", "|---|---|---|---|"]
    for i, entry in enumerate(rows, start=1):
        lines.append(
            f"| {i} | [{entry['title']}]({entry['site_url']}) | {entry['trending_score']} | {entry['popularity']} |"
        )
    return "\n".join(lines) + "\n"


def render_events_table(events):
    if not events:
        return "_예정된 이벤트가 없습니다._\n"
    lines = ["| Title | Venue | Start | End | Source |", "|---|---|---|---|---|"]
    for event in events:
        link = event.get("url") or event.get("source_url", "")
        lines.append(
            f"| {event['title']} | {event.get('venue', '')} | {event.get('start_date') or '-'} | "
            f"{event.get('end_date') or '-'} | [link]({link}) |"
        )
    return "\n".join(lines) + "\n"


def replace_marker_section(readme_text, name, new_body):
    pattern = re.compile(
        r"<!--START_SECTION:" + re.escape(name) + r"-->.*?<!--END_SECTION:" + re.escape(name) + r"-->",
        re.DOTALL,
    )
    replacement = f"<!--START_SECTION:{name}-->\n{new_body}\n<!--END_SECTION:{name}-->"
    if pattern.search(readme_text):
        return pattern.sub(replacement, readme_text)
    return readme_text + "\n\n" + replacement + "\n"


def latest_anilist_entries():
    anilist_dir = DATA_RAW_DIR / "anilist"
    if not anilist_dir.exists():
        return []
    files = sorted(anilist_dir.glob("*.json"))
    if not files:
        return []
    return load_json(files[-1], default=[])


def render_global_report():
    trend_7d = load_json(DATA_TRENDS_DIR / "global-7d.json", default={"entries": []})
    trend_30d = load_json(DATA_TRENDS_DIR / "global-30d.json", default={"entries": []})
    anilist_entries = latest_anilist_entries()

    content = "# Global Trend Report\n\n"
    content += "## AniList Trending Anime\n\n" + render_anilist_table(anilist_entries) + "\n"
    content += "## News Buzz — Last 7 Days\n\n" + render_trend_table(trend_7d["entries"]) + "\n"
    content += "## News Buzz — Last 30 Days\n\n" + render_trend_table(trend_30d["entries"]) + "\n"

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (REPORTS_DIR / "global.md").write_text(content, encoding="utf-8")
    return content


def render_japan_report():
    trend_7d = load_json(DATA_TRENDS_DIR / "japan-7d.json", default={"entries": []})
    trend_30d = load_json(DATA_TRENDS_DIR / "japan-30d.json", default={"entries": []})
    events = load_json(DATA_EVENTS_PATH, default=[])

    content = "# Japan Trend Report\n\n"
    content += "## News Buzz — Last 7 Days\n\n" + render_trend_table(trend_7d["entries"]) + "\n"
    content += "## News Buzz — Last 30 Days\n\n" + render_trend_table(trend_30d["entries"]) + "\n"
    content += "## 콜라보 & 이벤트 일정\n\n" + render_events_table(events) + "\n"

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (REPORTS_DIR / "japan.md").write_text(content, encoding="utf-8")
    return content


def update_readme():
    trend_global_7d = load_json(DATA_TRENDS_DIR / "global-7d.json", default={"entries": []})
    trend_japan_7d = load_json(DATA_TRENDS_DIR / "japan-7d.json", default={"entries": []})

    readme_text = README_PATH.read_text(encoding="utf-8") if README_PATH.exists() else ""
    readme_text = replace_marker_section(
        readme_text, "global-top5", render_trend_table(trend_global_7d["entries"], limit=5)
    )
    readme_text = replace_marker_section(
        readme_text, "japan-top5", render_trend_table(trend_japan_7d["entries"], limit=5)
    )
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    readme_text = replace_marker_section(readme_text, "last-updated", f"Last updated: {timestamp}")

    README_PATH.write_text(readme_text, encoding="utf-8")
    return readme_text


def run():
    render_global_report()
    render_japan_report()
    update_readme()


if __name__ == "__main__":
    run()
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/Scripts/pytest tests/test_render_reports.py -v`
Expected: 11 passed

- [ ] **Step 5: Commit**

```bash
cd "D:/Github/nanodesu"
git add scripts/render_reports.py tests/test_render_reports.py
git commit -m "feat: add report and README-marker rendering stage"
```

---

## Task 13: README.md design with Alice

**Files:**
- Create: `README.md`
- Modify: none

**Interfaces:**
- Consumes: `assets/alice_face.png`, `assets/alice_upper.png`, `assets/alice_fullbody.png` (from Task 1); marker section names `global-top5`, `japan-top5`, `last-updated` (must match `scripts/render_reports.py` from Task 12)

- [ ] **Step 1: Write `README.md`**

```markdown
<div align="center">
  <img src="assets/alice_face.png" width="120" alt="Alice" />

  # nanodesu 🐰📖

  <sub>서브컬쳐(애니메이션·게임) 최신 동향을 Global / Japan 두 축으로 자동 정리하는 트렌드 리포트</sub>

  <!--START_SECTION:last-updated-->
  _아직 자동 갱신이 실행되지 않았습니다._
  <!--END_SECTION:last-updated-->
</div>

---

## 📖 이 레포는 무엇인가요?

`nanodesu`는 GitHub Actions가 월/수/금마다 애니메이션·게임 뉴스, AniList 트렌딩 데이터, 일본 잡지·콜라보카페 정보를 수집해서 **언급량 기반 트렌딩 랭킹(최근 7일 / 30일)** 과 **일본 콜라보 이벤트 캘린더**를 자동으로 갱신하는 저장소입니다.

- 🌐 [Global 리포트 전체 보기](reports/global.md)
- 🎌 [Japan 리포트 전체 보기](reports/japan.md)

## 🌐 Global — News Buzz Top 5 (최근 7일)

<!--START_SECTION:global-top5-->
_아직 집계된 데이터가 없습니다._
<!--END_SECTION:global-top5-->

## 🎌 Japan — News Buzz Top 5 (최근 7일)

<!--START_SECTION:japan-top5-->
_아직 집계된 데이터가 없습니다._
<!--END_SECTION:japan-top5-->

전체 이벤트 캘린더(콜라보 카페·팝업·컨벤션 일정)는 [reports/japan.md](reports/japan.md)에서 확인할 수 있습니다.

## 🛠️ 어떻게 동작하나요?

```
fetch_all.py → extract_mentions.py → rank_trends.py → build_events.py → render_reports.py
     │                │                    │                │                  │
  RSS/API/         watchlist.yaml       7d/30d 윈도우      이벤트 병합       README/reports
  스크레이핑         매칭                집계               ·중복제거·정렬     자동 갱신
```

원자료는 `data/raw/`, 집계 결과는 `data/trends/`·`data/events/`에 날짜별로 버전 관리됩니다. 자세한 아키텍처는 [설계 문서](docs/superpowers/specs/2026-07-18-subculture-trend-tracker-design.md)를 참고하세요.

## 🐰 About Alice

<img src="assets/alice_upper.png" width="200" align="right" alt="Alice upper body" />

이 저장소의 마스코트, **앨리스**입니다. 매번 리포트가 갱신될 때마다 가장 먼저 소식을 확인하는 담당이에요.

<br clear="right"/>
```

- [ ] **Step 2: Verify the README renders sensibly**

Run: `.venv/Scripts/python -c "print(open('README.md', encoding='utf-8').read()[:200])"`
Expected: prints the top of the file without errors (confirms UTF-8 read/write round-trips cleanly on Windows).

- [ ] **Step 3: Commit**

```bash
cd "D:/Github/nanodesu"
git add README.md
git commit -m "docs: add README with Alice mascot and auto-generated report markers"
```

---

## Task 14: GitHub Actions workflow

**Files:**
- Create: `.github/workflows/update-report.yml`

**Interfaces:**
- Consumes: `scripts.fetch_all`, `scripts.extract_mentions`, `scripts.rank_trends`, `scripts.build_events`, `scripts.render_reports` (all as `python -m` invocable modules from Tasks 8–12)

- [ ] **Step 1: Write `.github/workflows/update-report.yml`**

```yaml
name: Update Trend Report

on:
  schedule:
    - cron: '0 13 * * 1,3,5'
  workflow_dispatch:

concurrency:
  group: update-report
  cancel-in-progress: false

permissions:
  contents: write

jobs:
  update:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4
        with:
          fetch-depth: 0

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.12'

      - name: Install dependencies
        run: pip install -r requirements.txt

      - name: Fetch sources
        run: python -m scripts.fetch_all

      - name: Extract mentions
        run: python -m scripts.extract_mentions

      - name: Rank trends
        run: python -m scripts.rank_trends

      - name: Build events
        run: python -m scripts.build_events

      - name: Render reports
        run: python -m scripts.render_reports

      - name: Commit changes if any
        run: |
          git config user.name "github-actions[bot]"
          git config user.email "github-actions[bot]@users.noreply.github.com"
          git add data reports README.md
          if git diff --cached --quiet; then
            echo "No changes to commit."
          else
            git commit -m "chore: update trend report [skip ci]"
            git push
          fi
```

- [ ] **Step 2: Validate YAML syntax locally**

Run: `.venv/Scripts/python -c "import yaml; yaml.safe_load(open('.github/workflows/update-report.yml', encoding='utf-8'))" && echo VALID`
Expected: `VALID`

- [ ] **Step 3: Commit**

```bash
cd "D:/Github/nanodesu"
git add .github/workflows/update-report.yml
git commit -m "ci: add Mon/Wed/Fri GitHub Actions pipeline with change-guarded commit"
```

---

## Task 15: End-to-end smoke run, GitHub repo creation, and push

**Files:** none created — this task validates the wired-together pipeline and publishes the repo.

**Interfaces:** none new — exercises every module from Tasks 2–12 together via `fetch_all.run()` → `extract_mentions.run()` → `rank_trends.run()` → `build_events.run()` → `render_reports.run()`.

- [ ] **Step 1: Run the full pipeline once against live sources**

```bash
cd "D:/Github/nanodesu"
.venv/Scripts/python -m scripts.fetch_all
.venv/Scripts/python -m scripts.extract_mentions
.venv/Scripts/python -m scripts.rank_trends
.venv/Scripts/python -m scripts.build_events
.venv/Scripts/python -m scripts.render_reports
```

Expected: no unhandled exception; `data/status.json` is written. Inspect it —

```bash
.venv/Scripts/python -c "import json; print(json.dumps(json.load(open('data/status.json', encoding='utf-8')), indent=2, ensure_ascii=False))"
```

Every entry should show `"ok": true` except possibly `reddit_gachagaming` (marked `"optional": true` in `config/sources.yaml`, tolerated per the spec's Section 8 error-handling design). If any **non-optional** source shows `"ok": false`, open its `"error"` message, check whether the site changed its feed URL or is temporarily down, and fix the URL in `config/sources.yaml` (or drop it with a comment) before proceeding — don't push a report built on a permanently broken required source without at least noting it.

- [ ] **Step 2: Inspect the generated reports and README**

```bash
.venv/Scripts/python -c "print(open('reports/global.md', encoding='utf-8').read())"
.venv/Scripts/python -c "print(open('reports/japan.md', encoding='utf-8').read())"
.venv/Scripts/python -c "print(open('README.md', encoding='utf-8').read())"
```

Confirm: AniList table has real entries, at least one of the two regions' trend tables has real mention entries (if both are empty, the watchlist likely needs broader aliases — that's a config tweak, not a pipeline bug), and README's marker sections were replaced (no literal `_아직 집계된 데이터가 없습니다._` placeholder left if any mentions were found).

- [ ] **Step 3: Run the full test suite once more before publishing**

Run: `.venv/Scripts/pytest -v`
Expected: all tests from Tasks 1–12 pass (no network calls in the suite itself — only Step 1 above touched the network).

- [ ] **Step 4: Commit the first real data snapshot**

```bash
cd "D:/Github/nanodesu"
git add data reports README.md
git commit -m "chore: first live data snapshot and rendered reports"
```

- [ ] **Step 5: Create the private GitHub repo and push**

```bash
cd "D:/Github/nanodesu"
gh repo create nanodesu --private --source=. --remote=origin
git push -u origin master
```

Expected: `gh repo create` prints the new repo's URL; `git push` completes without error.

- [ ] **Step 6: Verify the workflow is registered on GitHub**

```bash
gh workflow list --repo <your-github-username>/nanodesu
```

Expected: `Update Trend Report` appears in the list with state `active`. (A manual trigger can be tested with `gh workflow run "Update Trend Report" --repo <your-github-username>/nanodesu` once the push has landed.)

---

## Addendum (post-launch): deferred spec features, added on request

Tasks 1-15 shipped the full pipeline; the final whole-branch review found two
spec features (design spec §6 and §9) that were silently trimmed during
planning and never became plan tasks. The user asked for both to be added now.

## Task 16: `scripts/sync_watchlist.py` — auto-refresh watchlist from AniList trending

**Files:**
- Create: `scripts/sync_watchlist.py`
- Test: `tests/test_sync_watchlist.py`
- Modify: `.github/workflows/update-report.yml` (add a pipeline step + include `config/watchlist.yaml` in the commit-guard `git add`)

**Interfaces:**
- Produces: `load_watchlist_data(path) -> dict` (`{"titles": [...]}`), `flatten_known_names(watchlist_data) -> set[str]` (lowercased canonical+aliases), `find_new_titles(anilist_entries, watchlist_data) -> list[str]`, `add_titles_to_watchlist(watchlist_data, new_titles) -> dict`, `load_latest_anilist_entries(raw_dir) -> list[dict]`, `run(anilist_raw_dir=ANILIST_RAW_DIR, watchlist_path=WATCHLIST_PATH) -> list[str]` (returns the titles actually added; empty list if nothing new)
- Consumes: `data/raw/anilist/<date>.json` (AniList entries, `{"title", ...}` shape from Task 4), `config/watchlist.yaml` (Task 9's `{"titles": [{"canonical", "aliases"}]}` shape)

- [ ] **Step 1: Write the failing tests**

```python
# tests/test_sync_watchlist.py
import json
import yaml

from scripts.sync_watchlist import (
    load_watchlist_data,
    flatten_known_names,
    find_new_titles,
    add_titles_to_watchlist,
    load_latest_anilist_entries,
    run,
)

SAMPLE_WATCHLIST = {
    "titles": [
        {"canonical": "ONE PIECE", "aliases": ["ワンピース", "One Piece"]},
        {"canonical": "Haikyu!!", "aliases": ["ハイキュー"]},
    ]
}


def test_flatten_known_names_includes_canonical_and_aliases_lowercased():
    known = flatten_known_names(SAMPLE_WATCHLIST)
    assert "one piece" in known
    assert "ワンピース" in known
    assert "haikyu!!" in known
    assert "ハイキュー" in known


def test_find_new_titles_excludes_already_known_case_insensitive():
    anilist_entries = [
        {"title": "one piece"},
        {"title": "Frieren: Beyond Journey's End"},
    ]
    new_titles = find_new_titles(anilist_entries, SAMPLE_WATCHLIST)
    assert new_titles == ["Frieren: Beyond Journey's End"]


def test_find_new_titles_dedupes_within_same_anilist_batch():
    anilist_entries = [
        {"title": "Frieren: Beyond Journey's End"},
        {"title": "frieren: beyond journey's end"},
    ]
    new_titles = find_new_titles(anilist_entries, SAMPLE_WATCHLIST)
    assert new_titles == ["Frieren: Beyond Journey's End"]


def test_find_new_titles_skips_blank_titles():
    anilist_entries = [{"title": ""}, {"title": "  "}]
    assert find_new_titles(anilist_entries, SAMPLE_WATCHLIST) == []


def test_add_titles_to_watchlist_appends_new_entries_with_empty_aliases():
    updated = add_titles_to_watchlist(SAMPLE_WATCHLIST, ["New Show"])
    assert updated["titles"][-1] == {"canonical": "New Show", "aliases": []}
    assert len(updated["titles"]) == 3
    assert updated["titles"][0] == SAMPLE_WATCHLIST["titles"][0]


def test_load_latest_anilist_entries_reads_most_recent_file(tmp_path):
    raw_dir = tmp_path / "anilist"
    raw_dir.mkdir()
    (raw_dir / "2026-07-16.json").write_text(json.dumps([{"title": "Old"}]), encoding="utf-8")
    (raw_dir / "2026-07-18.json").write_text(json.dumps([{"title": "New"}]), encoding="utf-8")
    entries = load_latest_anilist_entries(raw_dir=raw_dir)
    assert entries == [{"title": "New"}]


def test_load_latest_anilist_entries_returns_empty_when_no_files(tmp_path):
    assert load_latest_anilist_entries(raw_dir=tmp_path / "missing") == []


def test_run_writes_updated_watchlist_and_returns_new_titles(tmp_path):
    raw_dir = tmp_path / "anilist"
    raw_dir.mkdir()
    (raw_dir / "2026-07-18.json").write_text(
        json.dumps([{"title": "ONE PIECE"}, {"title": "Frieren: Beyond Journey's End"}]),
        encoding="utf-8",
    )
    watchlist_path = tmp_path / "watchlist.yaml"
    watchlist_path.write_text(yaml.safe_dump(SAMPLE_WATCHLIST, allow_unicode=True), encoding="utf-8")

    added = run(anilist_raw_dir=raw_dir, watchlist_path=watchlist_path)

    assert added == ["Frieren: Beyond Journey's End"]
    updated = yaml.safe_load(watchlist_path.read_text(encoding="utf-8"))
    canonicals = [e["canonical"] for e in updated["titles"]]
    assert "Frieren: Beyond Journey's End" in canonicals
    assert "ONE PIECE" in canonicals


def test_run_does_not_rewrite_file_when_nothing_new(tmp_path):
    raw_dir = tmp_path / "anilist"
    raw_dir.mkdir()
    (raw_dir / "2026-07-18.json").write_text(json.dumps([{"title": "ONE PIECE"}]), encoding="utf-8")
    watchlist_path = tmp_path / "watchlist.yaml"
    original_text = yaml.safe_dump(SAMPLE_WATCHLIST, allow_unicode=True)
    watchlist_path.write_text(original_text, encoding="utf-8")
    before_mtime = watchlist_path.stat().st_mtime_ns

    added = run(anilist_raw_dir=raw_dir, watchlist_path=watchlist_path)

    assert added == []
    assert watchlist_path.stat().st_mtime_ns == before_mtime
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv/Scripts/pytest tests/test_sync_watchlist.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'scripts.sync_watchlist'`

- [ ] **Step 3: Implement `scripts/sync_watchlist.py`**

```python
# scripts/sync_watchlist.py
import json
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
WATCHLIST_PATH = REPO_ROOT / "config" / "watchlist.yaml"
ANILIST_RAW_DIR = REPO_ROOT / "data" / "raw" / "anilist"


def load_watchlist_data(path=WATCHLIST_PATH):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {"titles": []}


def flatten_known_names(watchlist_data):
    known = set()
    for entry in watchlist_data.get("titles", []):
        known.add(entry["canonical"].strip().lower())
        for alias in entry.get("aliases", []):
            known.add(alias.strip().lower())
    return known


def find_new_titles(anilist_entries, watchlist_data):
    known = flatten_known_names(watchlist_data)
    new_titles = []
    seen_this_call = set()
    for entry in anilist_entries:
        title = entry.get("title", "").strip()
        if not title:
            continue
        key = title.lower()
        if key in known or key in seen_this_call:
            continue
        seen_this_call.add(key)
        new_titles.append(title)
    return new_titles


def add_titles_to_watchlist(watchlist_data, new_titles):
    titles = list(watchlist_data.get("titles", []))
    for title in new_titles:
        titles.append({"canonical": title, "aliases": []})
    return {"titles": titles}


def load_latest_anilist_entries(raw_dir=ANILIST_RAW_DIR):
    if not raw_dir.exists():
        return []
    files = sorted(raw_dir.glob("*.json"))
    if not files:
        return []
    with open(files[-1], encoding="utf-8") as f:
        return json.load(f)


def run(anilist_raw_dir=ANILIST_RAW_DIR, watchlist_path=WATCHLIST_PATH):
    watchlist_data = load_watchlist_data(watchlist_path)
    anilist_entries = load_latest_anilist_entries(anilist_raw_dir)
    new_titles = find_new_titles(anilist_entries, watchlist_data)
    if new_titles:
        updated = add_titles_to_watchlist(watchlist_data, new_titles)
        with open(watchlist_path, "w", encoding="utf-8") as f:
            yaml.safe_dump(updated, f, allow_unicode=True, sort_keys=False)
    return new_titles


if __name__ == "__main__":
    added = run()
    if added:
        print(f"Added {len(added)} new title(s) to watchlist: {added}")
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/Scripts/pytest tests/test_sync_watchlist.py -v`
Expected: 9 passed

- [ ] **Step 5: Wire into the GitHub Actions workflow**

In `.github/workflows/update-report.yml`, add a new step between "Fetch sources" and "Extract mentions":

```yaml
      - name: Sync watchlist from AniList trending
        run: python -m scripts.sync_watchlist
```

And change the commit step's `git add` line from:
```yaml
          git add data reports README.md
```
to:
```yaml
          git add data reports README.md config/watchlist.yaml
```
(so an automated watchlist update is committed alongside the report — `config/sources.yaml` and `config/conventions.yaml` stay manually-maintained and are deliberately not added here.)

Validate: `.venv/Scripts/python -c "import yaml; yaml.safe_load(open('.github/workflows/update-report.yml', encoding='utf-8'))"` still parses cleanly.

- [ ] **Step 6: Commit**

```bash
cd "D:/Github/nanodesu"
git add scripts/sync_watchlist.py tests/test_sync_watchlist.py .github/workflows/update-report.yml
git commit -m "feat: auto-refresh watchlist from AniList trending results"
```

---

## Task 17: Trending Δ (rank-change) indicator

**Files:**
- Modify: `scripts/rank_trends.py`
- Modify: `scripts/render_reports.py`
- Modify: `tests/test_rank_trends.py`
- Modify: `tests/test_render_reports.py`

**Interfaces:**
- Produces (new, in `rank_trends.py`): `load_previous_ranks(path) -> dict[str, int]` (title → 1-indexed rank from the trend file already on disk at that path, `{}` if the file doesn't exist yet), `attach_deltas(entries, previous_ranks) -> list[dict]` (adds a `"delta"` key to each entry: positive int if the title rose in rank since the previous render, negative if it fell, `0` if unchanged, `None` if the title wasn't present in the previous render)
- Changes trend entry shape from `{"title", "mentions", "sources"}` to `{"title", "mentions", "sources", "delta"}` — this is a superset, so it does not break `render_reports.py`'s existing field access, only the rendering needs updating to show it.
- Produces (new, in `render_reports.py`): `format_delta(delta) -> str` (`"NEW"` if `None`, `"▲{n}"` if positive, `"▼{n}"` if negative, `"-"` if zero)

- [ ] **Step 1: Write the failing tests for `rank_trends.py`'s delta logic**

Add to `tests/test_rank_trends.py`:

```python
from scripts.rank_trends import load_previous_ranks, attach_deltas


def test_load_previous_ranks_reads_existing_trend_file(tmp_path):
    path = tmp_path / "global-7d.json"
    path.write_text(
        json.dumps({"entries": [{"title": "A", "mentions": 5, "sources": []}, {"title": "B", "mentions": 3, "sources": []}]}),
        encoding="utf-8",
    )
    assert load_previous_ranks(path) == {"A": 1, "B": 2}


def test_load_previous_ranks_returns_empty_dict_when_file_absent(tmp_path):
    assert load_previous_ranks(tmp_path / "missing.json") == {}


def test_attach_deltas_marks_risen_fallen_unchanged_and_new():
    entries = [{"title": "B", "mentions": 9, "sources": []}, {"title": "A", "mentions": 5, "sources": []}, {"title": "C", "mentions": 1, "sources": []}]
    previous_ranks = {"A": 1, "B": 2}
    result = attach_deltas(entries, previous_ranks)
    assert result[0]["delta"] == 1
    assert result[1]["delta"] == -1
    assert result[2]["delta"] is None
```

Add `import json` at the top of `tests/test_rank_trends.py` if not already present (it already is, from Task 10).

- [ ] **Step 2: Run tests to verify they fail**

Run: `.venv/Scripts/pytest tests/test_rank_trends.py -v -k "previous_ranks or attach_deltas"`
Expected: FAIL — `ImportError: cannot import name 'load_previous_ranks'`

- [ ] **Step 3: Implement the delta logic in `scripts/rank_trends.py`**

Add these two functions (near `build_trend_report`):

```python
def load_previous_ranks(path):
    path = Path(path)
    if not path.exists():
        return {}
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return {entry["title"]: idx + 1 for idx, entry in enumerate(data.get("entries", []))}


def attach_deltas(entries, previous_ranks):
    for idx, entry in enumerate(entries):
        current_rank = idx + 1
        previous_rank = previous_ranks.get(entry["title"])
        entry["delta"] = (previous_rank - current_rank) if previous_rank is not None else None
    return entries
```

Add `from pathlib import Path` to the imports if not already present (it already is, from Task 10).

Then update `run()` so each output file's previous ranks are captured BEFORE that file is overwritten, and attached to the freshly-ranked entries:

```python
def run(reference_date=None, mentions_dir=DATA_MENTIONS_DIR, out_dir=DATA_TRENDS_DIR):
    reference_date = reference_date or datetime.now(timezone.utc).date()
    all_mentions = load_all_mentions(mentions_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for region in REGIONS:
        for window_days in WINDOWS:
            out_path = out_dir / f"{region}-{window_days}d.json"
            previous_ranks = load_previous_ranks(out_path)
            report = build_trend_report(all_mentions, region, window_days, reference_date)
            report["entries"] = attach_deltas(report["entries"], previous_ranks)
            with open(out_path, "w", encoding="utf-8") as f:
                json.dump(report, f, ensure_ascii=False, indent=2)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `.venv/Scripts/pytest tests/test_rank_trends.py -v`
Expected: all tests pass (existing 6 + 3 new = 9)

- [ ] **Step 5: Write the failing tests for `render_reports.py`'s delta rendering**

Add to `tests/test_render_reports.py`:

```python
from scripts.render_reports import format_delta

TREND_ENTRIES_WITH_DELTA = [
    {"title": "ONE PIECE", "mentions": 5, "sources": ["ann", "gematsu"], "delta": 2},
    {"title": "Haikyu!!", "mentions": 3, "sources": ["ann"], "delta": -1},
    {"title": "Chainsaw Man", "mentions": 2, "sources": ["ann"], "delta": 0},
    {"title": "New Show", "mentions": 1, "sources": ["ann"], "delta": None},
]


def test_format_delta_formats_all_four_cases():
    assert format_delta(2) == "▲2"
    assert format_delta(-1) == "▼1"
    assert format_delta(0) == "-"
    assert format_delta(None) == "NEW"


def test_render_trend_table_includes_delta_column():
    table = render_trend_table(TREND_ENTRIES_WITH_DELTA)
    assert "| # | Title | Mentions | Δ | Sources |" in table
    assert "| 1 | ONE PIECE | 5 | ▲2 | ann, gematsu |" in table
    assert "| 2 | Haikyu!! | 3 | ▼1 | ann |" in table
    assert "| 3 | Chainsaw Man | 2 | - | ann |" in table
    assert "| 4 | New Show | 1 | NEW | ann |" in table
```

Note: this changes `render_trend_table`'s existing header/row format (adds a column), so the pre-existing tests `test_render_trend_table_produces_markdown_rows` and `test_render_trend_table_respects_limit` (from Task 12) must be updated to include `"delta"` in their `TREND_ENTRIES` fixture and to assert against the new column layout — update those two tests' `TREND_ENTRIES` fixture at the top of the file to add a `"delta"` key to each dict (e.g. `"delta": 2` and `"delta": None`), and update their row-string assertions to include the `Δ` column in the expected position, consistent with the format shown above.

- [ ] **Step 6: Run tests to verify they fail**

Run: `.venv/Scripts/pytest tests/test_render_reports.py -v`
Expected: FAIL — `ImportError: cannot import name 'format_delta'` and/or assertion failures on the updated row-format tests

- [ ] **Step 7: Implement delta rendering in `scripts/render_reports.py`**

Add `format_delta` and update `render_trend_table`:

```python
def format_delta(delta):
    if delta is None:
        return "NEW"
    if delta > 0:
        return f"▲{delta}"
    if delta < 0:
        return f"▼{abs(delta)}"
    return "-"


def render_trend_table(entries, limit=None):
    rows = entries if limit is None else entries[:limit]
    if not rows:
        return "_아직 집계된 데이터가 없습니다._\n"
    lines = ["| # | Title | Mentions | Δ | Sources |", "|---|---|---|---|---|"]
    for i, entry in enumerate(rows, start=1):
        sources = ", ".join(entry["sources"])
        delta_str = format_delta(entry.get("delta"))
        lines.append(f"| {i} | {entry['title']} | {entry['mentions']} | {delta_str} | {sources} |")
    return "\n".join(lines) + "\n"
```

- [ ] **Step 8: Run tests to verify they pass**

Run: `.venv/Scripts/pytest tests/test_render_reports.py -v`
Expected: all tests pass

- [ ] **Step 9: Regenerate committed data and reports from the fixed pipeline**

Since `data/trends/*.json` already exists from the live run, re-run the now-delta-aware stage so committed data matches the new shape (no network calls):

```bash
cd "D:/Github/nanodesu"
.venv/Scripts/python -m scripts.rank_trends
.venv/Scripts/python -m scripts.render_reports
```

Every entry should show `"delta": null` on this first delta-aware run (there is no earlier delta-aware snapshot to compare against — this is expected and correct, not a bug: `load_previous_ranks` reads the pre-delta file, which has no `"delta"` key but does have `"entries"` with titles/order, so ranks ARE captured correctly from it; only entries that are brand new to the ranking would show `None` for a different reason). Confirm `reports/global.md` and `reports/japan.md` render a `Δ` column, and README's top-5 sections do too.

- [ ] **Step 10: Run the full test suite once**

Run: `.venv/Scripts/pytest -v`
Expected: all tests pass, no regressions

- [ ] **Step 11: Commit**

```bash
cd "D:/Github/nanodesu"
git add scripts/rank_trends.py scripts/render_reports.py tests/test_rank_trends.py tests/test_render_reports.py data reports README.md
git commit -m "feat: add rank-change (Δ) indicator to trend tables"
```

---

## Self-Review Notes

- **Spec coverage:** Every section of the design spec has a task — scaffolding (1), all Global sources (2–5, 8), all Japan sources (6–8), event calendar (6, 11), trending computation (9–10), automation (14), README/Alice (13), and a real end-to-end validation + repo creation (15). The three documented deviations (Walkerplus/コラボカフェ本舗 dropped, conventions as YAML not scrapers, Dengeki Online dropped) are called out explicitly above rather than silently shipped.
- **Placeholder scan:** No TBD/TODO markers; every step has complete, runnable code or an exact command with expected output.
- **Type consistency:** Raw item shape (`title`/`url`/`published`/`source`/`region`/`summary`) is identical across every fetcher (Tasks 3–7) and consumed as-is by `collect_items_for_date`/`extract_mentions_from_items` (Task 9). Mention record shape (`watch_title`/`region`/`date`/`source`/`item_url`) is produced in Task 9 and consumed unchanged in Task 10's `rank_mentions`. Event shape (`title`/`venue`/`start_date`/`end_date`/`url or source_url`/`source_site`) is produced in Tasks 6 and 11 and consumed unchanged by Task 12's `render_events_table`. Marker section names (`global-top5`, `japan-top5`, `last-updated`) match exactly between Task 12's `render_reports.py` and Task 13's `README.md`.
