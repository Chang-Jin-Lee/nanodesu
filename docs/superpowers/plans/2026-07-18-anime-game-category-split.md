# Anime/Game Category Split Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Split every News Buzz ranking surface by `category` (anime | game) in addition to the existing `region` (global | japan) axis.

**Architecture:** `category` lives on each watchlist entry, gets stamped onto mention records by `extract_mentions.py`, becomes a third loop axis in `rank_trends.py` (8 output files instead of 4), and drives separate "Anime Buzz" / "Game Buzz" tables in `render_reports.py`. Spec: `docs/superpowers/specs/2026-07-18-anime-game-category-split-design.md`.

**Tech Stack:** Python 3.12, PyYAML, pytest. Run tests with `python -m pytest` from the repo root (venv at `.venv`).

## Global Constraints

- Category values are exactly `anime` and `game`. Anything missing defaults to `anime` (never crash).
- Trend file naming: `{region}-{category}-{window}d.json` — e.g. `global-anime-7d.json`. The old `{region}-{window}d.json` files are deleted.
- README markers: `global-anime-top5`, `global-game-top5`, `japan-anime-top5`, `japan-game-top5` (replacing `global-top5` / `japan-top5`).
- Buzz section order inside each report: Anime 7d, Game 7d, Anime 30d, Game 30d.
- AniList auto-added watchlist entries get `category: anime`.
- Every commit message ends with `Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>`.

---

### Task 1: Classify existing watchlist entries

**Files:**
- Modify: `config/watchlist.yaml`

**Interfaces:**
- Produces: every entry in `config/watchlist.yaml` has `category: anime` or `category: game`. Later tasks' code reads this field.

- [ ] **Step 1: Add `category` to every title entry**

Edit `config/watchlist.yaml`: add `category: game` to exactly these 6 entries — `Umamusume: Pretty Derby`, `Genshin Impact`, `Honkai: Star Rail`, `Zenless Zone Zero`, `Wuthering Waves`, `Blue Archive` — and `category: anime` to every other entry. Place the `category:` line directly after the `canonical:` line for each entry. Example of the two shapes:

```yaml
- canonical: ONE PIECE
  category: anime
  aliases:
  - ワンピース
  - One Piece
- canonical: Genshin Impact
  category: game
  aliases:
  - 原神
```

- [ ] **Step 2: Verify the classification**

Run:

```bash
python -c "
import yaml
data = yaml.safe_load(open('config/watchlist.yaml', encoding='utf-8'))
titles = data['titles']
missing = [e['canonical'] for e in titles if e.get('category') not in ('anime', 'game')]
games = sorted(e['canonical'] for e in titles if e['category'] == 'game')
assert not missing, f'missing category: {missing}'
assert games == sorted(['Umamusume: Pretty Derby', 'Genshin Impact', 'Honkai: Star Rail', 'Zenless Zone Zero', 'Wuthering Waves', 'Blue Archive']), games
print(f'OK: {len(titles)} titles, {len(games)} games')
"
```

Expected: `OK: <N> titles, 6 games` (N = total entry count, ~40).

- [ ] **Step 3: Commit**

```bash
git add config/watchlist.yaml
git commit -m "feat: classify watchlist entries as anime or game

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 2: Stamp category onto mention records (extract_mentions.py)

**Files:**
- Modify: `scripts/extract_mentions.py`
- Test: `tests/test_extract_mentions.py`

**Interfaces:**
- Consumes: `config/watchlist.yaml` entries with a `category` field (Task 1).
- Produces: `load_watchlist(path)` returns `[(canonical: str, names: list[str], category: str), ...]` (3-tuples, category defaults to `"anime"` when absent). `find_mentions(item_title, watchlist)` still returns `list[str]` of canonicals. Mention records written by `extract_mentions_from_items` / `run` gain a `"category"` key.

- [ ] **Step 1: Update the test module for 3-tuple watchlists and category-stamped mentions**

In `tests/test_extract_mentions.py`, replace `SAMPLE_WATCHLIST` and the tests shown below (leave the other `find_mentions` tests alone except for updating their inline watchlist literals to 3-tuples):

```python
SAMPLE_WATCHLIST = [
    ("ONE PIECE", ["ONE PIECE", "ワンピース"], "anime"),
    ("Haikyu!!", ["Haikyu!!", "ハイキュー"], "anime"),
    ("Genshin Impact", ["Genshin Impact", "原神"], "game"),
]


