"""Trend discovery for Colour Diam ads.

Uses the official YouTube Data API when YOUTUBE_API_KEY is available and
falls back to Google Trends RSS, then to evergreen jewellery angles.
Network failures never block a render: the evergreen list keeps the studio
working offline.
"""

from __future__ import annotations

import json
import os
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

from generator.brand import FORMATS
from generator.campaigns import get_campaign
from generator.copy import pack_for

API_URL = "https://www.googleapis.com/youtube/v3/videos"
SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
TRENDS_RSS = "https://trends.google.com/trending/rss"
SEARCH_QUERIES = ["colour diamond", "pink diamond ring", "diamond jewelry gift"]
USER_AGENT = "ColourDiamTrendRadar/1.0 (+https://www.colourdiam.com)"

EVERGREEN = [
    "Pink diamond engagement rings",
    "Yellow diamond necklaces",
    "Blue diamond collector stones",
    "Custom colour diamond jewelry",
    "GIA certified diamond gifts",
    "Colour diamond wedding bands",
]

SAFE_BLOCKLIST = {
    "war",
    "election",
    "politics",
    "political",
    "shooting",
    "murder",
    "death",
    "dead",
    "crash",
    "disaster",
    "earthquake",
    "flood",
    "riot",
    "protest",
    "scandal",
    "arrest",
    "drug",
    "gambling",
    "betting",
    "adult",
}

KEYWORD_WEIGHTS = {
    "diamond": 8,
    "diamonds": 8,
    "jewelry": 7,
    "jewellery": 7,
    "ring": 6,
    "rings": 6,
    "necklace": 6,
    "earring": 6,
    "earrings": 6,
    "bracelet": 6,
    "gold": 5,
    "luxury": 5,
    "engagement": 5,
    "wedding": 5,
    "proposal": 5,
    "bride": 4,
    "gift": 4,
    "gifts": 4,
    "style": 3,
    "outfit": 3,
    "fashion": 3,
    "gemstone": 5,
    "gem": 4,
    "collector": 5,
    "investment": 4,
    "certified": 4,
    "gia": 4,
    "pink": 4,
    "blue": 4,
    "yellow": 4,
    "green": 3,
    "fancy": 4,
    "colour": 3,
    "color": 3,
    "anniversary": 4,
    "couple": 3,
    "bridal": 5,
}

ENQUIRE_TERMS = {
    "rare",
    "pink",
    "blue",
    "yellow",
    "green",
    "fancy",
    "colour",
    "color",
    "collector",
    "investment",
    "custom",
    "bespoke",
    "proposal",
    "engagement",
    "wedding",
    "bridal",
    "anniversary",
}

SHOP_TERMS = {
    "ring",
    "rings",
    "necklace",
    "earring",
    "earrings",
    "bracelet",
    "jewelry",
    "jewellery",
    "gold",
    "gemstone",
    "gem",
    "gift",
    "gifts",
    "style",
    "outfit",
    "fashion",
    "buy",
    "shop",
}


def _clip(text: str, limit: int) -> str:
    text = re.sub(r"\s+", " ", str(text)).strip()
    if len(text) <= limit:
        return text
    return text[: max(0, limit - 3)].rstrip() + "..."


def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def is_brand_safe(term: str) -> bool:
    return not (_words(term) & SAFE_BLOCKLIST)


def score_trend(term: str) -> int:
    words = _words(term)
    return sum(weight for keyword, weight in KEYWORD_WEIGHTS.items() if keyword in words)


def pick_campaign(term: str) -> str:
    words = _words(term)
    if words & ENQUIRE_TERMS:
        return "enquire"
    if words & SHOP_TERMS:
        return "shop"
    return "register"


def _http_text(url: str, timeout: float = 6.0) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read().decode("utf-8", errors="replace")


def _http_json(url: str, timeout: float = 6.0) -> dict:
    return json.loads(_http_text(url, timeout=timeout))


def fetch_trending_videos(region: str = "US", limit: int = 10) -> list[dict]:
    key = os.getenv("YOUTUBE_API_KEY", "").strip()
    if not key:
        return []
    params = urllib.parse.urlencode(
        {
            "key": key,
            "part": "snippet,statistics",
            "chart": "mostpopular",
            "regionCode": region,
            "maxResults": max(1, min(limit, 25)),
        }
    )
    data = _http_json(f"{API_URL}?{params}")
    signals = []
    for item in data.get("items", []):
        snippet = item.get("snippet", {})
        stats = item.get("statistics", {})
        title = snippet.get("title", "")
        if not title:
            continue
        signals.append(
            {
                "term": _clip(title, 120),
                "source": "youtube_trending",
                "url": f"https://www.youtube.com/watch?v={item.get('id', '')}",
                "views": int(stats.get("viewCount", 0) or 0),
            }
        )
    return signals


