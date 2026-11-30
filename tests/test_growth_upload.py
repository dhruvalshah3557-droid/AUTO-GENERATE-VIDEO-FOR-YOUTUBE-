"""Growth plan and dry-run upload checks for Colour Diam."""

import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from generator.brand import FORMATS
from generator.growth import growth_report
from generator.upload import build_metadata, upload_video


def main() -> None:
    metadata = build_metadata(
        campaign="enquire",
        fmt="vertical",
        trend="Pink diamond engagement rings",
        privacy="public",
    )
    assert len(metadata["title"]) <= 100
    assert "colourdiam.com/contactus" in metadata["description"]
    assert "#Shorts" in metadata["description"]
    assert "Shorts" in metadata["tags"]
    assert sum(len(tag) + 1 for tag in metadata["tags"]) <= 500
    assert metadata["privacy"] == "public"
    assert metadata["category_id"] == "26"

    short_title = build_metadata(
        campaign="shop",
        fmt="horizontal",
        trend="x" * 300,
        privacy="unlisted",
    )
    assert len(short_title["title"]) <= 100
    assert "#Shorts" not in short_title["description"]

    try:
        build_metadata(campaign="shop", fmt="vertical", privacy="secret")
        raise AssertionError("invalid privacy should fail")
    except ValueError:
        pass

    try:
        build_metadata(campaign="shop", fmt="vertical", privacy="public", publish_at="2030-01-01T00:00:00Z")
        raise AssertionError("scheduled public upload should fail")
    except ValueError:
        pass

    report = growth_report()
    assert report["primary_goal"].startswith("https://www.colourdiam.com/register")
    assert len(report["calendar"]) == 7
    assert all(item["format"] in FORMATS for item in report["calendar"])
    assert all(item["url"].startswith("https://www.colourdiam.com/") for item in report["calendar"])
    assert any("No purchased followers" in rule for rule in report["compliance_rules"])
    assert report["seo_checklist"] and report["community_rules"]

    with TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        video = tmp / "colourdiam_enquire_vertical.mp4"
        video.write_bytes(b"not-a-real-video-but-fine-for-dry-run")
        digest = hashlib.sha256(video.read_bytes()).hexdigest()

        plan = upload_video(video, metadata, dry_run=True, plan_dir=tmp)
        assert plan["dry_run"] is True
        assert plan["uploaded"] is False
        assert Path(plan["plan_path"]).is_file()
        saved = json.loads(Path(plan["plan_path"]).read_text(encoding="utf-8"))
        assert saved["sha256"] == digest
        assert saved["metadata"]["title"] == metadata["title"]

        ledger = tmp / "ledger.json"
        ledger.write_text(json.dumps({digest: {"video_id": "abc123", "url": "https://youtu.be/abc123"}}), encoding="utf-8")
        again = upload_video(video, metadata, dry_run=False, plan_dir=tmp, ledger_path=ledger)
        assert again["skipped"] is True
        assert again["video_id"] == "abc123"
        assert again["url"] == "https://youtu.be/abc123"

    print("Growth plan and dry-run upload checks passed")


if __name__ == "__main__":
    main()
