# Building the firmware

The output is `payloads/firmware-f5l009.bin`. It contains:
- a small boot stub (`payloads/flashboot.S`)
- a Linux 4.19 zImage, with the root filesystem built in as an initramfs

The same file can be written to flash or booted from RAM.

## Requirements

Debian/Ubuntu:

```sh
sudo apt install build-essential gcc-arm-none-eabi flex bison bc libelf-dev libssl-dev \
                 rsync cpio unzip file wget python3
```

About 6 GB of disk and 30 to 60 minutes for the first Buildroot build. Later builds are much faster.

## Steps

```sh
buildroot/build.sh     # Buildroot 2026.02.3 toolchain + rootfs  -> buildroot/output/images/rootfs.cpio
linux/build.sh         # Linux 4.19.325 + our patch + boot stub  -> payloads/firmware-f5l009.bin
```

Both scripts download pinned, checksummed sources. `linux/build.sh` needs the Buildroot rootfs first, because it is
embedded in the kernel.

## What's where

| Path | Contents |
|---|---|
| `linux/patches/` | Board support (`board-f5l009.c`: PCI IRQs, flash partitions, MAC address), `f5l009_defconfig`, decompressor fix |
| `buildroot/f5l009_br_defconfig` | Buildroot config (uClibc-ng, BusyBox, usbip) |
| `buildroot/overlay/` | Files added to the rootfs, e.g. `etc/init.d/S90usbip` (starts usbipd and shares all devices) |
| `buildroot/post-build.sh` | Removes what we don't need, to keep the image small (2 MB flash) |
| `payloads/flashboot.S` | Flash boot stub at flash offset 0x20000 |
| `payloads/linuxboot.S` | Shim for booting from RAM through the recovery loader |
| `tools/mkflash.py` | Joins the stub and zImage, and checks the result fits the 1.875 MiB partition |

## Changing the kernel

Edit inside `linux/linux-4.19.325/`, rebuild with `linux/build.sh`, then regenerate the patch against a pristine
tree so the repository reproduces your build:

```sh
cd linux && mkdir -p /tmp/pristine && tar xf linux-4.19.325.tar.xz -C /tmp/pristine
for f in $(grep '^+++ b/' patches/0001-*.patch | cut -c7-); do
  diff -uN --label a/$f --label b/$f /tmp/pristine/linux-4.19.325/$f linux-4.19.325/$f
done > patches/0001-ARM-ks8695-add-Belkin-F5L009-board.patch
```

(Add any new files you touched to the list.)
