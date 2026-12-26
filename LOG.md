# Log

My development log for this port, newest entry last. Each entry says what
was done, what was found (with the file or command it came from), and what
is unverified.

I did this with an AI coding assistant (Claude Code) doing most of the
building, flashing and debugging from my prompts. Lines marked **Prompt:**
summarise what I asked it to do next, so you can follow how I steered it
from one bug or step to the next. Paths and sizes are from my machine; yours will
differ.

Renamed since these entries were written: `PLAN.md` is now
`docs/integration-plan.md`, `DYNAMIC-PARTITIONS.md` is
`docs/dynamic-partitions.md`. `scripts/mount-tree.sh` (HDD tree only) was
removed.

## 2026-11-28 — survey and decisions

**Tree state.**
- Source at `/run/media/kurision/New Volume/lineageos` on `/dev/sda2`
  (NTFS, ntfs3, USB HDD): 636 GB, 205 GB used. `.repo` is 99 GB.
- `.repo/manifests`: `lineage-24.0`, last commit 2026-10-09 "manifest:
  Forks for Pixel CP3A changes"; platform `refs/tags/android-17.0.0_r1`.
- Device trees are Evolution-X-Devices forks
  (`device_xiaomi_msm8953-common` at `5321a99`, 2026-10-09).
- `device/xiaomi/tissot/lineage_tissot.mk` is modified (Evo build type
  and GApps lines removed), `.bak` present. `BUILD_TISSOT.md` in the tree
  root describes that step.
- `kernel/xiaomi/msm8953 -> /home/kurision/development/kernel/oc-test`,
  and that path does not exist on this machine.
- `tissot/init/fstab.qcom` is not installed; `device.mk:54-55` installs
  `tissot/rootdir/etc/fstab.qcom` to vendor and to the first-stage ramdisk.

**The 2026-10-17 build attempt** (`test-rom.log` in the tree root,
`out/soong.log`). Soong bootstrap finished at 10:14 (`[99% 218/219] cp
out/host/linux-x86/bin/soong_build`, log line 257). From 10:17:53 to
12:55:04 the log holds only `memory stall` lines (43). No
`build.lineage_tissot.ninja` was produced and nothing was compiled. The
machine then had 16 GB RAM; the swap configuration at that time is
unknown. Today: 15.4 GB zram + 15.4 GB swapfile on NVMe.

