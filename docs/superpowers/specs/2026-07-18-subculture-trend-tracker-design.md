# nanodesu — Subculture Trend Tracker: Design Spec

Date: 2026-07-18
Status: Approved for implementation planning

## 1. Purpose

`nanodesu` is a private GitHub repo that automatically tracks anime/game
("subculture") trends and publishes them as a clean, readable report — the
same idea as "last30days"-style trending-paper repos, but for the anime/game
world instead of AI research. The report is split into two regions:

- **Global** — English-language anime/manga news, gacha-adjacent game
  coverage, and community trending signal.
- **Japan** — Japanese-language news, magazine feature/cover announcements,
  and collab-cafe / pop-up / convention event calendars (where an event is
  held and when).

The repo mascot/host character is **Alice (앨리스)**, the user's original
character (rabbit ears, silver twin-tails, navy floral kimono). Her images
(`face.png`, `upper.png`, `fullbody.png`, provided in the repo root) are used
in the README.

## 2. Scope for this iteration

Full automated pipeline, not just a static curated document:

- Scheduled scraping via GitHub Actions (not on-demand only)
- Structured raw-data storage, versioned in the repo
- A trending computation step (mention-count based, not just a raw feed dump)
- Auto-regenerated reports + README, committed back by the workflow
- Repo creation on GitHub as **private**

Out of scope for this iteration (explicitly deferred, not forgotten):
- A browsable static site / GitHub Pages dashboard
- LLM-based summarization of articles
- X/Twitter trend tracking (no viable free API access found)
- niconico ranking (geo-blocked outside Japan; GitHub-hosted runners are
  non-Japan IPs)
- Comic Natalie (403-blocked in this session's testing; worth a live retry
  from an actual Actions runner IP later, but not a blocker now)

## 3. Update cadence

GitHub Actions cron: **Mon/Wed/Fri**, plus `workflow_dispatch` for manual
runs. This matches the 2–3×/week cadence requested and fits how often the
underlying sources meaningfully change (news sites update constantly, but a
2–3×/week digest is the target reading cadence, not the source-polling
cadence).

## 4. Repo layout

```
nanodesu/
├── .github/
│   └── workflows/
│       └── update-report.yml       # cron + manual trigger, runs the pipeline
├── config/
│   ├── sources.yaml                 # every tracked source: url, region, type, crawl-delay, notes
│   └── watchlist.yaml               # known anime/game titles to match mentions against
├── scripts/
│   ├── fetch/
│   │   ├── rss.py                   # generic RSS/Atom/RDF fetcher (feedparser-based)
│   │   ├── anilist.py               # AniList GraphQL trending query
│   │   ├── steam_news.py            # per-appid Steam news RSS
│   │   ├── scrape_collabocafe.py    # コラボカフェ.com event cards
│   │   ├── scrape_walkerplus.py     # Walkerplus event listings
│   │   ├── scrape_magazines.py      # Shonen Jump/Magazine/Sunday news pages
│   │   └── scrape_conventions.py    # Comiket/AnimeJapan/Jump Festa date pages
│   ├── extract_mentions.py          # match fetched items' titles against watchlist.yaml
│   ├── rank_trends.py               # aggregate mention counts into 7d/30d windows
│   ├── build_events.py              # parse/dedupe/sort event-calendar entries
│   └── render_reports.py            # generate reports/*.md and update README markers
├── data/
│   ├── raw/<source-slug>/<YYYY-MM-DD>.json   # raw fetched items, one file per source per run day
│   ├── trends/
│   │   ├── global-7d.json
│   │   ├── global-30d.json
│   │   ├── japan-7d.json
│   │   └── japan-30d.json
│   └── events/
│       └── japan-events.json        # deduped, sorted upcoming/ongoing events
├── reports/
│   ├── global.md                    # full Global trending tables
│   └── japan.md                     # full Japan trending tables + event calendar
├── assets/
│   ├── alice_face.png
│   ├── alice_upper.png
│   └── alice_fullbody.png
├── requirements.txt
└── README.md
```

## 5. Data sources (all verified live via direct fetch on 2026-07-18)

### Global

| Source | Feed/API | Role |
|---|---|---|
| Anime News Network | `animenewsnetwork.com/all/rss.xml` | backbone general news |
| AniList | `graphql.anilist.co` (POST, TRENDING_DESC) | authoritative anime trending — used directly, not re-derived |
| MyAnimeList news | `myanimelist.net/rss/news.xml` | general news |
| Reddit r/anime | `reddit.com/r/anime/.rss` | community trending signal |
| Reddit r/manga | `reddit.com/r/manga/.rss` | community trending signal |
| Gematsu | `gematsu.com/feed` | JP-game news in English, gacha coverage |
| Anime Corner | `animecorner.me/feed/` | high-cadence news |
| Automaton West | `automaton-media.com/en/feed/` | VN/indie/JP subculture games |
| Noisy Pixel | `noisypixel.net/feed/` (10s crawl-delay) | anime/game crossover news |
| RPG Site | `rpgsite.net/feed` (Atom) | JRPG/gacha-adjacent |
| Steam news (per title) | `store.steampowered.com/feeds/news/app/<appid>/` | official patch notices for tracked gacha titles (verify appid per title — confirmed for Zenless Zone Zero `4162040`, Wuthering Waves `3513350`) |

Reddit r/gachagaming is a **best-effort optional** source (confirmed URL
pattern but returned 429 during research) — fetch with retry/backoff and
silently skip that source for the run if it fails, rather than failing the
whole pipeline.

### Japan

