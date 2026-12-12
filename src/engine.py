
import argparse
import json

from pathlib import Path
from compiler import ProjectCompiler
from templates import TEMPLATES


def main():

    parser = argparse.ArgumentParser(
        description="Abundance Motion Studio v0.1"
    )

    parser.add_argument(
        "command",
        choices=[
            "validate",
            "info",
            "preview",
            "render",
            "templates"
        ]
    )

    parser.add_argument(
        "project", nargs="?"
    )

    parser.add_argument(
        "--output",
        default="output"
    )

    args = parser.parse_args()

    if args.command == "templates":

        for name in TEMPLATES:
            print(name)

        return

    if not args.project:
        parser.error("Project path is required")

    studio = ProjectCompiler(args.project)

    if args.command == "validate":
        print("Project valid")
        print(studio.summary)

    elif args.command == "info":
        print(json.dumps(
            studio.info(), indent=4
        ))

    elif args.command == "preview":

        path = Path(args.output) / "preview.png"

        studio.preview(path)

        print("Preview saved:", path)

    elif args.command == "render":

        report = studio.render(args.output)

        print(json.dumps(report, indent=4))


if __name__ == "__main__":
    main()
