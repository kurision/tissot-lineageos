# Known bugs and status

What works, what doesn't, and what was fixed where, for LineageOS 24 on the
Mi A1 with the 6.18 kernel. Last checked on my phone on **2026-12-04**
with build `lineage-24.0-20261203` (userdebug, SELinux permissive) and
kernel 6.18.66.

Commits link to the repository they're in:
[kernel](https://github.com/kurision/tissot-kernel-port) (`6.18-lts`),
[msm8953-common](https://github.com/kurision/device_xiaomi_msm8953-common),
[tissot](https://github.com/kurision/device_xiaomi_tissot) (both
`lineageos-24-dynpart`),
[vendor](https://github.com/kurision/vendor_xiaomi_msm8953-common)
(`lineageos-24`), and this repository. A commit marked *(local)* is
tested on my phone but not pushed yet.

**Status key:** **Open** — broken, no fix yet. **Workaround** — usable,
but the real cause isn't fixed. **Fixed** — fixed and checked on the
phone. **Untested** — I couldn't test it yet (see why).

## Summary

| Area | Status |
|---|---|
| Boot, display, touch, audio playback, vibration, sensors (42), cameras (3, incl. telephoto) | Working |
| Wi-Fi client | Working |
| Wi-Fi hotspot | Working; after a hotspot, Wi-Fi keeps the hotspot's MAC (**Open**, B12) |
| Bluetooth | On and scanning; audio untested |
| GPS | Working with XTRA (fix time not measured) |
| Camera LED flash / torch | **Open** (B2) |
| IR blaster | **Open** (B3) |
| Battery / deep sleep | Deep sleep **fixed** in the kernel, not in a ROM build yet; no battery saving seen yet (B4) |
| SELinux | Permissive; no denials left on boot and camera use |
| Calls, SMS, mobile data | **Untested** (no SIM in my phone) |
| Fingerprint | **Untested** (HAL up, enrolment not tried) |
| FM radio, microphone, headset, USB tethering/MTP | **Untested** |
| OTA updates (Virtual A/B), both slot directions | Working |

---

## Open

### B2. No camera LED flash or torch

- **How it shows:** no flash button in the camera, and no flashlight tile.
  `dumpsys media.camera` reports `Has a flash unit: false` on all three
  cameras.
- **Cause:** the PMI8950 flash LED isn't described in the 6.18 device
  tree. The donor tree's camera node pointed at a `qcom,camera-flash` node
  that this tree doesn't have (see the comment in
  `msm8953-xiaomi-tissot-camera.dtsi`).
- **To do:** port the PMI8950 flash LED (upstream `leds-qcom-flash` doesn't
  cover PMI8950; the downstream `qpnp-flash` does) and hook it to the
  camera's flash node.

### B3. IR blaster doesn't work

- **How it shows:** IR remote apps find no IR transmitter, or send nothing.
- **Cause:** the IR HAL is registered, but the kernel has no IR transmitter
  driver (`CONFIG_IR_SPI` off) and no device-tree node, so `/dev/lirc0`
  doesn't exist.
- **To do:** add the IR LED node from the stock device tree, enable the
  driver, and check what the IR HAL expects.

### B4. Battery drain at idle

- **Status:** Fixed in the kernel on `tissot-6.18.71` *(local)*, checked
  with a temporarily booted kernel on 2026-12-25. Not in a ROM build yet.
- **How it showed:** idle screen-off current of about 11 mA, and
  `qcom_stats` had `vlow` and `vmin` at count 0. The APSS never reached XO
  shutdown and the SoC never reached VDD minimisation.
- **Cause:** drivers left clocks running, or failed to change them, across
  suspend. Four fixes, all *(local)*:
  - `eef9998786a2`: the RPM interrupt was off during noirq suspend, so
    clock requests timed out.
  - `31b284d20dab`: the USB interface clock stopped before the core clock,
    which then failed to halt.
  - `b5eea4b81773`: the SPI controller leaked a clock reference on each
    sleep, which held XO on.
  - `59ef8c0b172e`: the IPA clock kept a 40 MHz vote in the sleep set,
    which kept the SoC out of VMIN.
- **Result:** 13 of 13 sleeps reached XO shutdown, with 318 s of 401 s in
  VMIN. Without the IPA fix, 22 of 22 reached XO shutdown and none VMIN.
  See the 2026-12-25 entry in [LOG.md](../LOG.md).
- **Overnight (2026-12-26, 8.2 h):** XO shutdown 94.5% of the time, but
  VMIN only 37% and no battery saving: 58 mAh/h with the screen off,
  against 40-50 on most earlier long idle stretches. The Wi-Fi chip was
  in XO shutdown only 40% of the time, which probably limits VMIN.
- **To do:**
  - Make USB runtime PM automatic. The tests set
    `7000000.usb/power/control` to `auto` by hand.
  - Let the Wi-Fi chip sleep longer: try Xiaomi's DTIM and beacon early
    termination settings in `wcn36xx` (see the 2026-12-26 log entry).
    Then repeat the overnight test.
  - Test mobile data with a SIM, including data arriving during suspend.
  - Look into the aborted suspends (`qpnp_fg_update_temp` is a common
    source) and the remaining USB PHY (`HS-PHY`) warnings.
  - Find what wakes the screen now and then (an RTC alarm → SystemUI
    RingtonePlayer → a notification).

### B5. GPU compression (UBWC) is turned off

- **Status:** Workaround ([msm8953-common db3fb5e](https://github.com/kurision/device_xiaomi_msm8953-common/commit/db3fb5e)).
- **How it showed:** with UBWC on, a 1–2 frame bright blue/cyan flash on
  large changes (the shade over the app drawer, the PIN pad).
- **Cause:** a 6.18 runtime problem in the GPU's UBWC path (cache
  maintenance or SMMU mapping of the metadata planes). The UBWC settings
  match the stock kernel.
- **Cost:** more memory bandwidth for the display.
- **To do:** trace KGSL with UBWC on, then turn it back on.

### B6. Compressed VoIP audio is probably broken

- **Status:** Open, partly worked around in [kernel 20bb82539992](https://github.com/kurision/tissot-kernel-port/commit/20bb82539992).
- **How it shows:** `Invalid FE ID 30` in the kernel log. VoIP calls in
  apps that use the compressed VoIP path may have no audio.
- **Cause:** `msm-pcm-voip-v2` isn't ported to 6.18.

### B7. Hardware random number generator not used

- **How it shows:** `prng_seeder: Hanging forever because setup failed`,
  `HWRNG read failed`; `/sys/class/misc/hw_random/rng_current` is `none`.
- **Impact:** low. Android falls back to the kernel's `getrandom`.
- **Cause:** the PRNG node exists in the device tree, but its driver
  (`CONFIG_CRYPTO_DEV_QCOM_RNG`) isn't built, and for this node type it
  only registers a crypto RNG, not `/dev/hw_random`.

### B8. Front camera calibration data isn't read

- **How it shows:** at boot, `read_eeprom_memory failed` for
  `qcom,eeprom@3` (`qtech_ov5675`, CCI master 1). The camera works.
- **Impact:** the front camera may run without its factory OTP
  calibration (colour shading, white balance).
- **To do:** compare the EEPROM read map with the stock device tree.

### B9. Kernel warnings at boot

- `debugfs_create_str() does not support writable files` (two `WARNING`
  traces at about 9 s): a driver creates a writable debugfs string file.
  Harmless, but it taints the kernel.
- `failed to send del client cmd: -28` (QRTR name service) repeats after
  the camera closes.
- The fingerprint driver can't claim GPIO 16
  (`could not request pin 16 ... goodix_fp`); whether fingerprint works
  anyway is untested.

### B10. SELinux is permissive

- **Status:** Open. The `user` build (in progress) is enforcing whatever the
  cmdline says, so it's the real test.
- **Now:** no denials from any system or vendor domain on boot, camera use,
  Wi-Fi, hotspot (one `hal_wifi_default` write to
  `/proc/sys/net/ipv4/tcp_limit_output_bytes`, to fix), Bluetooth or video
  playback. Calls, SMS, fingerprint, GPS fix, FM and USB modes still to be
  checked.

### B11. Smaller open items

- `xtra-daemon` (GPS assistance, vendor blob) crashed once with a null
  pointer in `LocTimer::start` while the framework was restarting. Not
  seen in normal use.
- `update_engine` logs COW writer v2 although the build asks for v3. OTAs
  install and merge fine.
- After a merge, slot 1's partition metadata still lists the `*_b-cow`
  partitions; the next update rewrites it.
- The kernel CI release workflow can't publish (the fix needs the GitHub
  `workflow` token scope).

### B12. Wi-Fi keeps the hotspot's MAC address after a hotspot

- **Status:** Open. Fix tested on the phone with a runtime override; it
  needs a ROM build (msm8953-common, *uncommitted*).
- **How it shows:** after a hotspot session, Wi-Fi connects with a random
  MAC (the hotspot's) instead of the device MAC, even for a network set to
  use the device MAC. The router sees a new device and hands out a new
  address. A reboot restores the device MAC.
- **Cause:** the hotspot runs on `wlan0`, and hotspot MAC randomization
  (`config_wifi_ap_mac_randomization_supported`, on by default) sets a
  random MAC on it. With connected MAC randomization off
  (`config_wifi_connected_mac_randomization_supported`, the default), the
  framework assumes the station interface still has its factory MAC and
  never sets it back.
- **Fix:** turn hotspot MAC randomization off in the msm8953-common Wi-Fi
  overlay, so the hotspot resets `wlan0` to its factory MAC when it
  starts. Tested with
  `cmd wifi force-overlay-config-value bool config_wifi_ap_mac_randomization_supported enabled false`:
  the hotspot and Wi-Fi afterwards both use `02:00:28:…`, and WPA2
  completes. Turning connected MAC randomization on also fixes it, but
  adds MAC changes (each restarts the `wcn36xx` firmware) and randomizes
  new networks by default.

---

## Limitations (by design, documented)

- The bootloader has no `reboot fastboot`; fastbootd is reached from
  Android or the LineageOS recovery (`adb reboot fastboot`, or
  **Advanced → Enter fastboot**). See [install.md](install.md).
- The LineageOS recovery starts with adb off (**Advanced → Enable ADB**).
- `fastboot reboot recovery` from fastbootd only returns to the recovery
  menu of the running session; a newly flashed recovery needs a real
  reboot.
- An `adb sideload` of the ROM can stop at about 47 % with
  `failed to read command: Success`; the phone keeps installing.
- A sensor HAL crash restarts the Android framework (AOSP behaviour).

---

## Fixed

| Bug | How it showed | Fix |
|---|---|---|
| Boot loop on the boot animation | `/metadata` empty, `Invalid feature flag`; the kernel's pstore snapshotter held `logdump` when first-stage init mounted it | [kernel 492138e20bbc](https://github.com/kurision/tissot-kernel-port/commit/492138e20bbc) |
| Random resets 1 in 2–3 boots | soft lockup on the first display unblank: bootloader DSI interrupts left armed | [kernel eccfd644f1c2](https://github.com/kurision/tissot-kernel-port/commit/eccfd644f1c2) |
| LineageOS recovery unreachable | the bootloader's `skip_initramfs` always booted Android | [kernel 4956f9450eeb](https://github.com/kurision/tissot-kernel-port/commit/4956f9450eeb), [msm8953-common f08307c](https://github.com/kurision/device_xiaomi_msm8953-common/commit/f08307c) |
| No adb in recovery | USB gadget bound to an empty controller | [msm8953-common 5f3495f](https://github.com/kurision/device_xiaomi_msm8953-common/commit/5f3495f) |
| Recovery panicked about 4 min in (sideload died at step 1/2) | hung-task watchdog on idle GPU/display threads with `hung_task_panic=1` | msm8953-common 21b9c84 *(local)* |
| No mobile data interfaces | IPA and rmnet not ported; netmgrd's kernel-version check | [kernel 9886ea448fd4](https://github.com/kurision/tissot-kernel-port/commit/9886ea448fd4)…[3d53786c82c2](https://github.com/kurision/tissot-kernel-port/commit/3d53786c82c2), [msm8953-common 012ea68](https://github.com/kurision/device_xiaomi_msm8953-common/commit/012ea68), [vendor b9ef8a9](https://github.com/kurision/vendor_xiaomi_msm8953-common/commit/b9ef8a9) (data call untested) |
| `dataqti` crash loop | `/dev/rmnet_ctrl` doesn't exist on 6.18 | [msm8953-common 48da203](https://github.com/kurision/device_xiaomi_msm8953-common/commit/48da203) |
| TDM audio DAIs failing to probe | `-EINVAL` on four unused TDM nodes | [kernel cd377b35ec63](https://github.com/kurision/tissot-kernel-port/commit/cd377b35ec63) |
| "No sensors" after boot | the sensor HAL started before the DSP side; `/dev/sensors` missing | [msm8953-common 1da6f18](https://github.com/kurision/device_xiaomi_msm8953-common/commit/1da6f18), kernel e7482a37ea1b *(local)*, msm8953-common [8f9785d](https://github.com/kurision/device_xiaomi_msm8953-common/commit/8f9785d), 93b14d9, 70b48db *(local)* |
| Front camera or telephoto missing at random | the camera HAL scanned before all media nodes existed | tissot e2650fd *(local)* |
| Telephoto not offered in the camera app | aux camera filter and Aperture's main-camera list | tissot b927253 *(local)* |
| SoC shown as SDM450 | vendor blobs set `ro.soc.model` | [msm8953-common 9594704](https://github.com/kurision/device_xiaomi_msm8953-common/commit/9594704) |
| Screen artifacts on partial updates | MDSS needs aligned damage regions | [tissot f51a68c](https://github.com/kurision/device_xiaomi_tissot/commit/f51a68c), [patches/frameworks-base-hwui-round-partial-update-damage.patch](../patches/frameworks-base-hwui-round-partial-update-damage.patch) |
| GPS without assistance data | `loc_launcher` lacked network groups | [msm8953-common 303c6d4](https://github.com/kurision/device_xiaomi_msm8953-common/commit/303c6d4) |
| ADSP/Wi-Fi firmware loaded too early | started before `/vendor/firmware` was mounted | [msm8953-common ea49f6a](https://github.com/kurision/device_xiaomi_msm8953-common/commit/ea49f6a) |
| SELinux denials on boot (326 → 0) | many | [msm8953-common a85b09b](https://github.com/kurision/device_xiaomi_msm8953-common/commit/a85b09b)…[93583d0](https://github.com/kurision/device_xiaomi_msm8953-common/commit/93583d0), camera props 6579450 *(local)* |
| Installer: a corrupt download could be flashed | only the partition zip was checksummed | this repo `dec1b72` |
| Wi-Fi stayed off after the hotspot (was B1) | `wcn36xx` has no `change_interface`, so mac80211 refused the hotspot-to-station type change with `-EBUSY` while `wlan0` was up; Wi-Fi self-recovery then turned Wi-Fi off | wifi_hal 7bef19d *(local)*, [patches/hardware-qcom-wlan-wifi_hal-busy-station-mode-retry.patch](../patches/hardware-qcom-wlan-wifi_hal-busy-station-mode-retry.patch) |
| Wi-Fi after a hotspot failed WPA2 ("wrong password") | with an STA+AP combination advertised, the station came back without a firmware restart; EAPOL 2/4 got no TX completion and the router deauthenticated (reason 15) | kernel c961272c1928 *(local)*, tissot ae29bb8 *(local)* |
| Hotspot failed to start while Wi-Fi was on 5 GHz | the same combination allowed one channel only, but the Wi-Fi HAL dropped that limit | kernel c961272c1928 *(local)*, tissot ae29bb8 *(local)* |

## How to report a bug

Open an issue with: the build name (Settings → About phone), what you did,
what happened, and if you can, `adb logcat -d -b all` and `adb shell dmesg`
(the latter needs root) right after it happens.
