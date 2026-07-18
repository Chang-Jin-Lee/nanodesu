# Contributing to nanodesu

Thanks for your interest! Contributions are welcome — new sources, watchlist additions, bug fixes, and ideas.

## Getting started

```bash
git clone https://github.com/Chang-Jin-Lee/nanodesu.git
cd nanodesu
python -m venv .venv
# Windows: .venv\Scripts\activate  /  macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
python -m pytest
```

All 90+ tests should pass before and after your change.

## Common contributions

- **Add a news source**: append an entry to `config/sources.yaml` (RSS feeds need only `slug`, `type: rss`, `region`, `url`). Please respect the site's terms and add a `crawl_delay` if it asks for one.
- **Add a title to track**: append to `config/watchlist.yaml` with `canonical`, `category` (`anime` or `game`), and any `aliases` (Japanese titles help a lot for Japan-region matching).
- **Pipeline changes**: the flow is `fetch_all → sync_watchlist → extract_mentions → rank_trends → build_events → render_reports`, each a module under `scripts/`. Every module has a matching test file under `tests/` — please keep it that way (TDD encouraged).

## Pull requests

- Keep PRs focused on one change.
- Run `python -m pytest` locally; CI data-refresh commits are made by the workflow, so don't hand-edit `data/` or `reports/` in a PR.
- English is preferred for code, comments, and PR descriptions so everyone can follow along.
