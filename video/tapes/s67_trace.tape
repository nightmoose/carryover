Output raw/s67_trace.mp4
Source tapes/settings.tape

# Story (sed 1,12), one decision card, the audit section, explain <id from
# out/trace.md>, then check on both session workspaces.
# Hidden until the first command is on screen so raw/s67_marks.txt matches.
Hide
Type `WITH_TOKEN=1 source /workspace/contextcon-plan/video/scripts/vhs_env.sh`
Enter
Wait+Screen@30s /carryover/
Type "bash /workspace/contextcon-plan/video/scripts/s67_trace.sh"
Enter
Wait+Screen@30s /sed -n 1,12p/
Show
Wait+Screen@180s /session-b --changed-since/
Sleep 5
