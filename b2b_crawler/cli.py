"""Command-line entrypoint for the B2B content-asset crawler.

Usage:
    python -m b2b_crawler.cli --targets targets.yaml --hours 24 --format markdown
"""

import argparse
import sys

from .config import load_targets
from .crawl import crawl_all
from .report import FORMATTERS


def build_parser():
    parser = argparse.ArgumentParser(
        description="Crawl B2B sites for white papers, ebooks, and reports published recently."
    )
    parser.add_argument("--targets", default="targets.yaml", help="Path to targets YAML file")
    parser.add_argument("--hours", type=int, default=24, help="Lookback window in hours")
    parser.add_argument(
        "--format", choices=sorted(FORMATTERS), default="markdown", help="Output format"
    )
    parser.add_argument("--out", help="Write report to this file instead of stdout")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    targets = load_targets(args.targets)
    if not targets:
        print(f"No targets found in {args.targets}", file=sys.stderr)
        return 1

    assets = crawl_all(targets, hours=args.hours)
    output = FORMATTERS[args.format](assets)

    if args.out:
        with open(args.out, "w") as f:
            f.write(output)
    else:
        print(output)

    print(
        f"\nFound {len(assets)} new asset(s) across {len(targets)} target(s) "
        f"in the last {args.hours}h.",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
