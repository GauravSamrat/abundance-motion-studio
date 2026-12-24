"""Inspect a data-only creative proposal without running Blender or synthesis."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from cinematic import PROFILES
from creative import compile_shots, validate_creative
from plate_adapter import profile
from timeline import plan_timeline


def propose(project, quality="draft"):
    # Require the restricted extension before invoking the legacy USS validator.
    validate_creative(project)
    timeline = plan_timeline(project)
    settings = project["project"]
    options = profile(quality, settings["width"], settings["height"],
                      controls=project["creative"].get("quality"))
    shots = compile_shots(project, options, "proposal")
    return dict(timeline=timeline, options=options, shots=shots)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--profile", choices=PROFILES, default="draft")
    args = parser.parse_args()
    data = json.loads(args.project.read_text(encoding="utf-8"))
    print(json.dumps(propose(data, args.profile), indent=2, sort_keys=True))
