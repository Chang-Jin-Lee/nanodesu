import plugin.server.nanodesu_mcp as nanodesu_mcp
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


from plugin.server.nanodesu_mcp import event_matches, filter_events

SAMPLE_EVENTS = [
    {
        "title": "Mandalorian Pop-up",
        "description": "Star Wars goods",
        "category": "ニュース",
        "start_date": "2026-07-16",
        "end_date": "2026-07-26",
    },
    {
        "title": "Sakura Momoko Store",
        "description": "Sakura Momoko yumeiro shoten",
        "category": "ポップアップストア",
        "start_date": "2026-07-17",
        "end_date": "2026-08-03",
    },
    {
        "title": "Tamagotchi Kuji",
        "description": "Ichiban kuji tamagotchi",
        "category": "くじ / プライズ / ガチャ",
        "start_date": "2026-07-25",
        "end_date": None,
    },
]


def test_event_matches_query_is_case_insensitive_substring_on_title_and_description():
    assert event_matches(SAMPLE_EVENTS[0], query="star wars", category=None, active_on=None) is True
    assert event_matches(SAMPLE_EVENTS[0], query="pokemon", category=None, active_on=None) is False


def test_event_matches_category_exact_match():
    assert event_matches(SAMPLE_EVENTS[1], query=None, category="ポップアップストア", active_on=None) is True
    assert event_matches(SAMPLE_EVENTS[1], query=None, category="ニュース", active_on=None) is False


def test_event_matches_active_on_within_range():
    assert event_matches(SAMPLE_EVENTS[0], query=None, category=None, active_on="2026-07-20") is True
    assert event_matches(SAMPLE_EVENTS[0], query=None, category=None, active_on="2026-08-01") is False


def test_event_matches_active_on_treats_null_end_date_as_ongoing():
    assert event_matches(SAMPLE_EVENTS[2], query=None, category=None, active_on="2026-12-31") is True
    assert event_matches(SAMPLE_EVENTS[2], query=None, category=None, active_on="2026-07-01") is False


def test_filter_events_sorts_newest_start_date_first():
    result = filter_events(SAMPLE_EVENTS)
    titles = [e["title"] for e in result]
    assert titles == ["Tamagotchi Kuji", "Sakura Momoko Store", "Mandalorian Pop-up"]


def test_filter_events_sorts_null_start_date_last():
    events = SAMPLE_EVENTS + [
        {"title": "No Date", "description": "", "category": None, "start_date": None, "end_date": None}
    ]
    result = filter_events(events)
    assert result[-1]["title"] == "No Date"


def test_filter_events_respects_limit():
    result = filter_events(SAMPLE_EVENTS, limit=1)
    assert len(result) == 1
    assert result[0]["title"] == "Tamagotchi Kuji"


def test_filter_events_applies_all_filters_together():
    result = filter_events(SAMPLE_EVENTS, category="ポップアップストア", active_on="2026-07-20")
    assert [e["title"] for e in result] == ["Sakura Momoko Store"]


def test_get_trends_impl_calls_fetch_json_with_correct_url_and_formats_result(monkeypatch):
    sample_report = {
        "generated_at": "2026-07-19T00:00:00+00:00",
        "region": "global",
        "category": "anime",
        "window_days": 7,
        "entries": [{"title": "X", "mentions": 3, "sources": ["a"], "delta": None}],
    }
    captured_urls = []

    def fake_fetch_json(url):
        captured_urls.append(url)
        return sample_report

    monkeypatch.setattr(nanodesu_mcp, "fetch_json", fake_fetch_json)

    result = nanodesu_mcp._get_trends_impl("global", "anime", 7)

    assert captured_urls == [
        "https://raw.githubusercontent.com/Chang-Jin-Lee/nanodesu/master/data/trends/global-anime-7d.json"
    ]
    assert result["entries"][0]["rank"] == 1
    assert result["entries"][0]["title"] == "X"


def test_search_events_impl_calls_fetch_json_with_events_url_and_filters(monkeypatch):
    sample_events = [
        {"title": "A", "description": "", "category": "ニュース", "start_date": "2026-07-16", "end_date": "2026-07-26"},
        {"title": "B", "description": "", "category": "グッズ", "start_date": "2026-07-20", "end_date": None},
    ]
    captured_urls = []

    def fake_fetch_json(url):
        captured_urls.append(url)
        return sample_events

    monkeypatch.setattr(nanodesu_mcp, "fetch_json", fake_fetch_json)

    result = nanodesu_mcp._search_events_impl("", "グッズ", "", 20)

    assert captured_urls == [
        "https://raw.githubusercontent.com/Chang-Jin-Lee/nanodesu/master/data/events/japan-events.json"
    ]
    assert result["count"] == 1
    assert result["events"][0]["title"] == "B"


def test_search_events_impl_defaults_to_all_events_when_no_filters_given(monkeypatch):
    sample_events = [
        {"title": "A", "description": "", "category": "ニュース", "start_date": "2026-07-16", "end_date": "2026-07-26"},
    ]
    monkeypatch.setattr(nanodesu_mcp, "fetch_json", lambda url: sample_events)

    result = nanodesu_mcp._search_events_impl("", "", "", 20)

    assert result["count"] == 1
    assert result["events"][0]["title"] == "A"
