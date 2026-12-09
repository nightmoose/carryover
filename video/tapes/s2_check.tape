Output raw/s2_check.mp4
Source tapes/settings.tape

# Cat the buggy orders model, then the local checker. No Meko token.
Hide
Type `source /workspace/contextcon-plan/video/scripts/vhs_env.sh`
Enter
Wait+Screen@20s /carryover/
Show

Type "cat demo/warehouse/models/staging/stg_shop__orders.sql"
Enter
Sleep 5
Type "python3 -m carryover check demo/warehouse"
Enter
Wait+Screen@20s /violation/
Sleep 6
