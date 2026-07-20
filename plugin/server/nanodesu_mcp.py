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
