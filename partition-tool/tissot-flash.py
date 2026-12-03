#!/usr/bin/env python3
"""tissot-flash: find a Mi A1 (tissot), read its partition layout, back it up,
repartition it with the tissot-gpt-to-<layout>.zip files and install a
dynamic-partition (super) build.

  tissot-flash.py                 guided mode: menus from detection to first boot
  tissot-flash.py detect
  tissot-flash.py backup  --out DIR
  tissot-flash.py boot-recovery IMG
  tissot-flash.py repartition --to LAYOUT --zip ZIP --backup DIR
  tissot-flash.py install-super --boot boot.img (--super-empty super_empty.img | --super super.img) [--zip ROM.zip]
  tissot-flash.py sideload ZIP
  tissot-flash.py status
  tissot-flash.py selftest --gpt-dir DIR

Commands that write to the phone show every step and ask you to type a word
before the first write. --dry-run does all the reads and checks and prints
the writes instead of running them. Needs adb and fastboot (platform-tools)
and Python 3.8+. Run with python3 -I.
"""
import argparse, hashlib, importlib.util, os, re, subprocess, sys, tempfile, time, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location('gpttool', os.path.join(HERE, 'test', 'gpttool.py'))
gpt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gpt)

SECTOR, DISK = gpt.SECTOR, gpt.DISK
BACKUP_FIRST = DISK - 33
LAYOUT_NAMES = [l for l in gpt.LAYOUTS if l != 'dual-boot']
BACKUP_PARTS = ['boot_a', 'boot_b', 'misc', 'devinfo', 'persist', 'modemst1', 'modemst2', 'fsg']


def fixed_entries():
    """The stock entries update-binary refuses to touch: {num: (name, first, last)}."""
    src = open(os.path.join(HERE, 'update-binary')).read()
    body = re.search(r'^FIXED="([^"]*)"', src, re.M).group(1)
    out = {}
    for e in body.split():
        n, nm, f, l = e.split(':')
        out[int(n)] = (nm, int(f), int(l))
    return out


FIXED = fixed_entries()


class Fail(Exception):
    pass


def say(msg=''):
    print(msg, flush=True)


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


_checked = {}


def check_sum(path, strict=False):
    """Compare path with the SHA256SUMS next to it (as in the release).
    A listed file that differs is refused; an unlisted one, or a folder
    without SHA256SUMS, is only reported unless strict. A file that
    matched is not hashed again in the same run."""
    path = os.path.abspath(path)
    st = os.stat(path)
    key = (path, st.st_size, st.st_mtime)
    if key in _checked:
        return
    name = os.path.basename(path)
    sums = os.path.join(os.path.dirname(path), 'SHA256SUMS')
    want = {}
    if os.path.isfile(sums):
        want = {l.split()[1].lstrip('*'): l.split()[0].lower() for l in open(sums) if len(l.split()) == 2}
    if name not in want:
        msg = f'{name} is not listed in {sums}' if want else f'no SHA256SUMS next to {name}'
        if strict:
            raise Fail(msg)
        say(f'   {msg}: not checked')
        return
    if st.st_size > 100 << 20:
        say(f'   checking {name} ({st.st_size >> 20} MiB)...')
    got = sha256(path)
    if got != want[name]:
        raise Fail(f'{name}: SHA-256 {got} does not match SHA256SUMS '
                   f'({want[name]}); download it again')
    say(f'   {name}: SHA-256 matches SHA256SUMS')
    _checked[key] = True


# ---------------------------------------------------------------- layouts

def classify(prim, bk):
    """(layout name or 'unrecognized', list of problems) for a GPT dump."""
    bad = gpt.problems(DISK * SECTOR, bytearray(prim), bytearray(bk))
    E = gpt.entries(bytearray(prim))
    for n, (nm, f, l) in FIXED.items():
        e = E.get(n)
        if not e or (e['name'], e['first'], e['last']) != (nm, f, l):
            bad.append(f'fixed entry {n} is not stock {nm} {f}-{l}')
    var = set()
    for n in gpt.VAR:
        e = E[n]
        if e['empty'] or (not e['name'] and e['first'] == e['last'] == 0):
            continue  # unused, or the known leftover entry 52
        var.add((n, e['name'], e['first'], e['last']))
    for name, spec in gpt.LAYOUTS.items():
        if var == {(n, nm, f, l) for n, nm, f, l in spec}:
            return name, bad
    return 'unrecognized', bad


def layout_lines(prim):
    E = gpt.entries(bytearray(prim))
    for n in gpt.VAR:
        e = E[n]
        if not e['empty'] and e['name']:
            yield f'  p{n:<3} {e["name"]:<11} {e["first"]:>10}-{e["last"]:<10} {(e["last"] - e["first"] + 1) // 2048:>6} MiB'


