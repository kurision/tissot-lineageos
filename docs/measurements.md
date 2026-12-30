# Measurements

Results from my phone, for comparing builds of the [mainline port](mainline.md).
Yours may differ. The first set was taken on 28 and 29 December 2026 with Linux 7.4 and LineageOS 24.

Unless a row says otherwise: phone on USB, one run or a few, so differences of
a few percent mean nothing. "Late" is the share of frames that missed their
deadline.

## Baseline before ROM 7.4x (ROM 7.4v)

### Storage (HCG8a4 eMMC, HS400 at 192 MHz, no command queue)

`scripts/perf/src/storage-parallel.c` reads the raw device with O_DIRECT for
1.5 s per row:

| Random read | 1 thread | 4 threads | 16 threads |
|---|---|---|---|
| 4 KiB, per second | 5,413 | 4,535 | 4,357 |
| 128 KiB, MB/s | 138 | 220 | 171 |

16 KiB: about 4,000 per second (65 MB/s).

`storage-latency.c`, 4 KiB, one thread, 3 s per row, in the order measured:

| | per second | median | 99 % | longest |
|---|---|---|---|---|
| CPU 0 free, interrupts on CPU 0 | 5,891 | 141 us | 375 us | 35.2 ms |
| CPU 0 busy, interrupts on CPU 0 | 6,686 | 132 us | 264 us | 11.4 ms |
| CPU 0 busy, storage on CPU 4, GPU on CPU 5 | 6,699 | 126 us | 299 us | 7.2 ms |
| CPU 0 free, storage on CPU 4, GPU on CPU 5 | 5,575 | 148 us | 401 us | 16.3 ms |

Moving the interrupts gives no clear gain, so they stay where they are.

| Sequential | MB/s |
|---|---|
| raw read | 188 |
| read through /data (encrypted) | 124 |
| write through /data (encrypted) | 142 |

### Settings in force at that time

| Setting | Value |
|---|---|
| storage autosuspend | 50 ms |
| GPU minimum clock | 19.2 MHz, 510 on touch, 650 for 2 s at app launch |
| `vm.page-cluster` / swappiness | 3 / 100 |
| zram | 1.8 GB lz4; 732 MB held in 239 MB at the time |
| MGLRU / anonymous mTHP | 0x0001 / never |
| USAP pool, cgroup favordynmods | off |
| CPU clock during boot | schedutil |

### CPU

- 652.8 to 2112 MHz. The PLL stops at 2.11 GHz whatever is asked (cycle
  counter, wall time and the hardware clock meter agree).
- A fixed job: 1.80 s at 1805 MHz, 1.62 s at 2016, 1.54 s at 2112 and at
  every higher request.
- Home screen on and idle, 5 s: about half of the time at 2112 MHz (cause not
  known). Screen off: 94 % at 652.8 MHz, none at 2112.

### GPU (Adreno 506, 725 MHz)

| Test | Result |
|---|---|
| multiply-add shader, Vulkan and OpenGL | 27-29 GFLOPS, same for both |
| texture test, normal / tiled textures | 580 / 1,960 Mtexel/s |

How long an app waits for its frame next to heavy Vulkan compute (20 command
buffers of about 108 ms, `gpu-app-wait.c`, longest wait):

| Driver | Longest wait |
|---|---|
| ROM 7.4v and 7.4w | 2,140 ms |
| one submit per command buffer | 910 ms |
| the same, compute on the lowest ring | 153-185 ms |
| one command buffer with many dispatches | 2,155 ms, not solved |
| idle GPU, for comparison | 2-3 ms |

Vulkan conformance (dEQP-VK samples): 1,763 + 15,256 + 193 + 102 passed, none
failed, one harmless quality warning.

### Smoothness

| Late frames | 7.4d | 7.4e | 7.4g | 7.4p (portrait) |
|---|---|---|---|---|
| Settings scroll | 13 % | 9 % | 4 % | 1.5 % |
| App drawer | 44 % | 15 % | 10-15 % | 9-12 % |
| Notification shade | 24-40 % | 10 % | 7-10 % | 6-10 % |

A Flutter (Impeller) app: 9 fps, then 35, 40 and 60 fps in ROM 7.4n.

### Video and screen mirroring

| 1080p mirror, delay on the phone | Delay | Per frame |
|---|---|---|
| 7.4s, H.264 | 484-511 ms | 31-33 ms |
| 7.4t, H.264 | 52-60 ms, some runs 175-370 | about 21 ms |
| 7.4u, H.264 / H.265 | 44.1-44.8 / 42.9 ms | 17-18 ms |
| 7.4v, H.264 / H.265 | 42.6-46.9 / 42.1 ms | 17-18 ms |

Camera recording 1080p, H.264 and H.265: 30.00 and 59.99 fps, no missed frame,
no decode error.

### Boot and security log

| | 7.4r | 7.4s |
|---|---|---|
| zygote starts | 36.8 s | 22.4-25.0 s |
| boot completed | | 47.9 s (first start 56.5 s) |

`mount_all --late` takes 7-9 s of it. SELinux refusals after a fresh start:
7.4u 848 lines of 54 kinds, 7.4v 86 of 18.

