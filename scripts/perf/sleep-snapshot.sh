#!/system/bin/sh
# Runs on the phone as root: prints the sleep, power and wakeup counters.
# Take one before and one after a night, then compare them:
#   adb shell sh < scripts/perf/sleep-snapshot.sh > start.txt
date; uname -a; cat /proc/uptime
echo "boot_id $(cat /proc/sys/kernel/random/boot_id)"
echo "usb $(cat /sys/bus/platform/devices/7000000.usb/power/control)"
echo "wifi $(settings get global wifi_on) bt $(settings get global bluetooth_on) airplane $(settings get global airplane_mode_on) adb_wifi $(settings get global adb_wifi_enabled)"
for f in status capacity charge_counter current_now voltage_now temp charge_full; do
	echo "$f $(cat /sys/class/power_supply/battery/$f 2>/dev/null)"
done
grep -H . /sys/power/suspend_stats/* 2>/dev/null
cd /sys/kernel/debug || exit 1
# Counters tick at 19.2 MHz
grep -E "Count|Votes|Duration" qcom_stats/*
grep -H . qcom_rpm_master_stats/*
echo "ipa_clk enabled $(cat clk/ipa_clk/clk_enable_count) rate $(cat clk/ipa_clk/clk_rate)"
cat wakeup_sources /proc/interrupts