# ---------------------------------------------------------------- device

class Phone:
    def __init__(self, serial, dry):
        self.serial, self.dry = serial, dry

    # read-only helpers run even with --dry-run
    def adb(self, *a, binary=False, check=True, timeout=120):
        cmd = ['adb'] + (['-s', self.serial] if self.serial else []) + list(a)
        r = subprocess.run(cmd, capture_output=True, timeout=timeout, stdin=subprocess.DEVNULL)
        if check and r.returncode:
            raise Fail(f'{" ".join(cmd)} failed: {r.stderr.decode(errors="replace").strip()}')
        return r.stdout if binary else r.stdout.decode(errors='replace').strip()

    def fastboot(self, *a, check=True, timeout=120):
        cmd = ['fastboot'] + (['-s', self.serial] if self.serial else []) + list(a)
        r = subprocess.run(cmd, capture_output=True, timeout=timeout, stdin=subprocess.DEVNULL)
        out = (r.stdout + r.stderr).decode(errors='replace')
        if check and r.returncode:
            raise Fail(f'{" ".join(cmd)} failed:\n{out.strip()}')
        return out

    def getvar(self, var):
        m = re.search(rf'^{re.escape(var)}:\s*(.*)$', self.fastboot('getvar', var, check=False), re.M)
        return m.group(1).strip() if m else ''

    # actions: printed, and skipped with --dry-run
    def act(self, tool, *a, timeout=900, stream=False):
        cmd = [tool] + (['-s', self.serial] if self.serial else []) + list(a)
        say(('   (dry run) ' if self.dry else '   $ ') + ' '.join(cmd))
        if self.dry:
            return ''
        if stream:
            r = subprocess.run(cmd, timeout=timeout, stdin=subprocess.DEVNULL)
            if r.returncode:
                raise Fail(f'{" ".join(cmd)} failed (exit {r.returncode})')
            return ''
        r = subprocess.run(cmd, capture_output=True, timeout=timeout, stdin=subprocess.DEVNULL)
        out = (r.stdout + r.stderr).decode(errors='replace')
        if out.strip():
            say('\n'.join('     ' + x for x in out.strip().splitlines()))
        if r.returncode:
            raise Fail(f'{" ".join(cmd)} failed (exit {r.returncode})')
        return out

    def mode(self):
        """android | recovery | sideload | bootloader | fastbootd | unauthorized | None"""
        for line in subprocess.run(['adb', 'devices'], capture_output=True, text=True, stdin=subprocess.DEVNULL).stdout.splitlines()[1:]:
            p = line.split()
            if len(p) >= 2 and p[0] == self.serial:
                return {'device': 'android'}.get(p[1], p[1])
        for line in subprocess.run(['fastboot', 'devices'], capture_output=True, text=True, stdin=subprocess.DEVNULL).stdout.splitlines():
            p = line.split()
            if p and p[0] == self.serial:
                return 'fastbootd' if self.getvar('is-userspace') == 'yes' else 'bootloader'
        return None

    def wait(self, want, timeout=300):
        want = want if isinstance(want, tuple) else (want,)
        say(f'   waiting for {" or ".join(want)}...')
        if self.dry:
            return want[0]
        end = time.time() + timeout
        while time.time() < end:
            m = self.mode()
            if m in want:
                time.sleep(2)
                return m
            time.sleep(2)
        raise Fail(f'the phone did not reach {"/".join(want)} within {timeout} s (now: {self.mode()})')

    def root_prefix(self):
        """How to run a root command over adb, or None."""
        if self.adb('shell', 'id -u', check=False) == '0':
            return ''
        if self.adb('shell', 'su -c "id -u"', check=False) == '0':
            return 'su -c '
        return None

    def root(self, cmd, binary=False, timeout=600):
        p = self.root_prefix()
        if p is None:
            raise Fail('no root shell over adb: boot a recovery (boot-recovery IMG) or grant adb root')
        full = cmd if not p else p + "'" + cmd.replace("'", "'\\''") + "'"
        return self.adb('exec-out' if binary else 'shell', full, binary=binary, timeout=timeout)

    def read_gpt(self):
        size = self.root('cat /sys/block/mmcblk0/size').strip()
        if size != str(DISK):
            raise Fail(f'eMMC has {size} sectors, not {DISK}: not a 64 GB Mi A1')
        prim = self.root('dd if=/dev/block/mmcblk0 bs=512 count=34 2>/dev/null', binary=True)
        bk = self.root(f'dd if=/dev/block/mmcblk0 bs=512 skip={BACKUP_FIRST} count=33 2>/dev/null', binary=True)
        if len(prim) != 34 * SECTOR or len(bk) != 33 * SECTOR:
            raise Fail(f'short GPT read ({len(prim)}/{len(bk)} bytes)')
        return prim, bk

    def product(self, mode):
        if mode in ('android', 'recovery'):
            return self.adb('shell', 'getprop ro.product.device', check=False) or \
                self.adb('shell', 'getprop ro.build.product', check=False)
        if mode in ('bootloader', 'fastbootd'):
            return self.getvar('product')
        return ''

    def to_bootloader(self):
        m = self.mode()
        if m == 'bootloader':
            return
        if m in ('android', 'recovery', 'sideload'):
            self.act('adb', 'reboot', 'bootloader')
        elif m == 'fastbootd':
            self.act('fastboot', 'reboot', 'bootloader')
        else:
            raise Fail(f'cannot reboot the phone from state {m}')
        self.wait('bootloader')


