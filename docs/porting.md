# Tissot porting inventory

Last reviewed 2026-12-06. This tracks Tissot-specific integration work for
LineageOS 24 and ACK 6.18. Record the donor or upstream source, the
destination commit, and the build or device test that backs each entry.
Local commits may be absent from the published branches. For symptoms
and reproduction details, see [known bugs](bugs.md). For kernel bring-up
history, see the [kernel porting reports][kernel-reports].

The kernel history has two steps. The [6.12 bring-up][stock-to-612]
adapted the CAF 4.19 interfaces on ACK android16-6.12. The
[6.18 bring-up][handoff-618] followed the forward-port of that work to
ACK android17-6.18. The early reports preserve findings for their own
boot images. The verification column below records the coverage we have
for the later port.

## Drivers and kernel forward ports

| Area | Source and integration | Verification |
|---|---|---|
| ACK 6.18 board support | The existing Tissot 6.12 port and its CAF 4.19 drivers were forward-ported to android17-6.18 in [kernel `307af7017b00`][base]. This includes the CAF camera, KGSL, display and audio interfaces needed by vendor userspace. | The current ROM boots on the staged 6.18.66 kernel. Display, GPU rendering, audio playback and three camera devices were checked during bring-up. Other functions have their own test coverage. |
| Display, GPU and ION | The 6.12 import `a1f811bff354` brought in CAF MDSS, panel/WLED support and ION. The 6.18 carry retained KGSL and the vendor EGL ABI, restored the fbdev blank notifier, and adapted the IOMMU and interconnect paths. Kernel `2ea7a92e92ac` fixes mapping of the original framebuffer entries. | The UI runs with GPU rendering. UBWC is disabled as a workaround for display artifacts, and sustained graphics and resume stability still need qualification. |
| Wi-Fi | In-tree wcn36xx with WCNSS firmware and the device's NV data. [Tissot `ae29bb8`][wifi] selects a single interface for station or SoftAP. Kernel `c961272c1928` removes the experimental STA+AP interface combination from newer source. | Station and hotspot have been exercised on the port. The staged kernel identifies as `17f75107f984-dirty`. The later source revert still needs a fresh kernel build and a phone test. Screen-off wireless ADB remains intermittent. |
| Camera flash and torch | The downstream PMI8950 flash controller, PON supply gate, and CAF camera triggers were adapted for 6.18 in local kernel `082f8963660f`. The canonical config enables the driver in `0eb0175607a1`. | The driver linked into the `tissot-ir-voip-flash-20261206` kernel. Probe, the Quick Settings tile, and flash photography still need a phone test. |
| IR blaster | Local kernel `cef17a065c5e` restores the donor's Peel transmit interface on SPI6 using PM8953 L8. It retains the shipping HAL's ioctl and mapped buffer format. The canonical config enables the driver in `0eb0175607a1`. | The driver linked into the `tissot-ir-voip-flash-20261206` kernel. The installed SELinux policy already allows the HAL to open, map and issue ioctls on the labeled node. Verify transmission with a receiver. |
| Modem data | The msm8953-mainline IPA v2 driver was imported in [kernel `9886ea448fd4`][ipa], with CAF rmnet ioctls and device-tree wiring in subsequent commits. Vendor `b9ef8a9` allows netmgrd to select rtnetlink rmnet on 6.x. | The staged kernel includes the IPA module. Mobile data and voice calls on the current ROM need a SIM test. |
| Camera HAL compatibility | The CAF camera and JPEG interfaces are carried by `307af7017b00`. Tissot `e2650fd` waits for all probed camera nodes and `b927253` exposes telephoto in Aperture. | Android enumerates three cameras. Front camera calibration remains open. |
| Venus video codec | CAF VIDC 3.x entered the 6.12 tree in `1692d33da812`. The 6.18 port adapted V4L2 file-handle lifetime and restored legacy control dispatch. Kernel `2095d6e4c8b1` invalidates encoded buffers on dequeue. | The kernel exposes the codec path. Confirm hardware encoder selection and complete an AVC encode on the current ROM. |
| Audio ABI | The CAF audio stack was carried forward in `307af7017b00`, with compress-offload UAPI in [kernel `11da7aa3f4af`][audio] and a hostless latency change in `28a091c77642`. Local kernel `6744f21de471` restores the Q6 VoIP front end on PCM device 3 for the mono PCM formats used by the shipping HAL. | Regular playback works on the earlier ROM. The new front end linked into `platform_dlkm.ko` in build `tissot-ir-voip-flash-20261206`. Test two-way VoIP and retest standard playback, recording, calls, and headset routes after installing the port. |
| Slimbus, Bluetooth and DSP transport | The 6.12 port added the Bluetooth SMD packet transport in `d3aafc9148b3`. The 6.18 carry restores Qualcomm Slimbus control and retains the WCNSS, MSS and ADSP firmware paths, QRTR/SMD and FastRPC integration. | Bluetooth scanning and audio playback have been observed. Test Bluetooth audio and DSP-dependent routes on the current ROM. |
| USB PHY, gadget and host | The 6.18 DWC3 port keeps VBUS notifications for the CAF charger. Kernel `8a3a1989fc72` and `c2469f23c5c1` add host VBUS and board wiring. The PHY sequence was changed in `12d1e73e2408` through `4ebc399a50ce`. | USB ADB works. Validate host VBUS, MTP, tethering and cold plug/resume on the same image. |
| Charging and fuel gauge | CAF QPNP SMB charger and fuel gauge carried forward, with a measured USB input voltage in `5f74aead82f6`, learned capacity reporting in `055aac156e44`, and cycle reporting in `5eb588370268` and `8dbb88c70812`. | Android exposes the charger-backed battery supply. Validate current and runtime estimates against a measured charge/discharge cycle. |
| Haptics, backlight and LEDs | The Qualcomm SPMI haptics driver and PMI8950 board setup are in `fc0d9b73335c`, `1260bdb01716`, and `8772bada7306`. QTI effects were adapted through `76966c0401e7`. AW2013 blink and the key backlight are in `813de3c4de62` and `cf6e5681008c`. | Vibration works and the white notification and button-backlight LED nodes are present. Test the predefined vibration effects and notification blink behavior. |
| Touch, fingerprint and sensors | The 6.12 Goodix port was added in `e339b0d2fa68` and enabled in `655f17a15a8d`. The 6.18 port adds EDT gesture IRQ handling and retry through `cf12928bcd5d`. Kernel `e7482a37ea1b` adds the Qualcomm sensor daemon's device node. | Touch and sensor enumeration work. Check Goodix enrolment and repeatable double-tap wake after suspend. |
| Wake and power domains | The port added the MSM8953 MPM wake map and timer handling in `63f6f3513cb7`, `a3d5885543b9`, and `7341cafad6a7`. System power collapse was added in `68e62361c03a` and removed from cpuidle in `91e5d78fb757`. | The current phone reaches s2idle. The deepest Qualcomm sleep counters still need to advance in an unplugged test. |
| TrustZone and Android compatibility | QSEECom and ION came from the 6.12 import `a1f811bff354`, ashmem was enabled in `35658ef32e03`, and KernelSU-Next was vendored in `0dc8a3c31aec`. The 6.18 port updates memory and firmware APIs used by QSEECom. | Earlier bring-up exercised selected QSEE and keymaster transactions. KernelSU root works on the current phone. |
| Diagnostics and recovery | The CAF DIAG transport carried over in `307af7017b00`. The 6.18 port adds a TrustZone log reader in `81ef1f785fed`, panic warm reset in `dc891e29fc54`, and pstore/logdump protection in `492138e20bbc`. | Bring-up captured boot and crash logs. Retest the full DIAG route and retained logs on a known image if that path is needed. |
| Scheduler and configuration | The experimental BORE 6.6.3 port on 6.12 (`f11c83bc43d5`) was replaced by the BORE 7.0.0 patch for 6.18 in `307af7017b00`, retaining Android scheduler hooks. The merge history records later BORE sync points, including `e6550153929d`. | The port boots. A controlled comparison is needed to quantify scheduling or battery impact. |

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
| Driver-core probe and power-domain lifetime | The 6.18 port brings back upstream probe readiness in `e86bfba35454`, supporting driver-core and firmware-node flag changes through `f69a7ddeea46`, and genpd device-link teardown ordering in `1d2219fe1de0`. | All are in the staged kernel's source ancestry. The current ROM boots. No controlled reproduction of the individual races was run for this inventory. |

