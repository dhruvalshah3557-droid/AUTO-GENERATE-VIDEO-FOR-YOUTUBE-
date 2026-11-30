"""Organic growth plan for Colour Diam social accounts.

Only legitimate levers: search intent, publishing cadence, stronger hooks,
Shorts, playlists, comments, collaborations, and email capture. No bought
followers, no engagement pods, no automation of likes/follows/comments.
"""

from __future__ import annotations

from generator.brand import FORMATS
from generator.campaigns import CAMPAIGNS
from generator.copy import pack_for

BEST_TIMES = {
    "youtube_shorts": ["12:00-14:00", "19:00-22:00"],
    "youtube_long": ["18:00-21:00"],
    "instagram_reels": ["11:00-13:00", "19:00-21:00"],
    "tiktok": ["10:00-12:00", "19:00-22:00"],
}

SEO_CHECKLIST = [
    "Put the primary keyword in the first 40 characters of the title.",
    "Use the exact landing page URL in the description and pinned comment.",
    "Add 3-5 specific tags: colour diamond, pink diamond, GIA, fine jewelry.",
    "Name the file colourdiam_<campaign>_<format>.mp4 before upload.",
    "Publish a custom thumbnail with one stone, one colour, one CTA.",
    "Keep the CTA on screen for the final 3 seconds of every cut.",
]

COMMUNITY_RULES = [
    "Reply to every genuine comment within 2 hours on launch day.",
    "Pin a comment with the register, shop, or enquire link.",
    "Ask one question per post, for example: pink, yellow, or blue?",
    "Feature real customer stories only with written permission.",
    "Collaborate with jewellers, stylists, and wedding planners.",
    "Drive viewers to the email list with a member-only colour preview.",
]

COMPLIANCE_RULES = [
    "No purchased followers, likes, views, or comments.",
    "No follow/unfollow automation or engagement pods.",
    "No misleading claims about rarity, value, or investment returns.",
    "Every ad must show www.colourdiam.com and the correct CTA.",
]

WEEKLY_ROTATION = [
    ("register", "vertical"),
    ("shop", "vertical"),
    ("enquire", "vertical"),
    ("register", "horizontal"),
    ("shop", "square"),
    ("enquire", "square"),
    ("register", "vertical"),
]


def weekly_calendar(start_day: str = "Monday") -> list[dict]:
    days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    offset = days.index(start_day) if start_day in days else 0
    calendar = []
    for index, (campaign, fmt) in enumerate(WEEKLY_ROTATION):
        data = CAMPAIGNS[campaign]
        pack = pack_for(campaign)
        day = days[(offset + index) % 7]
        calendar.append(
            {
                "day": day,
                "campaign": campaign,
                "format": fmt,
                "ratio": FORMATS[fmt]["label"],
                "title": pack["titles"][index % len(pack["titles"])],
                "description": pack["description"].strip(),
                "cta": data["primary_cta"],
                "url": data["url"],
                "best_times": BEST_TIMES["youtube_shorts"] if fmt == "vertical" else BEST_TIMES["youtube_long"],
            }
        )
    return calendar


def growth_report() -> dict:
    return {
        "positioning": (
            "Fancy colour diamonds from a family house since 1984. "
            "One clear action per film: register, shop, or enquire."
        ),
        "primary_goal": CAMPAIGNS["register"]["url"],
        "posting_cadence": {
            "shorts": "5 per week, one campaign per day",
            "long_form": "1 per week, 16:9 YouTube cut with full description",
            "feed": "2 per week, 1:1 square cut",
        },
        "best_times": BEST_TIMES,
        "seo_checklist": SEO_CHECKLIST,
        "community_rules": COMMUNITY_RULES,
        "compliance_rules": COMPLIANCE_RULES,
        "calendar": weekly_calendar(),
    }


if __name__ == "__main__":
    import json

    print(json.dumps(growth_report(), indent=2))