def test_load_watchlist_reads_canonical_aliases_and_category(tmp_path):
    path = tmp_path / "watchlist.yaml"
    path.write_text(
        "titles:\n"
        "  - canonical: \"ONE PIECE\"\n"
        "    category: anime\n"
        "    aliases: [\"ワンピース\"]\n"
        "  - canonical: \"Genshin Impact\"\n"
        "    category: game\n"
        "    aliases: []\n",
        encoding="utf-8",
    )
    watchlist = load_watchlist(path)
    assert watchlist == [
        ("ONE PIECE", ["ONE PIECE", "ワンピース"], "anime"),
        ("Genshin Impact", ["Genshin Impact"], "game"),
    ]


def test_load_watchlist_defaults_missing_category_to_anime(tmp_path):
    path = tmp_path / "watchlist.yaml"
    path.write_text(
        "titles:\n  - canonical: \"ONE PIECE\"\n    aliases: []\n",
        encoding="utf-8",
    )
    assert load_watchlist(path) == [("ONE PIECE", ["ONE PIECE"], "anime")]
```

Update the inline watchlist literals in the four GTO/Spy x Family tests, e.g.:

```python
watchlist = [("GTO", ["GTO", "グレート・ティーチャー・オニヅカ"], "anime")]
```

```python
watchlist = [("Spy x Family", ["Spy x Family", "SPY×FAMILY", "スパイファミリー"], "anime")]
```

Replace `test_extract_mentions_from_items_builds_mention_records` with:

```python
def test_extract_mentions_from_items_builds_mention_records():
    items = [
        {"title": "ONE PIECE 連載29周年を祝う", "url": "https://x/1", "published": "2026-07-17", "source": "ann", "region": "global"},
        {"title": "Genshin Impact 6.0 update", "url": "https://x/2", "published": "2026-07-17", "source": "gematsu", "region": "global"},
        {"title": "unrelated headline", "url": "https://x/3", "published": "2026-07-17", "source": "ann", "region": "global"},
    ]
    mentions = extract_mentions_from_items(items, SAMPLE_WATCHLIST)
    assert len(mentions) == 2
    assert mentions[0] == {
        "watch_title": "ONE PIECE",
        "category": "anime",
        "region": "global",
        "date": "2026-07-17",
        "source": "ann",
        "item_url": "https://x/1",
    }
    assert mentions[1]["watch_title"] == "Genshin Impact"
    assert mentions[1]["category"] == "game"
```

In `test_run_writes_mentions_file_for_the_date`, keep the watchlist file without a `category` line (it exercises the default) and add one assertion after `assert len(mentions) == 1`:

```python
    assert mentions[0]["category"] == "anime"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pytest tests/test_extract_mentions.py -v`
Expected: FAIL — `load_watchlist` returns 2-tuples (`ValueError: not enough values to unpack` or assertion mismatches), and mention records lack `"category"`.

- [ ] **Step 3: Implement in scripts/extract_mentions.py**

Replace `load_watchlist`, the unpack line in `find_mentions`, and `extract_mentions_from_items`:

```python
def load_watchlist(path=WATCHLIST_PATH):
    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    entries = []
    for entry in data.get("titles", []):
        canonical = entry["canonical"]
        names = [canonical] + entry.get("aliases", [])
        category = entry.get("category", "anime")
        entries.append((canonical, names, category))
    return entries
```

In `find_mentions`, change the loop header only:

```python
    for canonical, names, _category in watchlist:
```

```python
def extract_mentions_from_items(items, watchlist):
    categories = {canonical: category for canonical, _names, category in watchlist}
    mentions = []
    for item in items:
        title = item.get("title", "")
        for canonical in find_mentions(title, watchlist):
            mentions.append(
                {
                    "watch_title": canonical,
                    "category": categories[canonical],
                    "region": item.get("region", ""),
                    "date": item.get("published", ""),
                    "source": item.get("source", ""),
                    "item_url": item.get("url", ""),
                }
            )
    return mentions
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_extract_mentions.py -v`
Expected: all PASS.

- [ ] **Step 5: Commit**

```bash
git add scripts/extract_mentions.py tests/test_extract_mentions.py
git commit -m "feat: stamp watchlist category onto mention records

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 3: Default new AniList titles to category anime (sync_watchlist.py)

