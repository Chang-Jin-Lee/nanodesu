"""MCP server exposing nanodesu trend and event data to Claude.

Data is always fetched live from GitHub (raw.githubusercontent.com) so
results reflect the latest Mon/Wed/Fri pipeline run regardless of when the
plugin was installed.
"""


def cached_fetch(key, fetch_fn, cache, ttl_seconds, now):
    """Return fetch_fn() cached in `cache` (a dict) under `key` for ttl_seconds.

    `cache` is mutated in place: key -> (cached_at, value). `now` is supplied
    by the caller so this is testable without a real clock.
    """
    entry = cache.get(key)
    if entry is not None:
        cached_at, value = entry
        if now - cached_at < ttl_seconds:
            return value
    value = fetch_fn()
    cache[key] = (now, value)
    return value


RAW_BASE_URL = "https://raw.githubusercontent.com/Chang-Jin-Lee/nanodesu/master"


def trend_data_url(region, category, window_days):
    return f"{RAW_BASE_URL}/data/trends/{region}-{category}-{window_days}d.json"


def format_trends_result(trend_report):
    """Shape a raw data/trends/*.json document into the tool's return payload."""
    entries = trend_report.get("entries", [])
    return {
        "region": trend_report["region"],
        "category": trend_report["category"],
        "window_days": trend_report["window_days"],
        "generated_at": trend_report["generated_at"],
        "entries": [
            {
                "rank": idx + 1,
                "title": entry["title"],
                "mentions": entry["mentions"],
                "delta": entry.get("delta"),
                "sources": entry.get("sources", []),
            }
            for idx, entry in enumerate(entries)
        ],
    }


EVENTS_PATH = "data/events/japan-events.json"


def event_matches(event, query=None, category=None, active_on=None):
    if query:
        haystack = f"{event.get('title', '')} {event.get('description', '')}".lower()
        if query.lower() not in haystack:
            return False
    if category is not None and event.get("category") != category:
        return False
    if active_on is not None:
        start = event.get("start_date")
        end = event.get("end_date")
        if start is None or active_on < start:
            return False
        if end is not None and active_on > end:
            return False
    return True


def _event_sort_key(event):
    start = event.get("start_date")
    return (start is not None, start or "")


def filter_events(events, query=None, category=None, active_on=None, limit=20):
    matched = [
        event
        for event in events
        if event_matches(event, query=query, category=category, active_on=active_on)
    ]
    matched.sort(key=_event_sort_key, reverse=True)
    return matched[:limit]


import time
from typing import Literal

import requests
from mcp.server.fastmcp import FastMCP

CACHE_TTL_SECONDS = 600
_CACHE = {}

mcp = FastMCP("nanodesu")


def _http_get_json(url):
    response = requests.get(url, timeout=15)
    response.raise_for_status()
    return response.json()


def fetch_json(url):
    return cached_fetch(
        key=url,
        fetch_fn=lambda: _http_get_json(url),
        cache=_CACHE,
        ttl_seconds=CACHE_TTL_SECONDS,
        now=time.monotonic(),
    )


def _get_trends_impl(region, category, window_days):
    trend_report = fetch_json(trend_data_url(region, category, window_days))
    return format_trends_result(trend_report)


@mcp.tool()
def get_trends(
    region: Literal["global", "japan"],
    category: Literal["anime", "game"],
    window_days: Literal[7, 30],
) -> dict:
    """Get anime/game buzz rankings for a region, category, and time window.

    Data is aggregated from RSS/API mentions over the trailing window and
    refreshed every Mon/Wed/Fri.
    """
    return _get_trends_impl(region, category, window_days)


def _search_events_impl(query, category, active_on, limit):
    events = fetch_json(f"{RAW_BASE_URL}/{EVENTS_PATH}")
    results = filter_events(
        events,
        query=query or None,
        category=category or None,
        active_on=active_on or None,
        limit=limit,
    )
    return {"count": len(results), "events": results}


@mcp.tool()
def search_japan_events(
    query: str = "",
    category: str = "",
    active_on: str = "",
    limit: int = 20,
) -> dict:
    """Search Japan collab-cafe, pop-up-store, and convention events.

    Args:
        query: case-insensitive substring match on title/description.
        category: exact match, e.g. "ポップアップストア", "コラボカフェ".
        active_on: a YYYY-MM-DD date; only events running on that date are returned.
        limit: max number of events to return (default 20).
    """
    return _search_events_impl(query, category, active_on, limit)


if __name__ == "__main__":
    mcp.run()
