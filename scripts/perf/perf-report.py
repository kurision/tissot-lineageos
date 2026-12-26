#!/usr/bin/env python3
"""Summarise one perf-bench.sh result directory. See perf-bench.sh."""
import collections, csv, io, os, re, statistics as st, subprocess, sys

d, tp = sys.argv[1], sys.argv[2]


def lines(name):
    path = os.path.join(d, name + ".txt")
    return [l.split() for l in open(path)] if os.path.exists(path) else []


def clocks(rows):
    s = [r for r in rows if r and r[0] == "SAMPLE" and len(r) == 9]
    if s:
        print("  CPU cap: lowest %d MHz | GPU clock: top %d MHz | hottest sensor: %.1f C" % (
            min(min(int(r[4]), int(r[5])) for r in s) // 1000,
            max(int(r[7]) for r in s) // 1000000, max(int(r[8]) for r in s) / 1000))


rows = lines("start")
if rows:
    print("App start, ms (cold: median of 5, warm: median of 3)")
    t = collections.OrderedDict()
    for r in rows:
        if r and r[0] == "START":
            t.setdefault(r[1], {"cold": [], "warm": []})
            if len(r) == 4:
                t[r[1]][r[2]].append(int(r[3]))
    for p, v in t.items():
        c, w = v["cold"], v["warm"]
        print("  %-32s cold %5s (%s-%s)  warm %5s" % (
            p, int(st.median(c)) if c else "-", min(c, default="-"), max(c, default="-"),
            int(st.median(w)) if w else "-"))
    clocks(rows)

rows = lines("ui")
if rows:
    marks = [(r[1], float(r[2])) for r in rows if r and r[0] == "MARK"]
    q = """SELECT f.ts, f.dur, coalesce(f.layer_name,'') layer, coalesce(p.name,'') proc,
      f.jank_type, f.present_type, f.display_frame_token tok
      FROM actual_frame_timeline_slice f LEFT JOIN process p USING(upid) WHERE f.dur>0;"""
    qf = os.path.join(d, "q.sql")
    open(qf, "w").write(q)
    r = subprocess.run([tp, "-q", qf, os.path.join(d, "ui.pftrace")], capture_output=True, text=True)
    os.unlink(qf)
    fr = [x for x in csv.DictReader(io.StringIO(r.stdout[r.stdout.index('"ts"'):]))]
    main = {"scroll": "com.android.settings", "scroll_ends": "com.android.settings",
            "scroll_mid": "com.android.settings",
            "scroll_loaded": "com.android.settings",
            "drawer_scroll": "com.android.launcher3", "drawer_open_close": "com.android.launcher3",
            "shade": "com.android.systemui", "home_switch": "", "recents": ""}
    # A stutter is a gap of a missed refresh or more that ends in a late frame.
    # Other gaps are not counted: between swipes, or before the finger moves,
    # the app has nothing to draw and asks for no frame.
    print("UI smoothness (60 Hz screen)")
    print("  %-18s %6s %9s %8s %8s %9s" % (
        "test", "frames", "stutters", "share", "longest", "smooth fps"))
    for (name, a), (_, b) in zip(marks, marks[1:]):
        if name not in main:
            continue
        # Windows only (VRI): animation leashes would count a frame twice
        sel = [f for f in fr if a <= int(f["ts"]) / 1e9 < b and "VRI-" in f["layer"]
               and f["present_type"] != "Dropped Frame"
               and (not main[name] or f["proc"] == main[name] or main[name] + "/" in f["layer"])]
        by = {}
        for f in sel:
            e = int(f["ts"]) + int(f["dur"])
            late = "Deadline Missed" in f["jank_type"] or "Display HAL" in f["jank_type"]
            old = by.get(f["tok"], (0, False, 0))
            by[f["tok"]] = (max(old[0], e), old[1] or late, max(old[2], int(f["dur"]) / 1e6))
        t = sorted(by.values())
        gaps = [((y[0] - x[0]) / 1e6, y[1], y[2]) for x, y in zip(t, t[1:])]
        # A gap longer than the late frame itself includes a pause
        gaps = [(min(g, max(dur, 17)), l) for g, l, dur in gaps if g < 25 or l]
        if not gaps:
            print("  %-18s no frames" % name)
            continue
        bad = [g for g, l in gaps if g >= 25 and l]
        n = len(gaps)
        print("  %-18s %6d %9d %7.1f%% %6.0fms %9.1f" % (
            name, n, len(bad), 100 * len(bad) / n, max(bad, default=0),
            60 * n / sum(max(1, round(g / 16.667)) for g, _ in gaps)))
    for r in rows:
        if r and r[0] == "DRAWER":
            print("  app drawer after the scroll test:", " ".join(r[1:]))
    clocks(rows)

rows = lines("cpu")
if rows:
    one = [512000 / int(r[3]) for r in rows if r[:2] == ["CPU", "single"]]
    all8 = [3072000 / int(r[3]) for r in rows if r[:2] == ["CPU", "eight"]]
    print("CPU, SHA-256 throughput")
    if not one or not all8 or st.median(one) > 5000:
        print("  FAILED: implausible speed, the test did not run properly")
    else:
        print("  one core   %5.0f MB/s" % st.median(one))
        k = max(1, len(all8) // 4)
        a, b = st.median(all8[:k]), st.median(all8[-k:])
        print("  all cores  %5.0f MB/s at the start, %.0f at the end (%+.0f%%)" % (a, b, 100 * (b / a - 1)))
    clocks(rows)

rows = lines("gpu")
if rows:
    print("GPU, 1080x1920 off-screen")
    sus = []
    for r in rows:
        if r and r[0] == "GPU" and r[1] == "sustained_shader":
            sus.append(float(r[2]))
        elif r and r[0] == "GPU" and len(r) >= 6 and r[3] == "fps":
            print("  %-10s %6.1f fps  %7s %s" % (r[1], float(r[2]), r[4], r[5]))
        elif r and r[0] == "GPU" and "FAILED" in r:
            print("  ", *r)
    if sus:
        print("  sustained  %6.1f -> %.1f fps" % (sus[0], sus[-1]))
    clocks(rows)
