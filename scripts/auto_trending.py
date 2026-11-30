#!/usr/bin/env python3
"""Find a relevant trend, render a Colour Diam ad, and prepare or upload it.

Default is safe: render one ad and write a dry-run upload plan.
Pass --upload to publish through the official YouTube Data API with the
channel owner's OAuth credentials. One video per run by design.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from generator.brand import FORMATS, OUTPUT
from generator.pipeline import generate_brand_video
from generator.trends import format_plan, trend_plan
from generator.upload import build_metadata, credentials, upload_video


def main() -> int:
    parser = argparse.ArgumentParser(description="Auto trend to Colour Diam ad")
    parser.add_argument("--region", default="US", help="Trend region code, for example US, GB, HK")
    parser.add_argument("--limit", type=int, default=5, help="Trend ideas to rank")
    parser.add_argument("--campaign", choices=["register", "shop", "enquire"], help="Force a campaign")
    parser.add_argument("--format", choices=sorted(FORMATS), default="vertical")
    parser.add_argument("--terms", help="Comma separated manual trends instead of live fetch")
    parser.add_argument("--plan-only", action="store_true", help="Show trend ideas without rendering")
    parser.add_argument("--upload", action="store_true", help="Publish with the official YouTube API")
    parser.add_argument("--privacy", choices=["public", "unlisted", "private"], default="public")
    parser.add_argument("--publish-at", help="ISO schedule time; requires --privacy private")
    args = parser.parse_args()

    if args.publish_at and args.privacy != "private":
        parser.error("--publish-at requires --privacy private")

    terms = [term.strip() for term in args.terms.split(",") if term.strip()] if args.terms else None
    ideas = trend_plan(
        limit=args.limit,
        region=args.region,
        fmt=args.format,
        terms=terms,
    )
    if not ideas:
        print("No brand-safe trends found.", file=sys.stderr)
        return 1

    idea = ideas[0]
    if args.campaign:
        idea = next((item for item in ideas if item["campaign"] == args.campaign), ideas[0])

    print(format_plan(ideas))
    print()

    trends_dir = OUTPUT / "trends"
    trends_dir.mkdir(parents=True, exist_ok=True)
    latest_path = trends_dir / "latest.json"

    if args.plan_only:
        payload = {"idea": idea, "ideas": ideas, "rendered": False}
        latest_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print(f"Plan saved to {latest_path}")
        return 0

    result = generate_brand_video(args.format, idea["campaign"])
    metadata = build_metadata(
        campaign=idea["campaign"],
        fmt=args.format,
        trend=idea["trend"],
        title=idea["title"],
        description=idea["description"],
        tags=idea["tags"],
        privacy=args.privacy,
        publish_at=args.publish_at,
    )

    if args.upload and credentials() is None:
        print(
            "YouTube credentials are missing. Wrote a dry-run plan instead.\n"
            "Set YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET and YOUTUBE_REFRESH_TOKEN.",
            file=sys.stderr,
        )
        dry_run = True
    else:
        dry_run = not args.upload

    upload = upload_video(result["video"], metadata, dry_run=dry_run)
    payload = {
        "idea": idea,
        "ideas": ideas,
        "rendered": True,
        "result": result,
        "upload": upload,
    }
    latest_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    print(f"Rendered: {result['video']}")
    if upload.get("uploaded"):
        print(f"Uploaded: {upload.get('url')} (skipped={upload.get('skipped')})")
    else:
        print(f"Upload plan: {upload.get('plan_path')}")
    print(f"Latest run: {latest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
