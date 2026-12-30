#!/usr/bin/env bash
set -euo pipefail

usage() {
    cat <<'EOF'
Usage: build-tissot.sh [all [run] | kernel [run] | stage run | rom]
       build-tissot.sh mainline-kernel | mainline-rom

  all      Build the kernel, stage it, and build the ROM (default).
  kernel   Build the kernel and its modules.
  stage    Stage a successful kernel run in the Android tree.
  rom      Verify the staged kernel and modules, then build the ROM.

  mainline-kernel   Build the inline kernel for lineage_tissot_mainline.
  mainline-rom      Build the mainline ROM including its kernel.

Configuration: KERNEL_REPO, LOS, FIRMWARE_DIR, FIRMWARE_IMAGE,
               CCACHE_DIR, JOBS, BUILD_SLICE.
EOF
}

repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
KERNEL_REPO=${KERNEL_REPO:-$HOME/development/kernel/ack-kgsl-618}
LOS=${LOS:-$HOME/android/lineageos}
CCACHE_DIR=${CCACHE_DIR:-$HOME/android/ccache}
JOBS=${JOBS:-4}
BUILD_SLICE=${BUILD_SLICE:-losbuild}
mode=${1:-all}
run=${2-}

case "$mode" in
    -h|--help)
        usage
        exit 0
        ;;
    all|kernel)
        [[ $# -le 2 ]] || { usage >&2; exit 2; }
        run=${run:-tissot-$(date -u +%Y%m%dT%H%M%SZ)}
        ;;
    stage)
        [[ $# -eq 2 && -n "$run" ]] || { usage >&2; exit 2; }
        ;;
    rom|mainline-kernel|mainline-rom)
        [[ $# -eq 1 ]] || { usage >&2; exit 2; }
        ;;
    *)
        usage >&2
        exit 2
        ;;
esac

if [[ -n "$run" && ! "$run" =~ ^[[:alnum:]][[:alnum:]._-]*$ ]]; then
    printf 'Invalid kernel run name: %s\n' "$run" >&2
    exit 2
fi

mkdir -p "$repo/logs"
exec 9>"$repo/logs/build-tissot.lock"
if ! flock -n 9; then
    printf 'Another build-tissot invocation is running.\n' >&2
    exit 1
fi

run_scoped() {
    # The limit belongs here: one set around this script does not reach the scope.
    systemd-run --user --scope --slice="$BUILD_SLICE" \
        -p MemoryHigh="${BUILD_MEMORY_HIGH:-9G}" -- "$@"
}

build_kernel() {
    printf 'Building kernel run %s\n' "$run"
    (
        cd -- "$KERNEL_REPO"
        run_scoped ./porting/tools/build-kernel.sh "$run"
    )
}

stage_kernel() {
    KERNEL_REPO="$KERNEL_REPO" "$repo/scripts/stage-kernel.sh" "$run" "$LOS"
}

build_rom() {
    local staged="$LOS/device/xiaomi/tissot-kernel"
    if [[ ! -s "$staged/STAGED" ]]; then
        printf 'No staged kernel manifest at %s/STAGED\n' "$staged" >&2
        exit 1
    fi
    (
        cd -- "$staged"
        tail -n +5 STAGED | sha256sum --check --status
        head -n 2 STAGED
    )
    build_android bacon tissot
}

build_android() {
    run_scoped env LOS="$LOS" JOBS="$JOBS" CCACHE_DIR="$CCACHE_DIR" \
        "$repo/scripts/build-probe.sh" "$1" userdebug "$2"
}

case "$mode" in
    all)
        build_kernel
        stage_kernel
        build_rom
        ;;
    kernel) build_kernel ;;
    stage) stage_kernel ;;
    rom) build_rom ;;
    mainline-kernel) build_android kernel tissot_mainline ;;
    mainline-rom) build_android bacon tissot_mainline ;;
esac
