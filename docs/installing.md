# Installing the open firmware

This replaces the stock Silex application firmware with Linux. The Silex **boot block, settings and recovery
loader** (the first 128 KiB of flash) are never touched, and Linux keeps them read-only. So the recovery loader is
always there to RAM-boot or re-flash the hub, whatever is in the rest of the flash.

You need:
- A Linux PC with an Ethernet port, on the same network segment as the hub (a direct cable works if the PC runs a
  DHCP server, e.g. a NetworkManager "Shared to other computers" connection).
- `payloads/firmware-f5l009.bin`, built as described in [building.md](building.md).
- A 3.3 V USB-serial adapter on the board's T/R pads ([using.md](using.md#serial-console)). It is used to run the
  flash command and is strongly recommended; network-only installation is planned.
- Python 3, plus a copy of it with raw-socket rights for the recovery-loader tools:
  ```sh
  cp "$(readlink -f /usr/bin/python3)" .rawpython && sudo setcap cap_net_raw+ep .rawpython
  export HUB_IFACE=eth0      # the PC's Ethernet interface connected to the hub
  ```

## 1. Back up your flash (stock firmware still installed)

The stock firmware has a hidden debug shell (DISH) on Telnet that can read the whole flash. Find the hub's IP
(it is shown in the Belkin/Silex utility, or use `python3 tools/jcp.py`), then:

```sh
HUB_IP=<hub ip> python3 tools/flash_dump.py 3000000 200000 fw/dump/my_flash.bin   # 2 MiB, a few minutes
```

Keep this file safe. It is the only copy of your unit's stock firmware and settings. Don't share it publicly: it
contains your settings and the vendor firmware.

## 2. Recovery mode

Power off. Hold the reset button, power on, and **release after about 1 second**. The hub is now in the Silex
recovery loader (the serial console shows its banner).

- **Don't hold it for about 5 seconds:** with the stock firmware, that resets its settings instead.
- **Releasing too early** just boots the normal firmware. Try again.

## 3. Test-boot from RAM (nothing is written)

```sh
./.rawpython -I tools/boot_linux.py payloads/firmware-f5l009.bin
```

Within about 20 s the serial console shows Linux booting, then `f5l009 login:`. The hub gets a DHCP lease and
`usbip list -r <hub ip>` should list your devices. If anything is wrong, power-cycle: the stock firmware is still
in flash.

## 4. Write to flash

Log in on the serial console as `root` and check the partitions:

```sh
cat /proc/mtd        # mtd3 "firmware" (0x1e0000 bytes) is the only writable one
```

Serve the image from the PC (`python3 -m http.server -d payloads 8000`) and on the hub run:

```sh
cd /tmp && wget http://<pc ip>:8000/firmware-f5l009.bin
sha256sum firmware-f5l009.bin                 # must match `sha256sum payloads/firmware-f5l009.bin` on the PC
flashcp -v firmware-f5l009.bin /dev/mtd3
```

Power-cycle **without** the button. The hub now boots Linux from flash.

## Updating later

Repeat step 4. A RAM test of a new image first (steps 2 and 3) is cheap insurance.

## Going back to the stock firmware

The `firmware` partition is flash offset 0x20000 to 0x200000. Cut that range out of your backup and write it back
from Linux:

```sh
dd if=fw/dump/my_flash.bin of=stock-firmware.bin bs=64k skip=2      # on the PC
flashcp -v stock-firmware.bin /dev/mtd3                              # on the hub, after copying it over
```

This hasn't been tested yet. The recovery loader stays available whatever happens.

## If the hub doesn't boot

A short reset press at power-on always reaches the Silex recovery loader: it lives in the read-only first 128 KiB.
From there, boot a good image from RAM (step 3) and re-flash (step 4).
