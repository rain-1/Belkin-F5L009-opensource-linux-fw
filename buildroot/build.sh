#!/bin/sh
# Build the F5L009 root filesystem (uClibc-ng, BusyBox, eudev, usbip) with Buildroot -> output/images/rootfs.cpio
set -e
cd "$(dirname "$0")"
V=2026.02.3
[ -f buildroot-$V.tar.xz ] || curl -fLO https://buildroot.org/downloads/buildroot-$V.tar.xz
echo "5a59e7501b0b4ec52c41f4bfa79412320e0b37eae5f719605a258e8d0c6fc7fb  buildroot-$V.tar.xz" | sha256sum -c -
[ -d buildroot-$V ] || tar xf buildroot-$V.tar.xz
mkdir -p overlay-local	# not in git: your own extra files for the rootfs
make -C buildroot-$V O="$PWD/output" BR2_DEFCONFIG="$PWD/f5l009_br_defconfig" defconfig
nice make -C buildroot-$V O="$PWD/output"