## Measured by others, not on this phone

From [tsv-lineage](https://github.com/salaman/tsv-lineage) on a Lenovo
ThinkSmart View (same chip family). These are what the changes in 7.4x should
be compared with.

| Change | Before | After |
|---|---|---|
| command queue, 4 KiB random reads at depth 8 | 4,392/s | 13,401/s |
| command queue, app start | | unchanged |
| storage autosuspend 1000 ms, first read after 100 ms | 18.2 ms | 1.1-1.4 ms |
| GPU minimum 400 MHz, late frames opening Settings | 123 of 888 | 69 of 892 |
| the same, first scroll | 40 of 1,035 | 0 of 1,052 |
| idle latency limit at launch, Settings | 955 ms | 873-878 ms |
| USAP pool, empty app | about 289 ms | about 271 ms |
| favordynmods, Settings | about 863 ms | about 843 ms |
| top CPU clock during boot, launcher visible | 27.3 s | 25.5 s |

## How to repeat

Build a test and run it as root:

```sh
CC=$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin/aarch64-linux-android35-clang
$CC -O2 -o storage-parallel scripts/perf/src/storage-parallel.c
adb push storage-parallel /data/local/tmp/
adb shell /data/local/tmp/storage-parallel /dev/block/mmcblk0
```

The storage tests only read. `scripts/perf/quick-bench.sh` measures scrolling,
app start and the GPU, in portrait. Let the phone settle for a few minutes
after a restart: the first runs are always slower.

## Vibration (ROM 7.4w, 29 December 2026)

Motor with a rotating mass, measured with the phone's accelerometer at 1600 Hz
while the driver plays a rumble. Peak is the
highest 5 ms average, start is the time to half of the peak.

| Magnitude (of 65535) | Drive voltage | 60 ms: peak | 170 ms: peak, start |
|---|---|---|---|
| 8,000 | 1.2 V | 0.26 m/s2 | |
| 13,900 | 2.0 V, the stock limit | | 1.5 m/s2, 50 ms |
| 16,000 | 2.3 V | 1.35 m/s2 | |
| 18,900 | 2.6 V | | 4.3 m/s2, 50 ms |
| 25,000 | 3.5 V | 4.1 m/s2 | |
| 43,000 | 3.6 V (capped) | 3.8 m/s2 | |
| 65,535 | 3.6 V (capped) | 3.6 m/s2 | 5.9 m/s2, 35 ms |

At 43,000: 10 ms gives 0.5, 15 ms 0.9 and 30 ms 3.9 m/s2. At the stock 2.0 V,
30 ms gives 0.36.

### New driver (ROM 7.4y, 30 December 2026)

2.0 V limit, start push of up to 3.6 V for 15 ms, 30 ms brake. Full magnitude:

| Length | Peak | |
|---|---|---|
| 8-10 ms | 0.4 m/s2 | |
| 12 ms | 0.7 m/s2 | |
| 15 ms | 0.9 m/s2 | |
| 20 ms | 1.2 m/s2 | |
| 60 ms | 1.4 m/s2 | half of the peak after 20 ms, quiet 10 ms after the end |
| 170 ms | 1.4 m/s2 | was 5.9 m/s2 at 3.6 V |

At 55-70 % of the magnitude the motor does not turn (0.2-0.3 m/s2, the noise is
0.1-0.2). 80 % gives 0.6 at 15 ms and 1.0 at 100 ms.

## SurfaceFlinger durations (ROM 7.4w, 29 December 2026)

`debug.sf.*.sf.duration` / `app.duration`, framework restarted for each round,
`quick-bench.sh ui`, order as listed. Late frames are the mean of three runs.

| SF / app duration | app drawer | shade | missed frames in SF | SF late on the GPU |
|---|---|---|---|---|
| default (15.7 / 16.7 ms) | 6.6 % | 10.2 % | 21 | 7 |
| 10.5 / 16.6 ms | 4.0 % | 10.5 % | 26 | 26 |
| 15.6 / 16.6 ms | 5.6 % | 8.1 % | 11 | 4 |
| default again | 6.9 % | 6.0 % | 11 | 5 |
| 10.5 / 16.6 ms again | 5.4 % | 8.1 % | 28 | 25 |

A shorter SF duration takes about 5 ms off the frame latency, but the GPU then
misses the deadline of the composition more often. The default stays. The shade
differs by up to 4 points between two rounds with the same setting.

## ROM 7.4x compared with 7.4w and 7.4v (30 December 2026)

New in 7.4x: eMMC command queue, `vm.page-cluster=0`, three pre-forked app
processes, a 2112 MHz limit after the first 40 s of a start.

| Measurement | Before | 7.4x |
| --- | --- | --- |
| Random 4K reads, 16 at once | 4,357/s | 27,300/s |
| Random 4K reads, 4 at once | 4,535/s | 15,100-17,000/s |
| Random 4K reads, one at a time | 5,413-5,891/s | 4,530-5,710/s |
| of these: median / 99 % / longest | 141 us / 375 us / 7-35 ms | 182-202 us / 338-384 us / 0.5-0.9 ms |
| Random 16K reads, 16 at once | 65 MB/s | 231 MB/s |
| Random 128K reads, 1 / 4 / 16 at once | 138 / 220 / 171 MB/s | 113-124 / 245-258 / 294 MB/s |
| Start until `sys.boot_completed` | - | 48.3 s (7.4y: 36.8 s) |
| zygote starts | 22.4-25.0 s | 23.6 s (7.4y: 14.9 s) |
| Settings scroll, late frames (p50 / p99) | 0 % (21 ms) | 1.0-1.5 % (10 / 28-32 ms) |
| App drawer, late frames | 5-8 % | 4.4-6.2 % |
| Notification shade, late frames | 5-11 % | 6.6-7.8 % |
| Settings / Clock, start after force-stop | - | 732-740 / 727-791 ms |

One request on its own takes about 50 us longer through the queue, but the long
waits are gone. The first run, during the merge after an update, showed lower
values for 4 at once (7,665/s): measure only when `snapshotctl dump` says
`Update state: none`.

Storage integrity with the command queue: 3 rounds of 1 serial and 6 parallel
write-and-compare jobs and 8 idle periods, no difference and no kernel error.

Scheduler `none` against `mq-deadline`, four cold app starts from storage,
three rounds each: 2.56-2.60 s against 2.60-2.72 s in total. That is within the
spread, so `mq-deadline` stays.

Idle home screen, 15 s: 99.5 % of the CPU time unused. The high clock shown at
idle is the last one set before the cores powered down.

## ROM 7.5b: shared storage and screen (30 December 2026)

New since 7.4z: FUSE passthrough, so that apps reach files in shared storage
(`/sdcard`) without a detour through MediaProvider, and a display driver fix.
Same ROM (7.5a) with `persist.sys.fuse.passthrough.enable` off and on, 200 MB
file, 4 KB random reads one at a time, median of three:

| Shared storage | Off | On | `/data` directly |
| --- | ---: | ---: | ---: |
| Read a large file | 144 MB/s | 197 MB/s | 196-197 MB/s |
| Random 4 KB reads | 914/s | 2,641/s | 2,793-3,443/s |
| Read 200 files of 100 kB | 1,112 ms | 828 ms | 467-472 ms |
| Write 200 files of 100 kB | 701 ms | 517 ms | 56-63 ms |
| Write a large file | 172 MB/s | 157 MB/s | 156-159 MB/s |

`shared-storage-test.c` reported 1 to 8 mixed reads in about 1,800 per reader on
7.5b, in 11 of 12 readers, and none in one run on `/data`: the read met a write to
the same 4 KB and returned part old, part new data. All other checks passed. A
longer test showed that this is not specific to shared storage: about 2 in 10,000
on `/data` as well. None of 12.5 million reads through shared storage was older
than the last finished write. The program now counts mixed reads apart from
failures.

Switching the screen on waited twice for 50 ms ("vblank timeout"); now never.

| Start and screen | 7.4z | 7.5b |
| --- | --- | --- |
| Start until `sys.boot_completed` | - | 38.4 s |
| Settings scroll, late frames | 0.5-1.8 % | 1.0-1.5 % |
| App drawer, late frames | 3.4-7.7 % | 2.6-4.4 % |
| Notification shade, late frames | 6.3-8.7 % | 4.4-8.0 % |

Infrared signals on 7.4z: 0.9997 to 1.0031 of the requested length, read from
the time the controller takes. Not tested with a receiver.

## Frame timing, ROM 7.5c (30 December 2026)

By default apps get 16.7 ms and SurfaceFlinger 15.7 ms for a frame. "New" is
20.5 and 10.5 ms, 16.5 and 16 ms while windows open, and 19 and 13.5 ms while
the GPU composes (`debug.sf.*.duration`). Set on ROM 7.5b, two runs each, late
frames; the two columns were measured in different rounds:

| Test | Default | New |
| --- | ---: | ---: |
| App drawer | 6.6 % | 2.9 % |
| Settings scroll | 0.65 % | 0 % |
| Notification shade | 5.8 % | 5.7 % |
| Notification shade, by finger | 18.1 % | 19.6 % |

Only the app drawer differs by more than the runs do. A screen
recording of about 30 fps plays the same with both: 46 to 49 of 54 steps last two
refreshes, 5 or 6 last longer.

ROM 7.5c, one round: app drawer 2.6 %, Settings 0 %, shade 5.5 %, shade by finger
17.8 %. `sys.boot_completed` after 42.2 s on the first start after the update.

The GPU clock does not limit the shade: about 34 late frames per run at 400 to
725 MHz and at a fixed 725 MHz. The first frame of a swipe is the slow one, about
35 ms, 13 ms of it on SystemUI's main thread.

About half of the late frames of a swipe by finger belong to the status bar
window, which fades its icons below the shade. The shade alone has 11.3 % late
frames, and 9.8 % with the icons hidden, so without the fade; the total delay
stays the same (1,254 and 1,249 ms in 72 swipes). Removing the fade would improve
the number, not the shade. What remains is mostly the first frame of each swipe.