**Files:**
- Modify: `scripts/sync_watchlist.py`
- Test: `tests/test_sync_watchlist.py`

**Interfaces:**
- Consumes: nothing new.
- Produces: `add_titles_to_watchlist` appends entries shaped `{"canonical": title, "category": "anime", "aliases": []}`.

- [ ] **Step 1: Update the failing test**

In `tests/test_sync_watchlist.py`, replace `test_add_titles_to_watchlist_appends_new_entries_with_empty_aliases`:

```python
def test_add_titles_to_watchlist_appends_new_entries_with_anime_category():
    updated = add_titles_to_watchlist(SAMPLE_WATCHLIST, ["New Show"])
    assert updated["titles"][-1] == {"canonical": "New Show", "category": "anime", "aliases": []}
    assert len(updated["titles"]) == 3
    assert updated["titles"][0] == SAMPLE_WATCHLIST["titles"][0]
```

In `test_run_writes_updated_watchlist_and_returns_new_titles`, add after the `canonicals` assertions:

```python
    by_canonical = {e["canonical"]: e for e in updated["titles"]}
    assert by_canonical["Frieren: Beyond Journey's End"]["category"] == "anime"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pytest tests/test_sync_watchlist.py -v`
Expected: the two updated tests FAIL (appended entry has no `category` key).

- [ ] **Step 3: Implement**

In `scripts/sync_watchlist.py`, change the append line in `add_titles_to_watchlist`:

```python
        titles.append({"canonical": title, "category": "anime", "aliases": []})
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_sync_watchlist.py -v`
Expected: all PASS.

- [ ] **Step 5: Commit**

```bash
git add scripts/sync_watchlist.py tests/test_sync_watchlist.py
git commit -m "feat: tag AniList auto-added watchlist titles as anime

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 4: Rank trends per region × category × window (rank_trends.py)

**Files:**
- Modify: `scripts/rank_trends.py`
- Test: `tests/test_rank_trends.py`

**Interfaces:**
- Consumes: mention records with a `"category"` key (Task 2); records without one count as `"anime"`.
- Produces: `CATEGORIES = ("anime", "game")` module constant; `rank_mentions(mentions, region, category)`; `build_trend_report(all_mentions, region, category, window_days, reference_date)` whose report dict includes `"category"`; `run()` writes 8 files named `{region}-{category}-{window}d.json`.

- [ ] **Step 1: Update the test module**

In `tests/test_rank_trends.py`, replace `SAMPLE_MENTIONS` and every test that calls `rank_mentions`/`build_trend_report`/`run` as follows. Leave `test_load_mentions_in_window_*`, `test_load_all_mentions_*`, `test_load_previous_ranks_*`, and `test_attach_deltas_*` untouched (window filtering and delta logic are category-agnostic).

```python
SAMPLE_MENTIONS = [
    {"watch_title": "ONE PIECE", "category": "anime", "region": "global", "date": "2026-07-18", "source": "ann", "item_url": "u1"},
    {"watch_title": "ONE PIECE", "category": "anime", "region": "global", "date": "2026-07-12", "source": "gematsu", "item_url": "u2"},
    {"watch_title": "ONE PIECE", "category": "anime", "region": "global", "date": "2026-06-01", "source": "ann", "item_url": "u3"},
    {"watch_title": "Haikyu!!", "category": "anime", "region": "global", "date": "2026-07-17", "source": "ann", "item_url": "u4"},
    {"watch_title": "Genshin Impact", "category": "game", "region": "global", "date": "2026-07-17", "source": "gematsu", "item_url": "u6"},
    {"watch_title": "Umamusume: Pretty Derby", "category": "game", "region": "japan", "date": "2026-07-17", "source": "4gamer", "item_url": "u5"},
]


def test_rank_mentions_counts_and_sorts_descending_within_region_and_category():
    ranked = rank_mentions(SAMPLE_MENTIONS, region="global", category="anime")
    assert ranked[0]["title"] == "ONE PIECE"
    assert ranked[0]["mentions"] == 3
    assert set(ranked[0]["sources"]) == {"ann", "gematsu"}
    assert ranked[1]["title"] == "Haikyu!!"
    titles = {e["title"] for e in ranked}
    assert "Genshin Impact" not in titles
    assert "Umamusume: Pretty Derby" not in titles


