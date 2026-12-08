#!/usr/bin/env bash
# Refresh the copies that live outside this folder, then stage everything for a commit.
# Run it before each commit:  ./snapshot.sh && git commit -m "..." && git push
#   scratch/two-hosts/  <- ns-3.49/scratch/two-hosts/   (the simulation scenario; the ns-3 tree itself is not in the repo)
#   scratch/net/        <- ns-3.49/scratch/net/         (the program that builds a network from a description)
#   HARNESS_SPEC.md     <- ~/ADRS/openevolve/HARNESS_SPEC.md   (the build specification)
#   rdma-sim/           <- ~/rdma/ns3-rdma (the RDMA simulator: only the files that differ from stock ns-3.43; rdma-sim/sync.sh)
set -euo pipefail
cd "$(dirname "$0")"
rm -rf scratch/two-hosts   # an exact copy: a file renamed or removed in the ns-3 tree must not stay behind here
mkdir -p scratch/two-hosts
cp -p ns-3.49/scratch/two-hosts/* scratch/two-hosts/
rm -rf scratch/net             # the program that builds a network from a description (briefs with "topology")
mkdir -p scratch/net
cp -p ns-3.49/scratch/net/* scratch/net/
cp -pu "$HOME/ADRS/openevolve/HARNESS_SPEC.md" HARNESS_SPEC.md   # -u: only when that copy is newer; since 2026-12-01 the spec is edited here, and the old copy had rolled it back
./rdma-sim/sync.sh
git add -A
git status --short
