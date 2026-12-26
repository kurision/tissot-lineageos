#!/system/bin/sh
# Runs on the phone. Called by perf-ab.sh; usage: perf-ab-device.sh SETTING mid|load|anim
# Changes one setting, runs a short UI test, then puts the setting back.
D=/data/local/tmp/perf-ab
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
scroll() {
	for i in $(seq $1); do
		for y in "1500 540 500" "1500 540 500" "500 540 1500" "500 540 1500"; do
			input swipe 540 $y 120; sleep 0.35
		done
	done
}
G=/sys/class/kgsl/kgsl-3d0; C=/sys/devices/system/cpu
B=/sys/class/devfreq/soc:qcom,cpu-cpu-ddr-bw
quick() {
	input keyevent HOME
	if [ "$W" = load ]; then
		am start -W -n com.android.settings/.Settings >/dev/null 2>&1; sleep 1
		input swipe 540 1400 540 1000 300; sleep 0.8
		rm -f $D/stopload
		for i in 1 2 3 4 5 6 7 8; do
			sh -c "echo \$\$ > /dev/cpuctl/background/cgroup.procs; echo \$\$ > /dev/cpuset/background/cgroup.procs; while [ ! -e $D/stopload ]; do dd if=/dev/zero bs=1048576 count=32 2>/dev/null | sha256sum >/dev/null; done" &
		done
		sleep 1
		echo "INBG $(wc -l < /dev/cpuset/background/cgroup.procs)"
		mark scroll_mid
		for i in 1 2 3 4 5 6 7 8; do
			input swipe 540 1300 540 1000 150; sleep 0.35
			input swipe 540 1000 540 1300 150; sleep 0.35
		done
		mark end; touch $D/stopload
	elif [ "$W" = mid ]; then
		am start -W -n com.android.settings/.Settings >/dev/null 2>&1; sleep 1
		input swipe 540 1400 540 1000 300; sleep 0.8
		mark scroll_mid
		for i in 1 2 3 4 5 6 7 8; do
			input swipe 540 1300 540 1000 150; sleep 0.35
			input swipe 540 1000 540 1300 150; sleep 0.35
		done
		mark scroll; scroll 4
	else
		am start -W -n com.android.settings/.Settings >/dev/null 2>&1; sleep 1
		mark shade
		for i in 1 2 3 4 5; do cmd statusbar expand-notifications; sleep 0.7; cmd statusbar collapse; sleep 0.6; done
		mark home_switch
		for i in 1 2 3 4 5; do input keyevent HOME; sleep 0.8; am start -n com.android.settings/.Settings >/dev/null 2>&1; sleep 0.8; done
		input keyevent HOME; sleep 0.8; input swipe 540 1450 540 500 150; sleep 1
		mark drawer_scroll
		for i in 1 2 3 4 5; do for y in "1500 540 950" "1500 540 950" "950 540 1400"; do input swipe 540 $y 150; sleep 0.35; done; done
	fi
	mark end
	input keyevent HOME
}
W=${2:-anim};
sh0=$(cat /dev/cpuctl/background/cpu.shares); cs0=$(cat /dev/cpuset/background/cpus)
bl0=$(settings get global disable_window_blurs)
g0=$(cat $G/min_pwrlevel); c0=$(cat $C/cpu0/cpufreq/scaling_governor); b0=$(cat $B/min_freq 2>/dev/null)
restore() { touch $D/stopload; echo $sh0 > /dev/cpuctl/background/cpu.shares; echo $cs0 > /dev/cpuset/background/cpus; if [ "$bl0" = null ]; then settings delete global disable_window_blurs >/dev/null; else settings put global disable_window_blurs $bl0; fi; echo $g0 > $G/min_pwrlevel; for c in 0 4; do echo $c0 > $C/cpu$c/cpufreq/scaling_governor; done; [ -n "$b0" ] && echo $b0 > $B/min_freq; }
trap 'restore; touch $D/stop' EXIT INT TERM HUP
case $1 in
	base) ;;
	gpu725) echo 0 > $G/min_pwrlevel ;;
	gpu510) echo 3 > $G/min_pwrlevel ;;
	cpumax) for c in 0 4; do echo performance > $C/cpu$c/cpufreq/scaling_governor; done ;;
	ddrmax) cat $B/max_freq > $B/min_freq ;;
	shares) echo 102 > /dev/cpuctl/background/cpu.shares ;;
	bg4) echo 0-3 > /dev/cpuset/background/cpus ;;
	bg8) echo 0-7 > /dev/cpuset/background/cpus ;;
	bg4shares) echo 102 > /dev/cpuctl/background/cpu.shares; echo 0-3 > /dev/cpuset/background/cpus ;;
	noblur) settings put global disable_window_blurs 1 ;;
	both) echo 0 > $G/min_pwrlevel; for c in 0 4; do echo performance > $C/cpu$c/cpufreq/scaling_governor; done ;;
	*) echo "unknown setting $1" >&2; exit 2 ;;
esac
echo "SET bg=$(cat /dev/cpuctl/background/cpu.shares):$(cat /dev/cpuset/background/cpus) min_pwrlevel=$(cat $G/min_pwrlevel) gov=$(cat $C/cpu0/cpufreq/scaling_governor) ddr=$(cat $B/min_freq 2>&1)"
rm -f $D/stop; sampler & quick; touch $D/stop; wait; restore
echo "RESTORED bg=$(cat /dev/cpuctl/background/cpu.shares):$(cat /dev/cpuset/background/cpus) blur=$(settings get global disable_window_blurs) min_pwrlevel=$(cat $G/min_pwrlevel) gov=$(cat $C/cpu0/cpufreq/scaling_governor)/$(cat $C/cpu4/cpufreq/scaling_governor)"
