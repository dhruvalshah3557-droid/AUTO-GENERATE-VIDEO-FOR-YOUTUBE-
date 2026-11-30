"""Official YouTube Data API upload helper for Colour Diam ads.

Credentials come from the account owner, never from the Agent runtime:
    YOUTUBE_CLIENT_ID
    YOUTUBE_CLIENT_SECRET
    YOUTUBE_REFRESH_TOKEN

Without credentials the helper produces a dry-run upload plan. It uploads one
video per invocation, keeps a hash ledger to prevent duplicate uploads, and
only uses OAuth authorized by the channel owner.
"""

from __future__ import annotations

import hashlib
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from generator.brand import OUTPUT
from generator.campaigns import get_campaign
from generator.copy import pack_for

TOKEN_URL = "https://oauth2.googleapis.com/token"
UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos"
USER_AGENT = "ColourDiamUploader/1.0 (+https://www.colourdiam.com)"
VALID_PRIVACY = {"public", "unlisted", "private"}


def credentials() -> tuple[str, str, str] | None:
    client_id = os.getenv("YOUTUBE_CLIENT_ID", "").strip()
    client_secret = os.getenv("YOUTUBE_CLIENT_SECRET", "").strip()
    refresh_token = os.getenv("YOUTUBE_REFRESH_TOKEN", "").strip()
    if client_id and client_secret and refresh_token:
        return client_id, client_secret, refresh_token
    return None


def refresh_access_token(client_id: str, client_secret: str, refresh_token: str, timeout: float = 15.0) -> str:
    body = urllib.parse.urlencode(
        {
            "client_id": client_id,
            "client_secret": client_secret,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        }
    ).encode("utf-8")
    request = urllib.request.Request(
        TOKEN_URL,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": USER_AGENT,
        },
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        payload = json.loads(response.read().decode("utf-8"))
    token = payload.get("access_token", "")
    if not token:
        raise RuntimeError("YouTube OAuth did not return an access token")
    return token


def build_metadata(
    campaign: str,
    fmt: str = "vertical",
    trend: str | None = None,
    title: str | None = None,
    description: str | None = None,
    tags: list[str] | None = None,
    privacy: str = "public",
    publish_at: str | None = None,
) -> dict:
    if campaign not in {"register", "shop", "enquire"}:
        raise ValueError(f"Unknown campaign: {campaign}")
    if privacy not in VALID_PRIVACY:
        raise ValueError(f"Unknown privacy status: {privacy}")
    if publish_at and privacy != "private":
        raise ValueError("Scheduled uploads must use --privacy private")

    data = get_campaign(campaign)
    pack = pack_for(campaign)
    clean_trend = " ".join((trend or "").split())[:120]

    if not title:
        base = f"{clean_trend.title()} | {data['headline']} | Colour Diam" if clean_trend else pack["titles"][0]
        title = base
    title = " ".join(str(title).split())[:100]

    if not description:
        parts = [
            clean_trend,
            "",
            data["hook"],
            data["promise"],
            "",
            pack["description"].strip(),
            "",
            data["caption"],
            data["hashtags"],
        ]
        if fmt == "vertical":
            parts.append("#Shorts")
        description = "\n".join(part for part in parts if part is not None).strip()
    description = description[:5000]

    if tags is None:
        words = [word for word in clean_trend.split() if len(word) > 2] if clean_trend else []
        hashtags = data["hashtags"].replace("#", " ").split()
        tags = []
        for value in words + hashtags + ["ColourDiam", "FancyColourDiamonds", "GIA"]:
            if value.lower() not in {tag.lower() for tag in tags}:
                tags.append(value)
    if fmt == "vertical" and "Shorts" not in tags:
        tags.append("Shorts")
    trimmed, total = [], 0
    for tag in tags:
        tag = " ".join(str(tag).split())[:60]
        total += len(tag) + 1
        if total > 480:
            break
        trimmed.append(tag)

    return {
        "title": title,
        "description": description,
        "tags": trimmed,
        "category_id": "26",
        "privacy": privacy,
        "publish_at": publish_at,
        "campaign": campaign,
        "format": fmt,
        "url": data["url"],
        "cta": data["primary_cta"],
        "made_for_kids": False,
    }


