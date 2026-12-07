#!/bin/sh
# Build the F5L009 firmware: fetch Linux 4.19.325, apply our patches, build the zImage and wrap it with the
# flash boot stub -> payloads/firmware-f5l009.bin (for flash offset 0x20000; also RAM-bootable via tools/boot_linux.py).
# Needs: arm-none-eabi-gcc, make, flex, bison, bc, libelf-dev. Build buildroot/ first (its rootfs.cpio is embedded).
set -e
cd "$(dirname "$0")"
V=4.19.325
[ -f linux-$V.tar.xz ] || curl -fLO https://cdn.kernel.org/pub/linux/kernel/v4.x/linux-$V.tar.xz
echo "607bed7de5cda31a443df4c8a78dbe5e8a9ad31afde2a4d28fe99ab4730e8de1  linux-$V.tar.xz" | sha256sum -c -
if [ ! -d linux-$V ]; then
	tar xf linux-$V.tar.xz
	for p in patches/*.patch; do patch -d linux-$V -p1 < "$p"; done
fi
export ARCH=arm CROSS_COMPILE=${CROSS_COMPILE:-arm-none-eabi-}
make -C linux-$V f5l009_defconfig
make -C linux-$V -j"${JOBS:-$(nproc)}" zImage
arm-none-eabi-gcc -mcpu=arm922t -nostdlib -Wl,-Ttext=0x01020000 -o ../payloads/flashboot.elf ../payloads/flashboot.S
arm-none-eabi-objcopy -O binary ../payloads/flashboot.elf ../payloads/flashboot.bin
arm-none-eabi-gcc -mcpu=arm922t -nostdlib -Wl,-Ttext=0x02F00000 -o ../payloads/linuxboot.elf ../payloads/linuxboot.S   # RAM-boot shim
arm-none-eabi-objcopy -O binary ../payloads/linuxboot.elf ../payloads/linuxboot.bin
python3 ../tools/mkflash.py linux-$V/arch/arm/boot/zImage ../payloads/firmware-f5l009.bin
