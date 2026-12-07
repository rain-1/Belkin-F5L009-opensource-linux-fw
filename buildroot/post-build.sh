#!/bin/sh
# Slim the rootfs to fit the F5L009's 2 MB flash. usbip only needs libudev; /dev is handled by devtmpfs.
set -e
T="$1"
rm -f  "$T"/sbin/udevd "$T"/usr/bin/udevadm "$T"/bin/udevadm "$T"/sbin/udevadm
rm -rf "$T"/lib/udev "$T"/etc/udev "$T"/usr/lib/udev
rm -f  "$T"/lib/libblkid.so* "$T"/usr/lib/libblkid.so*
rm -f  "$T"/usr/lib/libkmod.so* "$T"/usr/bin/kmod "$T"/sbin/kmod
rm -f  "$T"/etc/init.d/S10udevd "$T"/etc/init.d/S11modules "$T"/etc/init.d/S50crond
rm -rf "$T"/usr/share/hwdata "$T"/usr/share/bash-completion
rm -f  "$T"/usr/sbin/vmcore-dmesg "$T"/usr/bin/getconf "$T"/lib/libatomic.so*   # unused
# Small helpers built from src/ with the Buildroot cross compiler.
"$HOST_DIR"/bin/arm-linux-gcc -Os -s -Wall -o "$T"/usr/sbin/hubpower "$(dirname "$0")"/src/hubpower.c
"$HOST_DIR"/bin/arm-linux-gcc -Os -s -Wall -o "$T"/usr/sbin/mdnsd "$(dirname "$0")"/src/mdnsd.c
