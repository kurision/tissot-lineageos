#!/system/bin/sh
# Runs on the phone as root, without tracing (perfetto's gfx events can hang the
# mainline GPU stack). Usage: quick-bench.sh ui|start|gpu|app PACKAGE
P=/data/local/tmp/perf; F=/sys/devices/system/cpu/cpufreq/policy0/stats/time_in_state
gfx() { dumpsys gfxinfo $1 | awk -F': ' '/Total frames rendered/{f=$2} /^Janky frames:/{j=$2} /^50th percentile/{a=$2} /^90th percentile/{b=$2} /^95th percentile/{c=$2} /^99th percentile/{d=$2} END{printf "frames %s janky %s p50 %s p90 %s p95 %s p99 %s\n",f,j,a,b,c,d}'; }
up() { input swipe 540 1500 540 500 180; sleep 0.45; input swipe 540 500 540 1500 180; sleep 0.45; }
input keyevent WAKEUP; mkdir -p $P
# The swipes are for portrait; in landscape they miss and the numbers are wrong.
R=$(settings get system accelerometer_rotation); U=$(settings get system user_rotation); [ "$U" = null ] && U=0
trap 'settings put system user_rotation $U; settings put system accelerometer_rotation $R' EXIT
settings put system accelerometer_rotation 0; settings put system user_rotation 0; sleep 1
case $1 in
ui)
  am force-stop com.android.settings; am start -n com.android.settings/.Settings >/dev/null; sleep 3; up
  for r in 1 2 3; do dumpsys gfxinfo com.android.settings reset >/dev/null; cat $F > $P/t; up; up; up; up; up
    echo "settings-scroll $(gfx com.android.settings) cpu $(paste $P/t - < $F | awk '{d=$4-$2;t+=d;w+=d*$1/1000}END{printf "%d MHz",w/t}')"; done
  input keyevent HOME; sleep 1; L=$(cmd package resolve-activity --brief -c android.intent.category.HOME -a android.intent.action.MAIN | tail -1 | cut -d/ -f1)
  for r in 1 2 3; do dumpsys gfxinfo $L reset >/dev/null; for i in 1 2 3; do input swipe 540 1500 540 400 150; sleep 0.9; input keyevent HOME; sleep 0.8; done; echo "app-drawer $(gfx $L)"; done
  for r in 1 2 3; do dumpsys gfxinfo com.android.systemui reset >/dev/null; for i in 1 2 3; do cmd statusbar expand-notifications; sleep 0.8; cmd statusbar collapse; sleep 0.8; done; echo "shade $(gfx com.android.systemui)"; done;;
start)
  for a in com.android.settings/.Settings com.android.deskclock/.DeskClock com.android.contacts/.activities.PeopleActivity com.android.vending/.AssetBrowserActivity; do
    for r in 1 2 3; do am force-stop ${a%%/*}; sleep 0.7; echo "start ${a%%/*} $(am start -W -n $a | awk '/TotalTime/{print $2}') ms"; done; done; input keyevent HOME;;
gpu) $P/gpubench 2>&1;;
app)
  am force-stop $2; monkey -p $2 -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1; sleep 7
  S=$(dumpsys SurfaceFlinger --list | grep "SurfaceView\[$2" | grep BLAST | tail -1); S=${S#RequestedLayerState\{}; S="${S%% parentId*}"; echo "layer $S"
  for r in 1 2 3; do dumpsys SurfaceFlinger --latency-clear; for i in 1 2 3; do up; done; dumpsys SurfaceFlinger --latency "$S" | awk 'NR>1&&$2>0&&$2<9e18{if(!a)a=$2;b=$2;n++}END{if(n>1)printf "presented %d frames %.1f fps\n",n,(n-1)*1e9/(b-a); else print "no frames"}'; done; input keyevent HOME;;
esac
