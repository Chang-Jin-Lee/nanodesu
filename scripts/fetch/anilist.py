# scripts/fetch/anilist.py
import requests

ANILIST_API_URL = "https://graphql.anilist.co"

TRENDING_QUERY = """
query ($page: Int, $perPage: Int) {
  Page(page: $page, perPage: $perPage) {
    media(sort: TRENDING_DESC, type: ANIME) {
      title { romaji english }
      trending
      popularity
      siteUrl
    }
  }
}
"""


def parse_anilist_response(payload):
    media_list = payload.get("data", {}).get("Page", {}).get("media", [])
    entries = []
    for media in media_list:
        title_obj = media.get("title", {}) or {}
        title = title_obj.get("english") or title_obj.get("romaji") or ""
        if not title:
            continue
        entries.append(
            {
                "title": title,
                "trending_score": media.get("trending", 0),
                "popularity": media.get("popularity", 0),
                "site_url": media.get("siteUrl", ""),
            }
        )
    return entries


def fetch_trending_anime(per_page=25, timeout=15):
    response = requests.post(
        ANILIST_API_URL,
        json={"query": TRENDING_QUERY, "variables": {"page": 1, "perPage": per_page}},
        timeout=timeout,
    )
    response.raise_for_status()
    return parse_anilist_response(response.json())
