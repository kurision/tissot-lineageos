# LineageOS 24 on mainline Linux 7.4

An experimental second build of LineageOS 24 for the Mi A1. It uses upstream
Linux 7.4 and open drivers (Mesa's Freedreno, the upstream display, video and
camera drivers) instead of ACK 6.18 with Qualcomm's KGSL and MDSS. The
[6.18 build](../README.md) stays the main one, and there is no mainline
download yet.

Everything here was tested on one phone in December 2026. Yours may differ.

## Status

| Area | State |
|---|---|
| Boot, display, touch, sound, Wi-Fi | Working |
| GPU (OpenGL ES, Freedreno) | Working, see [performance](#performance) |
| Vulkan | Not available: Mesa has no Vulkan driver for Adreno 5xx |
| Hardware video playback: H.264, HEVC, VP8, VP9 | Working |
| Hardware H.264 recording | Working |
| Hardware VP8 recording | Working |
| Main and front camera | Working: photos, 1080p video at 30 fps |
| Telephoto camera | Working: photos, 1080p video at 30 fps; focus not confirmed |
| Focus motors, torch, notification LED | Working; focus on a real scene not checked |
| Suspend | Working, over 100 sleeps in a row without a crash |
| Double tap to wake | Ported, off by default |
| Dynamic partitions, Virtual A/B updates | Working |
| Calls, mobile data, GPS, Bluetooth | Not retested on 7.4 |
| Automatic brightness, compass | Ported, not checked properly |
| Fingerprint | Missing: needs a bridge to the secure world (QSEECOM) |
| KernelSU-Next | Missing: waiting for official 7.4 support |
| Video above 30 fps, slow motion, video stabilisation | Missing |
| Lens shading and colour correction | Missing: photos look plainer than on stock |
| SELinux | Permissive |

## Performance

Late frames, measured with [`quick-bench.sh`](../scripts/perf/quick-bench.sh).
The phone was in portrait. In landscape the display planes can't be used, and
about 5–7 % of the frames in Settings are late.
The GPU ran at up to 725 MHz in these tests; Xiaomi's limit is 650 MHz.

| Test | Before the graphics work | Now |
|---|---:|---:|
| Settings, scrolling | 13 % | 2 % |
| App drawer | 44 % | 7–12 % |
| Notification shade | 24–40 % | 6–10 % |
| A Flutter app with blur, scrolling | 9 fps | 60 fps, the limit of the display |

What made the difference, roughly in order:

1. **Draw state groups in Mesa.** The Adreno 506 draws the screen in tiles, up
   to 135 of them. Freedreno set up the state of every draw again in every
   tile, even where nothing of it was visible. Shader programs, constants and
   textures now sit in groups that the GPU loads only for a visible draw. The
   main pass of the Flutter app went from 11.5 to 5.4 ms.
2. **Multisampling limit.** Flutter picks 4x multisampled layers if the driver
   offers them, which are very slow here. An option hides them from apps.
3. **Display planes.** Wallpaper, app, status and navigation bar each go to
   their own display plane. Before, the GPU combined them for every frame.
4. **Compressed buffers (UBWC)** and less work per draw, from the ThinkSmart
   View port.
5. **Whole uniform blocks as constants.** Blur shaders read their weights from
   memory for every pixel. A test blur went from 9.5 to 4.0 ms.
6. **Faster clock ramp.** A higher minimum GPU clock during touches, and the
   CPU stays out of its deepest idle state while the GPU works.

An old GPU isn't always the limit. Measuring the GPU time of each pass, then
leaving out one kind of draw at a time, showed that most of the time went into
state setup and not into drawing.

## Bugs found and fixed

| Problem | Cause | Fix |
|---|---|---|
| Random restart while idle | In `blk_finish_plug()` the compiler clears `current->plug` before `PF_BLOCK_TS`. A task switch in between uses the NULL pointer. | A `barrier()` between the two. ACK 6.18 has it, Linux 7.4 does not. |
| Memory lost on every app start (about 50 MB) | The GPU mapping stayed when a process without a GPU address space closed the last handle. | Release it on the last handle (Chris Paslawski). |
| Crash when closing the camera | A reset of the ISPIF block turned off a VFE still in use. | Count the users of the VFE. |
| Video freezes for one second | camss switches its frame drop period between two values. A late interrupt cancels the change. | Use three values. |
| No 1080p from the rear camera | Wrong parent map for the camera timer clocks. | Fix the map in `gcc-msm8953.c`. |
| Telephoto sends frames without a picture | The stock library keeps the sensor's start settings in two tables, and the driver had only the first. | Add the other 511 registers. |
| Front camera video at 17 fps | The software image processing was too slow. | NEON code and better threading: 27 → 14 ms a frame. |
| Video recording doesn't start | The video firmware wants all capture buffers before it loads its resources. | Register them first. |
| Stopping a recording takes 13 s | The stop command went to an encoder that was already powered off. | Wake it up first. |
| Local updates fail | `/data` had no device-mapper layer, which Virtual A/B needs. | [Wrap userdata](../patches/system-fs-fs_mgr-tissot-userdata-wrapper.patch). |
| No log after a crash | The phone stopped on a panic, and the log was lost. | Restart after a panic and keep the log in RAM. |

## Source code

Each change names its original author. Kernel commits that combine the work of
several people list them in the message.

| Repository | Branch | Content |
|---|---|---|
| [linux](https://github.com/kurision/linux/tree/tissot-7.4) | `tissot-7.4` | The whole kernel: Linux 7.4 with the Mi A1 support |
| [android_external_mesa](https://github.com/kurision/android_external_mesa/tree/tissot-mesa-26.3.3) | `tissot-mesa-26.3.3` | Mesa 26.3.3 with the Adreno 506 work |
| [android_external_minigbm-upstream](https://github.com/kurision/android_external_minigbm-upstream/tree/tissot-mainline) | `tissot-mainline` | Compressed buffers |
| [android_external_drm_hwcomposer-upstream](https://github.com/kurision/android_external_drm_hwcomposer-upstream/tree/tissot-mainline) | `tissot-mainline` | Display fixes |
| [android_external_v4l2_codec2](https://github.com/kurision/android_external_v4l2_codec2/tree/tissot-mainline) | `tissot-mainline` | Hardware video |
| [android_hardware_mainline_common](https://github.com/kurision/android_hardware_mainline_common/tree/tissot-mainline) | `tissot-mainline` | Camera: autofocus, three cameras, faster image processing |
| [android_device_xiaomi_mi89xx-mainline](https://github.com/kurision/android_device_xiaomi_mi89xx-mainline/tree/tissot-mainline) | `tissot-mainline` | Device tree: partitions, power, thermal, camera, video |
| [android_device_mainline_qcom-common](https://github.com/kurision/android_device_mainline_qcom-common/tree/tissot-mainline) | `tissot-mainline` | GPU settings |
| [android_hardware_lineage_interfaces](https://github.com/kurision/android_hardware_lineage_interfaces/tree/tissot-port) | `tissot-port` | Power HAL fixes |
| [android_hardware_linaro_libpm](https://github.com/kurision/android_hardware_linaro_libpm/tree/tissot-port) | `tissot-port` | Thermal HAL version 3 |
| [android_system_fs_fs_mgr](https://github.com/kurision/android_system_fs_fs_mgr/tree/tissot-port) | `tissot-port` | Userdata layer for Virtual A/B |
| [android_vendor_lineage](https://github.com/kurision/android_vendor_lineage/tree/tissot-port) | `tissot-port` | Kernel build fixes |
| [android_build_soong](https://github.com/kurision/android_build_soong/tree/tissot-port) | `tissot-port` | Memory setting for small build machines |

[`tissot-7.4-gpu`](https://github.com/kurision/linux/tree/tissot-7.4-gpu) has only the kernel's GPU and display changes.

## Building

This is how I build it, for reference:

1. Sync LineageOS 24 with
   [`tissot-mainline.xml`](../local_manifests/tissot-mainline.xml) as an extra
   local manifest. Use a separate checkout from the 6.18 build.
2. Switch the projects above to the branches listed there. The kernel goes to
   `kernel/mainline/msm8953-mainline-7.4`.
3. The phone needs the [dynamic partition layout](dynamic-partitions.md).
4. Run `./scripts/build-tissot.sh mainline-rom` with
   `TARGET_KERNEL_SOURCE=kernel/mainline/msm8953-mainline-7.4` set. It builds
   the kernel too and writes to `out-mainline/`.

With 16 GB of RAM I use `JOBS=4` and `SOONG_BUILD_GOGC=60` (needs
[this patch](../patches/build-soong-SOONG_BUILD_GOGC.patch)).

After a full build, [`build-mesa-fast.sh`](../scripts/build-mesa-fast.sh)
rebuilds only the changed Mesa files, in seconds instead of minutes. Mount the
result over `/vendor/lib64/libgallium_dri.so` to test it without flashing.

## Credits

Much of this builds on the work of others:

- [ThinkSmart View port](https://github.com/salaman/tsv-lineage) by druby-luke,
  Chris Paslawski and others: most of the Adreno 506 fixes in Mesa, compressed
  buffers, the graphics memory leak and display bandwidth fixes.
- [msm8953-mainline](https://github.com/msm8953-mainline/linux): the kernel
  support for this chip, including work by Vladimir Lypak, Vldly and
  Barnabás Czémán.
- [me-cafebabe](https://github.com/me-cafebabe-aosp-mainline) and contributors:
  LineageOS on mainline Linux, including the device tree this started from.
- Dmitry Baryshkov, Fabricio Akio and the Mesa and Freedreno developers.
- Andrii Cherniavskyi: the front camera driver.
- [LineageOS](https://github.com/LineageOS).

I used an AI assistant (Claude Code) for most of the debugging and code, and a
second one (Codex) for reviews.
