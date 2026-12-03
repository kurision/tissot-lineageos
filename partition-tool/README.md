# Mi A1 (tissot) partition tool

One recovery zip per target layout. Each zip moves **any** Mi A1 (64 GB eMMC)
to its target layout, whatever was done to the phone before:

- stock;
- Tissot Manager Treble, either variant, including its dual-boot split;
- `Xiaomi_mi_a1_4GB_System.zip`;
- the reclaim zip;
- the super zip;
- any other arrangement of the same partitions.

**Download:** the built zips, their `SHA256SUMS` and the 6.18 OrangeFox
image are attached to the [latest release](https://github.com/kurision/tissot-lineageos/releases/latest). Or build them yourself
with `./build.sh`.

It replaces the earlier one-way zips (`tissot_reclaim_zip`,
`tissot_super_zip`). Those only accept the exact table they were written for.

**Every conversion erases userdata, and everything in system, vendor and
super.** Afterwards: Format Data, then install a ROM built for the new layout.

## Layouts

Sectors are 512 bytes, inclusive. Only entries 25, 26, 49, 50, 51 and 52
ever change. They live in two regions:

- **R1:** sectors 1,185,792–13,893,631, between `devinfo` and `persist`;
- **R2:** sectors 14,550,032–122,142,686, after `logdump`.

| Zip (`tissot-gpt-to-…`) | Layout | Source of the numbers |
|---|---|---|
| `stock` | system_a 1185792–7477247 (3 GiB), system_b 7477248–13768703 (3 GiB), userdata 14550032– | Tissot Manager `constants.sh` |
| `treble-system` | system_a 1185792–6248447, vendor_a 6248448–7477247, system_b 7477248–12539903, vendor_b 12539904–13768703, userdata 14550032– | Tissot Manager, "shrink system" |
| `treble-userdata` | stock system_a/b, vendor_a 14550032–15778832, vendor_b 15778834–17007633, userdata 17007634– | Tissot Manager, "shrink userdata" |
| `4gb` | system_a 14550032–22938639 (4 GiB), system_b 22938640–31327247, userdata 31327248–; R1 left empty | `4GB_System.zip` run on stock (computed, see below) |
| `4gb-treble-system` | vendor_a/b as in `treble-system`, system_a/b and userdata as in `4gb` | `4GB_System.zip` run on treble-system (computed) |
| `4gb-treble-userdata` | vendor_a/b as in `treble-userdata`, system_a 17007634–25396241, system_b 25396242–33784849, userdata 33784850– | `4GB_System.zip` run on treble-userdata; measured on a real phone (October 2026) |
| `reclaim` | system_b 1185792–9574399, vendor_a 9574400–10803199, vendor_b 10803200–12031999, system_a 14551040–22939647, userdata 22939648– | `Xiaomi_mi_a1_reclaim_hole.zip`; measured |
| `super` | system_b stub 1185792–1187839, system_a stub 1187840–1189887, super 1189888–13893631 (6203 MiB), userdata 14551040– | super repartition; measured |

All userdata entries end at sector 122,142,686.

**The two "computed" 4 GB layouts.** `4GB_System.zip` creates its
partitions with `sgdisk --new 0:0:+4G`, which places each one at the start
of the largest free block. On this phone, and with the sgdisk the zip ships,
that start isn't aligned: the measured October table starts system_a at
17007634. Run on stock or on treble-system, the largest free block after its
deletes begins at 14550032. That gives the computed numbers above, and
nothing has measured them.

If you want 4 GiB system partitions anyway, prefer `reclaim`. It's the same
partition sizes without the unused 6 GiB.

**Dual-boot** (Tissot Manager `userdata_a`/`userdata_b`) is accepted as a
source. It's not offered as a target.

## What the script checks and writes

Before writing, it refuses unless all of these hold:

- the disk has exactly 122,142,720 sectors;
- entries 1–24 and 27–48 are exactly at their stock positions with their
  stock names;
- the only other entries are 25 `system_a`, 26 `system_b`, 49 `userdata` /
  `userdata_a`, 50 `vendor_a` / `super`, 51 `vendor_b` and 52 `userdata_b`,
  each inside R1 or R2;
- `system_a`, `system_b` and `userdata` exist;
- entry 52 is unused, `userdata_b`, or the known leftover entry (type GUID
  set, everything else zero), which gets deleted;
- `sgdisk --verify` is clean. The single overlap warning that the leftover
  entry 52 causes is the only finding tolerated.

It names the current layout, or says "unrecognized" for a valid unknown
arrangement, and refuses if the phone already has the target.

Partitions present before and after (matched by name) keep their type GUID,
unique GUID and attribute flags. New ones get:

- the Linux data type, which is what this phone uses for system, vendor and
  userdata;
- a random unique GUID;
- for `vendor_X`, the slot attribute flags of `system_X`;
- for `super`, attribute flags 0.

All changes go into **one** sgdisk call, so a failed operation writes
nothing. Before that call, the script copies the old GPT to
`/tmp/tissot-gpt/gpt_*.bin`.

After writing, it checks:

- `--verify` is fully clean;
- the fixed entries are unchanged;
- the variable entries are exactly the target;
- types, GUIDs and attributes are what it planned;
- entry 52 is all zero.

If any check fails, it says not to reboot and to restore the backup.
Otherwise it reboots to recovery.

## `tissot-flash.py` (PC side)

A small CLI that drives the steps below over `adb` and `fastboot`. It needs
Python 3.8+ and platform-tools, and uses the same layouts as the zips and
tests (`test/gpttool.py`, and `FIXED` from `update-binary`).

```sh
python3 -I tissot-flash.py detect                       # mode, slot, layout (read-only)
python3 -I tissot-flash.py backup --out DIR             # GPT, boot, misc, devinfo, persist, modemst1/2, fsg
python3 -I tissot-flash.py boot-recovery OrangeFox-R12.0-tissot-6.18.img   # RAM only
python3 -I tissot-flash.py repartition --to super --zip out/tissot-gpt-to-super.zip --backup DIR
python3 -I tissot-flash.py install-super --boot boot.img --super-empty super_empty.img --zip lineage-….zip
python3 -I tissot-flash.py status                       # after the first boot
```

Reading the table needs a root adb shell: a recovery, or Android with root.
Every image and zip it uses is checked against the `SHA256SUMS` in the same
folder, as downloaded from the release; a file that doesn't match is
refused. `repartition` also refuses unless `--backup` holds the phone's
current GPT and the zip is listed, and it checks the new table on the PC
with `gpttool.py check` after the reboot. Commands that write ask you to type
the layout name (or `wipe`) first; `--dry-run` prints the writes instead.
`selftest --gpt-dir DIR` classifies every layout built from a GPT dump,
offline.

## Use by hand

1. **Back up your current GPT first.** It's the only exact way back to the
   table you have now, unique GUIDs included:

   ```sh
   adb shell 'dd if=/dev/block/mmcblk0 bs=512 count=34' > gpt_primary.bin
   adb shell 'dd if=/dev/block/mmcblk0 bs=512 skip=122142687 count=33' > gpt_backup.bin
   ```

   Also keep raw copies of `persist`, `modemst1`, `modemst2` and `fsg` (IMEI
   and MACs). Copy your personal data off the phone.
2. Boot any recovery with a root shell: TWRP, OrangeFox, or Lineage recovery
   with adb. `fastboot boot` of an image is enough. I use the OrangeFox
   image from the [release](https://github.com/kurision/tissot-lineageos/releases/latest), repacked with the 6.18 kernel:
   `fastboot boot OrangeFox-R12.0-tissot-6.18.img`.
3. Install `tissot-gpt-to-<layout>.zip`, or from adb:

   ```sh
   adb push tissot-gpt-to-<layout>.zip /tmp/t.zip
   adb shell 'cd /tmp && unzip -o t.zip && sh META-INF/com/google/android/update-binary 3 1 /tmp/t.zip'
   ```

4. After the reboot to recovery: **Format Data**.
5. Install a matching ROM:
   - **Non-super layouts:** flash it to both slots. Treble layouts need a ROM
     or GSI with a vendor image, and 3 GiB systems no longer fit current ROMs.
   - **`super`:** from fastbootd, `fastboot format:ext4 logdump`, then
     `fastboot flash super super.img`, then `fastboot set_active a`. Don't
     sideload a ROM zip onto a blank super.

### Going back

- **To the exact table you had:** `dd` your backup back, from a recovery
  shell:

  ```sh
  dd if=/tmp/gpt_primary.bin of=/dev/block/mmcblk0 bs=512 count=34
  dd if=/tmp/gpt_backup.bin  of=/dev/block/mmcblk0 bs=512 seek=122142687
  ```

- **To any layout above,** e.g. back to the 4 GB or reclaim layout, or to
  stock: flash that layout's zip. The sectors are restored exactly. A
  partition the current table doesn't have gets a new unique GUID; nothing
  on the phone depends on those.

## Tests (`test/`)

`test/run_matrix.sh <scratch dir>` builds sparse 62.5 GB image files from the
phone's real GPT (`GPT_BASE=<dir>`, holding `gpt_primary.bin` and
`gpt_backup.bin`; `GPT_SUPER=<dir>` adds the round-trip tests from a
post-repartition dump). `gpttool.py make`
rewrites the variable entries into each layout and recomputes the CRCs. The
runner then runs the shipped script, with the **bundled ARM sgdisk** under
`qemu-arm` in `bwrap`, against every image. `blkshim.py` answers the block
size ioctls, because that old bionic misreads the size of large files.
`gpttool.py check` then verifies each result independently, without sgdisk.

It checks:

- CRCs, identical primary and backup arrays, an unchanged MBR and header
  fields;
- fixed entries byte-identical;
- exact target positions and names;
- types, GUIDs and attributes kept or fresh as designed;
- no overlaps;
- nothing written outside the GPT areas.

Results on 2026-12-02: **84 passed, 0 failed.**

- **9 sources × 8 targets.** Sources: the 8 layouts plus dual-boot. Reclaim,
  super and 4gb-treble-userdata were built with the leftover entry 52, the
  rest without. Every conversion passed the independent check, and every
  same-layout run was refused.
- **Round trips** from the phone's real super table to stock,
  4gb-treble-userdata and reclaim, then back to super. Each came back with the
  original table, apart from super's new unique GUID.
- **Refusals, image unchanged each time:**

  | Case | Refused with |
  |---|---|
  | persist moved | "fixed entry 27 is not stock" |
  | unknown partition name | "unexpected partition 51 'cust'" |
  | vendor_b outside R1/R2 | "outside the system/userdata regions" |
  | entry 52 with a name byte | "sgdisk --verify reports problems" |
  | missing system_b | "no system_b partition" |
  | `/dev/mmcblk0`, `/dev/block/mmcblk0`, `/dev/null`, a missing file as test target | refused before opening |

Nothing in the test harness runs as root or touches a block device. The
super zip was run on a phone on 2026-12-02. On 2026-12-03 `tissot-flash.py`
ran detect, backup and a full `install-super` (wipe-super, sideload, first
boot) on a phone already in the super layout.

## Files

| File | What it is |
|---|---|
| `update-binary` | the script, shared by all zips |
| `build.sh` | builds `out/tissot-gpt-to-*.zip` and `SHA256SUMS`; the zips carry `layout.conf` with `TARGET=` |
| `sgdisk` | static ARM sgdisk 0.8.10.2 from `Xiaomi_mi_a1_4GB_System.zip` |
| `test/gpttool.py` | image maker and independent checker |
| `test/run_matrix.sh` | the test matrix |
| `test/blkshim.py` | ptrace helper for the block-size ioctls |
