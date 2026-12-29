#!/usr/bin/env bash
#
# Build one Tissot target, timed, with memory pressure sampled
# alongside it.
#
#   usage: build-probe.sh [target] [variant] [device]
#     target   default: nothing (Soong + Kati analysis only); e.g. bootimage
#     variant  default: userdebug
#     device   tissot (default) or tissot_mainline
#   JOBS=n     parallel jobs for the compile phase (default 4: 16 GB RAM)
#   SOONG_BUILD_GOGC=n   Go GC target for soong_build (needs
#              patches/build-soong-SOONG_BUILD_GOGC.patch applied; else ignored)
#   CCACHE_DIR=dir       enable ccache with this cache directory
#
# The build environment is fixed here and printed to the log. Soong records
# the variables it reads and re-runs the whole analysis when any of them
# changes, so keep these settings the same from run to run:
#   SKIP_ABI_CHECKS=true                  always (skips ABI dump checks)
#   ALLOW_MISSING_DEPENDENCIES=true       when prune-tree.sh markers are present
#
# Tree: $LOS, default ~/android/lineageos (ext4 partition on the NVMe).
# Writes logs/<UTC time>-<target>.log (build output) and
# logs/<UTC time>-<target>-mem.log (every 30 s: MemAvailable, swap used,
# /proc/pressure/memory).
set -uo pipefail

NOTES=$(cd "$(dirname "$0")/.." && pwd)
LOS=${LOS:-$HOME/android/lineageos}
TARGET=${1:-nothing}
VARIANT=${2:-userdebug}
device=${3:-tissot}
case "$device" in
    tissot) ;;
    tissot_mainline) export OUT_DIR=out-mainline ;;
    *) echo "Unknown Tissot device: $device" >&2; exit 2 ;;
esac
JOBS=${JOBS:-4}
[ -f "$LOS/build/envsetup.sh" ] || { echo "error: no Lineage tree at $LOS" >&2; exit 1; }

stamp=$(date -u +%Y%m%dT%H%M%SZ)
log=$NOTES/logs/$stamp-$TARGET.log
mem=$NOTES/logs/$stamp-$TARGET-mem.log
mkdir -p "$NOTES/logs"

(
	while :; do
		avail=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)
		swap=$(awk '/SwapTotal/{t=$2}/SwapFree/{f=$2}END{print int((t-f)/1024)}' /proc/meminfo)
		psi=$(head -1 /proc/pressure/memory)
		echo "$(date -u +%H:%M:%S) avail=${avail}M swap_used=${swap}M $psi"
		sleep 30
	done
) > "$mem" &
sampler=$!
trap 'kill $sampler 2>/dev/null' EXIT

cd "$LOS"
# Keep the previous bootstrap.ninja: if the next run rebuilds soong_build and
# re-analyses unexpectedly, diff this copy against the new one.
bootstrap=${OUT_DIR:-out}/soong/bootstrap.ninja
[ -f "$bootstrap" ] && cp -p "$bootstrap" "$NOTES/logs/$stamp-bootstrap.ninja.before"
start=$(date +%s)
(
	set -e
	export SKIP_ABI_CHECKS=true
	if "$NOTES/scripts/prune-tree.sh" status "$LOS" >/dev/null 2>&1; then
		export ALLOW_MISSING_DEPENDENCIES=true
	else
		unset ALLOW_MISSING_DEPENDENCIES
	fi
	if [ -n "${CCACHE_DIR:-}" ]; then
		export USE_CCACHE=1 CCACHE_EXEC=/usr/bin/ccache CCACHE_DIR
	else
		unset USE_CCACHE CCACHE_EXEC
	fi
	[ -n "${SOONG_BUILD_GOGC:-}" ] && export SOONG_BUILD_GOGC
	source build/envsetup.sh
	breakfast "$device" "$VARIANT"
	if [[ ${TARGET_PRODUCT:-} != "lineage_$device" ]]; then
		echo "Expected lineage_$device, got ${TARGET_PRODUCT:-no product}" >&2
		exit 1
	fi
	echo "target=$TARGET variant=$VARIANT jobs=$JOBS"
	echo "env: SKIP_ABI_CHECKS=${SKIP_ABI_CHECKS} ALLOW_MISSING_DEPENDENCIES=${ALLOW_MISSING_DEPENDENCIES:-} USE_CCACHE=${USE_CCACHE:-} CCACHE_DIR=${CCACHE_DIR:-} SOONG_BUILD_GOGC=${SOONG_BUILD_GOGC:-} BUILD_USERNAME=${BUILD_USERNAME:-$USER}"
	grep -q SOONG_BUILD_GOGC build/soong/ui/build/soong.go && echo "gogc-patch: applied" || echo "gogc-patch: not applied"
	m -j"$JOBS" --skip-soong-tests "$TARGET"
) > "$log" 2>&1
rc=$?
echo "rc=$rc elapsed=$(( $(date +%s) - start ))s" | tee -a "$log"
echo "log: $log"
echo "mem: $mem"
exit $rc