NOT_FOUND = """no phone found by adb or fastboot. Depending on what the phone shows:
  Android           Settings -> System -> Developer options -> USB debugging on,
                    and accept the "Allow USB debugging?" prompt
  LineageOS recovery Advanced -> Enable ADB
  OrangeFox         adb is already on; reconnect the cable
  bootloader        should be found; try another cable or USB port
  black screen      hold Volume Down + Power for the bootloader"""


def pick_serial(want):
    seen = []
    for line in subprocess.run(['adb', 'devices', '-l'], capture_output=True, text=True, stdin=subprocess.DEVNULL).stdout.splitlines()[1:]:
        p = line.split()
        if len(p) >= 2:
            seen.append((p[0], p[1], 'usb:' in line))
    for line in subprocess.run(['fastboot', 'devices'], capture_output=True, text=True, stdin=subprocess.DEVNULL).stdout.splitlines():
        p = line.split()
        if p:
            seen.append((p[0], 'fastboot', True))
    if want:
        if not any(s == want for s, _, _ in seen):
            raise Fail(f'no device {want}; connected: {[s for s, _, _ in seen] or "none"}')
        return want
    # an adb-over-Wi-Fi entry duplicates the USB one: prefer USB serials
    usb = sorted({s for s, _, u in seen if u})
    pool = usb or sorted({s for s, _, _ in seen})
    if not pool:
        raise Fail(NOT_FOUND)
    if len(pool) > 1:
        raise Fail(f'several devices {pool}: pass --serial')
    return pool[0]


def confirm(dry, word, what):
    say()
    say(what)
    if dry:
        say(f'   (dry run: would ask you to type "{word}")')
        return
    if input(f'Type "{word}" to continue, anything else stops: ').strip() != word:
        raise Fail('stopped, nothing written')


def need_tissot(ph, mode):
    if ph.dry and ph.mode() != mode:
        return  # a dry run only pretends to have rebooted
    if mode == 'sideload':
        return  # minadbd answers no getprop; the zip's own assert checks the device
    p = ph.product(mode)
    if 'tissot' not in p:
        raise Fail(f'product is "{p}", not tissot: refusing')


# ---------------------------------------------------------------- commands

def cmd_detect(ph, a):
    m = ph.mode()
    say(f'device   {ph.serial}')
    say(f'mode     {m}')
    if m in (None, 'unauthorized', 'offline'):
        say('Accept the USB debugging prompt on the phone, or reconnect it.')
        return
    say(f'product  {ph.product(m) or "?"}')
    if m in ('bootloader', 'fastbootd'):
        say(f'slot     {ph.getvar("current-slot") or "?"}')
        if m == 'fastbootd':
            say(f'super    {ph.getvar("super-partition-name") or "none"}')
        else:
            say(f'unlocked {ph.getvar("unlocked") or "?"}')
        say('\nThe partition table is read over adb with root. To read it without')
        say('writing anything: tissot-flash.py boot-recovery OrangeFox-R12.0-tissot-6.18.img')
        return
    if m == 'sideload':
        say('In sideload mode: nothing else to read.')
        return
    for k, p in (('slot', 'ro.boot.slot_suffix'), ('dynpart', 'ro.boot.dynamic_partitions'),
                 ('build', 'ro.lineage.version'), ('selinux', 'ro.boot.selinux')):
        v = ph.adb('shell', f'getprop {p}', check=False)
        if v:
            say(f'{k:<8} {v}')
    if ph.root_prefix() is None:
        say('\nNo root shell over adb: cannot read the partition table.')
        say('Boot a recovery from RAM: tissot-flash.py boot-recovery OrangeFox-R12.0-tissot-6.18.img')
        return
    prim, bk = ph.read_gpt()
    name, bad = classify(prim, bk)
    say(f'layout   {name}')
    for line in layout_lines(prim):
        say(line)
    if bad:
        say('PROBLEMS: ' + '; '.join(bad))
        say('The repartition zips will refuse this table. Do not continue.')
        return
    say()
    if name == 'super':
        say('Next: back up (backup --out DIR), then install-super for a dynamic-partition build.')
    else:
        say('Next: back up (backup --out DIR), then repartition --to super --zip tissot-gpt-to-super.zip.')


