# Open-source Linux firmware for the Belkin F5L009 Network USB Hub

The Belkin F5L009 is a 5-port "Network USB Hub" from around 2008, a rebadged Silex device. Its stock firmware shares USB
devices over the network with a proprietary protocol and Windows/macOS-only drivers that are long abandoned.

This project replaces that firmware with **mainline Linux**. The hub becomes a standard **USB/IP** server, so any Linux
PC can use its USB ports with the stock `usbip` tools. Your USB devices work across the network as if plugged in
locally, with no custom drivers.

```sh
sudo modprobe vhci-hcd
usbip list -r f5l009                  # what the hub is sharing
sudo usbip attach -r f5l009 -b 1-5    # the device now shows up on your PC
```

## Features

- **USB/IP server**: plug a device into the hub and it's shared within seconds; attach it from any Linux PC.
- **Web page** (`http://f5l009.local/`): every physical port with power and over-current status, who's using what, a
  **replug** button that power-cycles a USB port, per-port power switches, renaming, and **firmware upload**.
- **Found by name**: multicast DNS (`f5l009.local`, renameable).
- **Network updates**: upload on the web page, or `tools/hub_update.py test` (boot from RAM via kexec) / `flash`.
- **Unattended**: hardware watchdog, NTP clock, kernel log over the network (`tools/hub_log.py`).
- **Safe to try**: the Silex boot code and recovery loader are never touched, so you can always get back.
- LEDs work like stock (front LED, Ethernet link), a telnet shell, and a persistent config block.

Under the hood: Linux 4.19 with a new board file, a few driver fixes (serial, Ethernet, decompressor), and a Buildroot
userland (BusyBox, usbip). Everything fits in the hub's 2 MB flash and 16 MB of RAM.

## Installing

**No soldering or serial cable needed.** You need the hub, an Ethernet cable, a Linux PC and the firmware image from
the [latest release](https://github.com/rain-1/Belkin-F5L009-opensource-linux-fw/releases/latest):

1. Back up your flash over the network, using the stock firmware's hidden debug shell.
2. Hold the reset button while powering on (release after about 1 s) to enter the Silex recovery loader.
3. `tools/boot_linux.py` sends Linux to the hub's RAM over raw Ethernet and boots it, with nothing written yet.
4. If it works, `tools/hub_update.py flash` installs it permanently.

Full steps: **[docs/installing.md](docs/installing.md)**. Using the hub: [docs/using.md](docs/using.md).
Building from source: [docs/building.md](docs/building.md).

## Status and caveats

- Tested on one unit: KS8695P SoC, NEC µPD720101 USB controller, stock firmware v1.2.0.
  Reports from other units are very welcome.
- There's no authentication: anyone on your LAN can use the shared devices and the telnet shell. It's meant for a
  home network you trust.
- USB/IP clients exist for Linux, and for Windows ([usbip-win2](https://github.com/vadimgrn/usbip-win2), untested).

## How it was done

The whole reverse-engineering log is in [NOTES.md](NOTES.md). It covers:
- the stock firmware format
- a hidden debug shell
- the recovery loader's raw-Ethernet protocol, mapped and used to run our own code
- getting Linux to boot (including a loader that leaves Ethernet DMA running, which corrupted the kernel while it
  decompressed)
- the GPIO/LED map
- the USB controller's per-port power switching

| Path | |
|---|---|
| `linux/` | Kernel patch (board support, defconfig, driver fixes) and `build.sh` |
| `buildroot/` | Root filesystem config, overlay (init scripts, `fwup`, `usbport`, web page) and `build.sh` |
| `payloads/` | Bare-metal boot code: flash boot stub, RAM boot shim |
| `tools/` | Host tools: RAM boot, network update, flash backup, recovery-loader protocol, analysis helpers |

## License

GPL-2.0, see [LICENSE](LICENSE).

No Belkin or Silex firmware or other vendor material is included. This is an independent project, not affiliated
with Belkin or Silex.
