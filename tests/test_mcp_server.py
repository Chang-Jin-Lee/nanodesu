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


from plugin.server.nanodesu_mcp import trend_data_url, format_trends_result

SAMPLE_TREND_REPORT = {
    "generated_at": "2026-07-19T05:32:04.724600+00:00",
    "region": "global",
    "category": "anime",
    "window_days": 7,
    "entries": [
        {"title": "Bleach", "mentions": 5, "sources": ["animecorner", "gematsu"], "delta": 1},
        {"title": "Jaadugar: A Witch in Mongolia", "mentions": 3, "sources": ["ann"], "delta": None},
    ],
}


def test_trend_data_url_builds_expected_path():
    url = trend_data_url("global", "anime", 7)
    assert url == (
        "https://raw.githubusercontent.com/Chang-Jin-Lee/nanodesu/master/"
        "data/trends/global-anime-7d.json"
    )


def test_format_trends_result_assigns_ranks_in_order():
    result = format_trends_result(SAMPLE_TREND_REPORT)
    assert [e["rank"] for e in result["entries"]] == [1, 2]
    assert result["entries"][0]["title"] == "Bleach"


def test_format_trends_result_preserves_null_delta_for_new_entries():
    result = format_trends_result(SAMPLE_TREND_REPORT)
    assert result["entries"][1]["delta"] is None


def test_format_trends_result_carries_metadata_through():
    result = format_trends_result(SAMPLE_TREND_REPORT)
    assert result["region"] == "global"
    assert result["category"] == "anime"
    assert result["window_days"] == 7
    assert result["generated_at"] == "2026-07-19T05:32:04.724600+00:00"


def test_format_trends_result_handles_empty_entries():
    empty_report = {**SAMPLE_TREND_REPORT, "entries": []}
    result = format_trends_result(empty_report)
    assert result["entries"] == []