def cmd_backup(ph, a):
    m = ph.mode()
    if m not in ('android', 'recovery'):
        raise Fail(f'backup needs Android or recovery with adb root, the phone is in {m}')
    need_tissot(ph, m)
    os.makedirs(a.out, exist_ok=True)
    if os.listdir(a.out):
        raise Fail(f'{a.out} is not empty')
    prim, bk = ph.read_gpt()
    name, bad = classify(prim, bk)
    files = {'gpt_primary.bin': prim, 'gpt_backup.bin': bk}
    for fn, data in files.items():
        open(os.path.join(a.out, fn), 'wb').write(data)
        say(f'   {fn:<18} {len(data):>10} bytes')
    for p in BACKUP_PARTS + (a.extra or []):
        dev = f'/dev/block/by-name/{p}'
        size = int(ph.root(f'blockdev --getsize64 {dev}').strip() or 0)
        data = ph.root(f'dd if={dev} bs=1M 2>/dev/null', binary=True)
        if not size or len(data) != size:
            raise Fail(f'{p}: read {len(data)} bytes, partition is {size}')
        open(os.path.join(a.out, p + '.img'), 'wb').write(data)
        say(f'   {p + ".img":<18} {size:>10} bytes')
    with open(os.path.join(a.out, 'SHA256SUMS'), 'w') as f:
        for fn in sorted(os.listdir(a.out)):
            if fn != 'SHA256SUMS':
                f.write(f'{sha256(os.path.join(a.out, fn))}  {fn}\n')
    with open(os.path.join(a.out, 'info.txt'), 'w') as f:
        f.write(f'serial={ph.serial}\ntime={time.strftime("%Y-%m-%dT%H:%M:%S%z")}\nlayout={name}\n'
                f'problems={"; ".join(bad) or "none"}\n')
    say(f'Backed up to {a.out} (layout {name}). Copy it off this computer too.')


def cmd_boot_recovery(ph, a):
    if not os.path.isfile(a.image):
        raise Fail(f'no file {a.image}')
    check_sum(a.image)
    if ph.mode() == 'recovery':
        say('Already in recovery.')
        return
    ph.to_bootloader()
    need_tissot(ph, 'bootloader')
    say(f'Booting {os.path.basename(a.image)} from RAM (nothing is flashed).')
    ph.act('fastboot', 'boot', a.image)
    ph.wait('recovery', timeout=180) if ph.dry else recovery_adb(ph, 'to reach the recovery shell')
    say('In recovery.' + ('' if ph.dry or ph.root_prefix() is not None else ' No root shell over adb in this recovery!'))


def check_zip(path, layout):
    if not os.path.isfile(path):
        raise Fail(f'no file {path}')
    with zipfile.ZipFile(path) as z:
        conf = z.read('layout.conf').decode()
        if f'TARGET={layout}' not in conf.split():
            raise Fail(f'{path} is not the {layout} zip ({conf.strip()})')
    if os.path.isfile(os.path.join(os.path.dirname(os.path.abspath(path)), 'SHA256SUMS')):
        check_sum(path, strict=True)


def sparse_image(d, name, prim, bk):
    p = os.path.join(d, name)
    with open(p, 'wb') as f:
        f.truncate(DISK * SECTOR)
        f.write(prim)
        f.seek(BACKUP_FIRST * SECTOR)
        f.write(bk)
    return p


