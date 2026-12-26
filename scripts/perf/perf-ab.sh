#!/usr/bin/env bash
# Compare UI smoothness with one setting changed at a time.
# Usage: perf-ab.sh REP SETTING:TEST...   e.g. perf-ab.sh 1 bg8:load bg4:load
#   SETTING  base, bg4, bg8 (cores for background apps), shares, bg4shares,
#            gpu725, gpu510, cpumax, ddrmax, noblur, both (GPU and CPU max)
#   TEST     mid (list scrolling), load (same, with background work),
#            anim (shade, app switching, app drawer)
# About 25 s each. Results go to out/perf/ab/SETTING:TEST-REP. Repeat with
# the settings in another order: single runs vary a lot.
# Configuration: ADB_SERIAL, TRACE_PROCESSOR.
set -euo pipefail
[[ $# -ge 2 ]] || { sed -n '2,12s/^# \?//p' "$0" >&2; exit 2; }
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
out=$(cd -- "$here/../.." && pwd)/out/perf/ab
R=/data/local/tmp/perf-ab T=/data/misc/perfetto-traces/ab.pftrace
a() { adb ${ADB_SERIAL:+-s "$ADB_SERIAL"} "$@"; }
rep=$1; shift
a shell mkdir -p $R
a push "$here/perf-ab-device.sh" "$here/perf-trace.cfg" $R/ >/dev/null
for c in "$@"; do
	o=$out/$c-$rep; mkdir -p "$o"
	pid=$(a shell "cat $R/perf-trace.cfg | perfetto --txt -c - -o $T --background-wait" | tail -1)
	a shell sh $R/perf-ab-device.sh "${c%%:*}" "${c##*:}" > "$o/ui.txt" || echo "$c: test failed" >&2
	a shell "kill -INT $pid; while kill -0 $pid 2>/dev/null; do sleep 0.2; done"
	a pull $T "$o/ui.pftrace" >/dev/null
	a shell rm -f $T
	echo "== $c, run $rep"
	grep -E '^(SET|RESTORED)' "$o/ui.txt"
	"$here/perf-bench.sh" report "$o" | grep -vE '^UI|test  |drawer:'
done
