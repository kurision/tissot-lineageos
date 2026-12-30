# LineageOS 24 on the Xiaomi Mi A1 (tissot) with Linux 6.18

LineageOS 24.0 (Android 17) for the Xiaomi Mi A1, running the
[android17-6.18 port kernel](https://github.com/kurision/tissot-kernel-port)
instead of the 4.9/4.19 vendor kernels. The phone uses dynamic partitions
with Virtual A/B compression, so updates install in the background to the
other slot.

This repository holds everything outside the device trees: build guide,
partition tool, patches for other projects, the scripts I use, and my
development log. The device-specific changes themselves are in the
device-tree and kernel repositories, with a commit message explaining each
one.

**Status (2026-12-02):** the port works. It boots to the home screen with
release-signed builds; OTAs from Settings → Updater → Local update install
and merge in both slot directions. SELinux is still permissive while the
last denials are fixed.

**Root:** the kernel is built with [KernelSU-Next](https://github.com/KernelSU-Next/KernelSU-Next)
(in `drivers/kernelsu`, `CONFIG_KSU=y`), so root needs no patched boot
image. Install the KernelSU-Next manager app to grant it; see
[docs/install.md](docs/install.md#root). Builds are userdebug, so
`adb root` works as well.

**Next: mainline Linux.** I'm also moving the phone to upstream Linux 7.4 with
open graphics, video and camera drivers. It scrolls smoothly and enforces
SELinux, but it is experimental and has no download yet. See
[docs/mainline.md](docs/mainline.md) for what works, what I fixed and how fast
it is.

## Start here

| You want to | Read |
|---|---|
| **Install the ROM on your phone** | [docs/install.md](docs/install.md) |
| **See what works, what's broken and what was fixed** | [docs/bugs.md](docs/bugs.md) |
| Track ported drivers, HALs, features, and backports | [docs/porting.md](docs/porting.md) |
| Build the ROM | [docs/building.md](docs/building.md) |
| Repartition your phone for it (required) | [docs/dynamic-partitions.md](docs/dynamic-partitions.md), then [partition-tool/](partition-tool/README.md) |
| See the mainline Linux 7.4 port: status, fixes, performance | [docs/mainline.md](docs/mainline.md) |
| Compare its performance between builds | [docs/measurements.md](docs/measurements.md) |
| Go back to stock, Treble, 4 GB or reclaim layout | [partition-tool/](partition-tool/README.md) |
| Download the partition zips and the 6.18 OrangeFox | [Releases](https://github.com/kurision/tissot-lineageos/releases/latest) |
| Follow how I went at it, bug by bug and step by step | [LOG.md](LOG.md) |
| See how the port's runtime fixes became device-tree changes | [docs/integration-plan.md](docs/integration-plan.md) |

## Disclaimer

```
/*
 * Your warranty is now void. (It's a 2017 phone. It was void anyway.)
 *
 * I am not responsible for bricked devices, dead SD cards, lost IMEIs,
 * thermonuclear war, or you getting fired because the alarm app failed.
 * Please do some research if you have any concerns about features
 * included in this ROM before flashing it! YOU are choosing to make
 * these modifications, and if you point the finger at me for messing
 * up your device, I will laugh at you. Ha ha.
 */
```

In plain words:

- The partition tool **rewrites your GPT and wipes `userdata`**. Back up
  everything first (the guide shows how), especially `persist`, `modemst1`,
  `modemst2` and `fsg`: lose those and your IMEI and MACs go with them.
- Keep a working fastboot and recovery. A mistake can leave you needing
  EDL, and EDL is not a fun weekend.
- This runs a kernel that Xiaomi never shipped, on a phone Xiaomi forgot
  about years ago. Some things work better than stock, some don't work yet.
  SELinux is still permissive.
- "It worked on my phone" is the only guarantee here.
- Bug reports with logs (`adb logcat`, `dmesg`) are welcome. "Doesn't
  work, fix it" without logs gets the same treatment as an unsigned zip.

## Repository layout

| Path | What |
|---|---|
| [`docs/building.md`](docs/building.md) | Sync, patches, kernel staging, build, install, SELinux status |
| [`docs/dynamic-partitions.md`](docs/dynamic-partitions.md) | From the stock GPT to `super` + Virtual A/B: partition maps, every tree change, flashing steps, OTA test |
| [`docs/integration-plan.md`](docs/integration-plan.md) | Every runtime change the port's diagnostic `/init` made, and where it went in the device tree |
| [`docs/mainline.md`](docs/mainline.md) | The experimental build on mainline Linux 7.4 |
| [`partition-tool/`](partition-tool/README.md) | Recovery zips that convert the GPT between any two known layouts, tested on disk images |
| [`local_manifests/tissot.xml`](local_manifests/tissot.xml) | repo manifest for the device, vendor, hardware and kernel trees |
| [`patches/`](patches) | Changes to LineageOS/AOSP projects that aren't in the device trees (apply after `repo sync`) |
| [`scripts/`](scripts) | Kernel staging, timed build probes, tree pruning |
| [`LOG.md`](LOG.md) | My development log, oldest first: each bug, what I tried, what the evidence showed, and the prompt I gave the AI assistant next |
| [`extras/zram-recomp/`](extras/zram-recomp/README.md) | Optional zram idle-page zstd recompression, not part of the ROM |

## Related repositories

| Repository | Branch | Role |
|---|---|---|
| [kurision/tissot-kernel-port](https://github.com/kurision/tissot-kernel-port) | `6.18-lts` | the kernel (ACK android17-6.18 + MSM8953 support) |
| [kurision/device_xiaomi_tissot](https://github.com/kurision/device_xiaomi_tissot) | `lineageos-24-dynpart` | device tree |
| [kurision/device_xiaomi_msm8953-common](https://github.com/kurision/device_xiaomi_msm8953-common) | `lineageos-24-dynpart` | common device tree and SELinux policy |
| [kurision/vendor_xiaomi_msm8953-common](https://github.com/kurision/vendor_xiaomi_msm8953-common) | `lineageos-24` | vendor blobs (with a netmgrd fix for 6.x) |
| [kurision/android_external_mesa](https://github.com/kurision/android_external_mesa/tree/tissot-mesa-26.3.3) | `tissot-mesa-26.3.3` | mainline: GPU driver |
| [kurision/linux](https://github.com/kurision/linux/tree/tissot-7.4) | `tissot-7.4` | mainline: kernel; the [full list](docs/mainline.md#source-code) has the other trees |
| [kurision/android_external_minigbm-upstream](https://github.com/kurision/android_external_minigbm-upstream/tree/tissot-mainline) | `tissot-mainline` | mainline: graphics buffers |
| [kurision/android_external_drm_hwcomposer-upstream](https://github.com/kurision/android_external_drm_hwcomposer-upstream/tree/tissot-mainline) | `tissot-mainline` | mainline: display composition |

The `lineageos-24` device-tree branches are the earlier non-super builds,
for phones still on the old layout. The device trees and vendor blobs
started from [Evolution-X-Devices](https://github.com/Evolution-X-Devices).

## Scripts

| Script | Use |
|---|---|
| `scripts/stage-kernel.sh <run> [tree]` | Copy a finished kernel build (image, modules in load order, ramdisk firmware) into `device/xiaomi/tissot-kernel/`. `KERNEL_REPO=`, `FIRMWARE_DIR=` or `FIRMWARE_IMAGE=` |
| `scripts/build-probe.sh [target] [variant]` | Timed build of one target with memory-pressure sampling into `logs/`. `LOS=`, `JOBS=`, `CCACHE_DIR=`, `SOONG_BUILD_GOGC=` |
| `scripts/prune-tree.sh apply\|undo\|status` | Hide directories tissot never builds from Soong, to cut analysis memory |
| `scripts/build-tissot.sh mainline-rom` | Build the mainline ROM with its kernel |
| `scripts/build-mesa-fast.sh OUT.so` | Rebuild only changed Mesa files, for quick driver tests |
| `scripts/perf/quick-bench.sh ui\|start\|gpu\|app` | Measure late frames, app starts and GPU speed (runs on the phone as root) |
| `partition-tool/build.sh` | Build the GPT conversion zips into `partition-tool/out/` |
| `partition-tool/test/run_matrix.sh` | Test every layout pair on disk images |

## What isn't here

- Build logs and boot captures (`logs/`, about 120 MB). `LOG.md` quotes
  the parts that matter.
- Images, zips and partition backups: they are device-specific and some
  hold per-device data (`persist`, `modemst`, IMEI).
- Signing keys.
- Vendor firmware. You copy it from your own phone (see the build guide).
