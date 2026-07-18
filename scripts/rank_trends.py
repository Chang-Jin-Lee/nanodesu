import json
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_MENTIONS_DIR = REPO_ROOT / "data" / "mentions"
DATA_TRENDS_DIR = REPO_ROOT / "data" / "trends"

REGIONS = ("global", "japan")
WINDOWS = (7, 30)


def load_mentions_in_window(mentions, reference_date, window_days):
    cutoff = reference_date - timedelta(days=window_days - 1)
    result = []
    for mention in mentions:
        date_str = mention.get("date")
        if not date_str:
            continue
        try:
            parsed = datetime.strptime(date_str, "%Y-%m-%d").date()
        except ValueError:
            continue
        if cutoff <= parsed <= reference_date:
            result.append(mention)
    return result


def rank_mentions(mentions, region):
    counts = defaultdict(int)
    sources = defaultdict(set)
    for mention in mentions:
        if mention.get("region") != region:
            continue
        title = mention["watch_title"]
        counts[title] += 1
        sources[title].add(mention["source"])

    entries = [
        {"title": title, "mentions": count, "sources": sorted(sources[title])}
        for title, count in counts.items()
    ]
    entries.sort(key=lambda e: (-e["mentions"], e["title"]))
    return entries


def build_trend_report(all_mentions, region, window_days, reference_date):
    windowed = load_mentions_in_window(all_mentions, reference_date, window_days)
    entries = rank_mentions(windowed, region)
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "region": region,
        "window_days": window_days,
        "entries": entries,
    }


def load_all_mentions(mentions_dir=DATA_MENTIONS_DIR):
    all_mentions = []
    if not mentions_dir.exists():
        return all_mentions
    for file_path in sorted(mentions_dir.glob("*.json")):
        with open(file_path, encoding="utf-8") as f:
            all_mentions.extend(json.load(f))
    return all_mentions


def run(reference_date=None, mentions_dir=DATA_MENTIONS_DIR, out_dir=DATA_TRENDS_DIR):
    reference_date = reference_date or datetime.now(timezone.utc).date()
    all_mentions = load_all_mentions(mentions_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for region in REGIONS:
        for window_days in WINDOWS:
            report = build_trend_report(all_mentions, region, window_days, reference_date)
            with open(out_dir / f"{region}-{window_days}d.json", "w", encoding="utf-8") as f:
                json.dump(report, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    run()
