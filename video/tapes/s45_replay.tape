Output raw/s45_replay.mp4
Source tapes/settings.tape

# Replay of saved artifacts from the verified live run (Dec 9 01:46 ET).
# Not a live agent recording and not sped up. No 5x tag.
# scripts/s45_replay.sh writes elapsed banner times to raw/s45_replay_marks.txt.
# Recording stays hidden until the Session 1 banner, so those marks line up
# with this file. Never prints MEKO_TOKEN.
Hide
Type `source /workspace/contextcon-plan/video/scripts/vhs_env.sh`
Enter
Wait+Screen@30s /carryover/
Type "bash /workspace/contextcon-plan/video/scripts/s45_replay.sh"
Enter
Wait+Screen@30s /verified live run of Dec 9/
Show
Wait+Screen@120s /replay complete/
Sleep 2
