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
