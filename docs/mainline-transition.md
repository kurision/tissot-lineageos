# Moving the Mi A1 to mainline Linux

Decision recorded 2026-12-27. Move ongoing Tissot development to
LineageOS 24 on the MSM8953 community kernel to reduce the work of carrying
Qualcomm vendor drivers across kernel upgrades. Keep ACK 6.18 available
for recovery until mainline passes the checks below. The community kernel
still has out-of-tree changes.

## Current checkpoint

The [ACK port](porting.md) boots Android 17 with KGSL and MDSS. Earlier
builds demonstrated camera enumeration, audio, Wi-Fi, deep sleep and OTA
merges in both directions. See the [test log](../LOG.md) for dates and
[known issues](bugs.md) for coverage. The December 26 fallback is an
untested OTA as a complete package. Its SHA-256 is
`0dc5d3c7c32a588c6e23423275586f3e9b9d10516f05609c1ee82daeb83aa69c`.

The [upstream Tissot product](https://github.com/me-cafebabe-aosp-mainline/android_device_xiaomi_mi89xx-mainline/tree/lineage-24.0/tissot_mainline)
is `lineage_tissot_mainline`. The [experimental manifest](../local_manifests/tissot-mainline.xml)
lists all 33 additional projects, including the [MSM8953 kernel](https://github.com/msm8953-mainline/linux/tree/7.1.3/main).
The branch names resolved at inspection time and can move. The manifest
does not pin the base platform or include the existing Xiaomi vendor tree.
The product copies A506 firmware from vendor/xiaomi/msm8953-common.

The [partition patch](../patches/tissot-mainline-dynpart.patch) was checked
against the upstream mi89xx tree at revision 9841cebbcb. Its hunks matched
in memory. No mainline checkout, build, flash or boot test has taken place.

## Storage and source preparation

- The Android volume had 26 GiB free. The existing output used 135 GiB,
  the repo metadata 101 GiB and ccache 13 GiB. Keep the 80 GiB of disk
  swap available for builds on this 16 GiB host. Only zram was active at
  inspection time.
- Reuse the existing platform sources where possible and budget for one
  active output tree. Removing the old output could leave about 161 GiB
  before sync. Verify free space again and get approval before cleanup.
  Preserve the release archive, signing keys, local changes and a recovery
  path first. Copy the archive off the machine for disk failure protection.
- Avoid syncing over hardware/sony/timekeep. The existing LineageOS fork
  and mainline fork use different APEX names. Isolate that checkout or
  use a separate source tree. Review dependencies and the upstream kernel
  patch instructions before syncing. Verify the firmware inputs.
- Check the patch with git apply --check from device/xiaomi/mi89xx-mainline.
  Adapt [the build wrapper](../scripts/build-tissot.sh) before using it for
  mainline. Its existing staging and hash checks are for ACK prebuilts.

## Keep the existing disk layout

Preserve the [GPT and Virtual A/B layout](dynamic-partitions.md). The stock
system slots are now 1 MiB bootloader stubs. Never write an upstream 3 GiB
system image to them. Keep both 64 MiB boot slots and recovery-as-boot.
Use 6,504,316,928 bytes for super and 6,500,122,624 bytes for the logical
group. Mount system, system_ext, product and vendor as logical ext4
partitions. Keep logdump for metadata and the current file encryption
options for userdata. The patch removes automatic formatting flags.
A normal boot still attempts to mount data. Key compatibility is unknown.

## Acceptance checklist

- [ ] Verify the merged kernel config includes device mapper, DM_SNAPSHOT,
  filesystem and encryption support. Check lk2nd, DTB selection, boot image
  size, recovery, fastbootd and logical image sizes with lpdump.
- [ ] Back up user files and device-specific partitions off-device. Confirm
  no snapshot merge is pending. Test a temporary recovery boot with data
  unmounted before attempting any writes. Verify ADB, slots and super mapping.
- [ ] Confirm boot, display, touch, Freedreno acceleration, charging, USB,
  Wi-Fi, Bluetooth, audio, calls, mobile data, VoLTE, GPS, sensors, camera,
  torch, fingerprint, encryption and enforcing SELinux on the phone.
- [ ] Compare suspend, wakeups, battery drain and UI latency with ACK under
  equivalent conditions. Test Virtual A/B update and merge in both directions,
  addon preservation and recovery after an interrupted update.
- [ ] Demonstrate rollback to a compatible signed ACK installation with the
  same GPT. Switching slots alone cannot restore overwritten super contents.
  Document remaining regressions before making mainline the default.
