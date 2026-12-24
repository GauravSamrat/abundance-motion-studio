#!/usr/bin/env python3
"""AMS episode publishing pipeline (standard library only).

Canonical source lives in episodes/*.json. Every file written by this script is
a generated target and must never be edited by hand:

  docs/promo/<episode-id>/    Per-episode promo kit (YouTube Shorts + social + UTM plan)
  episodes/dist/web/          Static bundle consumed by the public website (C5)

Usage:
  python scripts/episode_build.py                 # validate + regenerate all targets
  python scripts/episode_build.py --check         # validate + fail if targets are stale
  python scripts/episode_build.py --validate      # validate canonical source only
  python scripts/episode_build.py --base-url URL  # override public origin
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import posixpath
import re
import shutil
import struct
import sys
from pathlib import Path
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_BASE_URL = "https://abundanceindiastudio.web.app"
LOCALES = ("en", "hi", "bn")
SLUG_RE = re.compile(r"^[a-z][a-z0-9-]*$")
PLACEHOLDER_RE = re.compile(r"\[[A-Z][A-Z ]*LINK\]")
SOF_MARKERS = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}
PROMO_CHANNELS = ("instagram", "facebook", "linkedin", "x", "whatsapp", "telegram")
CHANNEL_LABELS = {
    "instagram": "Instagram",
    "facebook": "Facebook",
    "linkedin": "LinkedIn",
    "x": "X",
    "whatsapp": "WhatsApp",
    "telegram": "Telegram",
}
UTM_ROWS = (
    ("youtube_description", "youtube", "video", "description", "YouTube description"),
    ("youtube_pinned_comment", "youtube", "video", "pinned-comment", "YouTube pinned comment"),
    ("youtube_community", "youtube", "community", "community-post", "YouTube community post"),
    ("instagram", "instagram", "social", "bio-link", "Instagram bio link"),
    ("facebook", "facebook", "social", "post", "Facebook post"),
    ("linkedin", "linkedin", "social", "post", "LinkedIn post"),
    ("x", "x", "social", "post", "X post"),
    ("whatsapp", "whatsapp", "community", "broadcast", "WhatsApp community broadcast"),
    ("telegram", "telegram", "channel", "post", "Telegram channel post"),
)


class EpisodeError(Exception):
    pass


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def normalize_base_url(base_url: str) -> str:
    base = (base_url or "").strip().rstrip("/")
    if not re.match(r"^https?://[^/\s?#]+(?:/[^\s?#]*)?$", base):
        raise EpisodeError(f"invalid --base-url {base_url!r}; expected http(s)://host[:port][/prefix]")
    return base


def repo_file(root: Path, rel: str, where: str) -> Path:
    if not isinstance(rel, str) or not rel or "\\" in rel or rel.startswith("/"):
        raise EpisodeError(f"{where}: expected a repository-relative POSIX path, got {rel!r}")
    path = (root / rel).resolve()
    try:
        path.relative_to(root)
    except ValueError:
        raise EpisodeError(f"{where}: path escapes the repository: {rel}") from None
    if not path.is_file():
        raise EpisodeError(f"{where}: file not found: {rel}")
    return path


def read_json(path: Path, where: str):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise EpisodeError(f"{where}: invalid JSON ({exc})") from None


def require_dict(value, where: str) -> dict:
    if not isinstance(value, dict):
        raise EpisodeError(f"{where}: expected an object")
    return value


def require_list(value, where: str, *, min_items: int = 1) -> list:
    if not isinstance(value, list) or len(value) < min_items:
        raise EpisodeError(f"{where}: expected a list with at least {min_items} item(s)")
    return value


def require_str(value, where: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise EpisodeError(f"{where}: expected a non-empty string")
    return value


def require_int(value, where: str, *, minimum: int = 0) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < minimum:
        raise EpisodeError(f"{where}: expected an integer >= {minimum}")
    return value


def loc_rows(value, where: str) -> list:
    if not isinstance(value, list) or len(value) != len(LOCALES):
        raise EpisodeError(f"{where}: expected {len(LOCALES)} localized strings (en, hi, bn)")
    for code, row in zip(LOCALES, value):
        require_str(row, f"{where}[{code}]")
    return value


def loc_lists(value, where: str, *, min_items: int = 1) -> list:
    if not isinstance(value, list) or len(value) != len(LOCALES):
        raise EpisodeError(f"{where}: expected {len(LOCALES)} localized lists (en, hi, bn)")
    for code, row in zip(LOCALES, value):
        require_list(row, f"{where}[{code}]", min_items=min_items)
        for i, item in enumerate(row):
            require_str(item, f"{where}[{code}][{i}]")
    return value


def image_size(path: Path) -> tuple[int, int]:
    """Read PNG or JPEG dimensions with the standard library only."""
    with path.open("rb") as fh:
        head = fh.read(24)
        if head[:8] == b"\x89PNG\r\n\x1a\n":
            width, height = struct.unpack(">II", head[16:24])
            return int(width), int(height)
        if head[:2] != b"\xff\xd8":
            raise EpisodeError(f"cover: unsupported image format (expected PNG or JPEG): {path.name}")
        fh.seek(2)
        while True:
            byte = fh.read(1)
            if not byte:
                break
            if byte != b"\xff":
                continue
            marker = fh.read(1)
            while marker == b"\xff":
                marker = fh.read(1)
            if not marker:
                break
            code = marker[0]
            if code in (0xD8, 0xD9) or 0xD0 <= code <= 0xD7:
                continue
            raw_len = fh.read(2)
            if len(raw_len) < 2:
                break
            seg_len = struct.unpack(">H", raw_len)[0]
            if seg_len < 2:
                break
            if code in SOF_MARKERS:
                data = fh.read(5)
                if len(data) < 5:
                    break
                height, width = struct.unpack(">HH", data[1:5])
                return int(width), int(height)
            fh.seek(seg_len - 2, 1)
    raise EpisodeError(f"cover: could not read image dimensions: {path.name}")


def parse_timestamp(value: str, where: str) -> float:
    if not isinstance(value, str):
        raise EpisodeError(f"{where}: timestamp must be a string")
    parts = value.strip().split(":")
    if len(parts) not in (2, 3) or not all(re.match(r"^\d+$", part) for part in parts):
        raise EpisodeError(f"{where}: invalid timestamp {value!r}")
    nums = [int(part) for part in parts]
    if len(nums) == 2:
        minutes, seconds = nums
        if seconds >= 60:
            raise EpisodeError(f"{where}: invalid timestamp {value!r}")
        return float(minutes * 60 + seconds)
    hours, minutes, seconds = nums
    if minutes >= 60 or seconds >= 60:
        raise EpisodeError(f"{where}: invalid timestamp {value!r}")
    return float(hours * 3600 + minutes * 60 + seconds)


SRT_TIME_RE = re.compile(
    r"^(\d{2}):(\d{2}):(\d{2}),(\d{3})\s+-->\s+(\d{2}):(\d{2}):(\d{2}),(\d{3})$"
)


def parse_srt(text: str, where: str, duration: float) -> list[tuple[float, float, str]]:
    blocks = re.split(r"\r?\n\r?\n", text.replace("\ufeff", "").strip())
    cues: list[tuple[float, float, str]] = []
    for index, block in enumerate(blocks, 1):
        lines = [line for line in block.splitlines() if line.strip()]
        if len(lines) < 3:
            raise EpisodeError(f"{where}: cue {index} needs an index, timing line and text")
        if lines[0].strip() != str(index):
            raise EpisodeError(f"{where}: cue {index} has unexpected index {lines[0].strip()!r}")
        match = SRT_TIME_RE.match(lines[1].strip())
        if not match:
            raise EpisodeError(f"{where}: cue {index} has invalid SRT timing line")
        h1, m1, s1, ms1, h2, m2, s2, ms2 = (int(part) for part in match.groups())
        start = h1 * 3600 + m1 * 60 + s1 + ms1 / 1000
        end = h2 * 3600 + m2 * 60 + s2 + ms2 / 1000
        if end <= start:
            raise EpisodeError(f"{where}: cue {index} ends before it starts")
        if cues and start < cues[-1][0]:
            raise EpisodeError(f"{where}: cue {index} starts before the previous cue")
        if end > duration + 0.05:
            raise EpisodeError(f"{where}: cue {index} ends after the video ({end:.2f}s > {duration:.2f}s)")
        cues.append((start, end, "\n".join(lines[2:])))
    if not cues:
        raise EpisodeError(f"{where}: no subtitle cues found")
    return cues


def srt_to_vtt(cues: list[tuple[float, float, str]]) -> str:
    def stamp(seconds: float) -> str:
        millis = int(round(seconds * 1000))
        hours, millis = divmod(millis, 3600_000)
        minutes, millis = divmod(millis, 60_000)
        secs, millis = divmod(millis, 1000)
        return f"{hours:02d}:{minutes:02d}:{secs:02d}.{millis:03d}"

    lines = ["WEBVTT", ""]
    for index, (start, end, text) in enumerate(cues, 1):
        lines.append(str(index))
        lines.append(f"{stamp(start)} --> {stamp(end)}")
        lines.extend(text.splitlines())
        lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Canonical manifest validation
# ---------------------------------------------------------------------------

def validate_manifest(root: Path, doc, manifest_rel: str) -> dict:
    where = manifest_rel
    require_dict(doc, where)
    if doc.get("schema") != 1:
        raise EpisodeError(f"{where}: unsupported schema {doc.get('schema')!r}")
    eid = require_str(doc.get("id"), f"{where}.id")
    if not SLUG_RE.match(eid):
        raise EpisodeError(f"{where}.id: invalid slug {eid!r}")
    series = require_dict(doc.get("series"), f"{where}.series")
    series_id = require_str(series.get("id"), f"{where}.series.id")
    if not SLUG_RE.match(series_id):
        raise EpisodeError(f"{where}.series.id: invalid slug {series_id!r}")
    series_number = require_int(series.get("number"), f"{where}.series.number", minimum=1)

    paths: dict[str, tuple[str, Path]] = {}
    for key in ("project", "report", "video", "cover", "youtube_metadata", "upload_kit"):
        rel = require_str(doc.get(key), f"{where}.{key}")
        paths[key] = (rel, repo_file(root, rel, f"{where}.{key}"))

    captions_raw = require_dict(doc.get("captions"), f"{where}.captions")
    if not captions_raw:
        raise EpisodeError(f"{where}.captions: at least one subtitle track is required")
    caption_paths: dict[str, tuple[str, Path]] = {}
    for code, rel in captions_raw.items():
        if not re.match(r"^[a-z]{2,3}$", code):
            raise EpisodeError(f"{where}.captions: invalid language code {code!r}")
        require_str(rel, f"{where}.captions.{code}")
        caption_paths[code] = (rel, repo_file(root, rel, f"{where}.captions.{code}"))

    publish = require_dict(doc.get("publish"), f"{where}.publish")
    published = require_str(publish.get("date"), f"{where}.publish.date")
    try:
        dt.date.fromisoformat(published)
    except ValueError:
        raise EpisodeError(f"{where}.publish.date: expected YYYY-MM-DD, got {published!r}") from None
    youtube_url = publish.get("youtube_url", "")
    if not isinstance(youtube_url, str):
        raise EpisodeError(f"{where}.publish.youtube_url: expected a string")
    if youtube_url and not re.match(r"^https://[^\s]+$", youtube_url):
        raise EpisodeError(f"{where}.publish.youtube_url: expected an https URL or an empty string")
    include_video = publish.get("include_video", True)
    if not isinstance(include_video, bool):
        raise EpisodeError(f"{where}.publish.include_video: expected true or false")

    # Project + report + media cross-checks
    project = require_dict(read_json(paths["project"][1], f"{where}.project"), f"{where}.project")
    project_meta = require_dict(project.get("project"), f"{where}.project.project")
    width = require_int(project_meta.get("width"), f"{where}.project.project.width", minimum=1)
    height = require_int(project_meta.get("height"), f"{where}.project.project.height", minimum=1)
    fps = require_int(project_meta.get("fps"), f"{where}.project.project.fps", minimum=1)
    output_name = require_str(project_meta.get("output"), f"{where}.project.project.output")
    if width * 16 != height * 9:
        raise EpisodeError(f"{where}: project must be 9:16 vertical, got {width}x{height}")
    if posixpath.basename(paths["video"][0]) != output_name:
        raise EpisodeError(f"{where}: video filename does not match project output {output_name!r}")
    scenes = require_list(project.get("scenes"), f"{where}.project.scenes")
    scene_total = 0.0
    for index, scene in enumerate(scenes):
        scene = require_dict(scene, f"{where}.project.scenes[{index}]")
        duration_value = scene.get("duration")
        if not isinstance(duration_value, (int, float)) or isinstance(duration_value, bool) or duration_value <= 0:
            raise EpisodeError(f"{where}.project.scenes[{index}].duration: expected a positive number")
        scene_total += float(duration_value)

    report = require_dict(read_json(paths["report"][1], f"{where}.report"), f"{where}.report")
    if report.get("status") != "PASS":
        raise EpisodeError(f"{where}: report status is {report.get('status')!r}, expected 'PASS'")
    verification = require_dict(report.get("verification"), f"{where}.report.verification")
    if not verification or not all(value is True for value in verification.values()):
        raise EpisodeError(f"{where}: report verification flags are not all true")
    audio = require_dict(report.get("audio"), f"{where}.report.audio")
    if audio.get("status") != "PASS":
        raise EpisodeError(f"{where}: report audio status is not PASS")
    audio_flags = require_dict(audio.get("verification"), f"{where}.report.audio.verification")
    if not audio_flags or not all(value is True for value in audio_flags.values()):
        raise EpisodeError(f"{where}: report audio verification flags are not all true")
    duration = report.get("duration")
    if not isinstance(duration, (int, float)) or isinstance(duration, bool) or duration <= 0:
        raise EpisodeError(f"{where}.report.duration: expected a positive number")
    frames = require_int(report.get("frames"), f"{where}.report.frames", minimum=1)
    reported_output = require_str(report.get("output"), f"{where}.report.output").replace("\\", "/")
    if reported_output != paths["video"][0]:
        raise EpisodeError(f"{where}: report output {reported_output!r} does not match video {paths['video'][0]!r}")
    if abs(scene_total - float(duration)) > 0.1:
        raise EpisodeError(
            f"{where}: scene durations sum to {scene_total:.2f}s but report duration is {float(duration):.2f}s"
        )
    if abs(frames - float(duration) * fps) > 0.51:
        raise EpisodeError(
            f"{where}: report frames {frames} do not match duration {float(duration):.2f}s x {fps} fps"
        )
    video_size = paths["video"][1].stat().st_size
    if video_size <= 0:
        raise EpisodeError(f"{where}: video file is empty")

    cover_path = paths["cover"][1]
    cover_w, cover_h = image_size(cover_path)
    if cover_w <= 0 or cover_h <= 0:
        raise EpisodeError(f"{where}: cover has invalid dimensions")
    if cover_w * height != cover_h * width:
        raise EpisodeError(f"{where}: cover aspect {cover_w}x{cover_h} does not match project {width}x{height}")

    vtt_by_lang: dict[str, str] = {}
    for code, (rel, path) in caption_paths.items():
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            raise EpisodeError(f"{where}.captions.{code}: cannot read {rel} ({exc})") from None
        cues = parse_srt(text, f"{where}.captions.{code}", float(duration))
        vtt_by_lang[code] = srt_to_vtt(cues)

    # YouTube metadata + chapters must agree with the manifest
    meta = require_dict(read_json(paths["youtube_metadata"][1], f"{where}.youtube_metadata"), f"{where}.youtube_metadata")
    project_stem = posixpath.splitext(posixpath.basename(paths["project"][0]))[0]
    if meta.get("episode") != project_stem:
        raise EpisodeError(f"{where}: youtube metadata episode {meta.get('episode')!r} != {project_stem!r}")
    meta_title = require_str(meta.get("title"), f"{where}.youtube_metadata.title")
    if len(meta_title) > 100:
        raise EpisodeError(f"{where}: youtube title is {len(meta_title)} characters (max 100)")
    alt_titles = require_list(meta.get("alt_titles", []), f"{where}.youtube_metadata.alt_titles")
    for index, alt in enumerate(alt_titles):
        require_str(alt, f"{where}.youtube_metadata.alt_titles[{index}]")
        if len(alt) > 100:
            raise EpisodeError(f"{where}: alternate title {index + 1} exceeds 100 characters")
    meta_description = require_str(meta.get("description"), f"{where}.youtube_metadata.description")
    if len(meta_description) > 5000:
        raise EpisodeError(f"{where}: youtube description exceeds 5000 characters")
    tags_raw = require_str(meta.get("tags"), f"{where}.youtube_metadata.tags")
    if len(tags_raw) > 500:
        raise EpisodeError(f"{where}: youtube tags exceed 500 characters ({len(tags_raw)})")
    tags = [tag.strip() for tag in tags_raw.split(",") if tag.strip()]
    if len(tags) < 3:
        raise EpisodeError(f"{where}: youtube tags must contain at least 3 comma-separated tags")
    hashtags = require_list(meta.get("hashtags"), f"{where}.youtube_metadata.hashtags", min_items=3)
    if len(hashtags) > 15:
        raise EpisodeError(f"{where}: youtube hashtags must not exceed 15")
    for index, tag in enumerate(hashtags):
        require_str(tag, f"{where}.youtube_metadata.hashtags[{index}]")
        if not re.match(r"^#[^\s#]+$", tag):
            raise EpisodeError(f"{where}: invalid hashtag {tag!r}")
    playlist = require_str(meta.get("playlist"), f"{where}.youtube_metadata.playlist")
    caption_file = require_str(meta.get("caption_file"), f"{where}.youtube_metadata.caption_file")
    if caption_file not in {rel for rel, _ in caption_paths.values()}:
        raise EpisodeError(f"{where}: youtube caption_file {caption_file!r} is not listed in captions")
    whatsapp = require_str(meta.get("whatsapp_community"), f"{where}.youtube_metadata.whatsapp_community")
    if not whatsapp.startswith("https://"):
        raise EpisodeError(f"{where}: youtube whatsapp_community must be an https URL")
    meta_chapters = require_list(meta.get("chapters"), f"{where}.youtube_metadata.chapters", min_items=3)
    meta_starts: list[float] = []
    for index, chapter in enumerate(meta_chapters):
        chapter = require_dict(chapter, f"{where}.youtube_metadata.chapters[{index}]")
        at = require_str(chapter.get("at"), f"{where}.youtube_metadata.chapters[{index}].at")
        require_str(chapter.get("title"), f"{where}.youtube_metadata.chapters[{index}].title")
        meta_starts.append(parse_timestamp(at, f"{where}.youtube_metadata.chapters[{index}].at"))
    if meta_starts[0] != 0:
        raise EpisodeError(f"{where}: first chapter must start at 0:00")
    if any(b <= a for a, b in zip(meta_starts, meta_starts[1:])):
        raise EpisodeError(f"{where}: chapters must be in strictly increasing order")
    if meta_starts[-1] >= float(duration):
        raise EpisodeError(f"{where}: last chapter starts after the video ends")
    for index, start in enumerate(meta_starts):
        end = meta_starts[index + 1] if index + 1 < len(meta_starts) else float(duration)
        if end - start < 10:
            raise EpisodeError(f"{where}: chapter {index + 1} is shorter than 10 seconds ({end - start:.2f}s)")

    # Localized site copy
    site = require_dict(doc.get("site"), f"{where}.site")
    order = require_int(site.get("order"), f"{where}.site.order", minimum=0)
    loc_rows(site.get("series"), f"{where}.site.series")
    loc_rows(site.get("title"), f"{where}.site.title")
    loc_rows(site.get("summary"), f"{where}.site.summary")
    loc_lists(site.get("paragraphs"), f"{where}.site.paragraphs", min_items=1)
    loc_lists(site.get("key_points"), f"{where}.site.key_points", min_items=3)
    site_chapters = require_list(site.get("chapters"), f"{where}.site.chapters")
    if len(site_chapters) != len(meta_chapters):
        raise EpisodeError(
            f"{where}: site has {len(site_chapters)} chapters but youtube metadata has {len(meta_chapters)}"
        )
    for index, chapter in enumerate(site_chapters):
        chapter = require_dict(chapter, f"{where}.site.chapters[{index}]")
        at = require_str(chapter.get("at"), f"{where}.site.chapters[{index}].at")
        loc_rows(chapter.get("title"), f"{where}.site.chapters[{index}].title")
        seconds = parse_timestamp(at, f"{where}.site.chapters[{index}].at")
        if at != meta_chapters[index].get("at") or seconds != meta_starts[index]:
            raise EpisodeError(
                f"{where}: site chapter {index + 1} at {at!r} does not match youtube chapter {meta_chapters[index].get('at')!r}"
            )
    credits = require_list(site.get("credits"), f"{where}.site.credits")
    for index, credit in enumerate(credits):
        credit = require_dict(credit, f"{where}.site.credits[{index}]")
        loc_rows(credit.get("label"), f"{where}.site.credits[{index}].label")
        loc_rows(credit.get("value"), f"{where}.site.credits[{index}].value")

    # Promo kit copy
    promo = require_dict(doc.get("promo"), f"{where}.promo")
    pinned_comment = require_str(promo.get("pinned_comment"), f"{where}.promo.pinned_comment")
    youtube_community = require_str(promo.get("youtube_community"), f"{where}.promo.youtube_community")
    promo_captions = require_dict(promo.get("captions"), f"{where}.promo.captions")
    if set(promo_captions) != set(PROMO_CHANNELS):
        raise EpisodeError(
            f"{where}.promo.captions: expected exactly {', '.join(PROMO_CHANNELS)}"
        )
    for channel in PROMO_CHANNELS:
        require_str(promo_captions.get(channel), f"{where}.promo.captions.{channel}")

    return {
        "id": eid,
        "manifest": manifest_rel,
        "order": order,
        "series": {"id": series_id, "number": series_number},
        "paths": {key: rel for key, (rel, _) in paths.items()},
        "captions": {code: rel for code, (rel, _) in caption_paths.items()},
        "vtt": vtt_by_lang,
        "publish": {"date": published, "youtube_url": youtube_url, "include_video": include_video},
        "site": site,
        "promo": promo,
        "width": width,
        "height": height,
        "fps": fps,
        "frames": frames,
        "duration": float(duration),
        "duration_iso": f"PT{int(round(float(duration)))}S",
        "cover_dims": (cover_w, cover_h),
        "cover_bytes": cover_path.stat().st_size,
        "video_bytes": video_size,
        "cues": len(vtt_by_lang[next(iter(vtt_by_lang))].split(" --> ")) - 1,
        "metadata": {
            "title": meta_title,
            "alt_titles": alt_titles,
            "description": meta_description,
            "tags": tags,
            "tags_raw": tags_raw,
            "hashtags": hashtags,
            "playlist": playlist,
            "caption_file": caption_file,
            "whatsapp": whatsapp,
            "chapters": meta_chapters,
        },
        "project_stem": project_stem,
    }


def load_episodes(root: Path) -> list[dict]:
    folder = root / "episodes"
    if not folder.is_dir():
        raise EpisodeError("episodes/: canonical episode folder not found")
    manifests = sorted(path for path in folder.glob("*.json") if path.is_file())
    if not manifests:
        raise EpisodeError("episodes/: no episode manifests found")
    episodes: list[dict] = []
    seen: set[str] = set()
    for path in manifests:
        rel = path.relative_to(root).as_posix()
        episode = validate_manifest(root, read_json(path, rel), rel)
        if episode["id"] in seen:
            raise EpisodeError(f"{rel}: duplicate episode id {episode['id']!r}")
        seen.add(episode["id"])
        episodes.append(episode)
    episodes.sort(key=lambda item: (item["order"], item["id"]))
    return episodes


# ---------------------------------------------------------------------------
# Generated targets
# ---------------------------------------------------------------------------

def utm_urls(base: str, episode_id: str) -> dict[str, str]:
    urls: dict[str, str] = {}
    for key, source, medium, content, _label in UTM_ROWS:
        query = urlencode(
            {
                "utm_source": source,
                "utm_medium": medium,
                "utm_campaign": episode_id,
                "utm_content": content,
            }
        )
        urls[key] = f"{base}/en/episodes/{episode_id}/?{query}"
    return urls


def description_with_page_link(description: str, url: str) -> str:
    lines = description.split("\n")
    hashtag_index = None
    for index, line in enumerate(lines):
        if line.strip().startswith("#"):
            hashtag_index = index
    link_line = "Episode page: " + url
    if hashtag_index is None:
        return description.rstrip() + "\n\n" + link_line
    head = lines[:hashtag_index]
    while head and not head[-1].strip():
        head.pop()
    tail = lines[hashtag_index:]
    return "\n".join(head + ["", link_line, ""] + tail)


def build_promo_kit(ep: dict, base: str) -> dict:
    eid = ep["id"]
    meta = ep["metadata"]
    promo = ep["promo"]
    urls = utm_urls(base, eid)
    page = f"{base}/en/episodes/{eid}/"

    description = description_with_page_link(meta["description"], urls["youtube_description"])
    placeholders = sorted(set(PLACEHOLDER_RE.findall(description)))
    pinned = promo["pinned_comment"] + "\n\n" + urls["youtube_pinned_comment"]
    community = promo["youtube_community"] + "\n\n" + urls["youtube_community"]

    channels: dict[str, dict] = {}
    for channel in PROMO_CHANNELS:
        caption = promo["captions"][channel]
        url = urls[channel]
        placement = "bio" if channel == "instagram" else "caption"
        text = caption if placement == "bio" else caption + "\n\n" + url
        if channel == "x":
            weighted = len(caption) + 1 + min(len(url), 23)
            if weighted > 280:
                raise EpisodeError(
                    f"{ep['manifest']}: X caption is too long ({weighted}/280 with link counted as 23)"
                )
        channels[channel] = {
            "platform": CHANNEL_LABELS[channel],
            "placement": placement,
            "caption": caption,
            "text": text,
            "url": url,
            "characters": len(text),
        }

    kit = {
        "schema": 1,
        "generated_by": "scripts/episode_build.py",
        "episode": eid,
        "base_url": base,
        "page": page,
        "source": {
            "manifest": ep["manifest"],
            "project": ep["paths"]["project"],
            "report": ep["paths"]["report"],
            "video": ep["paths"]["video"],
            "cover": ep["paths"]["cover"],
            "captions": ep["captions"],
            "youtube_metadata": ep["paths"]["youtube_metadata"],
            "upload_kit": ep["paths"]["upload_kit"],
        },
        "media": {
            "duration_seconds": round(ep["duration"], 3),
            "width": ep["width"],
            "height": ep["height"],
            "fps": ep["fps"],
            "cover_width": ep["cover_dims"][0],
            "cover_height": ep["cover_dims"][1],
            "video_bytes": ep["video_bytes"],
        },
        "youtube": {
            "title": meta["title"],
            "alt_titles": meta["alt_titles"],
            "description": description,
            "description_source": meta["description"],
            "replace_before_publish": placeholders,
            "tags_text": meta["tags_raw"],
            "tags": meta["tags"],
            "hashtags": meta["hashtags"],
            "playlist": meta["playlist"],
            "chapters": meta["chapters"],
            "pinned_comment": pinned,
            "community_post": community,
            "cover": ep["paths"]["cover"],
            "captions": ep["captions"].get("hi") or next(iter(ep["captions"].values())),
            "upload_kit": ep["paths"]["upload_kit"],
        },
        "channels": channels,
        "utm": {
            key: {
                "source": source,
                "medium": medium,
                "campaign": eid,
                "content": content,
                "url": urls[key],
            }
            for key, source, medium, content, _label in UTM_ROWS
        },
    }
    return kit


def build_episode_bundle(ep: dict, base: str) -> dict:
    eid = ep["id"]
    site = ep["site"]
    cover_ext = posixpath.splitext(ep["paths"]["cover"])[1].lower()
    cover_web = f"assets/episodes/{eid}/cover{cover_ext}"
    video_web = f"assets/episodes/{eid}/episode.mp4" if ep["publish"]["include_video"] else None
    captions_web = {
        code: f"assets/episodes/{eid}/captions-{code}.vtt" for code in ep["captions"]
    }
    media = {
        "cover": cover_web,
        "cover_width": ep["cover_dims"][0],
        "cover_height": ep["cover_dims"][1],
        "captions": captions_web,
    }
    if video_web:
        media["video"] = video_web
    return {
        "id": eid,
        "series": {
            "id": ep["series"]["id"],
            "number": ep["series"]["number"],
            "title": site["series"],
        },
        "published": ep["publish"]["date"],
        "duration_seconds": round(ep["duration"], 3),
        "duration_iso": ep["duration_iso"],
        "width": ep["width"],
        "height": ep["height"],
        "fps": ep["fps"],
        "aspect": "9:16",
        "title": site["title"],
        "summary": site["summary"],
        "paragraphs": site["paragraphs"],
        "chapters": [
            {
                "at": chapter["at"],
                "seconds": parse_timestamp(chapter["at"], f"{ep['manifest']}.site.chapters"),
                "title": chapter["title"],
            }
            for chapter in site["chapters"]
        ],
        "key_points": site["key_points"],
        "credits": site["credits"],
        "media": media,
        "links": {"youtube": ep["publish"]["youtube_url"]},
        "stats": {
            "frames": ep["frames"],
            "video_bytes": ep["video_bytes"] if video_web else 0,
            "cover_bytes": ep["cover_bytes"],
        },
    }


def _code_block(text: str) -> str:
    return "```\n" + text + "\n```"


def build_promo_markdown(ep: dict, kit: dict) -> dict[str, str]:
    eid = ep["id"]
    meta = ep["metadata"]
    notice = (
        "> Generated by `scripts/episode_build.py` from the canonical episode manifest and "
        "`" + ep["paths"]["youtube_metadata"] + "`. Do not edit by hand."
    )
    utm_lines = ["| Placement | URL |", "| --- | --- |"]
    for key, _source, _medium, _content, label in UTM_ROWS:
        utm_lines.append(f"| {label} | `{kit['utm'][key]['url']}` |")

    readme = "\n".join(
        [
            f"# Promo kit - {eid} ({ep['project_stem']})",
            "",
            notice,
            "",
            f"- **Episode page:** {kit['page']}",
            f"- **Cover:** `{ep['paths']['cover']}` ({ep['cover_dims'][0]}x{ep['cover_dims'][1]}, procedural, no AI-generated image)",
            f"- **Video:** `{ep['paths']['video']}` ({ep['duration']:.2f} s, {ep['width']}x{ep['height']}, {ep['fps']} fps, {ep['frames']} frames)",
            f"- **Captions:** `{kit['youtube']['captions']}` ({ep['cues']} cues, converted to WebVTT for the website)",
            f"- **YouTube publish sheet:** `{ep['paths']['upload_kit']}` (full Studio settings)",
            "- **Machine-readable kit:** `promo-kit.json`",
            "",
            "## Files",
            "",
            "- `youtube-shorts.md` - title, description, tags, hashtags, pinned comment and community post",
            "- `social.md` - Instagram, Facebook, LinkedIn, X, WhatsApp and Telegram captions",
            "- `promo-kit.json` - the same content for tools and automation",
            "",
            "## Link tracking (UTM)",
            "",
            "\n".join(utm_lines),
            "",
            "## Before publishing",
            "",
            "- Replace `[PLAYLIST LINK]` in the YouTube description with the real playlist URL; never publish the placeholder."
            if kit["youtube"]["replace_before_publish"]
            else "- No placeholders were found in the YouTube description.",
            "- Upload the cover and captions from the paths above.",
            "- Keep the generated UTM links so traffic can be attributed per channel.",
            "- After the episode is live on YouTube, set `publish.youtube_url` in the manifest and regenerate.",
            "",
        ]
    )

    hashtag_text = " ".join(meta["hashtags"])
    yt_lines = [
        f"# YouTube Shorts promo - {eid}",
        "",
        notice,
        "",
        f"## Title ({len(meta['title'])}/100 characters)",
        "",
        _code_block(meta["title"]),
        "",
        "### Alternate titles",
        "",
    ]
    yt_lines += [f"{index}. `{alt}` ({len(alt)} characters)" for index, alt in enumerate(meta["alt_titles"], 1)]
    yt_lines += [
        "",
        f"## Description ({len(kit['youtube']['description'])}/5000 characters)",
        "",
    ]
    if kit["youtube"]["replace_before_publish"]:
        yt_lines += [
            "> Replace " + ", ".join(f"`{item}`" for item in kit["youtube"]["replace_before_publish"]) + " before publishing.",
            "",
        ]
    yt_lines += [
        _code_block(kit["youtube"]["description"]),
        "",
        f"## Tags ({len(meta['tags_raw'])}/500 characters, {len(meta['tags'])} tags)",
        "",
        _code_block(meta["tags_raw"]),
        "",
        "## Hashtags",
        "",
        _code_block(hashtag_text),
        "",
        "## Playlist",
        "",
        _code_block(meta["playlist"]),
        "",
        "## Pinned comment (first 48 hours)",
        "",
        _code_block(kit["youtube"]["pinned_comment"]),
        "",
        "## Community post",
        "",
        _code_block(kit["youtube"]["community_post"]),
        "",
        "## Chapters",
        "",
    ]
    yt_lines += [f"- `{chapter['at']}` {chapter['title']}" for chapter in meta["chapters"]]
    yt_lines += [
        "",
        "## Upload assets",
        "",
        f"- Cover: `{kit['youtube']['cover']}`",
        f"- Captions: `{kit['youtube']['captions']}`",
        f"- Full Studio settings: `{kit['youtube']['upload_kit']}`",
        "",
    ]

    social_lines = [
        f"# Social promo - {eid}",
        "",
        notice,
        "",
        f"Link target: {kit['page']}",
        "",
    ]
    for channel in PROMO_CHANNELS:
        entry = kit["channels"][channel]
        social_lines += [f"## {entry['platform']}", ""]
        if channel == "instagram":
            social_lines += ["Caption (link goes in bio):", "", _code_block(entry["caption"]), "", f"Bio link: `{entry['url']}`", ""]
        elif channel == "x":
            social_lines += [
                f"Post ({entry['characters']} characters; X counts links as 23):",
                "",
                _code_block(entry["text"]),
                "",
            ]
        else:
            social_lines += ["Post:", "", _code_block(entry["text"]), ""]

    return {
        f"docs/promo/{eid}/README.md": readme,
        f"docs/promo/{eid}/youtube-shorts.md": "\n".join(yt_lines),
        f"docs/promo/{eid}/social.md": "\n".join(social_lines),
    }


def build_outputs(root: Path, episodes: list[dict], base: str) -> dict[str, str | bytes]:
    files: dict[str, str | bytes] = {}
    bundle_episodes: list[dict] = []
    for ep in episodes:
        eid = ep["id"]
        kit = build_promo_kit(ep, base)
        bundle = build_episode_bundle(ep, base)
        bundle_episodes.append(bundle)
        files[f"docs/promo/{eid}/promo-kit.json"] = (
            json.dumps(kit, ensure_ascii=False, indent=2) + "\n"
        )
        files.update({key: value for key, value in build_promo_markdown(ep, kit).items()})
        files[f"episodes/dist/web/{bundle['media']['cover']}"] = (root / ep["paths"]["cover"]).read_bytes()
        if bundle["media"].get("video"):
            files[f"episodes/dist/web/{bundle['media']['video']}"] = (root / ep["paths"]["video"]).read_bytes()
        for code, web_rel in bundle["media"]["captions"].items():
            files[f"episodes/dist/web/{web_rel}"] = ep["vtt"][code].encode("utf-8")
    files["episodes/dist/web/episodes.json"] = (
        json.dumps(
            {
                "schema": 1,
                "generated_by": "scripts/episode_build.py",
                "episodes": bundle_episodes,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    )
    return files


def _as_bytes(data: str | bytes) -> bytes:
    return data if isinstance(data, bytes) else data.encode("utf-8")


def compare_targets(root: Path, files: dict[str, str | bytes]) -> list[str]:
    existing: dict[str, Path] = {}
    for target in (root / "docs" / "promo", root / "episodes" / "dist"):
        if target.exists():
            for fp in sorted(target.rglob("*")):
                if fp.is_file():
                    existing[fp.relative_to(root).as_posix()] = fp
    problems: list[str] = []
    for rel in sorted(files):
        if rel not in existing:
            problems.append(f"missing: {rel}")
        elif existing[rel].read_bytes() != _as_bytes(files[rel]):
            problems.append(f"changed: {rel}")
    for rel in sorted(existing):
        if rel not in files:
            problems.append(f"stale (not generated): {rel}")
    return problems


def write_outputs(root: Path, files: dict[str, str | bytes]) -> None:
    targets = (root / "docs" / "promo", root / "episodes" / "dist")
    for target in targets:
        if target.exists():
            shutil.rmtree(target)
    for rel in sorted(files):
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(_as_bytes(files[rel]))


def summary_line(episodes: list[dict]) -> str:
    parts = []
    for ep in episodes:
        parts.append(
            f"{ep['id']} ({ep['duration']:.2f}s, {ep['width']}x{ep['height']} @ {ep['fps']}fps, "
            f"{ep['cues']} caption cues)"
        )
    return "; ".join(parts)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="episode_build.py",
        description="AMS episode publishing pipeline (stdlib only): validate episodes/*.json and generate the promo kit + website bundle.",
    )
    parser.add_argument("--root", default=str(ROOT), help="repository root (default: repo containing this script)")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help=f"public website origin (default: {DEFAULT_BASE_URL})")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="validate and fail if generated targets differ from canonical source (writes nothing)")
    mode.add_argument("--validate", action="store_true", help="validate canonical source only (writes nothing)")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    try:
        base = normalize_base_url(args.base_url)
        episodes = load_episodes(root)
        if args.validate:
            print(f"Episodes OK: {summary_line(episodes)}")
            return 0
        files = build_outputs(root, episodes, base)
        if args.check:
            problems = compare_targets(root, files)
            if problems:
                print("Episode drift detected - regenerate with `python scripts/episode_build.py`:", file=sys.stderr)
                for line in problems[:40]:
                    print(f"  {line}", file=sys.stderr)
                if len(problems) > 40:
                    print(f"  ... and {len(problems) - 40} more", file=sys.stderr)
                return 1
            print(f"Episodes check OK: {summary_line(episodes)}; {len(files)} generated files match canonical source")
            return 0
        write_outputs(root, files)
        print(f"Episodes built: {summary_line(episodes)}; wrote {len(files)} files under docs/promo/ and episodes/dist/")
        return 0
    except EpisodeError as exc:
        print("Episode validation failed:", file=sys.stderr)
        for line in str(exc).splitlines():
            print(f"  {line}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