def cmd_repartition(ph, a):
    if a.to not in LAYOUT_NAMES:
        raise Fail(f'unknown layout {a.to}; one of {", ".join(LAYOUT_NAMES)}')
    check_zip(a.zip, a.to)
    m = ph.mode()
    if m != 'recovery':
        raise Fail(f'repartition runs from a recovery with adb root; the phone is in {m}. Use boot-recovery IMG first.')
    need_tissot(ph, m)
    if ph.root_prefix() != '':
        raise Fail('this recovery gives no root adb shell')
    prim, bk = ph.read_gpt()
    try:
        saved = open(os.path.join(a.backup, 'gpt_primary.bin'), 'rb').read(), \
            open(os.path.join(a.backup, 'gpt_backup.bin'), 'rb').read()
    except OSError as e:
        raise Fail(f'no GPT backup in {a.backup}: run backup --out DIR first ({e})')
    if saved != (prim, bk):
        raise Fail(f'the GPT in {a.backup} is not the phone\'s current table: take a fresh backup')
    src, bad = classify(prim, bk)
    if bad:
        raise Fail('the current table has problems, the zip would refuse it: ' + '; '.join(bad))
    if src == a.to:
        raise Fail(f'the phone already has the {a.to} layout')
    say(f'Current layout: {src}')
    for line in layout_lines(prim):
        say(line)
    say(f'Target layout:  {a.to}')
    for n, nm, f, l in gpt.LAYOUTS[a.to]:
        say(f'  p{n:<3} {nm:<11} {f:>10}-{l:<10} {(l - f + 1) // 2048:>6} MiB')
    confirm(ph.dry, a.to, f'This ERASES userdata and everything in system/vendor/super. Backup: {a.backup}')
    ph.act('adb', 'push', a.zip, '/tmp/tissot-gpt.zip')
    out = ph.act('adb', 'shell', 'cd /tmp && rm -rf tf && mkdir tf && cd tf && '
                 'unzip -o /tmp/tissot-gpt.zip META-INF/com/google/android/update-binary >/dev/null && '
                 'sh META-INF/com/google/android/update-binary 3 1 /tmp/tissot-gpt.zip 3>&1', timeout=300)
    if ph.dry:
        return
    if 'Done:' not in out:
        raise Fail('the zip did not finish; read its messages above (it says whether the table was modified)')
    say('The zip reboots to recovery in 10 s.')
    time.sleep(15)  # the zip counts down 10 s before rebooting
    recovery_adb(ph, 'to read the new partition table')
    new_prim, new_bk = ph.read_gpt()
    name, bad = classify(new_prim, new_bk)
    with tempfile.TemporaryDirectory(dir=a.work) as d:
        rc = gpt.cmd_check(sparse_image(d, 'before.img', prim, bk), sparse_image(d, 'after.img', new_prim, new_bk), a.to)
    if rc or name != a.to or bad:
        raise Fail(f'independent check FAILED (layout {name}). Do not reboot; restore {a.backup} with dd (README).')
    say(f'Repartitioned {src} -> {a.to}; independent check passed.')
    say('Next: Format Data in recovery, then install a ROM for this layout' +
        (' (install-super).' if a.to == 'super' else '.'))


def cmd_install_super(ph, a):
    for f in [a.boot, a.super_empty, a.super, a.zip]:
        if f and not os.path.isfile(f):
            raise Fail(f'no file {f}')
    for f in [a.boot, a.super_empty, a.super, a.zip]:
        if f:
            check_sum(f)
    if bool(a.super_empty) == bool(a.super):
        raise Fail('give exactly one of --super-empty or --super')
    if a.super_empty and not a.zip:
        raise Fail('--super-empty leaves super without partitions: also give --zip')
    m = ph.mode()
    need_tissot(ph, m)
    if m in ('android', 'recovery') and ph.root_prefix() is not None:
        name, bad = classify(*ph.read_gpt())
        if name != 'super':
            raise Fail(f'the phone has the {name} layout: repartition --to super first')
    say('Plan:')
    say('  fastbootd   reached with adb reboot fastboot (the Mi A1 bootloader cannot reboot into it)')
    say(f'  fastbootd   flash boot_a and boot_b with {os.path.basename(a.boot)}')
    say('  fastbootd   ' + (f'wipe-super {os.path.basename(a.super_empty)}' if a.super_empty
                            else f'flash super {os.path.basename(a.super)}'))
    say('  fastbootd   format:ext4 logdump (/metadata), set_active a, reboot recovery')
    if a.zip:
        say(f'  recovery    adb sideload {os.path.basename(a.zip)}')
    say('  recovery    you: Factory reset -> Format data -> Reboot system')
    confirm(ph.dry, 'wipe', 'This ERASES the system, all apps and all data on the phone.')
    to_fastbootd(ph, a.boot)
    ph.act('fastboot', 'flash', 'boot_a', a.boot)
    ph.act('fastboot', 'flash', 'boot_b', a.boot)
    if not ph.dry and ph.getvar('super-partition-name') != 'super':
        raise Fail('fastbootd does not see a super partition: is the phone repartitioned?')
    if a.super_empty:
        ph.act('fastboot', 'wipe-super', a.super_empty)
    else:
        ph.act('fastboot', 'flash', 'super', a.super, timeout=1800)
    ph.act('fastboot', 'format:ext4', 'logdump')
    ph.act('fastboot', 'set_active', 'a')
    # In the LineageOS recovery this only leaves fastbootd for the recovery
    # menu of the SAME session: still the old recovery, not the boot.img just
    # flashed. A real reboot loads the new one.
    ph.act('fastboot', 'reboot', 'recovery')
    say('\nOn the phone: Advanced -> Reboot to recovery (loads the recovery just flashed).')
    if a.zip:
        sideload(ph, a.zip)
    if not getattr(a, 'guided', False):
        say('\nOn the phone: Factory reset -> Format data, then Reboot system.')
        say('Then run: tissot-flash.py status')


