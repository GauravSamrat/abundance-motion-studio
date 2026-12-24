import sys
import json
import argparse
import subprocess
import tempfile

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from hyperframes_adapter import hyperframes_command, stage_composition, render_visual


def resolve_path(value):

    # Project files ko repository ke andar rakho.
    path = (ROOT / value).resolve()

    if not path.is_relative_to(ROOT):
        raise ValueError("Path outside project")

    return path


def render(config, fresh=False, reuse=False):
    if fresh and reuse:
        raise ValueError("Choose fresh or reuse")

    renderer = config["renderer"]

    print("Selected renderer:", renderer)

    # Existing Python engine ko bina rewrite kiye use karo.
    if renderer == "python":

        if reuse:
            raise ValueError("--reuse is for existing HyperFrames visuals")
        subprocess.run([
            sys.executable,
            str(ROOT / "src/engine.py"),
            "render",
            str(resolve_path(config["project"])),
            "--profile", config.get("profile", "draft"),
            *(["--no-cache"] if fresh else []),
            *(["--output", str(resolve_path(config["output_dir"]))] if "output_dir" in config else [])
        ], cwd=ROOT, check=True)

        return

    if renderer != "hyperframes":
        raise ValueError("Unsupported renderer")

    output = resolve_path(config["output"])

    visual = resolve_path(config["visual"])
    soundtrack = resolve_path(config["soundtrack"])
    # Check the original inputs before --fresh substitutes a temporary video.
    if output in (visual, soundtrack) or output.suffix.lower() != ".mp4":
        raise ValueError("Output must be a separate MP4")
    if not soundtrack.is_file():
        raise FileNotFoundError(soundtrack)

    # Temporary files se existing video safe rahega.
    with tempfile.TemporaryDirectory() as temp:

        temp = Path(temp)

        if visual.exists() and not (fresh or reuse):
            raise ValueError("Existing visual has no freshness proof. Choose --fresh or --reuse")
        if not reuse:
            visual = temp / "visual.mp4"
            render_visual(resolve_path(config["composition"]), temp, visual, config.get("fps", 24))

        else:

            if not visual.is_file():
                raise FileNotFoundError(visual)
            print("Reusing existing visual:", visual)

        # Existing AMS muxer video aur audio ko jodega.
        from muxer import mux_audio

        report = mux_audio(visual, soundtrack, output)

        report["visual_source"] = "existing-unverified" if reuse else "fresh"
        print(json.dumps(report, indent=2, default=str))


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument("project")

    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--reuse", action="store_true")
    modes.add_argument(
        "--fresh",
        action="store_true"
    )

    args = parser.parse_args()

    config = json.loads(
        resolve_path(args.project).read_text(
            encoding="utf-8"
        )
    )

    render(config, fresh=args.fresh, reuse=args.reuse)
