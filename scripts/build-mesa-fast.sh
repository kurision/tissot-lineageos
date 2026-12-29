#!/bin/bash
# Rebuild only the changed Mesa files in the build folder of the last mainline ROM
# build. Usage: build-mesa-fast.sh OUTPUT.so. For tests only, not for a ROM.
# Copies files that differ from git; copy files you reverted by hand.
set -u; OUT=$(realpath -m "$1"); LOG=$OUT.log
cd "${LOS:-$HOME/android/lineageos}"; O=$PWD/out-mainline/target/product/tissot_mainline/obj/MESON_MESA3D
for f in $(git -C external/mesa diff --name-only); do cmp -s external/mesa/$f $O/$f || cp -v external/mesa/$f $O/$f; done
PATH=~/.cargo/bin:$PWD/prebuilts/mesa-build-dep/bin:/usr/bin:/bin:/sbin:$PATH timeout 560 systemd-run --user --scope -q --slice=losbuild -p MemoryHigh=11G ninja -j8 -C $O/build > $LOG 2>&1; r=$?; echo "ninja rc=$r"; grep -E ': error:|undefined' -A3 $LOG | head -30; tail -1 $LOG | cut -c1-200
[ $r = 0 ] || exit 1
L=$(find $O/build -name 'libgallium_dri.so' -type f | head -1); S=$(ls prebuilts/clang/host/linux-x86/clang-*/bin/llvm-strip | tail -1); $S --strip-unneeded -o $OUT $L; ls -la $OUT