| Source | Feed/access | Role |
|---|---|---|
| 4Gamer | `4gamer.net/rss/index.xml` | game news, includes anime-collab coverage |
| GAME Watch | `game.watch.impress.co.jp/data/rss/1.0/gmw/feed.rdf` | game news |
| ねとらぼ (ITmedia nlab) | `rss.itmedia.co.jp/rss/2.0/netlab.xml` | net/subculture news |
| アニメアニメ (Anime!Anime!) | `animeanime.jp/rss/index.rdf` (5s crawl-delay) | anime news |
| 電撃オンライン (Dengeki Online) | `dengekionline.com/newsSitemap.xml` | game/anime news via sitemap-as-feed |
| 少年ジャンプ公式 (Shonen Jump) | `shonenjump.com/j/news/newsmore_rensai.html` | magazine feature/cover news (scrape) |
| 少年マガジン (Shonen Magazine) | `shonenmagazine.com/info/` | magazine news (scrape) |
| 少年サンデー (Shonen Sunday) | `websunday.net/news/` | magazine news (scrape) |
| コラボカフェ.com | HTML event cards (scrape; its `/feed/` returns empty body under automated fetch) | primary collab-cafe/pop-up calendar |
| Walkerplus | HTML event listings (scrape; robots.txt names ClaudeBot explicitly w/ 3s crawl-delay) | nationwide event calendar supplement |
| コラボカフェ本舗 | HTML 開催中/開催予定/開催終了 sections (scrape) | narrower collab-cafe supplement (Akihabara/Nihonbashi/Ikebukuro) |
| Comiket / AnimeJapan / Jump Festa official pages | HTML (scrape, low frequency) | major convention dates |

## 6. Trending computation

Two distinct mechanisms, not one:

1. **Global anime trending** — pass through AniList's own `TRENDING_DESC`
   query result directly. This is already a maintained, authoritative
   ranking; no need to reinvent it.
2. **Mention-count news buzz ranking** (the "언급량 기반" ranking the user
   asked for) — applies to both Global and Japan:
   - `extract_mentions.py` matches every fetched item's title (and, where
     available, tags/categories) against `config/watchlist.yaml`, a list of
     known anime/game titles (seeded manually + periodically refreshed from
     AniList's trending/popular results so new seasonal titles get picked up
     automatically).
   - `rank_trends.py` counts mentions per title per region across a trailing
     **7-day** and a trailing **30-day** window (both shown, per the user's
     choice), using the dated files under `data/raw/` as the historical
     ledger — no separate "current state" file to overwrite.
   - Output: `data/trends/{global,japan}-{7d,30d}.json`, each a ranked list
     of `{title, mentions, sources: [...]}`.
   - This is intentionally simple (raw count-in-window, no decay function or
     z-score) — matches how every real trending repo surveyed in research
     actually does it.

## 7. Event calendar (Japan)

Not a trending ranking — a chronological calendar. `build_events.py`:
- Parses event cards from コラボカフェ.com, Walkerplus, コラボカフェ本舗,
  and the convention pages into `{title, venue, start_date, end_date,
  source_url, source_site}`.
- Dedupes by `(title, venue, start_date)`.
- Drops events whose `end_date` has already passed.
- Sorts by `start_date` ascending.
- Writes `data/events/japan-events.json`.
- `render_reports.py` turns this into a markdown table in
  `reports/japan.md` under a "콜라보 & 이벤트 일정" section.

## 8. Automation (GitHub Actions)

`.github/workflows/update-report.yml`:
- Triggers: `schedule: cron '0 13 * * 1,3,5'` (Mon/Wed/Fri, ~22:00 KST) +
  `workflow_dispatch`.
- `concurrency` group to prevent overlapping runs.
- `permissions: contents: write`.
- Steps: checkout → setup Python → install deps → run fetchers (each source
  wrapped in its own try/except so one dead source doesn't kill the run) →
  `extract_mentions.py` → `rank_trends.py` → `build_events.py` →
  `render_reports.py` → `git diff --quiet` change-check → commit (message
  ends with `[skip ci]`) + push only if something actually changed.
- Failures in an individual fetcher are logged (written into a per-run
  `data/status.json` with per-source success/failure) but do not fail the
  whole job — the report renders with whatever data is available.

## 9. README design

- Masthead: repo title + short description, Alice's `assets/alice_face.png`
  as a small mascot image near the top.
- "Last updated: <timestamp>" line, regenerated every run — proof the
  automation is alive.
- Anchor links to `reports/global.md` and `reports/japan.md`.
- Marker-comment sections (`<!--START_SECTION:global-top5-->` /
  `<!--START_SECTION:japan-top5-->` etc.) so `render_reports.py` only
  rewrites the generated regions — any hand-written intro/about text
  survives regeneration.
- A short "About Alice" section using `assets/alice_upper.png` or
  `alice_fullbody.png`, introducing her as the report's host/mascot.
- Emoji section headers, ranked markdown tables (rank / title / mentions /
  Δ vs previous window), consistent with patterns observed across the
  researched high-star repos.

## 10. Error handling

- Per-source fetch failures: caught, logged, skipped — never crash the run.
- No new data at all for a given run (e.g. total network failure): workflow
  still completes, `render_reports.py` regenerates from the latest available
  `data/` state, and the commit step naturally no-ops if nothing changed.
- Sources that are already known to be dead/blocked (Crunchyroll, Siliconera,
  GamesIndustry.biz, niconico, Comic Natalie) are simply not included in
  `config/sources.yaml` for this iteration — not stubbed in as
  always-failing entries.

## 11. Testing approach

- Each `scripts/fetch/*.py` module runnable standalone against a single
  source for manual verification.
- `scripts/render_reports.py` runnable against existing `data/` without
  re-fetching, so README/report formatting can be iterated without hitting
  live sources every time.
- First real end-to-end validation happens via a manual
  `workflow_dispatch` run before relying on the cron schedule.