def fetch_youtube_search(region: str = "US", limit: int = 10) -> list[dict]:
    """Find fast-moving videos inside our own category, not just global charts."""
    key = os.getenv("YOUTUBE_API_KEY", "").strip()
    if not key:
        return []
    cutoff = datetime.now(timezone.utc).timestamp() - 14 * 86400
    published_after = datetime.fromtimestamp(cutoff, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    signals, seen = [], set()
    per_query = max(1, min(5, limit))
    for query in SEARCH_QUERIES:
        params = urllib.parse.urlencode(
            {
                "key": key,
                "part": "snippet",
                "q": query,
                "type": "video",
                "order": "viewCount",
                "publishedAfter": published_after,
                "regionCode": region,
                "maxResults": per_query,
            }
        )
        data = _http_json(f"{SEARCH_URL}?{params}")
        for item in data.get("items", []):
            video_id = (item.get("id") or {}).get("videoId", "")
            if not video_id or video_id in seen:
                continue
            seen.add(video_id)
            snippet = item.get("snippet", {})
            title = snippet.get("title", "")
            if not title:
                continue
            signals.append(
                {
                    "term": _clip(title, 120),
                    "source": "youtube_search",
                    "url": f"https://www.youtube.com/watch?v={video_id}",
                    "views": 0,
                    "channel": snippet.get("channelTitle", ""),
                    "published_at": snippet.get("publishedAt", ""),
                }
            )
            if len(signals) >= limit:
                return signals
    return signals


def fetch_trending_searches(region: str = "US", limit: int = 10) -> list[dict]:
    url = f"{TRENDS_RSS}?{urllib.parse.urlencode({'geo': region})}"
    root = ET.fromstring(_http_text(url))
    signals = []
    for item in root.findall(".//item"):
        title = (item.findtext("title") or "").strip()
        if not title:
            continue
        traffic = (item.findtext("{https://trends.google.com/trending/rss}approx_traffic") or "").strip()
        link = (item.findtext("link") or "").strip()
        signals.append(
            {
                "term": _clip(title, 120),
                "source": "google_trends",
                "url": link,
                "views": 0,
                "traffic": traffic,
            }
        )
        if len(signals) >= limit:
            break
    return signals


def fetch_trend_signals(region: str = "US", limit: int = 10) -> list[dict]:
    try:
        search = fetch_youtube_search(region, limit)
        if search:
            return search
    except Exception:
        pass
    try:
        videos = fetch_trending_videos(region, limit)
        if videos:
            return videos
    except Exception:
        pass
    try:
        searches = fetch_trending_searches(region, limit)
        if searches:
            return searches
    except Exception:
        pass
    return [{"term": term, "source": "evergreen", "url": "", "views": 0} for term in EVERGREEN]


def _title_for(term: str, campaign: dict) -> str:
    topic = _clip(term.title(), 58)
    title = f"{topic} | {campaign['headline']} | Colour Diam"
    return _clip(title, 100)


def _description_for(term: str, campaign_name: str, fmt: str) -> str:
    campaign = get_campaign(campaign_name)
    pack = pack_for(campaign_name)
    lines = [
        _clip(term, 160),
        "",
        campaign["hook"],
        campaign["promise"],
        "",
        pack["description"].strip(),
        "",
        campaign["caption"],
        campaign["hashtags"],
    ]
    if fmt == "vertical":
        lines.append("#Shorts")
    return "\n".join(line for line in lines if line is not None).strip()[:5000]


def _tags_for(term: str, campaign: dict, fmt: str) -> list[str]:
    words = [word for word in re.findall(r"[A-Za-z0-9]+", term) if len(word) > 2]
    hashtags = campaign["hashtags"].replace("#", " ").split()
    tags = []
    for value in words + hashtags + ["ColourDiam", "FancyColourDiamonds", "GIA"]:
        if value.lower() not in {tag.lower() for tag in tags}:
            tags.append(value)
    if fmt == "vertical":
        tags.append("Shorts")
    trimmed, total = [], 0
    for tag in tags:
        total += len(tag) + 1
        if total > 480:
            break
        trimmed.append(tag)
    return trimmed


def build_idea(term: str, source: str = "evergreen", fmt: str = "vertical", rank: int = 0) -> dict:
    term = _clip(term, 120)
    campaign_name = pick_campaign(term)
    campaign = get_campaign(campaign_name)
    base = score_trend(term)
    bonus = 4 if source == "youtube_search" else 3 if source == "youtube_trending" else 0
    score = base + max(0, 12 - rank) + bonus
    return {
        "trend": term,
        "source": source,
        "score": score,
        "campaign": campaign_name,
        "format": fmt,
        "title": _title_for(term, campaign),
        "description": _description_for(term, campaign_name, fmt),
        "tags": _tags_for(term, campaign, fmt),
        "cta": campaign["primary_cta"],
        "url": campaign["url"],
        "hook": campaign["hook"],
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def trend_plan(
    limit: int = 5,
    region: str = "US",
    fmt: str = "vertical",
    terms: list[str] | None = None,
) -> list[dict]:
    if fmt not in FORMATS:
        raise ValueError(f"Unknown format: {fmt}")
    limit = max(1, min(int(limit), 12))
    if terms is None:
        signals = fetch_trend_signals(region=region, limit=limit * 4)
    else:
        signals = [{"term": term, "source": "manual", "url": "", "views": 0} for term in terms]

    ideas = []
    for rank, signal in enumerate(signals):
        term = signal.get("term", "")
        if not term or not is_brand_safe(term):
            continue
        ideas.append(build_idea(term, signal.get("source", "unknown"), fmt=fmt, rank=rank))

    relevant = [idea for idea in ideas if score_trend(idea["trend"]) > 0]
    if not relevant:
        relevant = [
            build_idea(term, "evergreen", fmt=fmt, rank=index)
            for index, term in enumerate(EVERGREEN)
        ]
    relevant.sort(key=lambda idea: idea["score"], reverse=True)
    return relevant[:limit]


def format_plan(ideas: list[dict]) -> str:
    lines = []
    for index, idea in enumerate(ideas, start=1):
        lines.append(
            f"{index}. [{idea['campaign']}] {idea['trend']} "
            f"(score {idea['score']}, {idea['source']})"
        )
        lines.append(f"   {idea['title']}")
    return "\n".join(lines)
