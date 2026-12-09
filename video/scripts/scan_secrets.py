#!/usr/bin/env python3
"""Fail the build if a token or token-like string is in the tape sources or logs.

Frames are PNGs, so this searches the tape, script, and log text that produced
them, plus a strings pass on the PNGs and the finished mp4 for token prefixes.
It prints match locations, never a secret value.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

TEXT_GLOBS = [
    "tapes/*.tape",
    "scripts/*",
    "raw/*.txt",
    "raw/*.log",
    "*.md",
    "*.srt",
    "build_video.sh",
]

PATTERNS = [
    ("mko_token", re.compile(r"mko_tkn_[A-Za-z0-9_\-]{4,}")),
    ("aws_access_key", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("bearer", re.compile(r"Bearer [A-Za-z0-9\-._]{12,}")),
    ("assigned_secret", re.compile(r"MEKO_TOKEN=[A-Za-z0-9_\-]{8,}")),
]


def token_value() -> str:
    try:
        return subprocess.check_output(["meko", "token"], text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


def scan_text(path: Path, token: str, hits: list[str]) -> None:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return
    for name, pattern in PATTERNS:
        if pattern.search(text):
            hits.append(f"{path}: pattern {name}")
    if token and token in text:
        hits.append(f"{path}: live meko token value")


def scan_binary(path: Path, token: str, hits: list[str]) -> None:
    if not path.is_file():
        return
    try:
        data = subprocess.check_output(["strings", "-n", "8", str(path)], text=True, errors="replace")
    except (OSError, subprocess.CalledProcessError):
        return
    for name, pattern in PATTERNS:
        if pattern.search(data):
            hits.append(f"{path}: strings pattern {name}")
    if token and token in data:
        hits.append(f"{path}: strings live meko token value")


def main() -> None:
    token = token_value()
    hits: list[str] = []
    for glob in TEXT_GLOBS:
        for path in ROOT.glob(glob):
            if path.is_file():
                scan_text(path, token, hits)
    for path in (ROOT / "frames").glob("*.png"):
        scan_binary(path, token, hits)
    scan_binary(ROOT / "carryover-demo.mp4", token, hits)
    if hits:
        print("secret scan failed:", file=sys.stderr)
        for hit in hits:
            print(f"  {hit}", file=sys.stderr)
        raise SystemExit(1)
    print(f"secret scan ok ({len(list(ROOT.glob('tapes/*.tape')))} tapes, frames, logs)")


if __name__ == "__main__":
    main()
