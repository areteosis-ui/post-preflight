"""Command line interface for Post Preflight."""

import argparse
import csv
import sys
from pathlib import Path

from . import __version__
from .core import differences, read_approval, read_queue, serialize_approval
from .review import render_review


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="post-preflight",
        description="Review local posts and catch unexpected changes before publishing.",
        allow_abbrev=False,
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    for command, help_text in (
        ("review", "Create a local HTML sheet for human review."),
        ("lock", "Record approved media and caption hashes."),
        ("check", "Report differences from a trusted approval."),
    ):
        sub = commands.add_parser(command, help=help_text, description=help_text, allow_abbrev=False)
        sub.add_argument("queue", type=Path, metavar="QUEUE", help="UTF-8 queue CSV")
        sub.add_argument("--root", type=Path, required=True, metavar="DIR", help="media directory")
        if command == "check":
            sub.add_argument("--against", required=True, type=Path, help="approved JSON file")
        else:
            kind = "HTML" if command == "review" else "JSON"
            sub.add_argument("--out", required=True, type=Path, help=f"new {kind} file")
        if command == "lock":
            sub.add_argument(
                "--yes", required=True, action="store_true",
                help="confirm you reviewed and approve the current queue",
            )
    return parser


def _run(args: argparse.Namespace) -> int:
    posts = read_queue(args.queue, args.root)
    count = f"{len(posts)} post" + ("s" if len(posts) != 1 else "")
    if args.command == "check":
        problems = differences(posts, read_approval(args.against))
        if problems:
            print(*problems, sep="\n", file=sys.stderr)
            return 1
        verb = "matches" if len(posts) == 1 else "match"
        print(f"OK: {count} {verb} the approval.")
        return 0

    # Fully validate the inputs before creating anything. Never truncate a
    # previous approval, another review or an input file, even via symlink.
    content = render_review(posts) if args.command == "review" else serialize_approval(posts)
    with args.out.open("x", encoding="utf-8", newline="\n") as output:
        output.write(content)
    action = "Review" if args.command == "review" else "Approval"
    print(f"{action} for {count} saved to {args.out}")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        return _run(args)
    except (OSError, ValueError, csv.Error, RuntimeError) as error:
        print(f"post-preflight: {error}", file=sys.stderr)
        return 2