def recovery_adb(ph, why):
    """Wait for adb in recovery; Lineage recovery starts with adb off."""
    try:
        return ph.wait('recovery', timeout=60)
    except Fail:
        pause(f'On the phone, in recovery: Advanced -> Enable ADB ({why}).')
        return ph.wait('recovery', timeout=300)


def to_fastbootd(ph, boot):
    """Get to fastbootd. The Mi A1 bootloader (LK) has no reboot-fastboot: it
    just reboots, so fastbootd is only reachable from Android or recovery."""
    m = ph.mode()
    if m == 'fastbootd':
        return
    if m == 'bootloader':
        # make sure the recovery we are about to boot is this build's (it has fastbootd)
        ph.act('fastboot', 'flash', 'boot_a', boot)
        ph.act('fastboot', 'flash', 'boot_b', boot)
        ph.act('fastboot', 'reboot', 'recovery', timeout=60) if ph.dry else \
            subprocess.run(['fastboot', '-s', ph.serial, 'reboot', 'recovery'], capture_output=True,
                           stdin=subprocess.DEVNULL, timeout=60)
        say('\nOn the phone: if the recovery screen appears, choose Advanced -> Enter fastboot.')
        say('If it boots to Android or stays black, hold Volume Up + Power until recovery appears,')
        say('then Advanced -> Enter fastboot.')
        m = ph.wait(('fastbootd', 'android', 'recovery'), timeout=600)
        if m == 'fastbootd':
            return
    if m in ('android', 'recovery', 'sideload'):
        ph.act('adb', 'reboot', 'fastboot')
    else:
        raise Fail(f'cannot get to fastbootd from state {m}')
    ph.wait('fastbootd', timeout=180)


def sideload(ph, zipf):
    say('\nOn the phone, in recovery: Apply update -> Apply from ADB.')
    ph.wait('sideload', timeout=900)
    cmd = ['adb', '-s', ph.serial, 'sideload', zipf]
    say(('   (dry run) ' if ph.dry else '   $ ') + ' '.join(cmd))
    if ph.dry:
        return
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    tail = b''
    for chunk in iter(lambda: p.stdout.read(256), b''):
        sys.stdout.buffer.write(chunk)
        sys.stdout.flush()
        tail = (tail + chunk)[-400:]
    rc = p.wait()
    say()
    # An A/B package often ends at ~47% with "failed to read command: Success":
    # the phone has read all it needs and closed the connection.
    if rc and b'failed to read command' not in tail:
        raise Fail(f'adb sideload failed (exit {rc}); on the phone: Advanced -> View recovery logs')
    say('The PC side is done. Watch the phone until it shows Step 2/2 finished.')
    say('If it asks to reboot to recovery to install additional packages: Yes to add')
    say('GApps now (sideload them the same way), No otherwise.')


def cmd_sideload(ph, a):
    if not os.path.isfile(a.zip):
        raise Fail(f'no file {a.zip}')
    check_sum(a.zip)
    sideload(ph, a.zip)


def cmd_status(ph, a):
    m = ph.wait('android', timeout=a.timeout)
    say('   waiting for boot_completed...')
    end = time.time() + a.timeout
    while not ph.dry and ph.adb('shell', 'getprop sys.boot_completed', check=False) != '1':
        if time.time() > end:
            raise Fail('no boot_completed')
        time.sleep(3)
    for k, p in (('build', 'ro.lineage.version'), ('slot', 'ro.boot.slot_suffix'),
                 ('dynpart', 'ro.boot.dynamic_partitions'), ('vab', 'ro.virtual_ab.enabled'),
                 ('selinux', 'ro.boot.selinux')):
        say(f'{k:<8} {ph.adb("shell", f"getprop {p}", check=False)}')
    say('mounts   ' + ph.adb('shell', "mount | grep -E ' /(system|vendor|product|system_ext) ' | "
                                      "sed 's/ type .*//' | tr '\\n' ' '", check=False))


def cmd_selftest(a):
    """Offline: build every layout from a GPT dump and classify it."""
    prim0 = os.path.join(a.gpt_dir, 'gpt_primary.bin')
    bk0 = os.path.join(a.gpt_dir, 'gpt_backup.bin')
    ok = 0
    with tempfile.TemporaryDirectory(dir=a.work) as d:
        img = os.path.join(d, 'x.img')
        _, p, b = gpt.read(prim0, bk0)
        say(f'dump: {classify(p, b)[0]}')
        for name in gpt.LAYOUTS:
            for opts in ([], ['--p52-empty']):
                gpt.cmd_make(prim0, bk0, name, img, *opts)
                _, p, b = gpt.read(img)
                got, bad = classify(p, b)
                res = got == name and not bad
                ok += res
                say(f'{"PASS" if res else "FAIL"}  {name:<20} {" ".join(opts):<12} -> {got} {"; ".join(bad)}')
        for kind in ('persist-moved', 'unknown-name', 'no-system_b'):
            gpt.cmd_make(prim0, bk0, 'reclaim', img, '--mutate', kind)
            _, p, b = gpt.read(img)
            got, bad = classify(p, b)
            res = got != 'reclaim' or bool(bad)
            ok += res
            say(f'{"PASS" if res else "FAIL"}  mutate {kind:<13} -> {got} {"; ".join(bad)}')
    total = 2 * len(gpt.LAYOUTS) + 3
    say(f'{ok}/{total} passed')
    return 0 if ok == total else 1