def _video_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load_ledger(path: Path) -> dict:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _save_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _upload_body(metadata: dict) -> dict:
    status = {
        "privacyStatus": metadata["privacy"],
        "selfDeclaredMadeForKids": bool(metadata.get("made_for_kids", False)),
    }
    if metadata.get("publish_at"):
        status["publishAt"] = metadata["publish_at"]
    return {
        "snippet": {
            "title": metadata["title"],
            "description": metadata["description"],
            "tags": metadata["tags"],
            "categoryId": metadata["category_id"],
        },
        "status": status,
    }


def upload_video(
    video_path: str | Path,
    metadata: dict,
    dry_run: bool = True,
    plan_dir: str | Path | None = None,
    ledger_path: str | Path | None = None,
    timeout: float = 120.0,
) -> dict:
    path = Path(video_path)
    if not path.is_file():
        raise FileNotFoundError(f"Video not found: {path}")
    if path.stat().st_size == 0:
        raise ValueError(f"Video is empty: {path}")
    if metadata.get("privacy") not in VALID_PRIVACY:
        raise ValueError("Invalid privacy status")

    plan_dir = Path(plan_dir) if plan_dir else OUTPUT / "uploads"
    ledger_path = Path(ledger_path) if ledger_path else plan_dir / "ledger.json"
    digest = _video_hash(path)
    ledger = _load_ledger(ledger_path)
    plan = {
        "video": str(path),
        "sha256": digest,
        "size_bytes": path.stat().st_size,
        "metadata": metadata,
        "created_at": metadata.get("created_at"),
    }

    if digest in ledger:
        return {
            "uploaded": True,
            "skipped": True,
            "dry_run": False,
            "video_id": ledger[digest].get("video_id", ""),
            "url": ledger[digest].get("url", ""),
            "plan": ledger[digest],
        }

    if dry_run:
        plan_path = plan_dir / f"{path.stem}_upload.json"
        _save_json(plan_path, plan)
        return {
            "uploaded": False,
            "skipped": False,
            "dry_run": True,
            "plan": plan,
            "plan_path": str(plan_path),
        }

    creds = credentials()
    if creds is None:
        raise RuntimeError(
            "Missing YouTube credentials. Set YOUTUBE_CLIENT_ID, "
            "YOUTUBE_CLIENT_SECRET and YOUTUBE_REFRESH_TOKEN owned by the channel."
        )

    token = refresh_access_token(*creds, timeout=timeout)
    init_body = json.dumps(_upload_body(metadata)).encode("utf-8")
    init_request = urllib.request.Request(
        f"{UPLOAD_URL}?uploadType=resumable&part=snippet,status",
        data=init_body,
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Type": "video/mp4",
            "X-Upload-Content-Length": str(path.stat().st_size),
            "User-Agent": USER_AGENT,
        },
    )
    try:
        with urllib.request.urlopen(init_request, timeout=timeout) as response:
            location = response.headers.get("Location", "")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[-500:]
        raise RuntimeError(f"YouTube upload init failed ({exc.code}): {detail}") from exc
    if not location:
        raise RuntimeError("YouTube upload init did not return a resumable location")

    put_request = urllib.request.Request(
        location,
        data=path.read_bytes(),
        method="PUT",
        headers={
            "Content-Type": "video/mp4",
            "Content-Length": str(path.stat().st_size),
            "User-Agent": USER_AGENT,
        },
    )
    try:
        with urllib.request.urlopen(put_request, timeout=timeout) as response:
            result = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[-500:]
        raise RuntimeError(f"YouTube upload failed ({exc.code}): {detail}") from exc

    video_id = result.get("id", "")
    if not video_id:
        raise RuntimeError("YouTube upload returned no video id")

    record = {
        "video_id": video_id,
        "url": f"https://www.youtube.com/watch?v={video_id}",
        "title": metadata["title"],
        "privacy": metadata["privacy"],
        "sha256": digest,
        "video": str(path),
    }
    ledger[digest] = record
    _save_json(ledger_path, ledger)
    _save_json(plan_dir / f"{path.stem}_upload.json", {**plan, **record})
    return {
        "uploaded": True,
        "skipped": False,
        "dry_run": False,
        **record,
        "plan": plan,
    }
