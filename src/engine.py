
import argparse
import subprocess
import sys
import json

from pathlib import Path
from cinematic import PROFILES
from compiler import ProjectCompiler
from templates import TEMPLATES
from cache import SceneCache


VERSION = "0.4.1"

ROOT_DIR = Path(__file__).resolve().parent.parent


def main():

    parser = argparse.ArgumentParser(
        description=f"Abundance Motion Studio v{VERSION}"
    )

    parser.add_argument(
        "--version",
        action="version",
        version=f"Abundance Motion Studio {VERSION}"
    )

    parser.add_argument(
        "command",
        choices=[
            "validate",
            "info",
            "preview",
            "render",
            "templates",
            "cache-info",
            "cache-prune"
        ]
    )

    parser.add_argument(
        "project",
        nargs="?"
    )

    parser.add_argument(
        "--output",
        default=str(ROOT_DIR / "output")
    )

    parser.add_argument(
        "--cache-dir",
        default=str(ROOT_DIR / "cache" / "scenes")
    )

    parser.add_argument(
        "--no-cache",
        action="store_true",
        help="Render the entire project without cache"
    )

    parser.add_argument(
        "--cache-limit-mb",
        type=int,
        default=500,
        help="Maximum scene cache size in MB"
    )

    parser.add_argument("--profile", choices=PROFILES, default="draft",
                        help="Cycles quality for creative shots")
    args = parser.parse_args()

    if args.cache_limit_mb < 0:
        parser.error("Cache limit cannot be negative")

    if args.command == "templates":

        for name in TEMPLATES:
            print(name)

        return

    if args.command == "cache-prune":

        cache = SceneCache(args.cache_dir)

        print(json.dumps(
            cache.prune(args.cache_limit_mb),
            indent=4
        ))

        return

    if args.command == "cache-info":

        cache = SceneCache(args.cache_dir)

        print(json.dumps(
            cache.info(),
            indent=4
        ))

        return

    if not args.project:
        parser.error("Project path is required")

    studio = ProjectCompiler(args.project, profile=args.profile)

    if args.command == "validate":

        print("Project valid")

        print(json.dumps(
            studio.summary,
            indent=4
        ))

    elif args.command == "info":

        print(json.dumps(
            studio.info(),
            indent=4
        ))

    elif args.command == "preview":

        path = Path(args.output) / "preview.png"

        studio.preview(path, args.cache_dir)

        print("Preview saved:", path)

    elif args.command == "render":

        if args.no_cache:

            print("MODE: Full rendering")

            report = studio.render(
                args.output
            )

        else:

            print("MODE: Intelligent caching")

            report = studio.render_cached(
                args.output,
                args.cache_dir
            )

            cache = SceneCache(args.cache_dir)

            report["cache_cleanup"] = cache.prune(
                args.cache_limit_mb
            )

            report["cache"] = cache.info()

            report_path = (
                Path(args.output)
                / studio.settings["output"]
            ).with_suffix(".report.json")

            report_path.write_text(
                json.dumps(report, indent=4),
                encoding="utf-8"
            )

        print(json.dumps(
            report,
            indent=4
        ))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as exc:
        sys.exit(f"AMS error: {exc}")