# ---------------------------------------------------------------- guided mode

def choose(title, options):
    """Numbered menu; returns the key of the chosen (key, label) option."""
    say()
    say(title)
    for i, (_, label) in enumerate(options, 1):
        say(f'  {i}) {label}')
    while True:
        r = input('Choose a number: ').strip()
        if r.isdigit() and 1 <= int(r) <= len(options):
            return options[int(r) - 1][0]


def ask_file(what, guess):
    while True:
        r = input(f'{what}' + (f' [{guess}]' if guess else '') + ': ').strip() or guess
        r = os.path.expanduser(r or '')
        if r and os.path.isfile(r):
            check_sum(r)
            return os.path.abspath(r)
        say(f'   no such file: {r or "(nothing entered)"}')


def find_file(dirs, pattern):
    """Newest file matching pattern in the first directory that has one."""
    for d in dirs:
        try:
            hits = [os.path.join(d, f) for f in os.listdir(d) if re.fullmatch(pattern, f)]
        except OSError:
            continue
        if hits:
            return max(hits, key=lambda f: (os.path.getmtime(f), f))
    return ''


def pause(msg):
    input(f'\n{msg}\nPress Enter when done... ')


def probe(ph):
    """Mode, product and (when root is available) layout of the phone."""
    m = ph.mode()
    info = dict(mode=m, product=ph.product(m) if m else '', layout=None, bad=[], gpt=None)
    if m in ('android', 'recovery') and ph.root_prefix() is not None:
        info['gpt'] = ph.read_gpt()
        info['layout'], info['bad'] = classify(*info['gpt'])
    return info


