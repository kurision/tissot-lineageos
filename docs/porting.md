# Tissot porting inventory

Last reviewed 2026-12-06. This tracks Tissot-specific integration work for
LineageOS 24 and ACK 6.18. Record the donor or upstream source, the
destination commit, and the build or device test that backs each entry.
Local commits may be absent from the published branches. For symptoms
and reproduction details, see [known bugs](bugs.md). For kernel bring-up
history, see the [kernel porting reports][kernel-reports].

## Drivers and kernel forward ports

| Area | Source and integration | Verification |
|---|---|---|
| ACK 6.18 board support | The existing Tissot 6.12 port and its CAF 4.19 drivers were forward-ported to android17-6.18 in [kernel `307af7017b00`][base]. This includes the CAF camera, KGSL, display and audio interfaces needed by vendor userspace. | The current ROM boots on the staged 6.18.66 kernel. Display, GPU rendering, audio playback and three camera devices were checked during bring-up. Other functions have their own test coverage. |
| Wi-Fi | In-tree wcn36xx with WCNSS firmware and the device's NV data. [Tissot `ae29bb8`][wifi] selects a single interface for station or SoftAP. Kernel `c961272c1928` removes the experimental STA+AP interface combination from newer source. | Station and hotspot have been exercised on the port. The staged kernel identifies as `17f75107f984-dirty`. The later source revert still needs a fresh kernel build and a phone test. Screen-off wireless ADB remains intermittent. |
| Camera flash and torch | The downstream PMI8950 flash controller, PON supply gate, and CAF camera triggers were adapted for 6.18 in local kernel `082f8963660f`. | Both C files passed Clang syntax checks, and the Tissot device tree compiled with the flash phandles. Kernel linking, probe, the Quick Settings tile, and a flash photo still need testing. |
| Modem data | The msm8953-mainline IPA v2 driver was imported in [kernel `9886ea448fd4`][ipa], with CAF rmnet ioctls and device-tree wiring in subsequent commits. Vendor `b9ef8a9` allows netmgrd to select rtnetlink rmnet on 6.x. | The staged kernel includes the IPA module. Mobile data and voice calls on the current ROM need a SIM test. |
| Camera HAL compatibility | The CAF camera and JPEG interfaces are carried by `307af7017b00`. Tissot `e2650fd` waits for all probed camera nodes and `b927253` exposes telephoto in Aperture. | Android enumerates three cameras. Front camera calibration remains open. |
| Audio ABI | The CAF audio stack was carried forward in `307af7017b00`, with compress-offload UAPI in [kernel `11da7aa3f4af`][audio] and a hostless latency change in `28a091c77642`. | Playback works. Compressed VoIP still needs a port or another supported route. Retest calls, recording, and headset routes on the current ROM. |

## HALs and ROM features

| Area | Source and integration | Verification |
|---|---|---|
| Thermal | Linaro libpm AIDL thermal HAL, enabled by Tissot `25e812b`. [The libpm patch][thermal] adds thermal netlink polling alongside Binder. Common tree `1751088` removes duplicate setup for the Qualcomm thermal daemon. | On-device `dumpsys thermalservice` reported HAL Ready and AIDL 3 connected. Exercise thresholds and callbacks under a controlled load. |
| Fastbootd | Tissot `8553f4c` adds the AIDL fastboot HAL for logical partitions. | See [partition and recovery validation](dynamic-partitions.md). |
| Virtual A/B and GApps | Lineage's dm-snapshot restoration in fs_mgr `6db70ed0`, [Tissot's userdata wrapper][wrapper] in fs_mgr `f65113a5`, and Tissot `f03f3dc` select writable kernel snapshots for stock `addon.d`. | The Dec 5 kernel-snapshot test kept MindTheGapps through OTA and merge. The Dec 6 userspace-snapshot test lost it after a target mount returned EIO. The `f03f3dc` rebuild needs its own OTA test. |
| Power HAL | Lineage libperfmgr with board-specific CPU, GPU, and double-tap-to-wake settings. Common tree commits `71c82dc`, `d897e7f`, `e020484`, and `f529de2` adjust sysfs access and ownership. | With Encore Tweaks disabled, `force_clk_on` stayed at `0644` after reboot and toggled on and off during app launch in enforcing mode. Encore's profile applies `0444` and can reintroduce the failure. |
| SELinux | Common tree `50b84a7` removes the permissive boot parameter. | The Dec 6 userdebug build reported enforcing. Wi-Fi and memtrack denials still need targeted investigation. |

## Kernel backports

| Change | Source and integration | Verification |
|---|---|---|
| Block plug timestamp ordering | An [upstream posted patch][block-patch] was brought to 6.18 in kernel `bd29f9571c8d`. | The failing arm64 instruction order was confirmed in older images. The commit records that it was not built at the time. Current phone boots do not exercise this race as a controlled test. |
| IOMMU attach callback | Linux 6.18.57 backported the IOMMU old-domain argument. Kernel `31ab6e6b4e66` adapts Android's pKVM pv-IOMMU and SMMUv3 callbacks. | The port moved to 6.18.66. Tissot's staged config disables protected KVM, so booting it does not validate pKVM runtime behavior. |

## Remaining ports and device tests

| Item | Next evidence needed |
|---|---|
| PMI8950 flash and torch | Build and boot the new kernel, confirm the Camera HAL reports flash on the intended camera, then test the tile and a flash photo. |
| IR blaster | Recover the stock board wiring and carrier requirements. Enable the matching kernel driver and test the existing IR HAL with a receiver. |
| Compressed VoIP | Identify the vendor HAL route and decide whether to forward-port `msm-pcm-voip-v2` or use an existing PCM route. |
| Deep sleep and screen-off Wi-Fi | Reproduce unplugged with a fixed build and measure Qualcomm sleep counters. Separate PSCI idle failures from Wi-Fi wake traffic. |
| UBWC and front camera calibration | Trace the GPU's UBWC path before re-enabling it. Compare the front EEPROM map and readout against stock. |
| Fingerprint, FM, cellular, USB and other audio modes | Verify enrolment, FM reception, calls, SMS, mobile data, MTP, tethering, microphone and headset on the current ROM before choosing another port. |
| Hardware RNG | Confirm the required userspace ABI and whether the existing driver's crypto RNG path can satisfy it. Android currently has a software fallback. |

[kernel-reports]: https://github.com/kurision/tissot-kernel-port/tree/6.18-lts/porting
[base]: https://github.com/kurision/tissot-kernel-port/commit/307af7017b00
[wifi]: https://github.com/kurision/device_xiaomi_tissot/commit/ae29bb8
[ipa]: https://github.com/kurision/tissot-kernel-port/commit/9886ea448fd4
[audio]: https://github.com/kurision/tissot-kernel-port/commit/11da7aa3f4af
[thermal]: ../patches/hardware-linaro-libpm-tissot-thermal.patch
[wrapper]: ../patches/system-fs-fs_mgr-tissot-userdata-wrapper.patch
[block-patch]: https://patchwork.kernel.org/series/1206155/
