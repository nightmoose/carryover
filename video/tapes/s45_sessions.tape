Output raw/s45_sessions.mp4
Source tapes/settings.tape

# Full live demo. Do not run this during a normal rebuild.
# RECORD_SESSIONS=1 bash build_video.sh
# The wrapper sets the run-demo3.sh agent env, reads `meko token` if needed,
# and writes elapsed banner times to raw/s45_marks.txt.
# Recording stays hidden until the wrapper's first line, so those marks
# line up with this file. Never prints MEKO_TOKEN.
Hide
Type `WITH_TOKEN=1 source /workspace/contextcon-plan/video/scripts/vhs_env.sh`
Enter
Wait+Screen@30s /carryover/
Type "bash /workspace/contextcon-plan/video/scripts/s45_sessions.sh"
Enter
Wait+Screen@60s /run_demo.sh --fresh/
Show
Wait+Screen@7200s /========== Done ==========/
Sleep 2
