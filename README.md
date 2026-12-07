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
| **Linux installed in flash**, boots standalone; Silex recovery loader kept as a safety net | **works** |
| Network updates (`tools/hub_update.py`: kexec test boot, verified flashing), telnet shell, persistent config | **works** |
| Status web page, per-port power switching ("replug" button), LEDs | **works** |

Detailed findings, register maps and protocol notes: [NOTES.md](NOTES.md).

## Layout

- `tools/`: Python tools: firmware unpacker, emulator, disassembly helpers, JCP client (stock config protocol),
  DISH debug-shell client and flash dumper, FLDP (recovery-loader protocol) client, RAM loader, Linux RAM-boot.
- `payloads/`: bare-metal ARM code run on the hub (flash boot stub, RAM-boot shim, test programs).
- `linux/`: kernel patch (board support `board-f5l009.c`, defconfig) for Linux 4.19.325, and `build.sh`.
- `buildroot/`: Buildroot defconfig, root filesystem overlay, and `build.sh`.
- `docs/`: user documentation.

## Documentation

- [docs/using.md](docs/using.md): using the hub from a Linux PC (`usbip attach`), serial console
- [docs/installing.md](docs/installing.md): backing up, test-booting from RAM, writing to flash, going back to stock
- [docs/building.md](docs/building.md): building the firmware image from source

Quick taste, once installed:

```sh
sudo modprobe vhci-hcd
usbip list -r f5l009
sudo usbip attach -r f5l009 -b 1-5
```

## License

GPL-2.0 (see LICENSE). The kernel patch is GPL-2.0 as part of Linux.

## Legal

No Belkin/Silex firmware or other vendor material is included. Obtain the firmware update from the vendor and dump
your own unit's flash if you need them. This is an independent project with no affiliation to Belkin or Silex.
