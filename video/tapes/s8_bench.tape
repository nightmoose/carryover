Output raw/s8_bench.mp4
Source tapes/settings.tape

# Three bench tables, then the README Results table. Local files only.
Hide
Type `source /workspace/contextcon-plan/video/scripts/vhs_env.sh`
Enter
Wait+Screen@20s /carryover/
Show

Type "cat docs/bench/run1.md"
Enter
Sleep 2.5
Type "cat docs/bench/run2.md"
Enter
Sleep 2.5
Type "cat docs/bench/run3.md"
Enter
Sleep 2.5
Type `awk 'BEGIN{p=0} /^## Results$/{p=1} /^The command:$/{exit} p' README.md`
Enter
Sleep 7
