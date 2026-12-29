#!/usr/bin/env python3
"""Generate Ep 03 Abundance Future YouTube upload kit (Khatpat series).

Creates new kit files under assets/youtube/abundance_future_ep03/ and docs/youtube/
with separate names — does NOT overwrite the Electronics & AI series kits.

Uses episode_timed.json for segment timing and Roman Hinglish captions.
"""
from pathlib import Path
import json
from datetime import timedelta

ROOT = Path(r'C:\abundance india\abundance-motion-studio')
PROJECT_DIR = ROOT / "projects" / "ep03_patthar_se_chip"
EPISODE_DIR = PROJECT_DIR
OUTPUT_DIR = ROOT / "assets" / "youtube" / "abundance_future_ep03"
KIT_DIR = ROOT / "docs" / "youtube" / "abundance_future_ep03"

SEGMENTS_FILE = EPISODE_DIR / "episode_timed.json"
ASSET_DIR = ROOT / "assets" / "library"


def fmt_srt_time(t: float) -> str:
    """Format time in SRT format HH:MM:SS,ms."""
    total_s = int(t)
    h = total_s // 3600
    m = (total_s % 3600) // 60
    s = total_s % 60
    ms = int((t - int(t)) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def seconds_to_hms(t: float) -> str:
    """Convert seconds to HH:MM:SS format."""
    td = timedelta(seconds=t)
    total_s = int(td.total_seconds())
    h = total_s // 3600
    m = (total_s % 3600) // 60
    s = total_s % 60
    return f"{h:02d}:{m:02d}:{s:02d}"


def load_segments() -> dict:
    """Load timed segments from episode_timed.json."""
    with open(SEGMENTS_FILE, encoding="utf-8") as f:
        return json.load(f)


def generate_metadata_json(segments: dict) -> dict:
    """Generate the metadata JSON file for YouTube upload."""
    # Channel/series info
    title = "Abundance Future Ep 3: \"Patthar se Chip?\""
    alt_titles = ["Khatpat Ep 3"]
    description = """Patthar se Chip? — Can chips really be made from stone? 

In this episode of Abundance Future, Ratta and Khurach explore how silicon chips are made from silica found in natural materials like quartz — but the process requires factory purification, not every white stone is quartz!

Watch as Ratta explains the factory process while Khurach investigates the results.

Silicon hi kyun? Agla sawaal: COPPER se kya banega?"""

    # Tags (≤500 chars)
    tags = """abundance future, patthar se chip, khatpat, rata, khurach, silicon, factory, quartz, ep03, hindi animation, educational, gen z"""

    # Hashtags (8 max)
    hashtags = "#AbundanceFuture #PattharSeChip #Khatpat #Silicon #FactoryProcess #RattaKhurach #EP03 #Science"

    # Chapters from segments (using start times)
    chapters = []
    for seg in segments["segments"]:
        start = seg["start"]
        td = timedelta(seconds=start)
        h = td.seconds // 3600
        m = (td.seconds % 3600) // 60
        s = td.seconds % 60
        chapters.append({
            "at": f"{h:02d}:{m:02d}:{s:02d}",
            "title": seg["title"]
        })

    # 8 hashtags as a single string
    hashtag_string = " ".join(["#AbundanceFuture", "#PattharSeChip", "#Khatpat",
                                "#Silicon", "#FactoryProcess", "#RattaKhurach", "#EP03", "#Science"])

    metadata = {
        "title": title,
        "alt_titles": alt_titles,
        "description": description,
        "tags": tags,
        "chapters": chapters,
        "hashtags": hashtags,
        "hashtag_list": ["#AbundanceFuture", "#PattharSeChip", "#Khatpat",
                         "#Silicon", "#FactoryProcess", "#RattaKhurach", "#EP03", "#Science"],
        "playlist": "Abundance Future Khatpat",
        "thumbnail": {
            "png": str(OUTPUT_DIR / "thumb.png"),
            "jpg": str(OUTPUT_DIR / "thumb.jpg"),
            "width": 1080,
            "height": 1920
        },
        "video": {
            "duration_seconds": 117.125,
            "language": "hi",
            "auto_dub": False,
            "auto_translated_captions": False
        },
        "captions": {
            "roman_hinglish": True,
            "language_policy": {
                "primary_language": "hi",
                "auto_language_change": False,
                "youtube_shorts_auto_dub": False,
                "youtube_shorts_auto_translated_captions": False
            }
        },
        "studio_settings": {
            "language_lock": "hi",
            "auto_dub": False,
            "ai_usage": "No",
            "made_in": "India"
        }
    }

    return metadata


def generate_srt_captions(segments: dict) -> str:
    """Generate Roman Hinglish SRT captions from episode_timed.json."""
    srt_lines = []
    cue_num = 1

    for seg in segments["segments"]:
        seg_start = seg["start"]
        seg_title = seg["title"]

        # Get dialogue lines for this segment from voice_script timing
        # The segments have 'dialogue' key with line info
        dialogue = seg.get("dialogue", [])

        for line in dialogue:
            line_at = line.get("at", 0)
            line_duration = line.get("duration", 1.0)
            line_roman = line.get("roman", seg_title)

            # Absolute start time
            abs_start = seg_start + line_at
            abs_end = abs_start + line_duration

            srt_lines.append(str(cue_num))
            srt_lines.append(f"{fmt_srt_time(abs_start)} --> {fmt_srt_time(abs_end)}")
            srt_lines.append(line_roman)
            srt_lines.append("")  # blank line
            cue_num += 1

    srt_content = "\n".join(srt_lines)
    return srt_content


def main() -> int:
    print("=== Ep 03 Abundance Future YouTube Kit Generator ===")

    # Load segments
    segments = load_segments()
    print(f"Loaded {len(segments['segments'])} segments")

    # Generate metadata JSON
    metadata = generate_metadata_json(segments)
    KIT_DIR.mkdir(parents=True, exist_ok=True)

    metadata_path = KIT_DIR / "ep03_metadata.json"
    metadata_path.write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8", newline="\n"
    )
    print(f"Generated: {metadata_path} ({metadata_path.stat().st_size} bytes)")

    # Generate SRT captions
    srt_content = generate_srt_captions(segments)
    srt_path = KIT_DIR / "ep03_captions.srt"
    srt_path.write_text(
        srt_content, encoding="utf-8", newline="\n"
    )
    print(f"Generated: {srt_path} ({srt_path.stat().st_size} bytes)")

    # Thumbnail already generated
    thumb_png = OUTPUT_DIR / "thumb.png"
    thumb_jpg = OUTPUT_DIR / "thumb.jpg"
    print(f"Thumbnail: {thumb_png} ({thumb_png.stat().st_size} bytes)")
    print(f"Thumbnail: {thumb_jpg} ({thumb_jpg.stat().st_size} bytes)")

    # Summary
    print(f"\n=== Kit Summary ===")
    print(f"  Metadata:  ep03_metadata.json")
    print(f"  Captions:  ep03_captions.srt")
    print(f"  Thumbnail: thumb.png / thumb.jpg (1080x1920)")
    print(f"  CTA bg:    assets/youtube/abundance_future_ep03/cta/cta_bg.png")

    print("\nYouTube kit ready under new names — Electronics & AI kit untouched!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