def test_rank_mentions_filters_by_category_within_region():
    ranked = rank_mentions(SAMPLE_MENTIONS, region="global", category="game")
    assert [e["title"] for e in ranked] == ["Genshin Impact"]


def test_rank_mentions_treats_missing_category_as_anime():
    mentions = [
        {"watch_title": "Old Record", "region": "global", "date": "2026-07-18", "source": "ann", "item_url": "u1"},
    ]
    assert rank_mentions(mentions, region="global", category="anime")[0]["title"] == "Old Record"
    assert rank_mentions(mentions, region="global", category="game") == []
```

Update the three dedup tests (`test_rank_mentions_dedupes_same_item_url_across_runs`, `test_rank_mentions_counts_distinct_item_urls_separately`, `test_rank_mentions_does_not_collapse_missing_item_urls`) by adding `"category": "anime"` to each mention dict and passing `category="anime"` to `rank_mentions`. Example of the first (apply the same pattern to the other two):

```python
def test_rank_mentions_dedupes_same_item_url_across_runs():
    mentions = [
        {"watch_title": "ONE PIECE", "category": "anime", "region": "global", "date": "2026-07-14", "source": "ann", "item_url": "https://ann/1"},
        {"watch_title": "ONE PIECE", "category": "anime", "region": "global", "date": "2026-07-16", "source": "ann", "item_url": "https://ann/1"},
    ]
    ranked = rank_mentions(mentions, region="global", category="anime")
    assert len(ranked) == 1
    assert ranked[0]["mentions"] == 1
```

Replace `test_build_trend_report_combines_window_and_rank`:

```python
def test_build_trend_report_combines_window_and_rank(tmp_path):
    report = build_trend_report(SAMPLE_MENTIONS, region="global", category="anime", window_days=7, reference_date=date(2026, 7, 18))
    assert report["region"] == "global"
    assert report["category"] == "anime"
    assert report["window_days"] == 7
    titles = [e["title"] for e in report["entries"]]
    assert "ONE PIECE" in titles
    assert "Genshin Impact" not in titles
    assert "generated_at" in report
```

Replace `test_run_writes_four_trend_files`:

```python
def test_run_writes_eight_trend_files(tmp_path):
    mentions_dir = tmp_path / "mentions"
    mentions_dir.mkdir()
    (mentions_dir / "2026-07-18.json").write_text(json.dumps(SAMPLE_MENTIONS), encoding="utf-8")
    out_dir = tmp_path / "trends"

    run(reference_date=date(2026, 7, 18), mentions_dir=mentions_dir, out_dir=out_dir)

    expected = [
        f"{region}-{category}-{window}d.json"
        for region in ("global", "japan")
        for category in ("anime", "game")
        for window in (7, 30)
    ]
    for name in expected:
        assert (out_dir / name).exists(), f"missing {name}"
    global_anime_7d = json.loads((out_dir / "global-anime-7d.json").read_text(encoding="utf-8"))
    assert global_anime_7d["entries"][0]["title"] == "ONE PIECE"
    global_game_7d = json.loads((out_dir / "global-game-7d.json").read_text(encoding="utf-8"))
    assert [e["title"] for e in global_game_7d["entries"]] == ["Genshin Impact"]
```

In `test_run_reads_previous_ranks_before_overwriting_out_file`, add `"category": "anime"` to all 8 mention dicts and change both filename reads from `"global-7d.json"` to `"global-anime-7d.json"`.

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pytest tests/test_rank_trends.py -v`
Expected: FAIL — `rank_mentions() got an unexpected keyword argument 'category'` and missing-file assertions.

- [ ] **Step 3: Implement in scripts/rank_trends.py**

Add the constant next to `REGIONS`:

```python
REGIONS = ("global", "japan")
CATEGORIES = ("anime", "game")
WINDOWS = (7, 30)
```

