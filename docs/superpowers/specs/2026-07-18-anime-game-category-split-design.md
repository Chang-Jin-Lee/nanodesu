# nanodesu — Anime/Game Category Split: Design Spec

Date: 2026-07-18
Status: Approved

## 1. Purpose

The News Buzz tables currently mix anime and game titles in a single
ranking, which makes them hard to scan. This change introduces a
`category` axis (`anime` | `game`) alongside the existing `region` axis
(`global` | `japan`), so every report surface shows anime and game
rankings separately.

## 2. Decisions

- **Two categories only**: `anime` and `game`. Manga-original titles that
  air as anime are `anime`; a separate `manga` category was considered
  and rejected (too few manga-only entries, ambiguous classification).
- **Full region × category split**: all report surfaces separate by both
  axes — Global-Anime / Global-Game / Japan-Anime / Japan-Game, each with
  7d and 30d windows.
- **AniList auto-added titles default to `category: anime`** — AniList
  trending is an anime API, so there is no ambiguity.

## 3. Schema changes

### config/watchlist.yaml

Each title entry gains a required `category` field:

```yaml
titles:
  - canonical: ONE PIECE
    category: anime
    aliases: [ワンピース, One Piece]
  - canonical: Genshin Impact
    category: game
    aliases: [原神]
```

Initial classification of existing entries — `game` (6): Umamusume:
Pretty Derby, Genshin Impact, Honkai: Star Rail, Zenless Zone Zero,
Wuthering Waves, Blue Archive. All other entries (~34): `anime`.
(Umamusume has an anime adaptation but its buzz in this repo's sources is
game-driven, so it is classified `game`.)

Entries with a missing `category` are treated as `anime` (defensive
default matching sync_watchlist's behavior), so a hand-edited file that
omits the field never crashes the pipeline.

### data/mentions/*.json

Each mention record gains a `category` field, copied from the matched
watchlist entry (parallel to how `region` comes from the raw item).

### data/trends/

File naming changes from `{region}-{window}d.json` (4 files) to
`{region}-{category}-{window}d.json` (8 files):

```
global-anime-7d.json   global-anime-30d.json
global-game-7d.json    global-game-30d.json
japan-anime-7d.json    japan-anime-30d.json
japan-game-7d.json     japan-game-30d.json
```

The old 4 files are deleted in the same commit. On the first pipeline run
after this change, every entry's Δ shows `NEW` once (no previous ranks
under the new filenames) — accepted one-time reset.

## 4. Script changes

- **extract_mentions.py** — `load_watchlist()` also returns each entry's
  category; `extract_mentions_from_items()` stamps `category` onto every
  mention record.
- **rank_trends.py** — iterate `REGIONS × CATEGORIES × WINDOWS`;
  `rank_mentions()` filters on both region and category; output files use
  the new naming. Mentions lacking a `category` field (old mention files)
  count as `anime`.
- **render_reports.py** —
  - `reports/global.md` / `reports/japan.md`: replace the single
    "News Buzz — Last Nd" sections with "Anime Buzz — Last Nd" and
    "Game Buzz — Last Nd" (7d and 30d each; 4 buzz sections per report).
    AniList table (global) and events table (japan) stay as-is.
  - `README.md`: replace `global-top5` / `japan-top5` markers with
    `global-anime-top5`, `global-game-top5`, `japan-anime-top5`,
    `japan-game-top5` (4 top-5 tables).
- **sync_watchlist.py** — new titles are appended with
  `category: anime`.

## 5. Testing

Update existing suites in place:

- `test_extract_mentions.py`: mentions carry the matched entry's
  category; missing category in watchlist defaults to anime.
- `test_rank_trends.py`: category filtering; 8 output files with new
  names; old mention records without category counted as anime; deltas
  read previous ranks from the new filenames.
- `test_render_reports.py`: reports contain Anime Buzz / Game Buzz
  sections; README gets 4 top-5 marker sections.
- `test_sync_watchlist.py`: auto-added titles get `category: anime`.

## 6. Out of scope

- Re-categorizing sources (`sources.yaml` keeps only `region`); category
  comes solely from the watchlist entry.
- A `manga` or `event` category.
- Backfilling `category` into existing `data/mentions/*.json` files
  (rank_trends' anime default covers them).