def wizard(serial, dry, dirs):
    say('tissot-flash: guided install for the Mi A1 (tissot)')
    say('=' * 52)
    say('Connect the phone by USB. In Android: USB debugging on. In the LineageOS')
    say('recovery: Advanced -> Enable ADB. The bootloader (fastboot) works as it is.')
    while True:
        try:
            ph = Phone(pick_serial(serial), dry)
            break
        except Fail as e:
            pause(str(e))
    st = probe(ph)
    say(f'\nFound {ph.serial}: {st["product"] or "?"} in {st["mode"]} mode')
    if st['mode'] in (None, 'unauthorized', 'offline'):
        raise Fail('accept the USB debugging prompt on the phone and start again')
    if 'tissot' not in st['product']:
        raise Fail(f'this is not a Mi A1 (product "{st["product"]}")')

    recovery_img = find_file(dirs, r'OrangeFox.*\.img')
    if st['layout'] is None:
        say('\nThe partition table can only be read with root. I will boot a recovery')
        say('from RAM to read it (nothing is flashed).')
        recovery_img = ask_file('Recovery image to boot', recovery_img)
        cmd_boot_recovery(ph, argparse.Namespace(image=recovery_img))
        if dry:
            say('(dry run: cannot read the table without really booting; stopping here)')
            return
        st = probe(ph)
        if st['layout'] is None:
            raise Fail('this recovery gives no root adb shell')

    say(f'\nYour partition layout: {st["layout"]}')
    for line in layout_lines(st['gpt'][0]):
        say(line)
    if st['bad']:
        raise Fail('the table has problems, nothing can be done safely: ' + '; '.join(st['bad']))

    if st['layout'] == 'super':
        opts = [('install', 'Install LineageOS (dynamic partitions; erases the phone)'),
                ('convert', 'Convert to another partition layout'),
                ('backup', 'Only back up the phone'), ('quit', 'Quit')]
    else:
        opts = [('super', 'Convert to dynamic partitions (super) and install LineageOS'),
                ('convert', 'Convert to another partition layout'),
                ('backup', 'Only back up the phone'), ('quit', 'Quit')]
    what = choose('What do you want to do?', opts)
    if what == 'quit':
        return
    target = 'super' if what == 'super' else None
    if what == 'convert':
        target = choose('Convert to which layout?',
                        [(l, l) for l in LAYOUT_NAMES if l != st['layout']])

    # Backup of the current table first, always
    default = os.path.expanduser(f'~/tissot-backup-{time.strftime("%Y%m%d-%H%M")}')
    say('\nStep 1: back up the partition table and the phone-specific partitions')
    say('(persist, modem state with your IMEI, boot, misc) to this computer.')
    out = os.path.expanduser(input(f'Backup folder [{default}]: ').strip() or default)
    cmd_backup(ph, argparse.Namespace(out=out, extra=None))
    if what == 'backup':
        return

    if target:
        zipf = find_file(dirs, rf'tissot-gpt-to-{re.escape(target)}\.zip')
        say(f'\nStep 2: repartition {st["layout"]} -> {target}')
        zipf = ask_file(f'Repartition zip for {target}', zipf)
        if ph.mode() != 'recovery':
            say('The zip runs from a recovery. Booting one from RAM first.')
            recovery_img = ask_file('Recovery image to boot', recovery_img)
            cmd_boot_recovery(ph, argparse.Namespace(image=recovery_img))
        cmd_repartition(ph, argparse.Namespace(to=target, zip=zipf, backup=out, work=None))
        if dry:
            say('(dry run: stopping after the repartition step)')
            return
        if target != 'super':
            say(f'\nDone. In recovery: Format Data, then install a ROM made for the {target} layout.')
            return

    say('\nStep 3: install LineageOS')
    boot = ask_file('boot.img', find_file(dirs, r'boot\.img'))
    kind = choose('How should super be filled?',
                  [('empty', 'super_empty.img + ROM zip (small download)'),
                   ('full', 'super.img (one large image)')])
    a = argparse.Namespace(boot=boot, super_empty=None, super=None, zip=None, guided=True)
    if kind == 'empty':
        a.super_empty = ask_file('super_empty.img', find_file(dirs, r'super_empty\.img'))
        a.zip = ask_file('ROM zip', find_file(dirs, r'lineage-.*\.zip'))
    else:
        a.super = ask_file('super.img', find_file(dirs, r'super\.img'))
    cmd_install_super(ph, a)
    if dry:
        return
    pause('On the phone, after the install finished: Factory reset -> Format data, then Reboot system.')
    cmd_status(ph, argparse.Namespace(timeout=900))
    say('\nAll done.')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--dir', action='append', help='where to look for images and zips (guided mode; repeatable)')
    ap.add_argument('--serial', help='adb/fastboot serial when several devices are connected')
    ap.add_argument('--dry-run', action='store_true', help='read and check, but only print the writes')
    sub = ap.add_subparsers(dest='cmd')
    sub.add_parser('detect', help='find the phone, its mode and partition layout (read-only)')
    p = sub.add_parser('backup', help='copy GPT, boot, misc, persist, modem state to a new directory')
    p.add_argument('--out', required=True)
    p.add_argument('--extra', nargs='*', help='more partitions by name')
    p = sub.add_parser('boot-recovery', help='boot a recovery image from RAM (fastboot boot)')
    p.add_argument('image')
    p = sub.add_parser('repartition', help='run tissot-gpt-to-<layout>.zip and check the result')
    p.add_argument('--to', required=True, choices=LAYOUT_NAMES)
    p.add_argument('--zip', required=True)
    p.add_argument('--backup', required=True, help='directory from the backup command')
    p.add_argument('--work', help='scratch directory for the sparse check images')
    p = sub.add_parser('install-super', help='flash boot, set up super, sideload the ROM')
    p.add_argument('--boot', required=True)
    p.add_argument('--super-empty')
    p.add_argument('--super')
    p.add_argument('--zip')
    p = sub.add_parser('sideload', help='wait for Apply from ADB and sideload a zip')
    p.add_argument('zip')
    p = sub.add_parser('status', help='wait for Android and show slot, dynamic partitions, build')
    p.add_argument('--timeout', type=int, default=600)
    p = sub.add_parser('selftest', help='offline: classify every layout built from a GPT dump')
    p.add_argument('--gpt-dir', required=True)
    p.add_argument('--work')
    a = ap.parse_args()
    try:
        if a.cmd is None:
            wizard(a.serial, a.dry_run, a.dir or [os.getcwd(), os.path.join(HERE, 'out')])
            return 0
        if a.cmd == 'selftest':
            return cmd_selftest(a)
        ph = Phone(pick_serial(a.serial), a.dry_run)
        {'detect': cmd_detect, 'backup': cmd_backup, 'boot-recovery': cmd_boot_recovery,
         'repartition': cmd_repartition, 'install-super': cmd_install_super,
         'sideload': cmd_sideload, 'status': cmd_status}[a.cmd](ph, a)
        return 0
    except Fail as e:
        say(f'ERROR: {e}')
        return 1
    except subprocess.TimeoutExpired as e:
        say(f'ERROR: timed out: {" ".join(e.cmd)}')
        return 1
    except EOFError:
        say('\nInput ended; stopped.')
        return 1
    except KeyboardInterrupt:
        say('\nInterrupted.')
        return 130


if __name__ == '__main__':
    sys.exit(main())
