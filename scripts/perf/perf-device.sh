#!/system/bin/sh
# Runs on the phone. Called by perf-bench.sh; usage: perf-device.sh start|ui|cpu|gpu
D=/data/local/tmp/perf
K=/sys/class/kgsl/kgsl-3d0
now() { cut -d' ' -f1 /proc/uptime; }
# mksh arithmetic is 32-bit, so subtract times in awk
since() { echo "$1 $(now)" | awk '{printf "%d", ($2-$1)*1000}'; }
mark() { echo "MARK $1 $(now)"; }
maxtemp() {
	m=0
	for z in $TZ; do t=$(cat $z/temp); [ "$t" -gt $m ] && m=$t; done
	echo $m
}
TZ=
for z in /sys/class/thermal/thermal_zone*; do
	case $(cat $z/type) in tsens*) TZ="$TZ $z";; esac
done
sampler() {
	while [ ! -e $D/stop ]; do
		echo "SAMPLE $(now) $(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq) $(cat /sys/devices/system/cpu/cpu4/cpufreq/scaling_cur_freq) $(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_max_freq) $(cat /sys/devices/system/cpu/cpu4/cpufreq/scaling_max_freq) $(cat $K/gpu_busy_percentage | tr -d ' %') $(cat $K/gpuclk) $(maxtemp)"
		sleep 1
	done
}
# Not "hash": that is a built-in alias in mksh
sha() { dd if=/dev/zero bs=1048576 count=$1 2>/dev/null | sha256sum >/dev/null; }
sha8() {
	# Wait for these jobs only: a plain wait would also wait for the sampler
	p=
	for i in 1 2 3 4 5 6 7 8; do sha $1 & p="$p $!"; done
	wait $p
}

start() {
	# Only apps that lose nothing when force-stopped (no clock, chat or browser)
	for a in com.android.settings/.Settings \
		com.android.calculator2/.Calculator \
		com.android.contacts/.activities.PeopleActivity \
		com.android.dialer/.main.impl.MainActivity \
		com.google.android.apps.maps/com.google.android.maps.MapsActivity \
		com.niksoftware.snapseed/com.google.android.apps.snapseed.WelcomeScreenActivity
	do
		p=${a%%/*}
		pm path $p >/dev/null 2>&1 || continue
		for i in 1 2 3 4 5; do
			am force-stop $p; sleep 0.4
			echo "START $p cold $(am start -W -n $a 2>/dev/null | sed -n 's/^TotalTime: //p')"
			sleep 0.4
		done
		for i in 1 2 3; do
			input keyevent HOME; sleep 0.6
			echo "START $p warm $(am start -W -n $a 2>/dev/null | sed -n 's/^TotalTime: //p')"
			sleep 0.3
		done
	done
	input keyevent HOME
}

scroll() {
	for i in $(seq $1); do
		for y in "1500 540 500" "1500 540 500" "500 540 1500" "500 540 1500"; do
			input swipe 540 $y 120; sleep 0.35
		done
	done
}
ui() {
	input keyevent HOME
	am start -W -n com.android.settings/.Settings >/dev/null 2>&1; sleep 1
	input swipe 540 1400 540 1000 300; sleep 0.8
	# Stays inside the list. "scroll_ends" hits both ends, where Android draws
	# its stretch effect, which is much heavier than scrolling.
	mark scroll
	for i in 1 2 3 4 5 6 7 8; do
		input swipe 540 1300 540 1000 150; sleep 0.35
		input swipe 540 1000 540 1300 150; sleep 0.35
	done
	mark scroll_ends; scroll 5
	input keyevent HOME; sleep 0.8
	mark drawer_open_close
	for i in 1 2 3 4 5; do
		input swipe 540 1450 540 500 150; sleep 0.7
		input keyevent HOME; sleep 0.7
	done
	input swipe 540 1450 540 500 150; sleep 1
	mark drawer_scroll
	# Shorter drags, more up than down: a downward fling at the top closes it
	for i in 1 2 3 4 5 6; do
		for y in "1500 540 950" "1500 540 950" "950 540 1400"; do
			input swipe 540 $y 150; sleep 0.35
		done
	done
	mark drawer_check
	uiautomator dump $D/ui.xml >/dev/null 2>&1
	if grep -q apps_list_view $D/ui.xml; then echo "DRAWER open"; else echo "DRAWER not open"; fi
	rm -f $D/ui.xml
	input keyevent HOME; sleep 0.5
	am start -n com.android.settings/.Settings >/dev/null 2>&1; sleep 1
	mark shade
	for i in 1 2 3 4 5; do
		cmd statusbar expand-notifications; sleep 0.7
		cmd statusbar collapse; sleep 0.6
	done
	mark home_switch
	for i in 1 2 3 4 5; do
		input keyevent HOME; sleep 0.8
		am start -n com.android.settings/.Settings >/dev/null 2>&1; sleep 0.8
	done
	mark recents
	for i in 1 2 3 4; do
		input keyevent APP_SWITCH; sleep 0.9
		input keyevent HOME; sleep 0.7
	done
	mark setup
	am start -W -n com.android.settings/.Settings >/dev/null 2>&1; sleep 1
	# Four busy workers: does the UI keep its frame rate next to background work?
	for i in 1 2 3 4; do (while [ ! -e $D/stopload ]; do sha 32; done) & done
	mark scroll_loaded; scroll 5
	mark end
	touch $D/stopload
	input keyevent HOME
}

gpu() {
	input keyevent HOME; sleep 1
	chmod 755 $D/gpubench
	$D/gpubench 5 20
}

cpu() {
	input keyevent HOME; sleep 1
	for i in 1 2 3; do t=$(now); sha 512; echo "CPU single 512 $(since $t)"; done
	s=$(now)
	while [ "$(since $s)" -lt 35000 ]; do
		t=$(now); sha8 384; echo "CPU eight 3072 $(since $t)"
	done
	for c in /sys/class/thermal/cooling_device*; do
		echo "COOLING $(cat $c/type) $(cat $c/cur_state) $(cat $c/max_state)"
	done
}

rm -f $D/stop $D/stopload
trap 'touch $D/stop $D/stopload' EXIT INT TERM HUP
sampler &
$1
touch $D/stop $D/stopload
wait
