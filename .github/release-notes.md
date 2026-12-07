Open-source Linux firmware for the Belkin F5L009 Network USB Hub: shares the hub's USB ports over standard USB/IP,
with a web status page (including per-port replug) and network updates.

**Files**
- `firmware-f5l009.bin`: the firmware image (boot stub + Linux kernel with the root filesystem built in)
- `linuxboot.bin`: shim for test-booting the image from RAM through the Silex recovery loader
- `SHA256SUMS`

**Install** (no soldering needed; see [docs/installing.md](https://github.com/rain-1/Belkin-F5L009-opensource-linux-fw/blob/main/docs/installing.md)):
clone the repository for the tools, put both `.bin` files in one folder, then
1. back up your flash with `tools/flash_dump.py` (stock firmware),
2. enter recovery mode (hold reset ~1 s at power-on) and test-boot: `./.rawpython -I tools/boot_linux.py <folder>/firmware-f5l009.bin`,
3. install: `python3 tools/hub_update.py -H <hub ip> flash <folder>/firmware-f5l009.bin`.

Already running this firmware? Just run step 3.