## Remaining ports and device tests

| Item | Next evidence needed |
|---|---|
| PMI8950 flash and torch | Boot the new kernel, confirm the Camera HAL reports flash on the intended camera, then test the tile and a flash photo. |
| IR blaster | With the port installed, check that the shipping HAL can open `/dev/peel_ir` and transmit a known remote command to a receiver. |
| Compressed VoIP | Verify PCM device 3 and the `Voip` mixer controls on boot, then run a two-way call through the CAF HAL's compressed-VoIP route. |
| Deep sleep and screen-off Wi-Fi | Reproduce unplugged with a fixed build and measure Qualcomm sleep counters. Separate PSCI idle failures from Wi-Fi wake traffic. |
| UBWC and front camera calibration | Trace the GPU's UBWC path before re-enabling it. Compare the front EEPROM map and readout against stock. |
| Fingerprint, FM, cellular, USB and other audio modes | Verify enrolment, FM reception, calls, SMS, mobile data, MTP, tethering, microphone and headset on the current ROM before choosing another port. |
| Hardware RNG | Confirm the required userspace ABI and whether the existing driver's crypto RNG path can satisfy it. Android currently has a software fallback. |

[kernel-reports]: https://github.com/kurision/tissot-kernel-port/tree/6.18-lts/porting
[stock-to-612]: https://github.com/kurision/tissot-kernel-port/blob/6.18-lts/porting/REPORT-stock-to-target-msm8953.md
[handoff-618]: https://github.com/kurision/tissot-kernel-port/blob/6.18-lts/porting/HANDOFF-6.18-bringup.md
[base]: https://github.com/kurision/tissot-kernel-port/commit/307af7017b00
[wifi]: https://github.com/kurision/device_xiaomi_tissot/commit/ae29bb8
[ipa]: https://github.com/kurision/tissot-kernel-port/commit/9886ea448fd4
[audio]: https://github.com/kurision/tissot-kernel-port/commit/11da7aa3f4af
[thermal]: ../patches/hardware-linaro-libpm-tissot-thermal.patch
[wrapper]: ../patches/system-fs-fs_mgr-tissot-userdata-wrapper.patch
[block-patch]: https://patchwork.kernel.org/series/1206155/
