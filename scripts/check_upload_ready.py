"""Check Ep01/Ep02 upload readiness: metadata, language lock, media, chapters, SRT."""
from __future__ import annotations
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT = {
    "ep01": ("output/electronics_ep01_final/electronics_ep01.report.json",
             "output/electronics_ep01_final/electronics_ep01.mp4",
             "assets/youtube/ep01_shorts_cover.jpg",
             "assets/youtube/ep01_shorts_hi.srt",
             "docs/youtube/ep01_upload_kit.md"),
    "ep02": ("output/electronics_ep02_v2/electronics_ep02_v2.report.json",
             "output/electronics_ep02_v2/electronics_ep02_v2.mp4",
             "assets/youtube/ep02_thumb_hinglish.png",
             "assets/youtube/ep02_shorts_hi.srt",
             "docs/youtube/ep02_upload_kit.md"),
}

def sec(mmss: str) -> float:
    m, s = mmss.split(":")
    return int(m) * 60 + int(s)

def srt_end(path: Path) -> float:
    ends = re.findall(r"--> (\d{2}):(\d{2}):(\d{2}),(\d{3})", path.read_text(encoding="utf-8"))
    if not ends:
        return 0.0
    h, m, s, ms = ends[-1]
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000

def check(ep: str) -> bool:
    rep, video, thumb, srt, kit = REPORT[ep]
    meta = json.loads((ROOT / "docs/youtube" / (ep + "_metadata.json")).read_text(encoding="utf-8"))
    dur = float(json.loads((ROOT / rep).read_text(encoding="utf-8"))["duration"])
    ok = True
    def req(cond: bool, msg: str) -> None:
        nonlocal ok
        print(("  OK  " if cond else " FAIL ") + msg)
        ok = ok and bool(cond)
    print("[" + ep + "] " + meta["title"])
    pol = meta.get("language_policy", {})
    req(pol.get("primary_language") == "hi" and pol.get("auto_language_change") is False
        and pol.get("youtube_shorts_auto_dub") is False
        and pol.get("youtube_shorts_auto_translated_captions") is False,
        "language_policy lock (Hinglish primary, auto-English OFF)")
    req(0 < len(meta["title"]) <= 100, "title " + str(len(meta["title"])) + "/100")
    req(len(meta["description"]) <= 5000, "description " + str(len(meta["description"])) + "/5000")
    req(len(meta["tags"]) <= 500, "tags " + str(len(meta["tags"])) + "/500")
    req("[PLAYLIST LINK]" in meta["description"], "description has [PLAYLIST LINK] (replace before publish)")
    for rel in (video, thumb, srt, kit):
        req((ROOT / rel).is_file(), "exists: " + rel)
    ch = meta["chapters"]
    times = [sec(c["at"]) for c in ch]
    req(times and times[0] == 0 and all(b - a >= 10 for a, b in zip(times, times[1:])),
        "chapters valid (" + str(len(ch)) + ", >=10s gap)")
    req(times and times[-1] < dur, "chapters within " + str(dur) + "s duration")
    if (ROOT / srt).is_file():
        end = srt_end(ROOT / srt)
        req(0 < end <= dur + 0.5, "SRT last cue " + str(round(end, 2)) + "s <= " + str(dur) + "s")
    return ok

def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    eps = sys.argv[1:] or ["ep01", "ep02"]
    results = {ep: check(ep) for ep in eps}
    print("RESULT: " + ("PASS" if all(results.values()) else "FAIL"))
    return 0 if all(results.values()) else 1

if __name__ == "__main__":
    raise SystemExit(main())
