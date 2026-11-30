"""Trend ranking and brand-safety checks for Colour Diam."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from generator.brand import FORMATS
from generator.campaigns import CAMPAIGNS
from generator.trends import (
    build_idea,
    is_brand_safe,
    pick_campaign,
    score_trend,
    trend_plan,
)


def main() -> None:
    assert score_trend("Pink diamond engagement rings") > score_trend("Football highlights")
    assert score_trend("GIA certified yellow diamond necklace") >= 20
    assert score_trend("random unrelated topic") == 0

    assert pick_campaign("Pink diamond engagement rings") == "enquire"
    assert pick_campaign("Gold necklace gift") == "shop"
    assert pick_campaign("Luxury brand campaign") == "register"

    assert not is_brand_safe("election results live")
    assert not is_brand_safe("war footage")
    assert is_brand_safe("Pink diamond engagement rings")

    idea = build_idea("Pink diamond engagement rings", source="youtube_trending")
    assert idea["campaign"] == "enquire"
    assert idea["campaign"] in CAMPAIGNS
    assert len(idea["title"]) <= 100
    assert "colourdiam.com" in idea["description"]
    assert "#Shorts" in idea["description"]
    assert idea["tags"]
    assert idea["url"].startswith("https://www.colourdiam.com/")
    assert idea["source"] == "youtube_trending"

    for fmt in FORMATS:
        plan = trend_plan(limit=6, fmt=fmt, terms=[
            "Pink diamond engagement rings",
            "election results live",
            "Gold necklace gift",
            "Celebrity gossip",
        ])
        assert len(plan) <= 6
        assert plan, "trend plan should never be empty"
        assert all(item["format"] == fmt for item in plan)
        assert all(item["campaign"] in CAMPAIGNS for item in plan)
        assert all("colourdiam.com" in item["description"] for item in plan)
        scores = [item["score"] for item in plan]
        assert scores == sorted(scores, reverse=True)

    evergreen = trend_plan(limit=3, terms=["football", "weather", "movie"])
    assert evergreen, "irrelevant trends should fall back to evergreen ideas"
    assert all(item["source"] == "evergreen" for item in evergreen)

    print("Trend ranking and brand-safety checks passed")


if __name__ == "__main__":
    main()
