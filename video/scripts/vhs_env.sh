# Hidden setup typed into the VHS shell (see the Hide/Show block in each tape).
# Must run in the current shell:  source scripts/vhs_env.sh
# WITH_TOKEN=1 reads `meko token` into MEKO_TOKEN and never prints it.
cd /workspace/carryover
export PATH="${HOME}/.local/bin:${PATH}"
export PS1='carryover $ '
if [[ "${WITH_TOKEN:-0}" == "1" ]]; then
  MEKO_TOKEN="$(meko token)"
  export MEKO_TOKEN
fi
clear
