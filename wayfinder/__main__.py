import argparse
import json
import sys
from pathlib import Path
from .planner import plan, render_html, PlanError


def main():
    parser = argparse.ArgumentParser(
        description="Wayfinder: dependency and resource planning"
    )
    parser.add_argument("file", type=Path)
    parser.add_argument("--html", type=Path, help="write a standalone Gantt report")
    args = parser.parse_args()
    try:
        report = plan(json.loads(args.file.read_text()))
        if args.html:
            args.html.write_text(render_html(report))
        print(json.dumps(report, indent=2))
        return 0
    except (OSError, ValueError, TypeError) as error:
        print(str(error), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
