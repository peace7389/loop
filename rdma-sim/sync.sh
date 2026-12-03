#!/usr/bin/env bash
# Refresh rdma-sim/ from the RDMA simulator (~/rdma/ns3-rdma, its last commit): the files listed in FILES.txt (those that
# differ from stock ns-3.43: Jakob Krebs' RDMA model and our changes) plus every file changed since Jakob's tree as received
# (346810f in the simulator's history), at the same paths as in the simulator. Run by ../snapshot.sh.
set -euo pipefail
cd "$(dirname "$0")"
SIM="${RDMA_SIM:-$HOME/rdma/ns3-rdma}"
BASE=346810f
mapfile -t paths < <({ grep -v '^#' FILES.txt; git -C "$SIM" diff --name-only "$BASE" HEAD; } | sort -u |
    while read -r p; do [ -n "$p" ] && git -C "$SIM" cat-file -e "HEAD:$p" 2>/dev/null && echo "$p"; done)
# an exact copy: a file removed from the simulator must not stay behind here
find . -mindepth 1 -maxdepth 1 ! -name README.md ! -name FILES.txt ! -name sync.sh ! -name COMMIT -exec rm -rf {} +
git -C "$SIM" archive --format=tar HEAD -- "${paths[@]}" | tar -xf -
git -C "$SIM" log -1 --format='%h %cs %s' > COMMIT
echo "rdma-sim: ${#paths[@]} files from the simulator's commit $(cut -d' ' -f1 COMMIT)"
