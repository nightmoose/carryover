# Carryover demo video

Captions-only screen recording of the real Carryover tools. No voice, no audio, no `vhs publish`.

The storyboard is `/workspace/contextcon-plan/storyboard.md`. Tapes record a 1920×1080 terminal (JetBrains Mono, Catppuccin Mocha). `scripts/assemble.py` scales each shot into the top of the frame and burns the caption into a bottom bar so the caption never covers the terminal text. Output is `carryover-demo.mp4`, `carryover-demo.srt`, and one PNG per shot in `frames/`.

## Rebuild

```bash
export PATH="/home/box/opt/bin:$HOME/.local/bin:$PATH"
cd /workspace/contextcon-plan/video
bash build_video.sh
```

`build_video.sh` records the tapes one at a time with `nice -n 10` (a lock in `raw/.build.lock` refuses a second build), then runs ffmpeg the same way. `SKIP_RECORD=1` only reassembles whatever is already in `raw/`.

The live agent tape is **not** recorded by a normal rebuild. That run is `tapes/s45_sessions.tape`: it executes `scripts/s45_sessions.sh`, which sets the agent environment from `/workspace/contextcon-plan/run-demo3.sh` and runs `bash demo/run_demo.sh --fresh` in `/workspace/carryover`. A vhs recording of that tape hung (the agent process disappeared and no output was written), so this box is not used for a live agent recording. Until you ask for a replay, the build records `tapes/s45_placeholder.tape` instead and does **not** put a 5× tag on it.

```bash
RECORD_SESSIONS=1 bash build_video.sh   # live agents; hung on this box, leave it unused
REPLAY=1 bash build_video.sh            # shots 4-5 replay saved output, real time, no 5x tag
```

`REPLAY=1` records `tapes/s45_replay.tape` (`scripts/s45_replay.sh`). Shots 4 and 5 are a replay of the saved output of a real run, not a live recording. The run finished Dec 9 01:46 ET (`/workspace/contextcon-plan/demo-run3.log`; workspaces `out/ws/session-a` and `out/ws/session-b`). The script prints each task, the model that agent wrote, and the checker result (`introduced 0` on the files that session changed). An on-screen line under the caption says "replay of the verified live run". Nothing in that tape is sped up, and there is no `5x` tag.

Re-record sessions until agent B applies the New York timezone lesson. Earlier weak-model runs did not. Keep that sentence here; it is not in the video. `run-demo3.sh` used Cursor CLI `grok-4.7-medium-fast` for session A and `composer-2.5` for session B. The wrapper uses those commands. It does not copy that file's log redirect, so the terminal stays on screen. Recording it rewrites `out/ws`, `out/trace.md`, and the check JSON under `/workspace/carryover`. The trace tape runs after the session tape so it shows that run. The replay tape does not run the agents and does not rewrite those files.

## What each tape runs

| Tape | On screen |
| --- | --- |
| `tapes/s2_check.tape` | `cat` the buggy `stg_shop__orders.sql`, then `python3 -m carryover check demo/warehouse` |
| `tapes/s3_init.tape` | `scripts/s3_init.sh`: `python3 -m carryover init --datapack carryover-video-demo`, `meko-cli datapacks`, then `meko-cli delete_datapack carryover-video-demo --force` |
| `tapes/s45_sessions.tape` | `scripts/s45_sessions.sh` (live demo). Banner lines that contain `==========` are copied to `raw/s45_marks.txt` with elapsed seconds. The assembler plays Session 1 and Session 2, from each session banner to the matching check banner, at 5× with a `5x` tag. Checks, init, and trace in that recording are not sped up; the trace shot is the separate tape. |
| `tapes/s45_replay.tape` | `scripts/s45_replay.sh` (replay, `REPLAY=1`). Real time. Banner marks in `raw/s45_replay_marks.txt` split Session 1 and Session 2 into shots 4 and 5. No `5x` tag. The caption bar adds "replay of the verified live run". |
| `tapes/s67_trace.tape` | `scripts/s67_trace.sh`: `sed -n 1,12p out/trace.md`, one decision card (Why, Evidence), the Audit report, `python3 -m carryover explain <id>` where the id is the TEAM LESSON memory id read from `out/trace.md`, then `carryover check` on both session workspaces |
| `tapes/s8_bench.tape` | `cat docs/bench/run1.md`, `run2.md`, `run3.md`, then the README Results section |

Commands run in `/workspace/carryover` with `~/.local/bin` on `PATH`. Tapes that talk to Meko `source scripts/vhs_env.sh` inside a VHS `Hide`/`Show` block. With `WITH_TOKEN=1` that script runs `` MEKO_TOKEN="$(meko token)" `` and never echoes it. `clear` runs before `Show`.

## Timing

Title card 6s. End card 6s (`github.com/nightmoose/carryover`, MIT). Other shots play at 1×. If a shot is longer than its ceiling, the assembler keeps the tail (the command result) for the check, init, and bench shots. The whole cut must stay under 4:30 or the assemble step fails. Nothing is sped up except the two live agent spans, and those stay at exactly 5× so the on-screen tag matches the `setpts` filter. The replay shots stay at 1×, with no `5x` tag. Shots 4 and 5 in a `REPLAY=1` build are a replay of saved output from a verified live run, not a live recording.

## Secrets

`scripts/scan_secrets.py` runs at the end. It searches the tapes, scripts, `raw/*.txt`, `raw/*.log`, the SRT, and `strings` on `frames/*.png` and the mp4 for token-shaped text and for the current `meko token` value. A hit fails the build. The report names the file, not the value.

## This checkout

`carryover-demo.mp4` in this directory is the `REPLAY=1` build: 2:05, 1920×1080, no audio. Shots 4 and 5 are a replay of the saved output of the verified live run (Dec 9 01:46 ET), not a live recording. They have no `5x` tag. The caption bar on those shots says "replay of the verified live run". `RECORD_SESSIONS=1` is the live tape; it hung inside vhs on this box, so it is not what this file shows.
