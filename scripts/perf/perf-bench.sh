#!/usr/bin/env bash
# Benchmark the connected phone: app starts, UI smoothness, CPU and GPU.
# Nothing is installed; files go to /data/local/tmp/perf on the phone.
set -euo pipefail

usage() {
	cat <<'EOF'
Usage: perf-bench.sh [all | start | ui | cpu | gpu]... [-o DIR]
       perf-bench.sh report DIR

  start  Cold and warm app start times (about 90 s)
  ui     Scrolling, app drawer, shade, app switching, scrolling under load (95 s)
  cpu    One-core and all-core speed, with throttling (45 s)
  gpu    Fill, shader, texture, triangles, sustained load (45 s)

Unlock the phone first and leave it alone during the run. Force-stops
Settings, Calculator, Contacts, Dialer, Maps and Snapseed.

Configuration: ADB_SERIAL, NDK, TRACE_PROCESSOR.
EOF
}

here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
LOS=${LOS:-$HOME/android/lineageos}
TRACE_PROCESSOR=${TRACE_PROCESSOR:-$LOS/prebuilts/tools/linux-x86_64/perfetto/trace_processor_shell}
NDK=${NDK:-$(ls -d "$HOME"/Android/Sdk/ndk/* 2>/dev/null | sort -V | tail -1)}
out= tests=()
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT

report() {
	# The copy in the Android tree isn't executable
	cp -L "$TRACE_PROCESSOR" "$work/tp"; chmod +x "$work/tp"
	python3 "$here/perf-report.py" "$1" "$work/tp" | tee "$1/summary.txt"
}

while [[ $# -gt 0 ]]; do
	case $1 in
		-h|--help) usage; exit 0 ;;
		report) [[ $# -eq 2 ]] || { usage >&2; exit 2; }; report "$2"; exit 0 ;;
		all) tests=(start ui cpu gpu) ;;
		start|ui|cpu|gpu) tests+=("$1") ;;
		-o) out=${2:?}; shift ;;
		*) usage >&2; exit 2 ;;
	esac
	shift
done
[[ ${#tests[@]} -gt 0 ]] || tests=(start ui cpu gpu)
out=${out:-$here/../../out/perf/$(date +%Y%m%d-%H%M%S)}

a() { adb ${ADB_SERIAL:+-s "$ADB_SERIAL"} "$@"; }
R=/data/local/tmp/perf
[[ $(a shell id -u) = 0 ]] || { echo "adb needs root (adb root)" >&2; exit 1; }
if a shell dumpsys window | grep -q 'mDreamingLockscreen=true' ||
	! a shell dumpsys power | grep -q 'mWakefulness=Awake'; then
	echo "Unlock the phone and turn the screen on first" >&2; exit 1
fi
mkdir -p "$out"
a shell mkdir -p $R
a push "$here/perf-device.sh" "$here/perf-trace.cfg" $R/ >/dev/null
if [[ " ${tests[*]} " = *" gpu "* ]]; then
	"$NDK"/toolchains/llvm/prebuilt/linux-x86_64/bin/aarch64-linux-android33-clang \
		-O2 -Wall -o "$work/gpubench" "$here/gpubench.c" -lEGL -lGLESv3
	a push "$work/gpubench" $R/ >/dev/null
fi
a shell 'cat /proc/version; getprop ro.build.display.id; grep -H . /sys/class/power_supply/battery/{capacity,temp,status}' > "$out/device.txt"

# One at a time: tests running together would slow each other down
for t in "${tests[@]}"; do
	echo "Running $t" >&2
	if [[ $t = ui ]]; then
		pid=$(a shell "cat $R/perf-trace.cfg | perfetto --txt -c - -o /data/misc/perfetto-traces/perf-ui.pftrace --background-wait" | tail -1)
	fi
	a shell sh $R/perf-device.sh "$t" > "$out/$t.txt"
	if [[ $t = ui ]]; then
		a shell "kill -INT $pid; while kill -0 $pid 2>/dev/null; do sleep 0.2; done"
		a pull /data/misc/perfetto-traces/perf-ui.pftrace "$out/ui.pftrace" >/dev/null
		a shell rm -f /data/misc/perfetto-traces/perf-ui.pftrace
	fi
done
cat "$out/device.txt"
report "$out"
echo "Saved in $out"
