#!/usr/bin/env bash
# On-screen init for the demo tape. Deletes the datapack afterwards.
# MEKO_TOKEN must already be in the environment. This script never prints it.
set -euo pipefail
cd /workspace/carryover
export PATH="${HOME}/.local/bin:${PATH}"
if [[ -z "${MEKO_TOKEN:-}" ]]; then
  echo "MEKO_TOKEN is not set" >&2
  exit 1
fi

name="carryover-video-demo"
log="/workspace/contextcon-plan/video/raw/s3_delete.log"
mkdir -p "$(dirname "$log")"

cleanup() {
  # Second chance if the visible delete did not run. Output stays off screen.
  meko-cli delete_datapack "$name" --force >"$log" 2>&1 || true
}
trap cleanup EXIT

out="/workspace/contextcon-plan/video/raw/s3_init_output.txt"
echo "$ python3 -m carryover init --datapack ${name}"
python3 -m carryover init --datapack "$name" | tee "$out"
clear
echo "$ python3 -m carryover init --datapack ${name}"
echo "--- init summary ---"
tail -n 4 "$out"
sleep 4
clear
echo "$ meko-cli datapacks"
meko-cli datapacks
sleep 3
echo
echo "$ meko-cli delete_datapack ${name} --force"
meko-cli delete_datapack "$name" --force
trap - EXIT
echo "deleted ${name}"
