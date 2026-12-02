"""spindle command line."""

import argparse
import sys
from collections.abc import Callable
from pathlib import Path
from typing import cast

from spindle import __version__
from spindle.doctor import render as render_doctor
from spindle.ingest import run_ingest
from spindle.measure.run import run_measure
from spindle.propose.run import run_propose
from spindle.report.run import run_report
from spindle.run.run import run_pipeline
from spindle.score.run import run_score
from spindle.segment.run import run_segment
from spindle.show.run import run_show

_AGENTS = ("claude-code", "codex", "cursor", "grok-build", "amp", "augment")


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    handler = getattr(args, "handler", None)
    if handler is None:
        parser.print_help(sys.stderr)
        return 2
    func = cast(Callable[[argparse.Namespace], int], handler)
    return func(args)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="spindle",
        description="Offline consolidation for AI coding-agent memory.",
    )
    parser.add_argument("--version", action="version", version=f"spindle {__version__}")
    sub = parser.add_subparsers(dest="command")

    ingest = sub.add_parser("ingest", help="Read local session stores into ~/.spindle")
    ingest.add_argument("--agent", action="append", default=[], choices=_AGENTS)
    ingest.add_argument("--since", default=None)
    ingest.add_argument(
        "--home",
        type=Path,
        default=None,
        help="Home directory whose agent stores are read and where .spindle is written.",
    )
    ingest.set_defaults(handler=_ingest)

    score = sub.add_parser("score", help="Label frustration evidence on ingested turns")
    score.add_argument(
        "--home",
        type=Path,
        default=None,
        help="Home directory whose .spindle/spindle.db is read and updated.",
    )
    score.set_defaults(handler=_score)

    report = sub.add_parser("report", help="Write a summary report under ~/.spindle/reports")
    report.add_argument("--format", choices=("md", "html"), default="md")
    report.add_argument(
        "--home",
        type=Path,
        default=None,
        help="Home directory whose .spindle database and proposals are summarized.",
    )
    report.set_defaults(handler=_report)

    propose = sub.add_parser(
        "propose", help="Write reviewable proposal artifacts under ~/.spindle/proposals"
    )
    propose.add_argument("--min-evidence", type=int, default=2)
    propose.add_argument(
        "--home",
        type=Path,
        default=None,
        help="Home directory whose .spindle database and proposals directory are used.",
    )
    propose.set_defaults(handler=_propose)

    show = sub.add_parser("show", help="Show one score finding and cited turn")
    show.add_argument("id", metavar="finding_id", help="Stable finding id from score/propose")
    show.add_argument(
        "--home",
        type=Path,
        default=None,
        help="Home directory whose .spindle/spindle.db is read.",
    )
    show.set_defaults(handler=_show)

    apply = sub.add_parser("apply", help="Dry-run only: refuses to write agent stores")
    apply.add_argument("id")
    apply.add_argument(
        "--home",
        type=Path,
        default=None,
        help="Home directory whose proposals directory would be read.",
    )
    apply.set_defaults(handler=_apply_dry_run)

    measure = sub.add_parser("measure", help="Print task one-shot rate from segmented tasks")
    measure.add_argument(
        "--since",
        default=None,
        help="Compare rates before and on or after YYYY-MM-DD.",
    )
    measure.add_argument(
        "--home",
        type=Path,
        default=None,
        help="Home directory whose .spindle/spindle.db is read.",
    )
    measure.set_defaults(handler=_measure)

    segment = sub.add_parser("segment", help="Split scored sessions into tasks")
    segment.add_argument(
        "--home",
        type=Path,
        default=None,
        help="Home directory whose .spindle/spindle.db is read and updated.",
    )
    segment.set_defaults(handler=_segment)

    doctor = sub.add_parser("doctor", help="Check which agent store paths exist")
    doctor.add_argument(
        "--home",
        type=Path,
        default=None,
        help="Home directory to scan. Defaults to the current user's home.",
    )
    doctor.set_defaults(handler=_doctor)

    run = sub.add_parser(
        "run",
        help="Ingest, score, segment, propose, and report for one home",
    )
    run.add_argument("--agent", action="append", default=[], choices=_AGENTS)
    run.add_argument("--since", default=None)
    run.add_argument("--min-evidence", type=int, default=2)
    run.add_argument(
        "--home",
        type=Path,
        default=None,
        help="Home directory whose agent stores are read and where .spindle is written.",
    )
    run.set_defaults(handler=_run)
    return parser


def _ingest(args: argparse.Namespace) -> int:
    home = args.home if args.home is not None else Path.home()
    agents = args.agent if args.agent else None
    return run_ingest(home, agents=agents, since=args.since)


def _score(args: argparse.Namespace) -> int:
    home = args.home if args.home is not None else Path.home()
    return run_score(home)


def _propose(args: argparse.Namespace) -> int:
    home = args.home if args.home is not None else Path.home()
    return run_propose(home, min_evidence=args.min_evidence)


def _report(args: argparse.Namespace) -> int:
    home = args.home if args.home is not None else Path.home()
    return run_report(home, format=args.format)


def _apply_dry_run(args: argparse.Namespace) -> int:
    home = args.home if args.home is not None else Path.home()
    print(
        f"spindle apply: dry-run only; refusing to write agent stores "
        f"(proposal id={args.id!r}, home={home})",
        file=sys.stderr,
    )
    return 1


def _show(args: argparse.Namespace) -> int:
    home = args.home if args.home is not None else Path.home()
    return run_show(home, args.id)


def _measure(args: argparse.Namespace) -> int:
    home = args.home if args.home is not None else Path.home()
    since = args.since if isinstance(args.since, str) else None
    return run_measure(home, since=since)


def _segment(args: argparse.Namespace) -> int:
    home = args.home if args.home is not None else Path.home()
    return run_segment(home)


def _doctor(args: argparse.Namespace) -> int:
    home = args.home if args.home is not None else Path.home()
    sys.stdout.write(render_doctor(home))
    return 0


def _run(args: argparse.Namespace) -> int:
    home = args.home if args.home is not None else Path.home()
    agents = args.agent if args.agent else None
    return run_pipeline(
        home,
        agents=agents,
        since=args.since,
        min_evidence=args.min_evidence,
    )
