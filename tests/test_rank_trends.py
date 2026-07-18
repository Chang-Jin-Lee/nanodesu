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


def test_rank_mentions_dedupes_same_item_url_across_runs():
    mentions = [
        {"watch_title": "ONE PIECE", "region": "global", "date": "2026-07-14", "source": "ann", "item_url": "https://ann/1"},
        {"watch_title": "ONE PIECE", "region": "global", "date": "2026-07-16", "source": "ann", "item_url": "https://ann/1"},
    ]
    ranked = rank_mentions(mentions, region="global")
    assert len(ranked) == 1
    assert ranked[0]["mentions"] == 1


def test_rank_mentions_counts_distinct_item_urls_separately():
    mentions = [
        {"watch_title": "ONE PIECE", "region": "global", "date": "2026-07-14", "source": "ann", "item_url": "https://ann/1"},
        {"watch_title": "ONE PIECE", "region": "global", "date": "2026-07-16", "source": "ann", "item_url": "https://ann/2"},
    ]
    ranked = rank_mentions(mentions, region="global")
    assert len(ranked) == 1
    assert ranked[0]["mentions"] == 2


def test_rank_mentions_does_not_collapse_missing_item_urls():
    mentions = [
        {"watch_title": "ONE PIECE", "region": "global", "date": "2026-07-14", "source": "ann", "item_url": ""},
        {"watch_title": "ONE PIECE", "region": "global", "date": "2026-07-16", "source": "gematsu", "item_url": ""},
    ]
    ranked = rank_mentions(mentions, region="global")
    assert len(ranked) == 1
    assert ranked[0]["mentions"] == 2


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
