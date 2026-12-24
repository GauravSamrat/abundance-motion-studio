"""Three isolated USS renders sharing a new cache. Compare encoded streams."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]


def stream_digest(path, stream):
    data = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(path),
                                    "-map", "0:" + stream, "-c", "copy", "-f", "data", "-"])
    if not data:
        raise RuntimeError(f"Missing {stream} data")
    return hashlib.sha256(data).hexdigest()


def run():
    (ROOT / "output").mkdir(exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="edits-", dir=ROOT / "output"))
    print(folder, flush=True)
    project = json.loads((ROOT / "projects/valley_story.json").read_text(encoding="utf-8"))
    results = {}
    for label in ("original", "caption", "speech"):
        if label == "caption":
            project["scenes"][1]["title"] = "OVER THE HILL"
        if label == "speech":
            project["audio"]["tracks"][0]["text"] = "Over the hill."
        target = folder / label
        target.mkdir()
        source = target / "story.json"
        source.write_text(json.dumps(project, indent=2), encoding="utf-8")
        start = time.monotonic()
        with (target / "compile.log").open("w") as log:
            subprocess.run([sys.executable, str(ROOT / "src/engine.py"), "render", str(source),
                            "--cache-dir", str(folder / "cache"), "--output", str(target)],
                           stdout=log, check=True, timeout=120)
        path = target / project["project"]["output"]
        report = json.loads(path.with_suffix(".report.json").read_text())
        result = dict(seconds=round(time.monotonic() - start, 3), bytes=path.stat().st_size,
                      rendered=report["plates"]["rendered"], reused=report["plates"]["reused"],
                      segment_hits=report["cache_hits"], video=stream_digest(path, "v"),
                      audio=stream_digest(path, "a"))
        results[label] = result
        print(label, result, flush=True)
    original, caption, speech = results.values()
    assert original["rendered"] == 6
    assert caption["rendered"] == speech["rendered"] == 0
    assert caption["reused"] == 3 and caption["segment_hits"] == 1
    assert speech["segment_hits"] == 2
    assert original["video"] != caption["video"] == speech["video"]
    assert original["audio"] == caption["audio"] != speech["audio"]
    (folder / "proof.json").write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    run()
