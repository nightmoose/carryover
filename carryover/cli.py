"""Command line for Carryover."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict

from carryover.check import check
from carryover.connect import connect
from carryover.meko import MekoClient, MekoError, _redact
from carryover.seed import init_datapack


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="carryover", description="Shared team memory for coding agents, built on Meko.")
    sub = parser.add_subparsers(dest="command", required=True)

    init_parser = sub.add_parser("init", help="create a datapack and seed knowledge plus standards")
    init_parser.add_argument("--datapack", required=True)
    init_parser.set_defaults(func=_cmd_init)

    connect_parser = sub.add_parser("connect", help="write MCP config and the agent protocol")
    connect_parser.add_argument("--agent", required=True, choices=["cursor", "claude", "codex"])
    connect_parser.add_argument("--repo", required=True)
    connect_parser.add_argument("--datapack", required=True)
    connect_parser.add_argument("--agent-id", default=None)
    connect_parser.set_defaults(func=_cmd_connect)

    check_parser = sub.add_parser("check", help="run warehouse standard checks")
    check_parser.add_argument("repo")
    check_parser.add_argument("--json", action="store_true")
    check_parser.set_defaults(func=_cmd_check)

    trace_parser = sub.add_parser("trace", help="render a decision story")
    trace_parser.add_argument("--datapack", default=None)
    trace_parser.add_argument("--out", default=None)
    trace_parser.add_argument("--html", default=None)
    trace_parser.set_defaults(func=_cmd_stub)

    explain_parser = sub.add_parser("explain", help="explain one decision")
    explain_parser.add_argument("target", nargs="?")
    explain_parser.set_defaults(func=_cmd_stub)

    bench_parser = sub.add_parser("bench", help="compare baseline and Meko arms")
    bench_parser.add_argument("--task", default=None)
    bench_parser.add_argument("--agent-cmd", default=None)
    bench_parser.add_argument("--arms", default=None)
    bench_parser.add_argument("--out", default=None)
    bench_parser.add_argument("--base", default=None)
    bench_parser.set_defaults(func=_cmd_stub)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except (MekoError, FileNotFoundError, ValueError) as exc:
        print(_redact(str(exc)), file=sys.stderr)
        return 1


def _cmd_init(args: argparse.Namespace) -> int:
    init_datapack(MekoClient(), args.datapack)
    return 0


def _cmd_connect(args: argparse.Namespace) -> int:
    print(connect(args.agent, args.repo, args.datapack, agent_id=args.agent_id), end="")
    return 0


def _cmd_check(args: argparse.Namespace) -> int:
    violations = check(args.repo)
    if args.json:
        print(json.dumps([asdict(item) for item in violations], indent=2))
    else:
        for item in violations:
            print(f"{item.file}:{item.line}: {item.rule_id}: {item.message}")
        if violations:
            print(f"{len(violations)} violation(s)")
        else:
            print("no violations")
    return 1 if violations else 0


def _cmd_stub(_args: argparse.Namespace) -> int:
    print("not implemented yet")
    return 0
