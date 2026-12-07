# Using the hub

With the open firmware installed, the F5L009 is a standard **USB/IP** server (TCP port 3240). Any Linux PC can use
its USB ports with the stock `usbip` tools. No vendor driver or custom client is needed.

## One-time setup on the PC

```sh
sudo apt install usbip            # Debian/Ubuntu (Fedora: usbip-utils, Arch: usbip)
sudo modprobe vhci-hcd            # virtual USB host controller; add to /etc/modules to load at boot
```

## Finding the hub

The hub gets its address by DHCP and its hostname is `f5l009`. Look it up in your router's client list. Or, if your
router registers DHCP hostnames in DNS, just use `f5l009`. The examples below use `HUB=192.168.1.50`.

## Listing, attaching, detaching

```sh
usbip list -r $HUB                       # what the hub is sharing
sudo usbip attach -r $HUB -b 1-5         # attach one device by bus ID (first column of the list)
sudo tools/hub_attach.sh $HUB            # or attach everything the hub shares
usbip port                               # devices attached to this PC, with their local port numbers
sudo usbip detach -p 0                   # give a device back (port number from `usbip port`)
```

An attached device behaves as if it were plugged into the PC: a USB stick shows up in `lsblk`, a keyboard types,
a printer appears in CUPS, and so on.

- **Hot-plug:** devices plugged into the hub are shared automatically within about 3 seconds.
- **One PC at a time:** a device can be attached to only one PC. `usbip attach` reports the device as *busy*
  if it is already attached somewhere, possibly on this same PC (check `usbip port`).
- **Unplugging at the hub** while attached: the PC sees an unplug, as with a local device.

## Status page and replugging

Open `http://<hub ip>/` in a browser. It shows:
- the hub's address, uptime and firmware
- every USB device with its **physical port (1–5)** and whether it's available or in use
- which PCs are connected

Each device has a **replug** button. It switches that port's 5 V off for 2 seconds and back on, exactly like pulling
the device out and plugging it back in. Useful for devices that hang or need a reset. The device is shared again
automatically. A PC that had it attached sees it disconnect, and has to attach it again.

From the hub's shell the same thing is `usbport <busid or port> replug`. `usbport <port> off` / `on` switches a
port's power, and `usbport <busid> port` shows which socket a device is in.

## Windows

The protocol is standard USB/IP, so [usbip-win2](https://github.com/vadimgrn/usbip-win2) should work as the client.
This hasn't been tested yet; reports are welcome.

## Security

There is no authentication: anyone on your network can attach the hub's devices, or get a root shell (telnet).
It's meant for a home network you trust.

## Shell access

`telnet <hub ip>` gives a root shell, no login needed. `tools/hub_update.py run "cmd"` runs a command from a script.

The root filesystem lives in RAM, so changes are lost at reboot. To keep files, list their paths in
`/etc/cfg.list` (default: `/root`) and run `cfg save`. They're stored in the flash `config` block and restored at
every boot. `cfg list` shows what's saved; `cfg erase` forgets it.

## Kernel log over the network

The hub broadcasts its kernel messages on UDP port 6666 once it has an address (netconsole). Watch them with
`python3 tools/hub_log.py` (or `nc -u -l 6666`). It's handy for seeing crashes without a serial cable.

## Serial console

3.3 V UART pads marked **T** and **R** on the board, **9600 8N1**. Use a 3.3 V USB-serial adapter; 5 V will damage
the SoC. Connect adapter RX to T, TX to R, and GND to GND. Log in as `root`.

Useful commands on the hub:

```sh
usbip list -l                 # local devices and their bus IDs
cat /proc/mtd                 # flash partitions
logread                       # system log (includes "exported <busid>" from the auto-bind script)
```