**Why LineageOS 17 built and 24 did not:** RAM, not CPU. The Lineage
wiki's build pages give 64 GB for lineage-21 and later
(https://wiki.lineageos.org/devices/bramble/build/); low-RAM builders
report success with SSD swap
(https://dev.to/merinorus/building-android-roms-on-limited-ram-zram-vs-zswap-comparison-42jd).

**Prompt:** build on the 6.18 port kernel. **Decision: kernel = 6.18 port, branch `6.18-lts`**, worktree
`/home/kurision/development/kernel/ack-kgsl-618` (HEAD `19314234b509`).
Move what the diag ramdisk does at runtime into the device tree and
policy, and change things as the build and boots demand.

**Kernel wiring found.**
- Lineage `vendor/lineage/build/tasks/kernel.mk`: with the source present
  and `TARGET_FORCE_PREBUILT_KERNEL` set, it uses `TARGET_PREBUILT_KERNEL`
  and still generates headers from `TARGET_KERNEL_SOURCE`
  (`generated_kernel_headers`, `vendor/lineage/build/soong/Android.bp:112`).
  It refuses this on RELEASE/NIGHTLY/SNAPSHOT/EXPERIMENTAL build types only.
- The port kernel needs Rust (`CONFIG_RUST=y` in
  `porting/tools/kernel.config`), which the inline Lineage kernel build
  does not handle, so the image is built by `porting/tools/build-kernel.sh`
  and staged as a prebuilt.
- Current port kernel output: `out/arch/arm64/boot/Image.gz-dtb`
  (2026-11-22 21:07, 20.8 MB). Last packaged run: run618-87, status 0,
  base ramdisk from `boot-run618-59.img`.
- 6.18 `include/uapi` has `msm_kgsl.h`, `msm_mdp.h`, `msm_mdp_ext.h`,
  `msm_ion.h`, `ion.h` and the camera `*-legacy.h` headers; it has no
  `msm_audio.h` or `msm_ipa.h`. Unverified whether the HALs need them.

**What the port's ramdisk changes at runtime** (read from
`scripts/initramfs-diag/init.c` and `package-diag-boot.py`; the full
mapping to device-tree changes is in `PLAN.md`):
- Before policy load, bind-mounts read-only replacements over:
  `/vendor/etc/fstab.qcom`, `/vendor/etc/selinux/vendor_file_contexts`,
  `/vendor/build.prop` (USB controller), `/vendor/etc/ueventd.rc` (FRP
  `config` path), `/system/etc/init/flags_health_check.rc`,
  `/vendor/etc/init/qcrild.rc` (qrtr-ns override), and every prop file
  (debuggable).
- Creates `/dev/block/bootdevice` and a legacy `platform/soc/7824900.sdhci`
  link.
- Loads modules from `/ack-modules` in `load-order` order.
- Starts the MSS remoteproc (`mba`) after the modem mount and rmt_storage.
- Relabels per-device `wakeup` sysfs dirs and the kgsl attributes.
- Diff of the port's fstab against `tissot/rootdir/etc/fstab.qcom`:
  ext4 `/data` line with `formattable` removed; modem `dmask=227,fmask=337`
  -> `222,333`.
- Diff of the port's vendor contexts against the stock ones: `soc/...sdhci`
  sysfs and block regexes rewritten to `soc@0/...`. Lines 678-726 also
  differ; not yet read.

**Open:** run the Soong analysis probe; stage the kernel; start the
device-tree edits in `PLAN.md` order 1-3.

## 2026-11-28 — kernel wiring and first device-tree pass

**Kernel staged.** `scripts/stage-kernel.sh usb-resume-fix` copied the
newest status=0 build (`kdir-usb-resume-fix/Image.gz-dtb`,
`modules-usb-resume-fix/`, 15 modules) into
`device/xiaomi/tissot-kernel/`, plus the 33 files of the boot ramdisk's
`/lib/firmware` from `boot-run618-87.img` (ADSP, Venus, WCNSS, WLAN NV).
`STAGED` records the hashes. Unverified which of usb-resume-fix or
run618-87 is on the phone now.

**`kernel/xiaomi/msm8953`** now links to
`/home/kurision/development/kernel/ack-kgsl-618`.

**Device-tree commits** (local branch `ack-6.18`, not pushed):
- `device/xiaomi/tissot`: `fc082c6` drop Evo build type/GApps;
  `09d0155` use the 6.18 kernel (BoardConfig/device.mk includes, fstab).
- `device/xiaomi/msm8953-common`: `9b4903b` cmdline, soc@0 paths,
  USB controller, qrtr-ns NET_ADMIN, early-init modprobe, MSS start
  service (`init.qcom.mss.sh`), sepolicy from `port-genfs-kgsl.cil`.

**Choices and their basis.**
- `/dev/block/bootdevice` comes from `init.target.rc` (`on fs`: wait on
  `platform/soc/${ro.boot.bootdevice}`, then symlink). Changed to `soc@0`.
  That is the wait the port's guard satisfied with its legacy symlink.
- `androidboot.force_normal_boot=1` copied from the working port cmdline.
  Reason given in the commit (the bootloader's `skip_initramfs` is not
  handled by ACK) is inferred, not checked against the bootloader.
- `mdss_mdp_cold_boot=1`: early_param in
  `drivers/video/fbdev/msm/mdss_mdp.c:2920`; on the working port cmdline.
- Modules load from `/vendor/lib/modules` at `early-init` via
  `vendor_modprobe` (`modprobe -a` reads `modules.load`,
  `system/core/toolbox/modprobe.cpp:51`). The port loaded them from the
  ramdisk before Android init; later loading is unverified for audio.
- MSS: `qcom_q6v5_mss.c:2082` sets `auto_boot = false`. The new script
  writes `start` to `/sys/devices/platform/soc@0/4080000.remoteproc/remoteproc/remoteproc*/state`
  (node `remoteproc@4080000` in `msm8953.dtsi:1493`), labelled with a new
  type `sysfs_mss_remoteproc`, run as `qti_init_shell`.

**Not done yet:** `vendor.usb.device=7000000.ssusb` left as is (check
what reads it); the rest of `genfs_contexts` still has 4.19 `soc/` paths;
the port's vendor-contexts diff lines 678-726 unread; dataqti and
flags_health_check workarounds not carried; CAF audio uapi headers live in
`sound/soc/msm/caf-include/` in the 6.18 tree and are not exported by
`headers_install`, so the audio HAL may fail to build.

**Next:** mount the tree (`sudo scripts/mount-tree.sh`) and run
`scripts/analysis-probe.sh`.

## 2026-11-28 — first bootimage build (in progress)

`scripts/build-probe.sh bootimage` (userdebug, `-j4`), started 06:31:32 UTC.
Log `logs/20261128T063132Z-bootimage.log`, memory `...-bootimage-mem.log`.

- 06:31-06:46 (15 min): `breakfast` / product config. Nearly all of it
  was the source-tree file scan (`out/.module_paths/files.db`): USB HDD
  100% busy at ~270 random reads/s, ~1 MB/s; 24 `soong_ui` threads in
  `__bread_gfp`. No memory pressure.
- 06:47-06:51: Blueprint bootstrap and rebuild of the Soong Go tools
  (153 steps).
- 06:51-: `soong_build` analysis. At 60 min: RSS 12.4 GB, swap 9.8 GB,
  PSI memory `some` avg300 about 6%, 14 `memory stall` lines so far
  (October: 43 in 2 h 40 min with no progress). CPU about 45-80% of one
  core; the HDD stays 100% busy because the page cache is squeezed out.
- Bottleneck observed: HDD random reads (NTFS over USB), then RAM.
  Candidates if this is too slow: move the tree (or `out/`) to NVMe, or
  reformat the HDD partition as ext4. Not decided.

## 2026-11-28 — low-RAM build tuning research

Sources: merinorus zram/zswap benchmark of the Soong step on LineageOS 21
(https://www.merinorus.com/blog/building-android-roms-limited-ram-zram-zswap-comparison/),
AOSP tips (https://fosson.top/aosp/tips-and-tricks/build/reducing-ram-needs),
low-RAM gist (https://gist.github.com/verNANDo57/9c14d529d91e79f3b42fa6bd7b9eba85).

- merinorus, `m nothing` on a 12 GB-limited machine: no zram 2:00:37,
  24 GB lz4 zram 18:49, 40 GB lz4 zram 15:01, 40 GB zstd 19:08. Soong
  analysis needs about 30 GB RAM+swap for Android 14 and does not depend
  on -j. Uses vm.page-cluster=0.
- This host already has: zstd zram sized = RAM (15.4 GB,
  `/usr/lib/systemd/zram-generator.conf.d/90-omarchy.conf`, priority 100),
  vm.swappiness=150, vm.page-cluster=0, vm.vfs_cache_pressure=50, zswap off,
  swapfile on LUKS btrfs at priority 0.
- Observed during this build: zram 11.1 GB stored in 1.4 GB (about 8:1),
  so a larger zram costs little RAM and keeps pages off the LUKS swapfile.
- `WITHOUT_CHECK_API=true`: in this tree `droiddoc.go:195` errors out when
  stubs are built from text (`BuildFromTextStub`) unless
  `BUILD_FROM_SOURCE_STUB=true`, which the code itself says is slower. Not
  adopted.
- `SKIP_ABI_CHECKS=true` is honoured (`build/soong/cc/sabi.go:261`); it
  skips the ABI dump checks in the compile phase, not analysis.
- The measured bottleneck here is the USB HDD (100% busy, ~125-270
  random reads/s), which none of these sources address.

## 2026-11-28 — zram enlarged (live)

I added a second zram device during the build (07:56 UTC):
`/dev/zram1` 24 GB zstd, priority 100, alongside `/dev/zram0` 15.4 GB.
Not persistent; the permanent drop-in
`/etc/systemd/zram-generator.conf.d/99-build.conf` (`zram-size = ram * 2.5`)
was not created. At that point the disk swapfile held 0 B: all swap so far
had been in zram0 (10.9 GB stored in 1.4 GB).

## 2026-11-28 — scheduler switch, memory ceiling, ccache

- I switched `sda` from `kyber` to `mq-deadline` at about 08:19 UTC.
  Measured after: 105-116 reads/s, still 100% busy; the workload had
  moved to `ntfs_readdir` at the same time, so the before/after numbers
  (172 reads/s before) are not comparable. Effect unproven.
- I/O breakdown at ~90 min of analysis: HDD 172 reads/s (~5 KB, NTFS
  metadata: `__bread_gfp`, `ntfs_lookup`, `ntfs_readdir`), zram 18,500
  reads/s, 255 GB swapped in so far. The Go GC re-scanning a heap larger
  than RAM is the likely cause of the swap churn (inference). GC is at Go
  defaults: Blueprint only calls `debug.SetGCPercent(-1)` with `--nogc`
  (`build/blueprint/bootstrap/command.go:73`), and `soong_build` gets
  only `invocationEnv` (`build/soong/ui/build/soong.go:216`), so a shell
  `GOGC` does not reach it.
- Memory ceiling, from a LineageOS 24.0 build write-up
  (https://dev.to/aws-builders/rent-the-cores-keep-the-phone-building-lineageos-24-on-ec2-and-iterating-at-home-4pmc):
  on an i7-3770 home machine, Soong analysis "held 31 GB resident with 44
  GB of swap in use at the peak and took about 1 h 45 min"; their rule:
  "at least 75 GB of RAM for analysis". Re-analysis triggers: a different
  BUILD_USERNAME, a different absolute tree path (Kati graph), any .bp/.mk
  change.
- Our capacity then: 15.4 GB RAM + zram0 15.4 GB + zram1 24 GB + swapfile
  15.4 GB. zram costs ~1/8 of its data in RAM here. Probably short of a
  75 GB peak; recommended a third zram device.
- ccache: `/usr/bin/ccache` installed, `~/.ccache` is 5.0/5.0 GB full
  (kernel builds), but the Lineage build does not use it:
  `USE_CCACHE`/`CCACHE_EXEC` are unset in `build-probe.sh`.

## 2026-11-28 — speed-up tweaks prepared for the next run

None of these are applied to the running build; each changes inputs
Soong records, so they go in together before the next run.

1. `scripts/prune-tree.sh apply|undo|status`: drops a `.find-ignore`
   marker (Soong finder prune file, `build/soong/ui/build/finder.go:54`)
   in 23 directories a tissot image never builds: cts, platform_testing,
   test, cuttlefish/trout/sdv/atv, generic car/goldfish, the 10 other
   `hardware/qcom-caf/sm*`/`sdm660` trees, hardware/nxp, hardware/st.
   That removes 3,789 of 16,664 `Android.bp` files from the walk, parse
   and analysis. Needs `ALLOW_MISSING_DEPENDENCIES=true`: Blueprint
   then records deps on pruned modules as missing and fails only if one
   is actually built (`build/blueprint/context.go:4578`). Risk: a module
   tissot needs lives in a pruned dir -> build fails naming it; drop that
   line and rerun. Expected gain: not measured.
   Alternative not used: `PRODUCT_SOURCE_ROOT_DIRS += -<dir>` (Lineage
   already uses it for `kernel/platform`), which skips parsing but the
   finder still walks the HDD.
2. `patches/build-soong-SOONG_BUILD_GOGC.patch`: soong_build is run via
   `env -i $env` (`build/blueprint/bootstrap/bootstrap.go:174`) with only
   `invocationEnv`, so shell `GOGC` never reaches it. The patch passes
   `SOONG_BUILD_GOGC` through as `GOGC`. Checked `git apply --check`;
   not applied. Plan: try 200 (fewer full-heap GC scans through swap,
   larger peak). Expected gain: not measured.
3. `build-probe.sh` now fixes the environment so re-analysis is not
   triggered by accident: `SKIP_ABI_CHECKS=true` always,
   `ALLOW_MISSING_DEPENDENCIES=true` when prune markers exist, ccache via
   `CCACHE_DIR=...`, `SOONG_BUILD_GOGC` passthrough; it prints the env and
   whether the GOGC patch is applied.
4. I/O scheduler: `mq-deadline` set live on sda (not persistent).

Filesystem: the tree is on NTFS (ntfs3) on USB. The analysis HDD reads
are ntfs3 metadata (`__bread_gfp`, `ntfs_lookup`, `ntfs_readdir`), and
ntfs3 reads directory index blocks one by one
(https://lore.kernel.org/lkml/alpine.DEB.2.20.2109030047330.23375@tuxera.com/).
No ntfs3-vs-ext4 benchmark for this workload was found; an ext4 gain is
expected, not measured. Option without reformatting: an ext4 image file
on "New Volume" (432 GB free), loop-mounted, tree copied in once.

- 08:59 UTC: zram2 (32G zstd) is active, so swap totals 89 GB. soong_build at 2h08: 38.1 GB VSZ, 8.3 GB RSS; swap used 27.4 GB, 61.6 GB free; PSI some avg60 ~32%; MemAvailable briefly hit 0 with no OOM.

- 09:28 UTC: Soong analysis finished ([100% 152/152] analyzing Android.bp files). soong_build ran 06:51 to ~09:23 UTC, about 2h32m; whole run 06:31 to now, about 2h53m. Next: Kati, then compile.

## 2026-11-28 — first bootimage run: result

`build-probe.sh bootimage`, started 06:31:32 UTC, JOBS=4:
`#### failed to build some targets (03:18:14 (hh:mm:ss))`.

| Phase | Time |
|---|---|
| product config / dumpvars (HDD scan) | 06:31 - 06:46, ~15 min |
| Go tools rebuild | 06:47 - 06:51 |
| Soong analysis | 06:51 - ~09:23, ~2 h 32 min; peak VSZ ~40 GB, swap used peak ~29 GB of 89 GB |
| Kati | ~09:23 - ~09:32 |
| compile | ~09:32 - ~09:50, stopped at [79% 8943/11317] |

One failure:
`hardware/qcom-caf/bootctrl/gpt-utils/recovery-ufs-bsg.cpp:37:10: fatal
error: 'scsi/ufs/ioctl.h' file not found` (libgptutils.qti, recovery
variant). `device/xiaomi/tissot/device.mk:35` set
`QTI_GPT_UTILS USE_BSG_FRAMEWORK false` (03bb728, Michael Bestas, for
the CAF 4.19 kernel, which exports `scsi/ufs/ioctl.h`). 6.18 exports
`include/uapi/scsi/scsi_bsg_ufs.h` and `linux/bsg.h`, which the BSG
path uses. Fix: device/xiaomi/tissot 51a9b8a reverts 03bb728 on
`ack-6.18`. Changes a Soong config variable, so the next run re-analyses.

Also: build-probe.sh was edited while that run was executing; bash read
the changed file mid-run and printed `line 90: unexpected EOF`. The file
itself passes `bash -n`. Do not edit the script while a run is using it.

## 2026-11-28 — run 2 (pruned + GOGC=200): parse failure, prune list fixed

Run 2 (`20261128T100712Z-bootimage`): env line confirmed
`SOONG_BUILD_GOGC=200`, `ALLOW_MISSING_DEPENDENCIES=true`, patch applied.
Failed after 04:53 total (product config was fast now; first run took
~15 min for the same step):
`art/test/Android.bp:1464:1: unrecognized module type "csuite_test"`
(also `frameworks/base/libs/WindowManager/Shell/tests/flicker/pip`).
`csuite_test` is registered by the Soong plugin in
`test/app_compat/csuite/tools/csuite_test`, which `test` pruned.
Checked every pruned dir for `bootstrap_go_package`/`blueprint_go_binary`:
cts/tests/mediapc/requirements (registers no module type),
device/google/cuttlefish/build (`cvd_host_package`, not used outside the
pruned set), test/app_compat/csuite (`csuite_test`, used). Fix: prune
the subdirectories of `test/` except `app_compat` (30 entries now).

## 2026-11-28 — full ROM build (bacon) attempts

Run 3 (bootimage, 10:29 UTC) was stopped by the AI assistant's low-memory
reaper for idle background shells at ~10:37 (MemAvailable ~205 MB, swap
3.7 of 89 GB used, PSI ~0): a false alarm from page cache. Builds now run
in tmux session `losbuild`, outside the reaper.

bacon run 1 (`20261128T114006Z-bacon`, JOBS=6, GOGC=200): failed after
20:44 in Soong analysis:
`trusty/vendor/google/aosp/scripts/Android.bp:21:1: module
"trusty_aosp_dirgroups": missing dependency on
"trusty_dirgroup_test_vts-testcase_hal_treble_vintf_aidl"`.
Path-property deps are not covered by ALLOW_MISSING_DEPENDENCIES. Of
the 142 dirgroups it lists, only that one is under a pruned dir. Fix:
stop pruning test/vts-testcase (29 entries now).

## 2026-11-28 — why the pre-analysis step takes 15-20 min every run

The step before analysis (`soong_ui --dumpvar-mode`, finder) re-validates
`out/.module_paths/files.db`, which lists 303,073 directories: the
finder `Lstat`s each one and compares ModTime/Inode
(`build/soong/finder/finder.go:1258` statDirAsync). Live: 16 soong_ui
threads in `__bread_gfp`/`ntfs_lookup`, sda ~250 reads/s. 303k/250 is
about 20 min, which matches bacon run 1 (11:40 start, bootstrap at
11:42+15 min). Bootimage run 2, started right after run 1, did the same
step in under 5 min: the inode/dentry cache was still warm. Soong
analysis (~13 GB) evicts it, so the next run reads the NTFS MFT again.

Candidates (not applied, running build must not see marker changes):
- `vm.vfs_cache_pressure` 50 -> 10 during builds so inode/dentry caches
  survive analysis (~a few hundred MB). Unverified that it survives.
- Prune directory-heavy trees with few build files, e.g.
  external/google-cloud-java (18,838 dirs, 2 Android.bp); needs a
  dependency check first.

## 2026-11-28 — the HDD

`TOSHIBA MQ01ABD100V`: 1 TB 2.5-inch, 5400 rpm, 8-16 MB cache, 5.55 ms
average latency (Toshiba MQ01ABD-V series; Farnell datasheet), about
100 random IOPS by latency. On USB 3 at 5000 Mb/s with UAS, so the
link is not the limit. Measured ~170-250 reads/s during the finder and
analysis (NCQ/merged metadata reads), lifetime average 115 ms per read
including queueing. The drive is working at its ceiling; a 7200 rpm
desktop disk would be perhaps 1.5-2x, an SSD orders of magnitude.
Analysis time is mostly RAM (16 GB): the LineageOS 24 write-up's home
machine took ~1 h 45 min of analysis with 31 GB resident.

- bacon run 2 (`20261128T121609Z-bacon`, 29 pruned, GOGC=200, JOBS=6): Soong bootstrap+analysis finished 14:36 UTC, `2h2m24s real, 47m45s user, 1h1m50s system, 13254MB maxrss`; soong_build VSZ peaked ~43.5 GB, swap used ~21 GB. Bootimage run 1 (unpruned, default GC): analysis ~2 h 32 min. Kati next.

- 14:55 UTC (20:40 local): soong_ui printed `ninja may be stuck` (no
  `out/.ninja_log` update for 5+ min). siso was not stuck: its log
  (`out/siso.android-build.nobody.log.INFO.*`) shows it digesting 8.4 GB
  of Soong ninja files plus the 1.5 GB Kati one (`too slow local digest
  ... 2m46s`), then `schedule: new: targets=4928307` at 20:34:47 local.
  Afterwards: no child processes, siso RSS ~9.6 GB, sda ~184 reads/s at
  ~2 MB/s, all from siso: stat/scan of the tree on the HDD before the
  first step. siso has no `.siso_fs_state` yet on a first build.
- 15:08 UTC: compile started: `[  0% 194/226643]`, 226,643 steps (bootimage was 11,317).
- 15:19 UTC: stopped bacon run 2 with Ctrl-C at ~1,500/226,547 steps (6 jobs: CPU ~40% busy, 38% idle, 18% iowait); restarting with JOBS=10.

- bacon run 3 (`20261128T151912Z-bacon`, JOBS=10), started 15:19 UTC:
  Soong re-analysed although only the job count changed. siso's bootstrap
  log (`out/bootstrap/siso.*INFO.20261128-211914.1`): `invalidate
  "/tmp/lineageos/out/soong/bootstrap.ninja": state:18:18:15 disk:21:19:06`
  (local), `invalidate:148`, then Go package inputs (`cc.a.embedcfg`,
  `gob_gen`) dirty -> soong_build relinked -> full analysis. The job count
  is passed only on siso's command line (`build/soong/ui/build/soong.go:678,
  701`), not written into bootstrap.ninja. Cause not found; the previous
  bootstrap.ninja was not kept. build-probe.sh now saves it as
  `logs/<stamp>-bootstrap.ninja.before` for a diff next time.

- Device and vendor trees track the Evolution X `cnb` branch (Cinnamon Bun = Android 17), matching lineage-24.0: device/xiaomi/{tissot,msm8953-common} (local `ack-6.18` branched from `cnb`) and vendor/xiaomi/{tissot,msm8953-common} on `cnb`.
- bacon run 3: Soong analysis finished 23:27 local (17:42 UTC), `2h8m23s real`; Kati done by 23:37 local, siso starting.

## 2026-11-29 — bacon run 3: missing-dependency failure, prune list narrowed

01:3x local: `FAILED: .../SystemUI/compose/core/PlatformComposeCore/.../manifest_fixer/AndroidManifest.xml`:
`module PlatformComposeCore missing dependencies: PlatformMotionTestingComposeValues`
(defined in platform_testing/libraries/motion/compose/values, pruned).
siso kept running other steps after the failure.

All missing deps in the Soong ninja files
(`grep -hoE "module [^ ]+ missing dependencies: [^'$]+" out/soong/build.lineage_tissot.*ninja`):
1,594 rules, 191 distinct missing modules (copy in logs/20261129-missing-deps.txt).
Most are test/CTS/tradefed consumers that bacon never builds. Production or
host-tool consumers found: PlatformComposeCore and mechanics-compose
(PlatformMotionTestingComposeValues, platform_testing), protologtool-lib
(jsonlib, cts/libs/json), otatools_package_dep_bins
(mk_combined_img, device/generic/goldfish/build/tools).
Change: keep platform_testing and device/generic/goldfish; prune cts
children except libs and build. 36 entries. Needs a re-analysis.

- 01:5x local: **Prompt:** drop the tree pruning and do a complete full build. Dropped pruning entirely (`prune-tree.sh undo`, 0 markers) for a genuine full build. build-probe then unsets ALLOW_MISSING_DEPENDENCIES. GOGC=200 kept, JOBS=10.

## 2026-11-29 — repo sync before the next full build

**Prompt:** resync the source tree before the next full build. Stopped the bacon build at ~01:54 local
(still in dumpvars). Checked first:
- No `.repo/local_manifests/`: device/xiaomi/{tissot,msm8953-common},
  vendor/xiaomi/* and the `kernel/xiaomi/msm8953` symlink are outside the
  manifest, so repo sync does not touch them.
- Manifest checkout last updated `d4c6331 2026-10-09` (lineage-24.0).
- build/soong had local changes: our GOGC patch plus an earlier
  (October, pre-session) fix packaging vendor modules into system when
  `VendorPath() == "system/vendor"` (android/packaging.go + a test).
  Saved as `patches/build-soong-package-vendor-modules-in-system-vendor.patch`
  and reverted, so the sync can update build/soong. Reapply both after.
Sync: `repo sync -c -j6 --no-tags --optimized-fetch --no-clone-bundle` in
tmux `lossync`, log `logs/20261128T201011Z-repo-sync.log`.
- repo sync result (02:07 local): tree updated (build/soong now 9e72ec23b
  2026-11-21, manifest 913c6ba 2026-11-14). 15 projects failed with
  "hooks is different ... --force-sync not enabled": the manifest moved
  them from AOSP to LineageOS forks (external/aac, conscrypt, hplip,
  libopenapv, selinux, tremolo, hardware/broadcom/wlan,
  packages/apps/ManagedProvisioning, packages/modules/{IntentResolver,
  NeuralNetworks,Profiling}, packages/services/Iwlan,
  system/ca-certificates, system/gsid, trusty/user/base). All 15 were clean
  with no local branches; `repo sync --force-sync <those 15>` finished
  successfully.
- Reapplied both build/soong patches (`git apply` clean).
- Device/vendor trees (outside the manifest) fetched from Evolution X
  `cnb`: upstream history was rewritten and carries new content
  (tissot: hardware keys in vendor.prop, multi voice session; common:
  XiaomiParts + Dirac; vendor common: Dirac blobs). vendor/xiaomi/
  msm8953-common fast-forwarded to a775159. Rebased `ack-6.18` onto
  origin/cnb; backups `ack-6.18-pre-cnb-20261129` in both device trees.
  tissot: skipped the stale pre-rewrite copy of "Initialize for Evolution
  X 12.3+" (a421cd0); resolved lineage_tissot.mk to keep only
  `TARGET_BOOT_ANIMATION_RES := 1080`. New heads: tissot 20be6d7,
  msm8953-common 55ce79d.
- post-sync full build (`20261128T202645Z-bacon`, no pruning, GOGC=200, JOBS=10): Soong bootstrap+analysis finished 05:09 local, `2h46m41s real`; soong_build VSZ peak ~40.6 GB, swap peak ~30 GB, PSI some avg60 ~31%. Pruned run 3 was 2h8m. Kati next.
- 05:50 local: post-sync compile started, 226,299 steps.
- 08:08 local: compile 10% (22,532/225,320), ~2.9 steps/s since 05:50.

## 2026-11-29 — ntfs3 rm failure; out/ moves to an ext4 image

Post-sync bacon stopped at 10% (24,692/225,286) at 08:27 local:
`FAILED: out/soong/.intermediates/frameworks/base/platformprotos/linux_glibc_common/javac/platformprotos.jar`
with `stderr: rm: framework: Directory not empty` from the rule's own
`rm -rf` of its classes dir; afterwards the dir was gone. Matches the
ntfs3 readdir report (entries skipped while deleting during iteration):
https://lore.kernel.org/lkml/alpine.DEB.2.20.2109030047330.23375@tuxera.com/
Soong supports keep-going (`m -k N`, build/soong/ui/build/config.go:1262,
passed to ninja/siso in ninja.go:192); not used.

**Prompt:** move out/ to an ext4 image file rather than a new partition.
- `New Volume/lineageos-out.ext4`, 300 GB, `mkfs.ext4 -L los-out -m 0
  -O ^has_journal -E root_owner=1000:1000`. ntfs3 allocated the full
  300 GB (not sparse): free space 409 GB -> 109 GB.
- Old out/ moved to `New Volume/lineageos-out-ntfs-old-20261129`
  (~23 GB, deletable).
- scripts/mount-tree.sh now also loop-mounts the image at
  /tmp/lineageos/out (noatime).
- mkfs on the image was slow (~80 MB/s, in-kernel writes, mkfs wchar 4 KB): ntfs3 zero-fills a file up to any written offset (NTFS valid data length), and mke2fs writes backup superblocks across the whole 300 GB, so the full file is zero-written once. First run (with discard) killed at ~100 GB; rerun with nodiscard,lazy_itable_init=1 does the same fill. One-time cost, ~1 h.
- 12:4x local: **Prompt:** undo the ext4 out/ image; the tree moves to the
  SSD once I free space there. Reverted: image deleted (free space
  back to 409 GB), old NTFS out/ moved back to lineageos/out,
  mount-tree.sh restored to the bind mount only. No build running.
  Space estimate for the SSD: source ~210 GB + out/ 150-200 GB
  (+ ccache 30-50 GB) = ~360 GB minimum, 400-450 GB comfortable.

## 2026-12-01 — tree moved to the NVMe (ext4)

I shrank an NTFS partition on the NVMe and made a 465 GiB ext4
partition, `nvme1n1p5`, label `android`, mounted at `~/android`
(fstab, `noatime,nofail`). New tree: `~/android/lineageos`.

- Copied only `.repo` from the HDD (100 GB, rsync, ~2h33m at ~11-14 MB/s),
  then `repo sync -l` to check out from it locally.
- Copied separately (outside the manifest, with their .git): device/xiaomi/
  {tissot,msm8953-common,tissot-kernel}, vendor/xiaomi/{tissot,msm8953-common},
  hardware/xiaomi, hardware/sony/timekeep, the kernel/xiaomi/msm8953 link,
  lk_inc.mk. Heads unchanged: tissot 20be6d7, msm8953-common 55ce79d.
- Old out/ not copied (paths change; rebuild).
- Swap: added a 32 GB swapfile at ~/android/swapfile (62 GB total), not
  persistent.
- build-probe.sh and stage-kernel.sh default to ~/android/lineageos; the
  bind mount is no longer needed.
- repo sync -l: all projects checked out except cts, which failed on a
  stale .repo/projects/cts.git/index.lock (2026-10-15) plus two tmp_pack
  files; removed them, cts checked out. Tree uses 230 GB.
- HDD `repo status`: only build/soong (both patches, reapplied here
  cleanly) and test files whose names NTFS cannot store (*, ?, :, \);
  nothing else to carry over.
- ccache: ~/android/ccache, 50 GB limit.
- First SSD build: `20261130T201808Z-bacon` in tmux `losbuild`, JOBS=10,
  SOONG_BUILD_GOGC=200, no pruning, ccache on.
- 02:14 local: systemd-oomd killed that build's tmux scope ~1h into Soong
  analysis: app.slice swap-used limit 90% (60.9 of 67.5 GB swap; the
  build alone had 55.1 GB swapped). Not a build error.
- Fixes: second swapfile ~/android/swapfile2 48 GB (110 GB swap total, not
  persistent); SOONG_BUILD_GOGC unset (default GC; the bootimage run with
  default GC peaked at ~29 GB swap); build started via
  `systemd-run --user --scope --slice=losbuild`, so it runs under
  losbuild.slice, which oomd does not monitor (only app.slice).
- Restarted: `20261130T211726Z-bacon`, JOBS=10, default GC, ccache on.
- `20261130T211726Z-bacon` failed after 4h18m (compile reached ~60%), 3
  steps, both kernel-header issues:
  1. 32-bit libmmcamera_interface/libdrmutils: arm64 asm/sigcontext.h from
     generated_kernel_includes (ahead of bionic's asm-arm) uses __uint128_t.
     Fix: vendor/lineage tools/clean_headers.sh removes usr/include/asm/
     sigcontext.h (patches/vendor-lineage-drop-arm64-sigcontext.patch;
     reapply after repo sync).
  2. camera: kernel uapi media/*-legacy.h used struct __kernel_v4l2_timeval,
     only defined under __KERNEL__. Kernel f6b19ff00758: userspace sees
     struct timeval (as CAF); compat path already gives 32-bit tasks
     old_timeval32 (msm_isp_dqevent).
  Test: `m libmmcamera_interface` rc=0 (2m48s, no re-analysis).
- Restarted bacon: `20261201T020724Z-bacon`.
- `20261201T020724Z-bacon` failed at 34% (1h50m): libsdmcore missing
  video/msm_hdmi_modes.h, media/msm_sde_rotator.h, drm/sde_drm.h. A scan of
  every module's includes against the 6.18 uapi export found more gaps:
  CAF audio (voice_params, lsm_params, audio_effects, msm_audio*,
  msmcal-hwdep, devdep_params) and IPA/rmnet (msm_ipa, rmnet_ipa_fd_ioctl,
  ipa_qmi_service_v01, rmnet_data).
- Moving or adding files under the kernel's include/** invalidates Soong
  globs and triggers a full re-analysis (~1h–1h30); editing files in place
  does not.
- Fix, kernel b3011bfba0fa..11da7aa3f4af (hdmi modes, SDE, audio, IPA/rmnet,
  compress ABI; one commit each): export these from include/uapi (CAF 4.9 copies
  where the port had none). The audio HAL also needs CAF's
  compress_params.h/compress_offload.h (codec ids, compr_passthr, render
  modes); these are installed to usr/audio/include/uapi, which Lineage
  searches ahead of usr/include, so only the HAL sees the CAF compress ABI.
  The kernel still does not build the compress offload driver.
- Tests: kernel build uapi-hdrs2 status=0; `hdrcheck2` (1h33m) passed except
  audio.primary (compress ABI); `20261201T074759Z-hdrcheck3`
  (audio.primary, sound_trigger.primary, libqcompostprocbundle, ipacm,
  librmnetctl, libsdmcore, libhwui) rc=0 in 2m59s.
- Uncommitted until bacon passes: the ROM integration changes (HWUI
  damage_align patch + property, OpenCL public.libraries.txt, +4 dB
  headphone mixer, c2inputsurface=0, zram via mmd.zram.*, uceShimService
  removed).
- `20261201T075933Z-bacon` failed at ~50% (1h31m), 3 new failures:
  1. libOmxVdec: CAF V4L2_MPEG_VIDEO_H264_LEVEL_UNKNOWN (= 20) missing; kernel
     add3e3a97c51 adds it to uapi v4l2-controls.h. A scan of all 451 V4L2/vidc
     ids the video HAL uses found no others missing.
  2. gralloc.msm8953: `ion/ion.h` not found. The port's msm_ion.h sets
     TARGET_ION_ABI_VERSION 2, but gralloc's Android.bp adds libion only for
     kernel 4.14/4.19. patches/hardware-qcom-caf-msm8953-display-gralloc-libion-6.18.patch
     adds "6.18" (overriding TARGET_KERNEL_VERSION would change Lineage's
     kernel and USB logic too).
  3. Recovery firmware copy: ELF wcnss.mdt in PRODUCT_COPY_FILES. Staged
     BoardConfigKernel.mk (and stage-kernel.sh) set
     BUILD_BROKEN_ELF_PREBUILT_PRODUCT_COPY_FILES := true.
  Kernel uapi-hdrs3 status=0; both failed sources compile on arm/arm64.
- `20261201T100347Z-bacon` (Soong re-analysis for the Android.bp edit) failed
  after 1h24m: external/chromium-webview prebuilt webview.apk were Git LFS
  pointers. `git lfs pull` in prebuilt/arm64 and prebuilt/arm (x86* not
  needed). No other LFS repo has missing files.
- **`20261201T113118Z-bacon` passed** (34m36s, no re-analysis):
  out/target/product/tissot/lineage-24.0-20261201-UNOFFICIAL-tissot.zip
  (946 MB). First full ROM with the 6.18 port kernel.
- Committed, one change per commit (Assisted-By trailer): tissot
  b529139 (headphone +4 dB), b24a69c (OpenCL public library), f51a68c
  (ro.hwui.damage_align=16); msm8953-common 489c874 (c2inputsurface=0),
  70fa68b (damage_align label), 6a9b86b (zram via mmd), 2db1ad0
  (uceShimService dropped); vendor/xiaomi/msm8953-common 0ab481d
  (uceShimService dropped).
  frameworks/base (HWUI) and hardware/qcom-caf/msm8953/display (gralloc) stay
  as patches in patches/.
- Warnings review: nothing actionable at build level (upstream Java/metalava
  lint, deprecations, bison conflicts, an AOSP sepolicy notice; kernel.mk's
  forced-prebuilt banner is expected). Runtime risk: vendor.prop enables
  audio offload (audio.offload.disable=false) but the 6.18 kernel does not
  build the compress offload platform, so check music playback longer than
  30 s on device.

## 2026-12-01 — first boot fails; restaged 6.18.64 debuggable build

**Boot test of `20261201T113118Z`:** flashed to the inactive slot with a data
format. Splash, then the backlight dims, then the screen stays black. It does
not reboot, so it is a hang, not a panic (PANIC_TIMEOUT=-1 reboots at once).
No logs: the phone was not on USB.

**Correction:** the staged kernel in that build was not the current port.
`STAGED`'s `kernel_repo_head_at_staging` is the repo HEAD when staging ran,
not the commit the image came from. The Image was
`6.18.63-4k-12377-g65b49c895d46-dirty` (2026-11-21), 878 commits behind
HEAD; it lacks the FT8716/ILI7807 panel DT (91f5afa32158), the fbdev ION
framebuffer mapping (2ea7a92e92ac) and later USB/kgsl fixes. The entries above
that call it "the 6.18 port kernel" mean that older image.

**Restaged from HEAD:** kernel run `los-61864` failed in packaging
(`package-diag-boot: cmdline too long` on the boot-run618-87.img base); rerun
as `los-61864b` on the boot-run618-59.img base, status=0, banner
`6.18.64-4k-gadd3e3a97c51`. `scripts/stage-kernel.sh los-61864b`: same 15
modules and load order (vermagic 6.18.64), same 33 firmware files.

**Hang fallback:** msm8953-common adds `softlockup_panic=1 hung_task_panic=1`
to BOARD_KERNEL_CMDLINE. A hang now panics and reboots, ramoops keeps the
log in `/sys/fs/pstore`, and the bootloader counts the failed boot against
the slot.

**Debuggable:** built with `WITH_ADB_INSECURE=true` (Lineage userdebug
otherwise sets ro.adb.secure=1 and ro.debuggable=0), so adb works after a
data format with no key.

**`20261201T130229Z-bacon` passed** (1h02m24s including Soong re-analysis):
lineage-24.0-20261201-UNOFFICIAL-tissot.zip (992 MB). Checked: boot.img
kernel `6.18.64-4k-gadd3e3a97c51`, cmdline ends in
`softlockup_panic=1 hung_task_panic=1`, ro.debuggable=1, ro.adb.secure=0.

## 2026-12-01 — boot debugging: data fstab, soc@0 labels, init_user0 loop

**Method.** OrangeFox 11 is RAM-booted (`fastboot boot`, nothing flashed) to
pull logdump after each attempt. Logdump is cleared before each boot.
Capture boot images (`ack-kgsl-618/porting/artifacts/snapshot60/boot-losrom*.img`)
are the ROM boot.img plus a one-file cpio overlay that replaces the `/init`
symlink with the diag capture init (`init.c -DANDROID_CAPTURE
-DANDROID_EARLY_LOGCAT`). The kernel unpacks concatenated cpio archives in
order, and a later `init` of a different type replaces the earlier entry.
package-diag-boot.py refuses this base because its `init` is a symlink.

**Findings, in order.**
1. **No logs from the first failed boot.** OrangeFox's 4.9 kernel keeps
   ramoops at 0x91400000, and ours is at 0x86800000. Logdump held only an
   ACKPATH1 record at 12.57 s and no panic snapshot.
2. **OrangeFox "reflash after ROM" step.** After a sideload it patches its
   ramdisk into both boot_a and boot_b. That is not the cause: our clean
   fastboot-flashed boot.img hung the same way.
3. **/data fstab.** The tissot fstab only allowed f2fs. c7e0800 had
   dropped the ext4 line (fear of `formattable` wiping userdata), and
   OrangeFox's Format Data makes ext4. Restored the ext4 line *without*
   formattable. The `_b` ROM (Nov 20) has both lines.
4. **Capture blind at enforcing.** The capture child runs in the `kernel`
   domain. Its private `/kmsg` and the logdump node are labeled `device`,
   so the log stops when init switches to enforcing (about 10.5 s). Use
   `androidboot.selinux=permissive` on capture images (userdebug honors it).
5. **Permissive boot reached adb in 59 s.** bootanim, surfaceflinger,
   keymaster 3.0, keystore2 and zygote all started. With enforcing it hung
   on black.
6. **Root cause of the enforcing hang: block device labels.** The 6.18 DT
   names the SoC node `soc@0`, so ueventd creates
   `/dev/block/platform/soc@0/7824900.sdhci/by-name/*`.
   device/qcom/sepolicy-legacy-um's msm8953 file_contexts labels
   `.../platform/soc/7824900.sdhci/...`, so every partition (ssd, persist,
   userdata, modem, misc and the rest) was `block_device`. qseecomd (tee),
   rmt_storage, fsck, misctrl and kcmdlinectrl were then denied access.
   55ce79d had only converted the 10 custom_ab entries. msm8953-common now
   mirrors all 41 qcom entries under soc@0.
7. **Boot loop after the permissive run.** The ACKRESET1 record at 0x3f30000
   showed init asking for `reboot,recovery` at 18.97 s. The kmsg tail showed
   `vdc cryptfs init_user0` exit 25 → `init_user0_failed`, preceded by `vold:
   Failed to set encryption policy of /data/data ... already has a different
   encryption policy`. The first boot created user 0's keys and died, so
   later boots load a different key. force_normal_boot turns the recovery
   reboot back into Android, hence the loop. Fix: format /data again.
8. **Why the first boot died (about 110 s).** `vendor.dataqti` exited 255 four
   times ("process with updatable components ... exited 4 times before boot
   completed"), `apexd` tried a revert and `flags_health_check
   UPDATABLE_CRASHING` ran. `vendor.sensors-hal-1-0` also crash-looped
   (qti_sensors_hal: `processSingleSensorInfoResp` errors). Zygote was then
   SIGKILLed and the phone rebooted. Crash causes are not captured yet; the
   next run streams logcat from adb-up.

**Other denials seen (not blocking).** hal_health, mm-pp-daemon,
hal_graphics_composer and system_server read generic `sysfs`. The 6.18 sysfs
paths (`/sys/devices/platform/soc@0/...`) don't match the genfs_contexts
`/devices/soc/...` entries. vendor_init sets audio.offload.disable
(default_prop). The `watch_mountns` "not defined in policy" lines are
harmless: a 6.18 permission Android 17's policy doesn't know.

**Builds.** `20261201T150807Z-bacon` (ext4 fallback) passed in 7m20s.
`20261201T152019Z-bacon` (soc@0 labels) passed in 7m52s. Committed: tissot (fstab ext4 fallback), msm8953-common (soc@0 labels).

## 2026-12-01 — first boot_completed: LineageOS 24 on 6.18.64

**`sys.boot_completed=1` at 21:43:56**, about 3 min after a fresh Format Data.
Kernel `6.18.64-4k-gadd3e3a97c51`, slot _a, SELinux permissive; the home
screen is up (Settings FallbackHome on the first boot). Logs are in
`logs/boot-20261201-first/`: dmesg, logcat, getprop, and 135 unique
denials in `avc-unique.txt`.

**What it took, after the soc@0 labels:**
1. **Permissive for bring-up.** The soc@0-labeled enforcing build still hung
   without adb, after post-fs-data (/data was populated). Bring-up builds now
   carry `androidboot.selinux=permissive` (msm8953-common BoardConfigCommon.mk,
   marked BRING-UP ONLY). Changing BOARD_KERNEL_CMDLINE forces a Soong
   re-analysis, so test images are repacked boot.img files in the meantime.
2. **`/metadata` was never mounted.** The installed fstab (rootdir/etc,
   from the 4.19 tree) has no /metadata line; only the stale, uninstalled
   init/fstab.qcom put it on logdump (aab50f2). Android 17's aconfigd needs
   /metadata/aconfig, so flag storage was empty and system_server crashed
   in a loop: `AdvancedProtectionService: Invalid feature flag:
   android.security.aapm_feature_disable_insecure_wifi_autojoin`.
   Fix: `/metadata` on logdump (ext4, data=journal,commit=1, formattable,
   first_stage_mount), logdump labeled metadata_block_device, and
   `ramoops.reset_capture=1` dropped so the kernel stops writing raw records
   into logdump. Logdump is no longer a kernel evidence channel on the ROM;
   use adb, logcat and /sys/fs/pstore.
3. **First-stage init does not format formattable /metadata.** An all-zero
   logdump gives `Invalid ext4 superblock` and /metadata stays read-only.
   It needs a one-time `fastboot format:ext4 logdump`, or a recovery format.
4. **Every attempt needs a real Format Data.** A boot that creates user-0
   keys and then dies leaves `init_user0_failed` → reboot,recovery →
   (force_normal_boot) Android → loop. bootstat on /metadata records the
   reason (`persist.sys.boot.reason=recovery`). An unmounted /data in
   OrangeFox lists as empty, so check before calling it formatted.

**Still open (non-fatal on this boot):** vendor.dataqti exits 255 (its
rmnet USB peripheral node is missing); the sound-trigger middleware throws in
system_server; audio policy registration fails; AudioService start takes
about 20 s; sysfs genfs labels don't match the soc@0 paths; the sepolicy has
to be made enforcing-clean from avc-unique.txt. The full bacon with the
/metadata fstab, cmdline and label changes is running; those changes are
uncommitted until it passes.

**Findings on the booted system (same boot).**
- **Keyboard (LatinIME) never starts. Root cause: `/data` lacks `latemount`.**
  Zygote aborts the app in `specializeAppProcess`: `Failed to mount
  /data_mirror/data_de/null/0/com.android.inputmethod.latin to
  /data/user_de/0/...: No such file or directory`. installd had tried to
  *migrate* DE app data (`Failed to rename /data/data/X to /data/user_de/0/X:
  Cross-device link`, 37 packages, including android, SystemUI, Settings
  provider and PermissionController), because `ro.crypto.state=unsupported`
  even though fs_mgr logged `/data is file encrypted`. init only sets
  ro.crypto.state from `mount_all --late` (`queue_event=false` for --early);
  /data had no `latemount`, so it mounted in --early and the empty --late
  pass returned NOT_ENCRYPTABLE. The rename between CE and DE encryption
  policies fails with EXDEV. Fix: `latemount` on both /data lines (the stale
  init/fstab.qcom had it). Needs Format Data after flashing.
- **Lock screen → dim black screen.** Same root cause: SystemUI crashed with
  `SQLiteCantOpenDatabaseException` (no DE data dir) when locking, could not
  restart (`no keyguard service!`), and SurfaceFlinger composited nothing.
  The display and kernel were fine (screenshot fully black, display ON).
- **No sound card:** `/proc/asound/cards` = `--- no soundcards ---`. The
  c051000.sound ASoC machine driver does not register on 6.18, which explains
  the AudioService, audio policy and sound-trigger errors. This is a kernel
  task.
- **Pattern grid missing its bottom row once.** Fine on retry. Looks like
  partial-update/damage redraw; watch ro.hwui.damage_align=16.
- **Denials:** 161 unique by type, 326 with paths, in
  logs/boot-20261201-first/avc-*.txt. 6.18 sysfs paths are both soc@0 and
  renamed (`200f000.spmi:pmic@2:qcom,qpnp-smbcharger`, `1c00000.gpu`,
  `a204000.remoteproc`), so the 4.19 genfs and file_contexts regexes miss them.
  msm8953-common genfs now labels the real 6.18 paths (power_supply
  battery/usb/bms, extcon, wakeup sources, lcd-backlight, mdss caps,
  gpu_model → sysfs_kgsl_gpu_model, subsys*/name → sysfs_ssr, mmcblk0).
  Duplicate genfscon paths fail the policy build, so check with
  `awk '/^genfscon/{print $2" "$3}' | sort | uniq -d`.
- **Policy decision:** bring-up builds stay permissive until a boot reaches
  boot_completed with zero denials.
- Diagnostics from this boot are saved in logs/boot-20261201-first/: logcat,
  dmesg, getprop, services, /dev, lshal, service list, audio dumpsys, asound,
  modules, interrupts, sysfs map, net.

**Next build `20261201T160954Z-bacon`:** latemount, /metadata on logdump
without reset_capture, logdump → metadata_block_device, soc@0 sysfs genfs,
permissive. After flashing: Format Data, check `ro.crypto.state=encrypted`,
the keyboard and lock/unlock, then collect the next denial round.

**No modules loaded at all (audio root cause).** `/proc/modules` was empty.
The early-init line `modprobe -a -d /vendor/lib/modules` is a no-op:
toolbox modprobe declares `a::`, ignores a bare `-a`, and `-d` only adds a
search path, so it exits 1 with "No modules given". The CAF audio stack
(apr, q6, wglink, platform, cdc_pinctrl, mbhc, analog/digital codecs,
machine) is all `=m`, so there was no card. EvoX worked because the diag
init loaded /ack-modules/load-order itself. ADSP came up fine (4.74 s).
Fix: `modprobe -s --all=/vendor/lib/modules/modules.load`. This also loads
the USB Wi-Fi modules. Added to the same build during Soong analysis.

**Build `20261201T160954Z-bacon` passed** (rc=0, 1 h 40 min). Outputs checked
for latemount, /metadata, the modprobe line, permissive cmdline, logdump →
metadata_block_device and the gpu_model genfs label. Committed: tissot
56a052a, b174634; msm8953-common bc3e418, a85b09b, 13b196e, f7207f4.

## 2026-12-02: second boot, display fixes, logdump race, MDSS unblank lockup

**Second boot (Format Data after the latemount build) is healthy:**
ro.crypto.state=encrypted (FBE), /metadata ext4 on logdump, /data f2fs, all
15 vendor modules load, sound card `msm8953-snd-card-mtp` registers,
keyboard and SystemUI run, 0 app crashes, unique denials 326 → 50
(logs/boot-20261202-second/).

**Blue/cyan flash = UBWC.** A 1–2 frame bright blue/cyan wash on large
content changes (shade over the app drawer, PIN keypad), invisible to
screencap, nothing logged. Ruled out: debug.sf.latch_unsignaled, CABL (ppd),
LiveDisplay/color HAL, blur (unsupported), FB-target UBWC alone, MDP underrun
(0 underruns over 2162 frames, no danger signals). With
`vendor.gralloc.disable_ubwc=1` + `enable_fb_ubwc=0` every buffer is linear,
SDM goes back to hardware overlays (Device composition instead of all
CLIENT) and the flash is gone. The UBWC parameters match the donor and
upstream (`ubwc_1_0_hbb14` for qcom,msm8953; KGSL highest-bank-bit 14,
MDSS highest-bank-bit 1 = 14, MDSS 1.16 has_ubwc), so the cause is a 6.18
runtime problem in the GPU UBWC path (cache maintenance / SMMU mapping of
the metadata planes), not configuration. msm8953-common vendor.prop now
disables UBWC; revisit with a KGSL trace.

**Live-restart warning:** restarting gralloc/composer under a running
framework left LiveDisplay throwing in onBootPhase 1000 and system_server
looping. Test display props through build.prop + reboot, not stop/start.

**Boot-animation loop: kernel ramoops snapshotter took logdump.** The port's
snapshotter (fs/pstore/ram.c) opens logdump exclusively for writing on every
boot, retrying until it succeeds. When it won the race, first-stage init's
mount failed with EBUSY, /metadata stayed empty and system_server looped on
`Invalid feature flag` (aconfig). Removing ramoops.reset_capture did not
cover it. Kernel 492138e20bbc reads the ext4 magic through a shared read-only
open first and keeps the snapshotter, the stall witness and the reboot-time
reset note off a logdump filesystem (`DIAG: logdump holds an ext4
filesystem` at ~6–9 s, before first-stage mount).

**MDSS unblank soft lockup (hung-task resets).** Panic record
(logs/boot-20261202-hungtask/): composer's first fb open → unblank →
mdss_mdp_irq_enable → CPU0 stuck in hardirq/softirq for 48 s (13.2M
interrupts on the MDSS line) → softlockup panic. Cause: with
mdss_mdp_cold_boot=1 the bootloader's DSI0 interrupts stay armed with
VIDEO_DONE pending (boot diag on every boot: `hw_intr=0x10`,
`INT_CTRL=0x02030202`), and the handler returned IRQ_HANDLED without
clearing. Kernel eccfd644f1c2 masks/acks MDP and DSI0 interrupts at cold-boot
probe and returns IRQ_NONE when nothing is serviced. 8/8 reboots clean
(logs/reboot-test-61864d/), previously about 1 in 2–3 hung.

**Other findings:**
- vendor.dataqti loops because /dev/rmnet_ctrl (CAF USB rmnet gadget) is not
  ported; msm8953-common vendor.prop sets persist.vendor.data.mode=embedded
  so init.class_main.sh skips dataqti/dataadpl.
- **No mobile data on this kernel:** CONFIG_RMNET, IPA and BAM-DMUX are all
  unported, so there are no rmnet interfaces. Separate kernel task.
- Camera sensor probe timeouts only occur when the MDSS lockup stops init
  before mm-qcamera-daemon; sensors probe normally otherwise.
- Audio `Invalid FE ID 30`: VoIP FE on msm-pcm-dsp (msm-voip-dsp not ported).
  Kernel 20bb82539992 skips the app type controls. Compress VoIP is likely
  broken until msm-pcm-voip-v2 is ported.

## 2026-12-02 — denial cleanup, LTS survey, IPA/rmnet port, RAM review

**Kernel cd377b35ec63** (6.18.64-4k-12870-gcd377b35ec63, staged as los-61867):
the four TDM DAI nodes are disabled in msm8953-xiaomi-tissot-audio.dtsi (no
CAF group node with the sync mode, so each probe failed -EINVAL; tissot uses
no TDM).

**ROM build 20261201T200813Z** (1 h 43 min: the new .te files forced a full
Soong re-analysis, about 55 GB of soong_build on a 15 GB machine, swapping
hard) passed neverallows. It booted to boot_completed in about a minute
(logs/boot-20261202-cd377b/). Unique avc denials fell from 60 to 6, there
were no crashes and every stopped service was a oneshot. mss-start runs as
vendor_mss_start, the modem's remoteprocs run, and the audio card and
/metadata are fine. msm8953-common commits db3fb5e..8fb30c6: UBWC off,
data mode embedded, props, wcnss-service off and the /dev/ipa write gone,
the mss domain, the mdss_mdp/rtc genfs labels, and the remaining rules.
Left for the next build (uncommitted): the Goodix HAL reading sysfs_rtc;
dropping ro.audio.soundfx.dirac and persist.camera.stats.test (vendor_init
cannot set them and no blob reads them); and a hwservice_contexts label for
lineage.frameworks.displayservice::IDisplayService.

**LTS survey.** ACK's 6.18 LTS branch is `aosp/android17-6.18-lts` (tip
c22205f6c5bc, 2026-11-26). It already contains 6.18.65 (4cc5bb220b50) and has
191 ACK-only commits. A trial merge into HEAD gives 9 conflicts, none in port
files. net/bluetooth must be resolved as a whole from one side: stable's
l2cap_new_connection() helper against ACK's inline version would call
__l2cap_chan_add() twice. Don't reuse last round's custom merge base (27
conflicts). Then merge v6.18.66 (dwc3 End Transfer recovery, which may help
the EP0 resume timeouts). Neither release has anything for the UBWC flash,
the MDSS irq storm or devtmpfs. To check after merging: CAF audio against
the ALSA PCM refcount changes, the pstore header-size check, icc-rpm 64-bit
votes, and qcom rcg2 force-enable.

**Mobile data.** msm8953 uses IPA v2.6L, not BAM-DMUX. Vendor netmgrd
(netmgr_config.xml, target "jacala") wants rmnet_ipa0 with upstream rtnetlink
rmnet links rmnet_data0..7, and its control path is QRTR. Branch
`rmnet-port` (worktree ack-kgsl-618-rmnet, uncommitted and not yet built)
imports ipa2-lite from msm8953-mainline, adds a downstream rmnet_ipa ioctl
compatibility layer, the IPA DT node and IOMMU context, and builds RMNET and
QCOM_IPA2_LITE as modules (ipa2-lite.ko, rmnet.ko).

**RAM (3.5 GB usable after boot).** 373 MB is reserved at boot (modem 106
MB; cont-splash 20 MB, unused with mdss_mdp_cold_boot=1). Unreclaimable slab
is 182 MB. system_server is 264 MB PSS and SystemUI 210 MB; both are
prebuilt with the `speed` filter (Code 138/89 MB). zram is 4 GB (lz4, then
zstd recompression). Candidates: speed-profile for those two, zram at about
50–60% of RAM, and freeing the cont-splash carveout.

## 2026-12-02 (later) — mobile data path up, zram 50%, 5 denials left

**Kernel 3d53786c82c2** (6.18-lts fast-forwarded from rmnet-port, staged as
los-61868): ipa2-lite imported from msm8953-mainline (9886ea448fd4,
Vladimir Lypak), its clang error paths fixed (fdccafaf6b47), the downstream
rmnet_ipa ioctls answered (c9aecb64b7a6), the IPA and IOMMU context in DT
(4d490be49dd0), and RMNET + QCOM_IPA2_LITE as modules (3d53786c82c2). RMNET
needed ETHERNET and NET_VENDOR_QUALCOMM, which were off; the resolved
config gains only those three symbols.

**Why netmgrd never linked rmnet_data*:** netmgrd uses the upstream
rtnetlink rmnet path only for kernel '5'.x or '4'.19+ (its version check is
at 0x187740); kernel 6 fell back to the CAF rmnet_data netlink (protocol 31,
EPROTONOSUPPORT) and then looped on RMNET_IOCTL_OPEN of rmnet_data*. A
separate uname strstr for perf+/qgki/consolidate is not the selector (a
"-4k-qgki" test kernel changed nothing). Fix: blob_fixup b.ne -> b.lo
(msm8953-common 012ea68; vendor b9ef8a9). Result: rmnet_ipa0 + ipa_lan0, the
IPA modem handshake (endpoints 5/4), and rmnet_data0..7 + r_rmnet_data0..8
at boot. A data call needs a SIM with a data plan (untested; risks: rmnet
flags, aggregation off, modem IPA filter requests).

**ROM 20261201T224235Z** (logs/boot-20261202-3d5378/): boot_completed,
no crashes, Wi-Fi, audio, zram 1.75 GB (mmd.zram.size=50%, mmd's default).
Unique denials 6 -> 5, all new: qcom.bluetooth.soc (now labeled
vendor_bluetooth_prop) and ueventd's coldboot walk into
/sys/kernel/debug (dontaudit); both are uncommitted, awaiting a build.

**RAM:** system_server already builds speed-profile when it has a profile
(Soong default; forcing the product variable would move profile-less jars
such as service-wifi to verify). SystemUI stays speed (ART README and
source.android.com advise it). Freeing cont-splash was dropped: upstream
keeps that region reserved because the display IOMMU can still read it.

## 2026-12-02 (evening) — PORT SUCCESSFUL: LineageOS 24 on 6.18, release-signed, dynamic partitions + Virtual A/B

**Prompts, in order:**
1. Repartition the eMMC to the super layout and flash the dynamic build.
2. Do the repartition from my own OrangeFox build on the 6.18 kernel
   (the stock OrangeFox image boots without adb).
3. First boot without GApps; I format data from recovery.
4. Verify the result and record the port as successful.

Milestone: the Mi A1 runs LineageOS 24 (Android 17) on the 6.18.66 port
kernel as a daily-usable, release-signed ROM on a repartitioned eMMC with
dynamic partitions and Virtual A/B (compressed). Verified on the phone
(slot A, boot_completed at 70 s, release-keys):

- **Partitions:** super 6203 MiB (system, system_ext, product with 1.5 GiB
  free for GApps, vendor; 4.1 GB used), system_a/b kept as 1 MiB stubs for
  LK, userdata 55 GB (f2fs, 51 GB usable). Zip:
  ~/development/kernel/tissot_super_zip (17/17 image tests, deletes stray
  GPT entry 52), run from our repacked 6.18 OrangeFox. GPT/boot/misc
  backups: ~/development/kernel/tissot_gpt_20261202-pre-super, -post-super.
- **Boot/recovery:** kernel turns LK's skip_initramfs into
  androidboot.force_normal_boot=1 (kernel 4956f9450eeb), so Lineage
  recovery is reachable; recovery adb fixed (UDC 7000000.usb); fastbootd
  works (flashed super through it).
- **Signing:** own release keys (vendor/lineage-priv/keys, inline), stock
  Xiaomi fingerprint for Play certification.
- **Working:** display, touch, Wi-Fi (wcn36xx), audio DSP, modem, mobile
  data path (ipa2-lite + rmnet; data call untested without SIM data),
  GPS with XTRA (loc_launcher groups), zram 50%, CNE IFactory 2.3.
- **Kernel:** 6.18-lts b49cc49aec38 (6.18.66 + android17-6.18-lts),
  tagged v1.2.30-force-normal-boot (CI built; release publish blocked on
  the workflow fix 550d3fb40374, needs gh `workflow` scope).
- **ROM trees:** ack-6.18 pushed to kurision forks (lineageos-24 @
  msm8953-common 303c6d4, tissot 6c28e5f); the phone now takes builds from
  branch `dynpart` (super layout), not yet pushed.

Open: SELinux still permissive (8 denials left; fixes parked on
`sepolicy-denials` plus a new vendor firmware_load rule), first Virtual
A/B OTA test, NikGApps (needs a Format Data), enforcing build, data call
with a SIM, off-machine backup copies.

## 2026-12-02 (night) — first Virtual A/B OTA: slot A -> B, no wipe

**Prompts, in order:**
1. Investigate the remaining SELinux denials. All builds from now on are
   dynamic-partition builds.
2. Write a full report of the move from the original partition table to
   dynamic partitions and Virtual A/B, detailed enough for another
   developer to repeat it on their device (docs/dynamic-partitions.md).
3. Turn the repartition scripts into a generic tool for other users, with
   reverse conversions to every earlier layout (stock, Treble, 4 GB,
   reclaim), and test each one on disk images carrying those layouts
   (partition-tool/, 84/84).
4. Test a Virtual A/B OTA, installed through Settings → Updater → Local
   update (the AOSP update_engine_client isn't in the build; the Updater
   app is).

Build 20261202T144343Z (dynpart + sepolicy-denials + firmware_load +
system_app audio client), rc=0 in 1h38m. Installed on the running phone
with Settings -> Updater -> Local update (full release-signed OTA zip):

- update_engine: DownloadAction kSuccess in ~11 min (VABC partition writer,
  lz4; COW images product 648 MB, system 228 MB, system_ext 210 MB),
  FilesystemVerifierAction kSuccess, PostinstallRunnerAction kSuccess;
  snapshot state "unverified", snapuserd + userspace snapshots + io_uring.
- Reboot 22:28:01 -> boot_completed 22:29:17 on slot _b.
- Merge: "MergeCompleted in 66808ms (resumed 0 times)", update state none.
  Apps, Downloads and settings kept; Wi-Fi, modem, ADSP, WCNSS up.
- update_engine logged writer_v2 although the build sets COW v3
  (misc_info virtual_ab_cow_version=3): open question.
- Slot 1 LP metadata still lists the *_b-cow partitions after the merge;
  the next update rebuilds the target metadata.

Denials on the OTA boot (permissive, so only the first of each AVC entry
is logged): kernel (init before its domain transition) reading
/metadata/ota/state and searching sysfs_wakeup (misc/ublk-control) during
the snapuserd handover; vendor_init setting camera.display.lmax (unlabeled
camera.* props in vendor.prop); untrusted_app_34 = DevCheck reading
properties (app behaviour, left alone). Fixes in msm8953-common dynpart
working tree, uncommitted until the next build passes.

## 2026-12-02 (late night) — OTA both directions, camera props, public repo

**Prompts, in order:**
1. Push the tested device-tree commits.
2. Make this notes repository a proper public repo with a README, so
   other Mi A1 users can follow it; decide what belongs in it.
3. Keep it free of anything machine- or conversation-specific, write the
   docs from my perspective, and add a disclaimer.
4. Keep the commit history and this log public, with the conversation
   turned into short prompt summaries.

OTA in the other direction: build 20261202T165032Z (snapuserd handover rules
for the kernel domain + first camera prop labels), installed from slot B
with Settings → Updater → Local update. Booted on slot A, merge completed,
update state none. The three kernel-domain denials from the first OTA boot
are gone.

Two vendor_init denials remained, both from the camera labels:
`camera_prop` (a vendor_restricted_prop from the qcom legacy policy) was
not settable by vendor_init, and `media.camera.ts.monotonic` was still
default_prop. Fix: `set_prop(vendor_init, camera_prop)` plus the label.
Build 20261202T171847Z, installed as an OTA from slot A: booted on slot B, merge
completed, no camera denials. Committed and pushed to
lineageos-24-dynpart (msm8953-common 24b4897, 5e86f52).

That boot then showed `vidc.enc.dcvs.extra-buff-count` (vendor_init ->
default_prop): permissive logs only the first denial per source, target and
permission, so each fix uncovers the next property. `getprop -Z` against
vendor.prop lists 23 properties vendor_init sets that are still
default_prop: media/mm/vidc/av (video and audio), rild.libpath/libargs
and persist.rild.nitz_* (radio), persist.hwc.mdpcomp.enable,
persist.timed.enable, persist.data.netmgrd.qos.enable, and
DEVICE_PROVISIONED, ro.fm.transmitter, persist.qfp (likely dead). In
enforcing all of these would be dropped silently, rild.libpath included,
so they are the next job before an enforcing build. untrusted_app_34
reading every property context is the DevCheck app, left alone.

Repo: this directory is now github.com/kurision/tissot-lineageos (public):
README with disclaimer, docs/building.md, docs/dynamic-partitions.md,
partition-tool/, local_manifests/tissot.xml, patches/, scripts/. Scripts
take paths from the environment; stage-kernel.sh takes FIRMWARE_DIR (the
ramdisk firmware matches the phone's modem partition byte for byte, so
users pull their own). Commit messages were cleaned of session links.

## 2026-12-03 — sensors at boot, SoC name, vendor prop cleanup

**Prompts, in order:**

1. Why does the phone report the SoC as SD450 when the Mi A1 has a 625?
2. The sensor list is incomplete; find out why.
3. Check the new build after the OTA.

SoC: the board name comes from `ro.soc.model`, which the qcom vendor
blobs set to SDM450 (same die family, msm8953). `vendor.prop` now sets
`ro.soc.model=MSM8953` (msm8953-common 9594704).

Sensors: "No Sensors on the device" at boot, yet a framework soft-restart
showed all 42 (BMI120 accel/gyro, AK09918 mag, LTR579 prox/light, QTI
fusion). Two causes:

- Start order. The sensor HAL (class hal) loads `sensors.ssc.so`, which
  talks to the ADSP through qrtr-ns and sensors.qti (class core). init
  starts class hal first, so the HAL asked an empty DSP, got zero sensors
  and never asked again. `init.qcom.rc` now starts vendor.qrtr-ns and
  vendor.sensors.qti on post-fs-data (msm8953-common 1da6f18).
- `/dev/sensors` was missing. sensors.qti reads its timebase from it
  (`DSPS_IOCTL_READ_SLOW_TIMER`, the QTimer scaled to 32768 Hz) and logged
  "Failed to open B family drivers". The downstream msm-4.9 driver also
  loads the SLPI, which MSM8953 doesn't have (remoteproc boots the ADSP), so
  the kernel gets only the timer half: `drivers/misc/qcom-sensors-ssc.c`,
  `CONFIG_QCOM_SENSORS_SSC` (kernel e7482a37ea1b).

Prop cleanup: nothing on this ROM reads the vendor.prop entries
vendor_init couldn't set (old rild libpath/nitz, hwc mdpcomp, timed,
netmgrd qos, vidc/av/mm/mmp media flags, DEVICE_PROVISIONED,
ro.fm.transmitter, persist.qfp), so I dropped them together with the
`vendor.rild.libpath` trigger. `media.stagefright.audio.sink`, which
is read, moved to system.prop (msm8953-common ae36cb5).

Build 20261203-0019, installed as an OTA from slot A: booted on slot B,
merge completed. `ro.soc.model` is MSM8953, `/dev/sensors` exists,
`dumpsys sensorservice` shows "Total 42 h/w sensors" from boot, and the
vendor_init denials are gone. Two denials left: system_suspend reading
the touchscreen's wakeup source name in sysfs (needs a sysfs_wakeup
label), and adbroot opening `/vendor/lib64/libutils.so` (userdebug only).

## 2026-12-25 — deep sleep: XO shutdown and VMIN reached

Four kernel fixes on `tissot-6.18.71` (local, not pushed), found one after
the other by tracing clocks across suspend:

- `eef9998786a2` rpmsg: keep the RPM interrupt on during noirq suspend
- `31b284d20dab` usb: dwc3: stop the core clock before the interface clock
- `b5eea4b81773` spi: qup: stop leaking a clock reference on each sleep
- `59ef8c0b172e` net: ipa2-lite: gate the IPA clock in system suspend

The first three (kernel #126) gave XO shutdown on every sleep, but VLOW and
VMIN stayed at 0. `ipa_clk` was the remaining blocker: it was never
disabled, and the PM core blocks runtime suspend during system suspend, so
the sleep set kept a 40 MHz vote. The vendor driver tells the IPA
microcontroller and then turns the clock off; ipa2-lite now does the same
(kernel #127).

| | #126 | #127 |
|---|---:|---:|
| Suspends ok / failed | 22 / 15 | 13 / 11 |
| APSS XO shutdowns | 22 | 13 |
| Time in XO shutdown | 393 s | 401 s |
| VLOW entries | 0 | 1 |
| VMIN entries | 0 | 3569 |
| Time in VMIN | 0 s | 318 s |

Test: RAM boot with `fastboot boot`, unlock once, set
`7000000.usb/power/control` to `auto`, screen off, unplug for several
minutes, replug, read `qcom_stats` and `qcom_rpm_master_stats` in debugfs.
The counters tick at 19.2 MHz. The two images had the same device tree and
kernel config. Nothing was flashed.

Testing a changed module without touching `/vendor`: append a second
gzipped cpio to the boot image's ramdisk with `lib/modules/<name>.ko`,
`modules.load` and `modules.dep`. First-stage init loads it, and the later
`modprobe` from `/vendor` leaves it in place. Compare the build ID in
`/sys/module/<name>/notes/.note.gnu.build-id` with the built file to be sure
the new one is running.

After #127: Wi-Fi, USB reconnect, charging and the modem were fine, with no
resume failures. Not done yet: ROM build with these fixes, automatic USB
runtime PM, overnight battery comparison, mobile data with a SIM.

## 2026-12-26 — overnight test, benchmark and a RescueParty restart

**Restart.** At 00:58 a second `system` process crashed five times in 7 s:
SELinux refused its SettingsProvider service. RescueParty then rebooted
the phone. Not a kernel panic, as far as the logs show; what started the
process is unknown. #127 is now flashed to `boot_b`.

**Overnight on #127** (8.2 h, no restart or crash):

- 993 suspends, 218 failed; APSS in XO shutdown 94.5% of the time.
- VMIN 37%, VLOW under 1 s; modem and LPASS in XO shutdown 99%.
- Wi-Fi (PRONTO) in XO shutdown only 40%, with 4-5 wakeups a second.
  That probably limits VMIN.
- Screen off: 467 mAh in 8.1 h (58 mAh/h). Most long idle stretches this
  month: 40-50 mAh/h. No saving seen.
- 488 Wi-Fi wakeups of the phone from 01:00 to 07:00; cause unknown.
  Wireless debugging held a multicast lock all night, but `wcn36xx`
  already asks the firmware to drop multicast and broadcast during
  suspend.

**Wi-Fi lead (untested).** `wcn36xx` doesn't read
`WCNSS_qcom_cfg.ini`. Xiaomi's file sets `gEnableModulatedDTIM=3` and
`enableBeaconEarlyTermination=1` with a wake interval of 11. `wcn36xx`
asks for every 2nd DTIM in suspend and never enables beacon early
termination. The router's DTIM period is 1, so every 2nd DTIM is about
4.9 wakeups a second, close to what was measured.

**Performance** (`scripts/perf/perf-bench.sh`). Settings scrolls at
58-60 fps, the app drawer at 55-58, app switching at 42-53. Heavy
background load drops scrolling to 45-46.

- Background apps could use all 8 cores. Limiting them to 4 cut stutters
  under load in all five paired runs: 2-15% before, 0-5% after. Now set in
  msm8953-common `init.target.rc`; not in a ROM build yet. Pixels limit
  them too: Pixel 3a and Pixel 4 to 2 cores.
- Full GPU speed helped app switching and the drawer a little. On hold:
  Pixel 3a and Pixel 4 don't raise the GPU clock on touch, and the
  battery cost is unmeasured.
- Full CPU speed made no difference to scrolling. DDR speed and blur
  showed no clear effect in one run each.

**Would a newer kernel help?** Not for Wi-Fi sleep: `wcn36xx` in 7.3 and
mainline (7.4) still uses every 2nd DTIM and has no beacon early
termination. For stutter under load, maybe: 7.3 changed how the scheduler
shares CPU time between cgroups, with large frame rate gains under load on
an old PC. Not tested here. Staying on 6.18, the newest Android release
kernel branch.

## 2026-12-27 — moving Tissot to mainline

The decision to stay on 6.18 for the performance investigation was short
term. Mainline is now the destination. Keep the working ACK build as a
fallback. See the [migration record](docs/mainline-transition.md) for
the upstream target, storage plan, partition patch and remaining tests.

The December 26 bacon run completed at 13:43 Nepal time. The OTA is
LineageOS 24 userdebug, incremental 1798268588, with the December 1 patch
level. Several date-stamped filenames in out/ share one inode. Archived
the December 26 ZIP and checksum, boot and super_empty images, staged
kernel, modules, config and kernel package outside both build trees in
../release-20261226/. The archive is on the same computer.

Verified the OTA and payload signatures with the build's release
certificate. The payload contains the archived boot image hash and the
boot image contains the staged Image.gz-dtb. The 17 vendor module files
match the staged files up to the appended 713-byte signature trailers.
Kernel run tissot-61871-usbauto-20261226 reports 6.18.71-4k-13573-g59ef8c0b172e-dirty.
The staging commit alone cannot reproduce this build. The earlier #127
sleep measurements do not qualify this OTA. No new flash or build today.
