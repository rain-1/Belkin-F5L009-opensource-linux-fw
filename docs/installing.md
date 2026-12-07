# Installing the open firmware

This replaces the stock Silex application firmware with Linux. The Silex **boot block, settings and recovery
loader** (the first 128 KiB of flash) are never touched, and Linux keeps them read-only. So the recovery loader is
always there to RAM-boot or re-flash the hub, whatever is in the rest of the flash.

You need:
- A Linux PC with an Ethernet port, on the same network segment as the hub (a direct cable works if the PC runs a
  DHCP server, e.g. a NetworkManager "Shared to other computers" connection).
- This repository (for the tools), and the firmware: either download `firmware-f5l009.bin` and `linuxboot.bin` from
  the [latest release](https://github.com/rain-1/Belkin-F5L009-opensource-linux-fw/releases/latest) into
  `payloads/`, or build them yourself ([building.md](building.md)).
- Optional: a 3.3 V USB-serial adapter on the board's T/R pads ([using.md](using.md#serial-console)) to watch it boot.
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

While the RAM-booted firmware is running:

```sh
python3 tools/hub_update.py -H <hub ip> flash
```

This makes the hub download the image from your PC and check its sha256. It then writes the image to the
`firmware` partition, reads it back to verify, and reboots into it. That's it: the hub now boots Linux from flash.

## Updating later

No button needed any more. Easiest: open the hub's web page and upload the new `firmware-f5l009.bin` under
*Firmware update*. Or from a PC with this repository:

```sh
python3 tools/hub_update.py -H <hub ip> test     # boot a new image from RAM via kexec; a power cycle undoes it
python3 tools/hub_update.py -H <hub ip> flash    # write it to flash and reboot into it
```

`fwup` on the hub refuses images that aren't F5L009 firmware, that are too big, or whose checksum doesn't match.

## Flash layout

| Flash range | Partition | |
|---|---|---|
| 0x000000–0x020000 | `silex-boot`, `silex-config`, `silex-loader` | Silex code and settings, read-only under Linux |
| 0x020000–0x1F0000 | `firmware` (mtd3) | our boot stub + Linux |
| 0x1F0000–0x200000 | `config` (mtd4) | persistent settings (`cfg save`), kept across updates |

## Going back to the stock firmware

The stock firmware lives at flash offset 0x20000 onwards (only the first ~450 KB are used). Cut that range out of your backup and write it back
from Linux:

```sh
dd if=fw/dump/my_flash.bin of=stock-firmware.bin bs=64k skip=2 count=29   # on the PC (0x20000..0x1F0000)
flashcp -v stock-firmware.bin /dev/mtd3                                   # on the hub, after copying it over
```

This hasn't been tested yet. The recovery loader stays available whatever happens.

## If the hub doesn't boot

A short reset press at power-on always reaches the Silex recovery loader: it lives in the read-only first 128 KiB.
From there, boot a good image from RAM (step 3) and re-flash (step 4).