Change `rank_mentions` signature and filter (docstring's first line becomes "Count mentions per watch_title within a single region and category."):

```python
def rank_mentions(mentions, region, category):
```

```python
    for mention in mentions:
        if mention.get("region") != region:
            continue
        if mention.get("category", "anime") != category:
            continue
```

Change `build_trend_report`:

```python
def build_trend_report(all_mentions, region, category, window_days, reference_date):
    windowed = load_mentions_in_window(all_mentions, reference_date, window_days)
    entries = rank_mentions(windowed, region, category)
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "region": region,
        "category": category,
        "window_days": window_days,
        "entries": entries,
    }
```

Change the loop in `run` (keep the read-before-write order — `load_previous_ranks` must run before the file is written):

```python
    for region in REGIONS:
        for category in CATEGORIES:
            for window_days in WINDOWS:
                out_path = out_dir / f"{region}-{category}-{window_days}d.json"
                previous_ranks = load_previous_ranks(out_path)
                report = build_trend_report(all_mentions, region, category, window_days, reference_date)
                report["entries"] = attach_deltas(report["entries"], previous_ranks)
                with open(out_path, "w", encoding="utf-8") as f:
                    json.dump(report, f, ensure_ascii=False, indent=2)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_rank_trends.py -v`
Expected: all PASS.

- [ ] **Step 5: Commit**

```bash
git add scripts/rank_trends.py tests/test_rank_trends.py
git commit -m "feat: rank trends per region, category, and window

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 5: Render category-split reports and README (render_reports.py)

**Files:**
- Modify: `scripts/render_reports.py`
- Modify: `README.md` (marker sections only)
- Test: `tests/test_render_reports.py`

**Interfaces:**
- Consumes: `data/trends/{region}-{category}-{window}d.json` files (Task 4).
- Produces: `reports/global.md` / `reports/japan.md` with "Anime Buzz — Last Nd" / "Game Buzz — Last Nd" sections; README markers `global-anime-top5`, `global-game-top5`, `japan-anime-top5`, `japan-game-top5`.

- [ ] **Step 1: Update the test module**

In `tests/test_render_reports.py`, add a game fixture after `TREND_ENTRIES`:

```python
GAME_TREND_ENTRIES = [
    {"title": "Genshin Impact", "mentions": 4, "sources": ["gematsu"], "delta": 1},
]
```

Replace `test_render_global_report_writes_file_with_sections`, `test_render_japan_report_includes_events_section`, and `test_update_readme_replaces_markers_and_writes_timestamp`:

```python
def _write_trend_files(trends_dir, region, anime_entries, game_entries):
    for window in (7, 30):
        (trends_dir / f"{region}-anime-{window}d.json").write_text(
            json.dumps({"entries": anime_entries}), encoding="utf-8"
        )
        (trends_dir / f"{region}-game-{window}d.json").write_text(
            json.dumps({"entries": game_entries}), encoding="utf-8"
        )


def test_render_global_report_writes_anime_and_game_sections(tmp_path, monkeypatch):
    trends_dir = tmp_path / "trends"
    trends_dir.mkdir()
    _write_trend_files(trends_dir, "global", TREND_ENTRIES, GAME_TREND_ENTRIES)
    raw_dir = tmp_path / "raw"
    (raw_dir / "anilist").mkdir(parents=True)
    (raw_dir / "anilist" / "2026-07-18.json").write_text(json.dumps(ANILIST_ENTRIES), encoding="utf-8")
    reports_dir = tmp_path / "reports"

    monkeypatch.setattr(render_reports, "DATA_TRENDS_DIR", trends_dir)
    monkeypatch.setattr(render_reports, "DATA_RAW_DIR", raw_dir)
    monkeypatch.setattr(render_reports, "REPORTS_DIR", reports_dir)

    content = render_global_report()
    assert "## Anime Buzz — Last 7 Days" in content
    assert "## Game Buzz — Last 7 Days" in content
    assert "## Anime Buzz — Last 30 Days" in content
    assert "## Game Buzz — Last 30 Days" in content
    assert content.index("Game Buzz — Last 7 Days") < content.index("Anime Buzz — Last 30 Days")
    assert "ONE PIECE" in content
    assert "Genshin Impact" in content
    assert "Slime Season 4" in content
    assert (reports_dir / "global.md").exists()


def test_render_japan_report_includes_categories_and_events(tmp_path, monkeypatch):
    trends_dir = tmp_path / "trends"
    trends_dir.mkdir()
    _write_trend_files(trends_dir, "japan", [], GAME_TREND_ENTRIES)
    events_path = tmp_path / "events.json"
    events_path.write_text(json.dumps(EVENT_ENTRIES), encoding="utf-8")
    reports_dir = tmp_path / "reports"

    monkeypatch.setattr(render_reports, "DATA_TRENDS_DIR", trends_dir)
    monkeypatch.setattr(render_reports, "DATA_EVENTS_PATH", events_path)
    monkeypatch.setattr(render_reports, "REPORTS_DIR", reports_dir)

    content = render_japan_report()
    assert "## Anime Buzz — Last 7 Days" in content
    assert "## Game Buzz — Last 7 Days" in content
    assert "Genshin Impact" in content
    assert "Cafe A" in content
    assert (reports_dir / "japan.md").exists()


def test_update_readme_replaces_four_category_markers(tmp_path, monkeypatch):
    trends_dir = tmp_path / "trends"
    trends_dir.mkdir()
    _write_trend_files(trends_dir, "global", TREND_ENTRIES, GAME_TREND_ENTRIES)
    _write_trend_files(trends_dir, "japan", [], [])
    readme_path = tmp_path / "README.md"
    readme_path.write_text(
        "# nanodesu\n"
        "<!--START_SECTION:global-anime-top5--><!--END_SECTION:global-anime-top5-->\n"
        "<!--START_SECTION:global-game-top5--><!--END_SECTION:global-game-top5-->\n"
        "<!--START_SECTION:japan-anime-top5--><!--END_SECTION:japan-anime-top5-->\n"
        "<!--START_SECTION:japan-game-top5--><!--END_SECTION:japan-game-top5-->\n"
        "<!--START_SECTION:last-updated--><!--END_SECTION:last-updated-->\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(render_reports, "DATA_TRENDS_DIR", trends_dir)
    monkeypatch.setattr(render_reports, "README_PATH", readme_path)

    updated = update_readme()
    marker_body = updated.split("<!--START_SECTION:global-anime-top5-->")[1].split("<!--END_SECTION:global-anime-top5-->")[0]
    assert "ONE PIECE" in marker_body
    game_body = updated.split("<!--START_SECTION:global-game-top5-->")[1].split("<!--END_SECTION:global-game-top5-->")[0]
    assert "Genshin Impact" in game_body
    assert "Last updated:" in updated
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pytest tests/test_render_reports.py -v`
Expected: the three rewritten tests FAIL (no Anime/Game Buzz sections, markers not replaced because the code still reads `global-7d.json` / uses `global-top5`).

- [ ] **Step 3: Implement in scripts/render_reports.py**

Add a module constant and a helper below `format_delta`:

```python
CATEGORIES = (("anime", "Anime"), ("game", "Game"))
```

```python
def render_buzz_sections(region):
    content = ""
    for window in (7, 30):
        for category, label in CATEGORIES:
            trend = load_json(
                DATA_TRENDS_DIR / f"{region}-{category}-{window}d.json", default={"entries": []}
            )
            content += f"## {label} Buzz — Last {window} Days\n\n" + render_trend_table(trend["entries"]) + "\n"
    return content
```

Replace `render_global_report` and `render_japan_report`:

```python
def render_global_report():
    anilist_entries = latest_anilist_entries()

    content = "# Global Trend Report\n\n"
    content += "## AniList Trending Anime\n\n" + render_anilist_table(anilist_entries) + "\n"
    content += render_buzz_sections("global")

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (REPORTS_DIR / "global.md").write_text(content, encoding="utf-8")
    return content


def render_japan_report():
    events = load_json(DATA_EVENTS_PATH, default=[])

    content = "# Japan Trend Report\n\n"
    content += render_buzz_sections("japan")
    content += "## 콜라보 & 이벤트 일정\n\n" + render_events_table(events) + "\n"

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (REPORTS_DIR / "japan.md").write_text(content, encoding="utf-8")
    return content
```

Replace `update_readme`'s marker loop (keep the timestamp logic):

```python
def update_readme():
    readme_text = README_PATH.read_text(encoding="utf-8") if README_PATH.exists() else ""
    for region in ("global", "japan"):
        for category, _label in CATEGORIES:
            trend = load_json(DATA_TRENDS_DIR / f"{region}-{category}-7d.json", default={"entries": []})
            readme_text = replace_marker_section(
                readme_text, f"{region}-{category}-top5", render_trend_table(trend["entries"], limit=5)
            )
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    readme_text = replace_marker_section(readme_text, "last-updated", f"Last updated: {timestamp}")

    README_PATH.write_text(readme_text, encoding="utf-8")
    return readme_text
```

- [ ] **Step 4: Update README.md marker sections**

In `README.md`, replace the `## 🌐 Global — News Buzz Top 5 (최근 7일)` heading plus its `global-top5` marker block, and the `## 🎌 Japan — News Buzz Top 5 (최근 7일)` heading plus its `japan-top5` marker block, with four heading+marker blocks (the marker bodies start empty; the pipeline fills them):

```markdown
## 🌐 Global — Anime Buzz Top 5 (최근 7일)

<!--START_SECTION:global-anime-top5-->
<!--END_SECTION:global-anime-top5-->

## 🌐 Global — Game Buzz Top 5 (최근 7일)

<!--START_SECTION:global-game-top5-->
<!--END_SECTION:global-game-top5-->

## 🎌 Japan — Anime Buzz Top 5 (최근 7일)

<!--START_SECTION:japan-anime-top5-->
<!--END_SECTION:japan-anime-top5-->

## 🎌 Japan — Game Buzz Top 5 (최근 7일)

<!--START_SECTION:japan-game-top5-->
<!--END_SECTION:japan-game-top5-->
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `python -m pytest tests/test_render_reports.py -v`
Expected: all PASS.

- [ ] **Step 6: Commit**

```bash
git add scripts/render_reports.py tests/test_render_reports.py README.md
git commit -m "feat: render anime and game buzz tables separately

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 6: Migrate data and regenerate reports

**Files:**
- Delete: `data/trends/global-7d.json`, `data/trends/global-30d.json`, `data/trends/japan-7d.json`, `data/trends/japan-30d.json`
- Regenerate: `data/mentions/2026-07-18.json`, `data/trends/*.json` (8 new files), `reports/global.md`, `reports/japan.md`, `README.md` marker bodies

**Interfaces:**
- Consumes: everything from Tasks 1–5.
- Produces: a repo whose committed data matches the new pipeline output.

- [ ] **Step 1: Run the full test suite**

Run: `python -m pytest -q`
Expected: all tests PASS (94+). If anything fails, fix before proceeding.

- [ ] **Step 2: Delete the old trend files**

```bash
git rm data/trends/global-7d.json data/trends/global-30d.json data/trends/japan-7d.json data/trends/japan-30d.json
```

- [ ] **Step 3: Regenerate mentions, trends, and reports from existing raw data**

Re-running extract for the existing raw-data date stamps `category` onto the mention records (the only mentions file is 2026-07-18):

```bash
python -m scripts.extract_mentions 2026-07-18
python -m scripts.rank_trends
python -m scripts.render_reports
```

Expected: no errors; `data/trends/` contains exactly the 8 new files.

- [ ] **Step 4: Sanity-check the output**

Run:

```bash
python -c "
import json, pathlib
trends = sorted(p.name for p in pathlib.Path('data/trends').glob('*.json'))
assert len(trends) == 8, trends
game = json.loads(pathlib.Path('data/trends/global-game-7d.json').read_text(encoding='utf-8'))
titles = [e['title'] for e in game['entries']]
assert 'Zenless Zone Zero' in titles, titles
anime = json.loads(pathlib.Path('data/trends/global-anime-7d.json').read_text(encoding='utf-8'))
anime_titles = [e['title'] for e in anime['entries']]
assert 'Zenless Zone Zero' not in anime_titles, anime_titles
print('OK:', trends)
"
```

Expected: `OK: [...8 filenames...]`. Also open `reports/global.md` and confirm the Zenless Zone Zero row appears under "Game Buzz" and not "Anime Buzz". All Δ values will be `NEW` — expected one-time reset from the filename change.

- [ ] **Step 5: Commit**

```bash
git add data reports README.md
git commit -m "feat: migrate trend data and reports to anime/game split

One-time delta reset: previous ranks lived under the old filenames.

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```
