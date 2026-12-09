#!/usr/bin/env python3
"""Assemble raw VHS recordings into carryover-demo.mp4, an SRT, and frames.

Terminal shots are scaled into the top of a 1920x1080 frame. Captions sit in a
bottom bar so they do not cover the terminal. Agent-session spans are the only
footage played at 5x, and only when raw/s45_marks.txt comes from the live tape.
REPLAY=1 uses raw/s45_replay.mp4 instead: real time, no 5x tag, split on the
Session 1 / Session 2 banner marks.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "raw"
BUILD = ROOT / "build"
FRAMES = ROOT / "frames"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

WIDTH = 1920
HEIGHT = 1080
BAR = 170
TERM_H = HEIGHT - BAR
FPS = 30
LIMIT = 4 * 60 + 30

CAPTIONS = {
    "title": "Carryover: one memory for every coding agent. Built on Meko.",
    "s2": "The team has standards. Agents still break them, and each agent relearns them from scratch.",
    "s3": "One Meko datapack holds the docs, the standards and every agent's decisions.",
    "s4": "Agent A learns something no document says: shop timestamps are New York local time. It saves it for the team.",
    "s5": "Agent B starts from a clean copy. It never sees A's code. Only Meko carries the lesson.",
    "s4_ph": "Placeholder. Session A was not recorded in this build. Run RECORD_SESSIONS=1 to record it.",
    "s5_ph": "Placeholder. Session B was not recorded in this build. The live tape is tapes/s45_sessions.tape.",
    "s4_replay": "Agent A (Cursor, Grok) fixes orders and learns what no document says: shop timestamps are New York local time. It saves it as a team lesson in Meko.",
    "s5_replay": "Agent B (a different model, fresh copy of the repo) never sees A's code. It finds the lesson in Meko and writes the correct conversion.",
    "replay_note": "replay of the verified live run",
    "trace": '"Why did it do that?" in two minutes: learned by A, applied by B, verified against Meko\'s call log.',
    "checks": "The checker: 0 violations introduced by session 2.",
    "bench": "Meko arm: 0 violations in 3 of 3. Pasting the docs: 1. No context: 2 to 3. Honest note: no token savings at this small corpus size.",
    "end": "github.com/nightmoose/carryover",
}


def run(cmd: list[str]) -> None:
    print("+", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)


def duration(path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        text=True,
    ).strip()
    return float(out)


def encode_args() -> list[str]:
    return [
        "-an",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-r",
        str(FPS),
        "-crf",
        "20",
        "-preset",
        "veryfast",
        "-movflags",
        "+faststart",
    ]


def wrap(text: str, width: int = 58) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        trial = word if not current else f"{current} {word}"
        if len(trial) > width and current:
            lines.append(current)
            current = word
        else:
            current = trial
    if current:
        lines.append(current)
    return lines


def write_text(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")


def card(dest: Path, title: str, lines: list[tuple[str, int, str]], seconds: float) -> None:
    filters = []
    filters.append(
        "drawtext="
        f"fontfile={FONT_BOLD}:text='{title}':fontsize=92:"
        "fontcolor=0xcdd6f4:x=(w-text_w)/2:y=(h/2)-150"
    )
    for text, size, color, y in lines:
        filters.append(
            "drawtext="
            f"fontfile={FONT}:text='{text}':fontsize={size}:"
            f"fontcolor={color}:x=(w-text_w)/2:y={y}"
        )
    run(
        [
            "nice",
            "-n",
            "10",
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"color=c=0x1e1e2e:s={WIDTH}x{HEIGHT}:d={seconds}:r={FPS}",
            "-vf",
            ",".join(filters),
            *encode_args(),
            str(dest),
        ]
    )


def composite(src: Path, dest: Path, caption: str, badge: bool, note: str = "") -> None:
    lines = wrap(caption)
    filters = [
        f"scale={WIDTH}:{TERM_H}:force_original_aspect_ratio=decrease",
        f"pad={WIDTH}:{TERM_H}:(ow-iw)/2:(oh-ih)/2:color=0x1e1e2e",
        f"pad={WIDTH}:{HEIGHT}:0:0:color=0x11111b",
        f"drawbox=x=0:y={TERM_H}:w={WIDTH}:h={BAR}:color=0x11111b:t=fill",
        "fps=30",
        "setsar=1",
    ]
    note_h = 28 if note else 0
    block = len(lines) * 42 + note_h
    y0 = TERM_H + max(12, (BAR - block) // 2)
    for index, line in enumerate(lines):
        text_path = BUILD / f".cap-{dest.stem}-{index}.txt"
        write_text(text_path, line)
        filters.append(
            "drawtext="
            f"fontfile={FONT}:textfile={text_path}:fontsize=32:"
            f"fontcolor=0xcdd6f4:x=(w-text_w)/2:y={y0 + index * 42}"
        )
    if note:
        note_path = BUILD / f".note-{dest.stem}.txt"
        write_text(note_path, note)
        filters.append(
            "drawtext="
            f"fontfile={FONT}:textfile={note_path}:fontsize=20:"
            f"fontcolor=0xa6adc8:x=(w-text_w)/2:y={y0 + len(lines) * 42 + 2}"
        )
    if badge:
        filters.append(
            "drawtext="
            f"fontfile={FONT_BOLD}:text='5x':fontsize=34:fontcolor=0x1e1e2e:"
            "box=1:boxcolor=0xf9e2af:boxborderw=12:"
            f"x=w-text_w-36:y={TERM_H + 16}"
        )
    run(
        [
            "nice",
            "-n",
            "10",
            "ffmpeg",
            "-y",
            "-i",
            str(src),
            "-vf",
            ",".join(filters),
            *encode_args(),
            str(dest),
        ]
    )


def cut(src: Path, dest: Path, start: float, end: float, speed: float | None) -> None:
    filters = ["fps=30", "setsar=1"]
    if speed and speed != 1:
        filters.insert(0, f"setpts=PTS/{speed}")
    run(
        [
            "nice",
            "-n",
            "10",
            "ffmpeg",
            "-y",
            "-ss",
            f"{start:.3f}",
            "-to",
            f"{end:.3f}",
            "-i",
            str(src),
            "-vf",
            ",".join(filters),
            *encode_args(),
            str(dest),
        ]
    )


def fit(src: Path, dest: Path, floor: float, ceiling: float, keep: str) -> None:
    length = duration(src)
    if length > ceiling:
        if keep == "tail":
            start = length - ceiling
            end = length
        else:
            start = 0
            end = ceiling
        cut(src, dest, start, end, None)
        return
    if length + 0.05 < floor:
        pad = floor - length
        run(
            [
                "nice",
                "-n",
                "10",
                "ffmpeg",
                "-y",
                "-i",
                str(src),
                "-vf",
                f"tpad=stop_mode=clone:stop_duration={pad:.3f},fps=30,setsar=1",
                *encode_args(),
                str(dest),
            ]
        )
        return
    run(
        [
            "nice",
            "-n",
            "10",
            "ffmpeg",
            "-y",
            "-i",
            str(src),
            "-vf",
            "fps=30,setsar=1",
            *encode_args(),
            str(dest),
        ]
    )


def parse_marks(path: Path) -> list[tuple[float, str]]:
    rows: list[tuple[float, str]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        time_s, _, label = line.partition(" ")
        rows.append((float(time_s), label))
    return rows


def rel_marks(rows: list[tuple[float, str]]) -> list[tuple[float, str]]:
    if not rows:
        return rows
    origin = rows[0][0]
    for _, label in rows:
        if label == "VIDEO_START":
            origin = next(t for t, lab in rows if lab == "VIDEO_START")
            break
    return [(t - origin, label) for t, label in rows]


def slice_span(rows: list[tuple[float, str]], start_pat: str, end_pat: str, limit: float) -> tuple[float, float]:
    start = next(t for t, label in rows if start_pat in label)
    end = next(t for t, label in rows if end_pat in label and t > start)
    end = min(end, limit)
    if end <= start:
        raise SystemExit(f"bad span {start_pat!r} -> {end_pat!r}: {start} .. {end}")
    return start, end


def srt_time(seconds: float) -> str:
    if seconds < 0:
        seconds = 0
    millis = int(round(seconds * 1000))
    hours, millis = divmod(millis, 3_600_000)
    minutes, millis = divmod(millis, 60_000)
    secs, millis = divmod(millis, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def write_srt(path: Path, cues: list[tuple[float, float, str]]) -> None:
    blocks = []
    for index, (start, end, text) in enumerate(cues, start=1):
        blocks.append(f"{index}\n{srt_time(start)} --> {srt_time(end)}\n{text}\n")
    path.write_text("\n".join(blocks) + "\n", encoding="utf-8")


def grab(src: Path, dest: Path, at: float) -> None:
    length = duration(src)
    at = min(max(0.2, at), max(0.0, length - 0.1))
    run(
        [
            "nice",
            "-n",
            "10",
            "ffmpeg",
            "-y",
            "-ss",
            f"{at:.3f}",
            "-i",
            str(src),
            "-frames:v",
            "1",
            str(dest),
        ]
    )


def concat(parts: list[Path], dest: Path) -> None:
    listing = BUILD / "concat.txt"
    listing.write_text("".join(f"file '{path}'\n" for path in parts), encoding="utf-8")
    run(
        [
            "nice",
            "-n",
            "10",
            "ffmpeg",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(listing),
            "-c",
            "copy",
            str(dest),
        ]
    )


def main() -> None:
    BUILD.mkdir(parents=True, exist_ok=True)
    FRAMES.mkdir(parents=True, exist_ok=True)
    for required in ("s2_check.mp4", "s3_init.mp4", "s67_trace.mp4", "s8_bench.mp4"):
        if not (RAW / required).is_file():
            raise SystemExit(f"missing {RAW / required}; record tapes first")

    replay = os.environ.get("REPLAY", "0") == "1"
    live = (RAW / "s45_sessions.mp4").is_file() and (RAW / "s45_marks.txt").is_file()
    placeholder = RAW / "s45_placeholder.mp4"
    replay_mp4 = RAW / "s45_replay.mp4"
    replay_marks = RAW / "s45_replay_marks.txt"
    if replay:
        if not replay_mp4.is_file() or not replay_marks.is_file():
            raise SystemExit("REPLAY=1 needs raw/s45_replay.mp4 and raw/s45_replay_marks.txt")
    elif not live and not placeholder.is_file():
        raise SystemExit("missing session recording and placeholder")

    title = BUILD / "01_title.mp4"
    end = BUILD / "09_end.mp4"
    card(
        title,
        "Carryover",
        [
            ("one memory for every coding agent.", 42, "0xbac2de", "(h/2)-10"),
            ("Built on Meko.", 42, "0xcba6f7", "(h/2)+52"),
        ],
        6,
    )
    card(
        end,
        "Carryover",
        [
            ("github.com/nightmoose/carryover", 42, "0xcdd6f4", "(h/2)-4"),
            ("MIT", 36, "0xcba6f7", "(h/2)+58"),
        ],
        6,
    )

    pieces: list[tuple[str, Path, str, bool]] = []

    def add_terminal(
        key: str,
        src: Path,
        caption: str,
        floor: float,
        ceiling: float,
        keep: str,
        badge: bool,
        note: str = "",
    ) -> None:
        fitted = BUILD / f"{key}.fit.mp4"
        fit(src, fitted, floor, ceiling, keep)
        shown = BUILD / f"{key}.shown.mp4"
        composite(fitted, shown, caption, badge, note)
        pieces.append((key, shown, caption, badge))

    add_terminal("02_check", RAW / "s2_check.mp4", CAPTIONS["s2"], 14, 22, "tail", False)
    add_terminal("03_init", RAW / "s3_init.mp4", CAPTIONS["s3"], 16, 40, "tail", False)

    if replay:
        rows = rel_marks(parse_marks(replay_marks))
        limit = duration(replay_mp4)
        a0, a1 = slice_span(rows, "Session 1", "Session 2", limit)
        b0, b1 = slice_span(rows, "Session 2", "END", limit)
        print(f"replay session A {a0:.2f}-{a1:.2f}s (real time, no 5x)")
        print(f"replay session B {b0:.2f}-{b1:.2f}s (real time, no 5x)")
        raw_a = BUILD / "04_session_a.raw.mp4"
        raw_b = BUILD / "05_session_b.raw.mp4"
        cut(replay_mp4, raw_a, a0, a1, None)
        cut(replay_mp4, raw_b, b0, b1, None)
        note = CAPTIONS["replay_note"]
        add_terminal("04_session_a", raw_a, CAPTIONS["s4_replay"], 8, 40, "head", False, note)
        add_terminal("05_session_b", raw_b, CAPTIONS["s5_replay"], 8, 40, "head", False, note)
    elif live:
        rows = rel_marks(parse_marks(RAW / "s45_marks.txt"))
        limit = duration(RAW / "s45_sessions.mp4")
        a0, a1 = slice_span(rows, "Session 1", "Check session 1", limit)
        b0, b1 = slice_span(rows, "Session 2", "Check session 2", limit)
        print(f"session A {a0:.2f}-{a1:.2f}s at 5x -> {(a1 - a0) / 5:.2f}s")
        print(f"session B {b0:.2f}-{b1:.2f}s at 5x -> {(b1 - b0) / 5:.2f}s")
        raw_a = BUILD / "04_session_a.raw.mp4"
        raw_b = BUILD / "05_session_b.raw.mp4"
        cut(RAW / "s45_sessions.mp4", raw_a, a0, a1, 5)
        cut(RAW / "s45_sessions.mp4", raw_b, b0, b1, 5)
        add_terminal("04_session_a", raw_a, CAPTIONS["s4"], 4, 75, "head", True)
        add_terminal("05_session_b", raw_b, CAPTIONS["s5"], 4, 75, "head", True)
    else:
        rows = rel_marks(parse_marks(RAW / "s45_placeholder_marks.txt"))
        limit = duration(placeholder)
        origin = 0.0
        a0 = next(t for t, label in rows if label == "SESSION_A")
        b0 = next(t for t, label in rows if label == "SESSION_B")
        end_t = next((t for t, label in rows if label == "END"), limit)
        # Marks are from script start. The tape shows from the first PLACEHOLDER
        # line, which is the SESSION_A mark. Clamp to the file.
        a0 = max(0.0, a0 - origin)
        b0 = min(b0, limit)
        end_t = min(end_t, limit)
        raw_a = BUILD / "04_session_a.raw.mp4"
        raw_b = BUILD / "05_session_b.raw.mp4"
        cut(placeholder, raw_a, a0, b0, None)
        cut(placeholder, raw_b, b0, end_t, None)
        # Placeholder is real time. No 5x tag.
        add_terminal("04_session_a", raw_a, CAPTIONS["s4_ph"], 3, 12, "head", False)
        add_terminal("05_session_b", raw_b, CAPTIONS["s5_ph"], 3, 12, "head", False)

    trace_src = RAW / "s67_trace.mp4"
    trace_rows = rel_marks(parse_marks(RAW / "s67_marks.txt")) if (RAW / "s67_marks.txt").is_file() else []
    trace_limit = duration(trace_src)
    if trace_rows:
        check_at = next(t for t, label in trace_rows if label == "CHECKS")
        check_at = min(max(0.0, check_at), trace_limit)
        # Show starts when "sed -n 1,12p" is visible, i.e. the TRACE mark.
        story = BUILD / "07_trace.raw.mp4"
        checks = BUILD / "06_checks.raw.mp4"
        cut(trace_src, story, 0, check_at, None)
        cut(trace_src, checks, check_at, trace_limit, None)
        add_terminal("07_trace", story, CAPTIONS["trace"], 12, 55, "head", False)
        add_terminal("06_checks", checks, CAPTIONS["checks"], 6, 20, "head", False)
    else:
        add_terminal("07_trace", trace_src, CAPTIONS["trace"], 20, 70, "head", False)

    add_terminal("08_bench", RAW / "s8_bench.mp4", CAPTIONS["bench"], 16, 32, "tail", False)

    sequence: list[tuple[str, Path, str]] = [("01_title", title, CAPTIONS["title"])]
    for key, path, caption, _badge in pieces:
        sequence.append((key, path, caption))
    sequence.append(("09_end", end, "github.com/nightmoose/carryover  ·  MIT"))

    # Reorder to the storyboard picture order while keeping each caption with its picture.
    # Tape order: story and explain, then the two check results.
    wanted = [
        "01_title",
        "02_check",
        "03_init",
        "04_session_a",
        "05_session_b",
        "07_trace",
        "06_checks",
        "08_bench",
        "09_end",
    ]
    have = {key: (path, caption) for key, path, caption in sequence}
    # checks may be absent if marks were missing; then trace stands in for both captions
    ordered: list[tuple[str, Path, str]] = []
    for key in wanted:
        if key in have:
            path, caption = have[key]
            ordered.append((key, path, caption))
    if "06_checks" not in have:
        print("s67 marks missing; trace caption covers the whole trace shot", file=sys.stderr)

    total = sum(duration(path) for _, path, _ in ordered)
    if total > LIMIT:
        raise SystemExit(f"cut is {total:.1f}s, over the {LIMIT:.0f}s limit")

    final = ROOT / "carryover-demo.mp4"
    concat([path for _, path, _ in ordered], final)

    cues = []
    cursor = 0.0
    for _key, path, caption in ordered:
        length = duration(path)
        cues.append((cursor, cursor + length, caption))
        cursor += length
    write_srt(ROOT / "carryover-demo.srt", cues)

    for key, path, _caption in ordered:
        length = duration(path)
        # Result shots end on the command output, so the still is taken there.
        if key in {"02_check", "03_init", "06_checks", "08_bench"}:
            at = max(0.4, length - 1.0)
        else:
            at = length / 2
        grab(path, FRAMES / f"{key}.png", at)

    print(f"wrote {final} ({cursor:.1f}s)")
    print(f"wrote {ROOT / 'carryover-demo.srt'}")
    print(f"frames in {FRAMES}")
    if replay:
        print("sessions shot is a replay of the verified live run (real time, no 5x)")
    elif not live:
        print("sessions shot is the placeholder (not 5x, no live agents)")
    else:
        print("sessions shot is the live recording at 5x")


if __name__ == "__main__":
    os.chdir(ROOT)
    main()
