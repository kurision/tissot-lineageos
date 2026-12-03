# Installing LineageOS 24 on the Xiaomi Mi A1

This guide takes a Mi A1 from whatever it runs now (stock Android One,
another ROM, a Treble layout) to this LineageOS build. It takes about
30 minutes.

**Everything on the phone is erased:** apps, photos, messages, accounts.
Copy what you want to keep to a computer first.

There are two ways to do it:

- **[A. With the guided tool](#a-with-the-guided-tool)** (recommended): one
  command, menus, and it tells you what to press on the phone.
- **[B. By hand](#b-by-hand)**: the same steps as plain commands.

Do [Before you start](#before-you-start) either way.

---

## Before you start

### 1. Check your phone

- It must be a **Mi A1 with 64 GB** of storage. The 32 GB model isn't
  supported, and the tools refuse it.
- **Charge it to at least 60 %.**
- The **bootloader must be unlocked.** If it isn't:
  1. Settings → About phone → tap **Build number** 7 times.
  2. Settings → System → Developer options → turn on **OEM unlocking** and
     **USB debugging**.
  3. Connect the phone, run `adb reboot bootloader`, then
     `fastboot oem unlock` and `fastboot flashing unlock_critical`.
     Unlocking erases the phone.

### 2. Set up your computer

- Install **Android platform-tools** (`adb` and `fastboot`) from
  [developer.android.com/tools/releases/platform-tools](https://developer.android.com/tools/releases/platform-tools),
  or with your package manager (`android-tools`).
- For the guided tool: **Python 3.8 or newer**.
- Use a USB cable that carries data, plugged straight into the computer.
- Check that the phone is seen: with the phone on and USB debugging enabled,
  `adb devices` lists it (accept the prompt on the phone).

### 3. Download

From the [latest release](https://github.com/kurision/tissot-lineageos/releases/latest),
put these in one folder:

| File | What it is |
|---|---|
| `OrangeFox-R12.0-tissot-6.18.img` | a recovery, only booted from memory to read and change the partition table |
| `tissot-gpt-to-super.zip` | changes the partition table to dynamic partitions (needed once) |
| `boot.img` | this ROM's kernel and recovery |
| `super_empty.img` | the empty dynamic-partition table |
| `lineage-24.0-…-tissot.zip` | the ROM |
| `SHA256SUMS` | checksums |

Check the downloads: `sha256sum -c SHA256SUMS` (Linux) should print `OK`
for each file.

For the guided tool, also download this repository (green **Code** button →
**Download ZIP**) and unzip it.

### Phone buttons you may need

| Mode | How to get there |
|---|---|
| Bootloader (fastboot) | phone off, hold **Volume Down + Power** |
| Recovery | phone off, hold **Volume Up + Power** |

---

## A. With the guided tool

1. Turn the phone on (normal Android is fine), connect it, and allow USB
   debugging.
2. Open a terminal in the repository's `partition-tool` folder and run,
   with your download folder:

   ```sh
   python3 -I tissot-flash.py --dir ~/Downloads/tissot
   ```

3. Follow the screen. The tool:
   - finds the phone and shows its partition layout (if it can't read it,
     it boots OrangeFox from memory to do so; nothing is flashed);
   - **backs up** the partition table, `persist`, the modem data with your
     IMEI and the boot partitions to your computer. Keep that folder;
   - if the layout isn't dynamic partitions yet, converts it. You type the
     layout name (`super`) to confirm;
   - installs the ROM. You type `wipe` to confirm.
4. When the tool asks, do this on the phone (in the recovery menu, Volume
   keys move, Power selects):
   - **Advanced → Reboot to recovery** after the fastbootd steps, so the
     recovery that was just flashed is the one running;
   - **Apply update → Apply from ADB** when it is ready to send the ROM;
   - **Advanced → Enable ADB** only if the tool says it is waiting for adb
     in recovery (the LineageOS recovery starts with adb off). The same
     applies if you start the tool while the phone is already in recovery.
5. The computer side may stop at about 47 % with
   `adb: failed to read command: Success`, or end with `Total xfer: 1.00x`.
   Both are normal. Watch the phone until it shows **Step 2/2** finished.
6. The recovery asks whether to reboot to recovery to install additional
   packages. Choose **Yes** only if you want to add Google apps (sideload
   them the same way after it reboots), otherwise **No**.
7. On the phone: **Factory reset → Format data** (confirm), then
   **Reboot system**.
8. The first boot takes about a minute and a half. The tool waits for it and
   prints the result.

If anything goes wrong, the tool stops and says why. Don't reboot the phone
until you've read the message.

---

## B. By hand

Run every command from the folder with the downloads.

### Step 1: Boot OrangeFox from memory

```sh
adb reboot bootloader
fastboot boot OrangeFox-R12.0-tissot-6.18.img
```

Wait until OrangeFox's screen appears, then check `adb devices` shows the
phone as `recovery`.

### Step 2: Back up

```sh
mkdir backup
adb shell 'dd if=/dev/block/mmcblk0 bs=512 count=34' > backup/gpt_primary.bin
adb shell 'dd if=/dev/block/mmcblk0 bs=512 skip=122142687 count=33' > backup/gpt_backup.bin
for p in persist modemst1 modemst2 fsg misc boot_a boot_b; do
  adb exec-out "dd if=/dev/block/by-name/$p" > backup/$p.img
done
```

Keep this folder somewhere safe. `persist` and `modemst*` hold your phone's
calibration and IMEI; nothing else can restore them.

### Step 3: Change the partition table (skip if already done)

If you installed this ROM before, the table is already right: skip to step 4.
Otherwise:

```sh
adb push tissot-gpt-to-super.zip /tmp/t.zip
adb shell 'cd /tmp && unzip -o t.zip && sh META-INF/com/google/android/update-binary 3 1 /tmp/t.zip 3>&1'
```

It prints `Current layout: …`, then `Done: … -> super`. If it prints
`ERROR`, stop: it tells you whether anything was changed.

After `Done`, the phone reboots by itself after 10 seconds.

### Step 4: Flash the ROM's boot image

Get to the bootloader: hold **Volume Down + Power** until the fastboot
screen appears. Then:

```sh
fastboot flash boot_a boot.img
fastboot flash boot_b boot.img
```

### Step 5: Prepare the dynamic partitions

1. Hold **Power** until the phone turns off, then hold **Volume Up + Power**
   until the LineageOS recovery appears.
2. Choose **Advanced → Enter fastboot**. The screen shows "fastbootd".
3. Run:

   ```sh
   fastboot wipe-super super_empty.img
   fastboot format:ext4 logdump
   fastboot set_active a
   fastboot reboot recovery
   ```

   The last command just returns to the recovery menu. That's expected.

### Step 6: Install the ROM

1. In the recovery: **Apply update → Apply from ADB**.
2. Run:

   ```sh
   adb sideload lineage-24.0-*-tissot.zip
   ```

   It takes several minutes. On the phone it shows "Step 1/2", then
   "Step 2/2". On the computer it either ends with `Total xfer: 1.00x` or
   stops at about 47 % with `adb: failed to read command: Success`. Both
   are normal: the phone keeps going. Wait until it says the install
   finished.
3. The recovery asks whether to reboot to recovery to install additional
   packages. The ROM went to the other slot, and only a recovery started
   from that slot can add to it:
   - **No GApps:** choose **No**.
   - **GApps:** choose **Yes**. When the recovery is back, **Apply update →
     Apply from ADB** and `adb sideload` the GApps zip.

### Step 7: Format and boot

1. **Factory reset → Format data** and confirm.
2. Go back and choose **Reboot system**.

The first boot takes about a minute and a half.

---

## Updating later

Copy the new `lineage-…-tissot.zip` to the phone's `Download` folder, then
**Settings → System → Updater → ⋮ → Local update**. It installs in the
background to the other slot; reboot when it asks. Your data stays.

## Root

The kernel has [KernelSU-Next](https://github.com/KernelSU-Next/KernelSU-Next)
built in, so there's nothing to flash for root:

1. Install the **KernelSU-Next manager** app (the APK from its
   [releases](https://github.com/KernelSU-Next/KernelSU-Next/releases)).
2. Open it. It should say the kernel is working. Grant root to apps from
   its list, and install modules from it.

Don't flash Magisk or a patched `boot.img` on top: root is already in the
kernel. OTA updates keep it, because each update brings the same kernel.

## If something goes wrong

| What you see | What to do |
|---|---|
| `adb devices` is empty | Accept the USB debugging prompt on the phone; try another cable or port. In recovery, choose **Advanced → Enable ADB**. |
| `fastboot` says `< waiting for any device >` | The phone isn't in bootloader or fastbootd mode. See [Phone buttons](#phone-buttons-you-may-need). |
| The sideload stops at ~47 % with `failed to read command: Success` | Normal. Look at the phone: it is still installing. |
| The phone reboots by itself during the install | The running recovery is from an older build. Flash the release's `boot.img` (step 4), start the recovery with the buttons (step 5.1) so the new one runs, and sideload again. |
| The partition zip prints `ERROR … NOT modified` | Nothing changed. The message says why (often: a partition it doesn't recognize). Open an issue with the message. |
| The phone boots only to the fastboot screen | Repeat from step 4. The partition table and your backup are still there. |
| You want stock Android back | See [partition-tool/](../partition-tool/README.md): flash `tissot-gpt-to-stock.zip` from OrangeFox, then install the stock firmware. Or restore your exact table from the backup. |
