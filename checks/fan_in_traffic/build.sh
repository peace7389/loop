#!/bin/bash
# Builds the simulator program from a given longcable.cc WITHOUT touching the live build (~/rdma/ns3-rdma): the live build's own compile
# and link commands (cmake-cache/compile_commands.json and cmake-cache/scratch/CMakeFiles/scratch_longcable_longcable.dir/link.txt, read
# 2026-12-30), with only the source file and the output paths changed. The program links against the live build's libraries (read only).
#   build.sh SOURCE.cc OUTDIR        -> OUTDIR/longcable.cc.o and OUTDIR/ns3.43-longcable-optimized
# The source's own folder is mapped to the live one in the strings the compiler writes (-ffile-prefix-map), so __FILE__ reads as in the
# live build.
set -euo pipefail
SRC=$(readlink -f "$1"); OUT=$2; NS3=/home/chunguck.kim/rdma/ns3-rdma; LIB=$NS3/build/lib
mkdir -p "$OUT"
case "$SRC" in "$NS3"/*) MAP=();; *) MAP=("-ffile-prefix-map=$(dirname "$(dirname "$(dirname "$SRC")")")=$NS3");; esac
/usr/bin/c++ -DNS3_BUILD_PROFILE_OPTIMIZED "-DPROJECT_SOURCE_PATH=\"$NS3\"" -D__LINUX__ -I$NS3/build/include -O3 -DNDEBUG -std=c++20 -fPIE \
  -fno-semantic-interposition -fdiagnostics-color=always -Wall -Wpedantic -march=native -mtune=native "${MAP[@]}" -o "$OUT/longcable.cc.o" -c "$SRC"
/usr/bin/c++ -O3 -DNDEBUG "$OUT/longcable.cc.o" -o "$OUT/ns3.43-longcable-optimized" -L$LIB -Wl,-rpath,$LIB -Wl,--no-as-needed \
  $LIB/libns3.43-flow-monitor-optimized.so $LIB/libns3.43-applications-optimized.so -Wl,--as-needed $LIB/libns3.43-point-to-point-optimized.so \
  $LIB/libns3.43-internet-optimized.so $LIB/libns3.43-traffic-control-optimized.so $LIB/libns3.43-bridge-optimized.so \
  $LIB/libns3.43-network-optimized.so $LIB/libns3.43-stats-optimized.so $LIB/libns3.43-core-optimized.so -Wl,--no-as-needed -Wl,--as-needed
echo "built $OUT/ns3.43-longcable-optimized from $SRC"
