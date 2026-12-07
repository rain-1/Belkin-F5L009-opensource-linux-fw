# Open firmware for the Belkin F5L009 Network USB Hub

Reverse engineering and open-source firmware for the **Belkin F5L009** "Network USB Hub", a rebadged
Silex device (Micrel **KS8695P** ARM922T SoC, **NEC µPD720101** PCI USB 2.0 host, 2 MB NOR flash, 16 MB SDRAM,
5 USB ports, 10/100 Ethernet).

The stock firmware shares USB devices over the network with a proprietary protocol and Windows/macOS drivers only.
The goal here: run **mainline Linux** on the hub and share its USB ports with the **standard Linux USB/IP**
protocol, so any Linux PC can use them with the stock `usbip` client. No custom PC driver needed.

## Status

| | |
|---|---|
| Stock firmware unpacked (.VUP format, LZ loader, CREAM RTOS) | done |
| Hidden debug shell (Telnet + Ctrl-_) and full flash backup over the network | done |
| Recovery loader: serial console, raw-Ethernet flashing protocol (EtherType 0x8813) mapped | done |
| Run our own code from RAM (no flashing) | done |
| **Linux 4.19 boots from RAM**: PCI, EHCI/OHCI (5 ports), Ethernet all detected | done |
| Buildroot userland (BusyBox, eudev, usbip) + auto-exporting `usbipd` | done |
| **USB devices on the hub usable from a Linux PC with stock `usbip attach`** | **works** |
| Writing Linux to flash, keeping the Silex recovery loader as a safety net | planned |

Detailed findings, register maps and protocol notes: [NOTES.md](NOTES.md).

## Layout

- `tools/`: Python tools: firmware unpacker, emulator, disassembly helpers, JCP client (stock config protocol),
  DISH debug-shell client and flash dumper, FLDP (recovery-loader protocol) client, RAM loader, Linux RAM-boot.
- `payloads/`: bare-metal ARM code run on the hub (hello world, Linux boot shim).
- `linux/`: kernel patch (board support `board-f5l009.c`, defconfig) for Linux 4.19.325, and `build.sh`.
- `buildroot/`: Buildroot defconfig, root filesystem overlay, and `build.sh`.

## Booting Linux on the hub (RAM only, flash untouched)

1. Build: `buildroot/build.sh`, then `linux/build.sh`. Needs `arm-none-eabi-gcc` (Debian `gcc-arm-none-eabi`).
2. Serial console (optional but recommended): 3.3 V UART pads **T**/**R** on the board, 9600 8N1.
3. Recovery mode: hold the reset button while powering on, release after about 1 s. (Holding about 5 s instead
   boots the stock firmware **and resets its settings**.)
4. Give a Python copy raw-socket rights once: `cp /usr/bin/python3 .rawpython && sudo setcap cap_net_raw+ep .rawpython`
5. `./.rawpython -I tools/boot_linux.py` (edit `IFACE` in `tools/fldp.py` to your Ethernet interface).

A power cycle always returns the hub to the stock firmware.

## License

GPL-2.0 (see LICENSE). The kernel patch is GPL-2.0 as part of Linux.

## Legal

No Belkin/Silex firmware or other vendor material is included. Obtain the firmware update from the vendor and dump
your own unit's flash if you need them. This is an independent project with no affiliation to Belkin or Silex.
