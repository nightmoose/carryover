Output raw/s3_init.mp4
Source tapes/settings.tape

# init --datapack carryover-video-demo, list datapacks, then the script deletes it.
# Token setup is hidden. The value is never typed or echoed.
Hide
Type `WITH_TOKEN=1 source /workspace/contextcon-plan/video/scripts/vhs_env.sh`
Enter
Wait+Screen@30s /carryover/
Show

Type "bash /workspace/contextcon-plan/video/scripts/s3_init.sh"
Enter
Wait+Screen@300s /deleted carryover-video-demo/
Sleep 4
