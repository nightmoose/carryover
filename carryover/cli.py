"""Command line for Carryover."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict

from carryover.bench import render_markdown, run_bench
from carryover.check import check
from carryover.connect import connect
from carryover.meko import MekoClient, MekoError, _redact
from carryover.seed import init_datapack
from carryover.trace import explain_datapack, trace_datapack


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
    check_parser.add_argument(
        "--changed-since",
        default=None,
        help="report violations only in files that are new or differ from this directory",
    )
    check_parser.set_defaults(func=_cmd_check)

    trace_parser = sub.add_parser("trace", help="render a decision story")
    trace_parser.add_argument("--datapack", required=True)
    trace_parser.add_argument("--out", default=None)
    trace_parser.add_argument("--html", default=None)
    trace_parser.set_defaults(func=_cmd_trace)

    explain_parser = sub.add_parser("explain", help="explain one decision")
    explain_parser.add_argument("target")
    explain_parser.add_argument("--datapack", default="carryover-demo")
    explain_parser.set_defaults(func=_cmd_explain)

    bench_parser = sub.add_parser("bench", help="compare baseline and Meko arms")
    bench_parser.add_argument("--task", required=True)
    bench_parser.add_argument("--agent-cmd", required=True)
    bench_parser.add_argument("--arms", default="none,stuffed,meko")
    bench_parser.add_argument("--out", required=True)
    bench_parser.add_argument("--base", required=True)
    bench_parser.add_argument("--datapack", default="carryover-demo")
    bench_parser.add_argument("--agent", default="cursor", choices=["cursor", "claude", "codex"])
    bench_parser.add_argument("--agent-id", default=None)
    bench_parser.set_defaults(func=_cmd_bench)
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
    violations = check(args.repo, changed_since=args.changed_since)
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


def _cmd_trace(args: argparse.Namespace) -> int:
    report, content_hash = trace_datapack(
        MekoClient(),
        args.datapack,
        out=args.out,
        html_out=args.html,
    )
    for line in report.story:
        print(f"- {line}")
    print(f"content_hash: {content_hash}")
    return 0


def _cmd_explain(args: argparse.Namespace) -> int:
    print(explain_datapack(MekoClient(), args.datapack, args.target), end="")
    return 0


def _cmd_bench(args: argparse.Namespace) -> int:
    arms = [item.strip() for item in str(args.arms).split(",") if item.strip()]
    payload = run_bench(
        task=args.task,
        agent_cmd=args.agent_cmd,
        base=args.base,
        out=args.out,
        arms=arms,
        datapack=args.datapack,
        agent=args.agent,
        agent_id=args.agent_id,
    )
    print(render_markdown(payload), end="")
    return 0
