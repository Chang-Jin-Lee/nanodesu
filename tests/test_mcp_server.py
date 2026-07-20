from plugin.server.nanodesu_mcp import cached_fetch


def test_cached_fetch_calls_fetch_fn_once_within_ttl():
    cache = {}
    calls = []

    def fetch_fn():
        calls.append(1)
        return "value"

    assert cached_fetch("k", fetch_fn, cache, ttl_seconds=600, now=100) == "value"
    assert cached_fetch("k", fetch_fn, cache, ttl_seconds=600, now=200) == "value"
    assert len(calls) == 1


def test_cached_fetch_refetches_after_ttl_expires():
    cache = {}
    calls = []

    def fetch_fn():
        calls.append(1)
        return "value"

    cached_fetch("k", fetch_fn, cache, ttl_seconds=600, now=100)
    cached_fetch("k", fetch_fn, cache, ttl_seconds=600, now=800)
    assert len(calls) == 2


def test_cached_fetch_uses_separate_entries_per_key():
    cache = {}
    calls = []

    def make_fetch_fn(value):
        def fetch_fn():
            calls.append(value)
            return value
        return fetch_fn

    cached_fetch("a", make_fetch_fn("A"), cache, ttl_seconds=600, now=100)
    cached_fetch("b", make_fetch_fn("B"), cache, ttl_seconds=600, now=100)
    assert calls == ["A", "B"]
