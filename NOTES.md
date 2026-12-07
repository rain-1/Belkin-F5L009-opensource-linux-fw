# Belkin F5L009 Network USB Hub — reverse engineering notes

## Hardware (iFixit teardown 10455 + boot log in its comments)
| Part | Role |
|---|---|
| Micrel KSZ8695PX | ARM922T SoC, 166 MHz, Ethernet MAC/PHY, PCI host |
| NEC µPD720101 | PCI USB 2.0 host controller (OHCI×2 + EHCI), 5 of its ports used |
| Excel Semi ES29LV160D | 2 MB parallel NOR flash |
| Winbond W9812G2GH | 128 Mbit (16 MB) SDRAM |
- UART pads labelled **T** and **R**, reportedly 9600 baud. Banner: `Hello, this is CREAM for KS8695P!!`. Shells: CAKE (kernel debugger), HeDEB (heap debugger), DISH (debug shell).
- The device is a rebadged **Silex** unit. Windows driver `Sxuptp.sys` is Silex "SX Virtual Link" (USB over IP).

## Memory map (from loader code)
- `0x00000000` SDRAM (16 MB), also aliased at `0x02000000`.
- `0x01000000` flash at boot (pre-remap). `0x03000000` flash after remap. 2 MB.
- `0x03FF0000` KS8695 IO block (UART `0x03FFE000`, GPIO `0x03FFE600`).
- Application image lives at flash offset `0x20000` (`0x03020000`). Flash `0x0000-0x1FFFF` (bootloader, EEPROM/config sectors) is **not** in the update file. Dump it from hardware.

## `.VUP` update file format (tools/vup_unpack.py)
- Header `0x00-0x4F`: `.VUP`, model "Network USB Hub", version "1.2.0", misc fields.
- Records from `0x50`: `u16 csum | u16 type=3 | u16 seq | u32 addr | u16 len | data`, big-endian.
- Data XOR key = `c3 f3 bc 8a cc e5 d7 9f`[(seq-1) % 8].
- End marker: `seq=0xFFFF, len=0`, then 4 trailer bytes `480f be56`.
- **Record checksum algorithm: still unknown.** It isn't a byte/word sum or a common CRC-16. The updater code (strings "Checksum error.", "Sequense number mismatch.", "Machine type mismatch.") is in the main image. Find it there before building our own `.VUP`.

## Image layout (flash `0x03020000`, executes from `0x01020000`)
- `0x000` vectors (`ldr pc,[pc,#0x18]`). `0x400` product info block. `0x480` reset (GPIO init). `0x800` sets SP=`0x2F66D0`, calls `0x01021970` (RAM test, fills RAM with `(a>>16)+(a&0xFFFF)`), `0x01021764`, `0x0102155C` (decompressor), then `bx 0x002F959D` (Thumb).
- Main image is LZ-compressed (custom). Decompressed by emulation (tools/emu_loader.py) → `fw/main_002f66d0.bin`, **load address `0x002F66D0`**, entry `0x002F959C` (Thumb), 588,712 bytes.

## Main image contents (strings)
- CREAM RTOS ("CREAM for FALCON"), CAKE/HeDEB/DISH debuggers, `'SXUPDEB' SXUPTP debugger`.
- Drivers for NEC µPD720100A/720102 OHCI+EHCI over PCI (KS8695 PCI host).
- Silex **JCP** config protocol: GET/SET EEP_DATA, CHK PASSWORD, EXEC REBOOT LOADER, GET USB_DEVICE_LIST…
- Web UI (multi-language), UPnP, mDNS, NetBIOS, DHCP/BOOTP, syslog, **FTP-based firmware loader** ("VPFTPLDR", "silex FTPD").

## Reproduce
```
python3 tools/vup_unpack.py fw/F5L009_v1.2.0.bin fw/flash_03020000.bin
.venv/bin/python tools/emu_loader.py fw/flash_03020000.bin fw/ram_dump.bin   # then carve 0x2F66D0..0x386278
```
Firmware sha256: `4b6fe30d…a26f5008` (v1.2.0).

## Next
1. Load `main_002f66d0.bin` in Ghidra (ARMv4T LE, base `0x2F66D0`). Find the VUP checksum, the SXUPTP protocol handler and the JCP handler.
2. Hardware: UART at 9600, dump the full 2 MB flash (bootloader + config sectors).
3. Wireshark capture of SX Virtual Link ↔ hub.

## Live device observations (2026-12-06, direct cable to laptop enp0s31f6)
- MAC `00:1c:df:xx:xx:xx`. Static IP **<public /27 address, redacted>** (leftover config from a previous owner/network). No DHCP.
- At boot: 3× Ethernet frames, ethertype 0x9000 (LOOP), sent to its own MAC, 1 s apart. The payload is a
  config/identity beacon: product id 0x48CA, "Network USB Hub", "1.2.0", IP/mask/gw at offset 0x45, MAC, "Belkin".
  Then ARP probe ×2 + announce ×2 for its static IP. **After that it transmits nothing.**
- It doesn't answer ARP (even from an address inside its /27), ICMP, JCP UDP 19541 (search `00 04 95 06`, GET CONTEXT),
  UDP 19540/19532/19538, SSDP, NetBIOS or mDNS. Probes sent at ~85 s and later after boot.
  Hypotheses: RX path dead (hardware), app stuck after NIC init (e.g. PCI/USB init hang), or running in a loader mode.
  → The serial console boot log will settle it.
- JCP framing (from firmware 0x32FE14): req `u16 cond | u16 rule | text`. cond 1-3 → command table, cond 4 + rule 0x9506 → special/search.
  Reply `u16 cond | u16 rule | u16 0 | u16 len | data`. Command tables at 0x33A4CC (core) and 0x33A5BC (bound to UDP 19541).
- Captures: captures/boot.pcap, captures/probe.pcap. Tools: tools/jcp.py, tools/xref.py, tools/tdis.py.

### Resolved: factory reset by holding the reset button while powering on (2026-12-06)
- A normal 5 s reset press while running did nothing (the firmware was hung). Holding the button **during power-on**
  restored factory defaults. The old static config was what hung it after NIC init.
- Factory default = DHCP → got 10.42.0.174 from the laptop's shared connection.
- Open TCP: 21 FTP ("220 Belkin Network USB Hub Ver 1.2.0 FTP server."), 23 Telnet (login prompt),
  80 HTTP (JC-HTTPD/1.16.22, frameset /en/top.htm + /en/status/devstat.htm), 19540 SXUPTP.
- **JCP search confirmed working**: send `00 04 95 06` to UDP 19541 → 166-byte reply: "Network USB Hub", MAC,
  "Ver 2.2.0" (JCP version), JCP name "BK-NUHXXXXXX" (BK-NUH + last 3 MAC bytes).

## Telnet (TCP 23) — config menu only
- Login: any username (e.g. `root`), **blank password** after factory reset. Captured in captures/telnet_menu.txt.
- Menu: 1 General (root password, LAN speed AUTO) · 2 TCP/IP (DHCP, IP, mask, gw, IP filter, Network PnP,
  host name BK-NUHXXXXXX, WINS, mDNS) · 96 Display Status · 97 Reset Defaults · 98 Restart · 99 Exit.
- No DISH/CAKE debug shell here. Those remain serial-only.
- Display Status reported **"USB status: Number of Device: 0"** with a stick plugged in (also empty in web UI + JCP).

## JCP (UDP 19541) — confirmed working
- Short form works: `u16 cond(=1) | u16 rule(=0) | "COMMAND\0"`. Reply: `u16 cond | u16 rule | u16 0 | u16 len | data`.
  - `00 04 95 06` → search reply (name, MAC, "Ver 2.2.0", BK-NUHxxxxxx).
  - `GET CONTEXT` → 520-byte config context. `GET PORT_NAME` → "system". `GET USB_DEVICE_LIST` → empty (len 1).
  - Replies leak stale buffer bytes (e.g. "E._LIST" after a short reply).
- EXEC-type commands go through preprocessor 0x32FCC8: header fields at +0x54 (pos) and +0x56 (total), data at +0x58.
  So the full request layout is probably `cond | rule | cmd[80] | pos | total | data`. Still to confirm.
- Extension table (0x33A5C4), all on 19541:
  GET PORT_NAME · GET STATUS · GET SCANNER PORT_NAME · GET SCANNER_STATUS · **EXEC SCANNER CONNECT** (0x2FA478) ·
  **EXEC SCANNER DISCONNECT** (0x2FA534) · GET USB_DEVICE_LIST (0x2FA414) · GET USB_PORT_NAME (0x2FA438).

## SXUPTP (USB over IP) — first map, static analysis only
- Components: **SXUPTPD** (job/connection manager, TCP+UDP 19540), **VP_SXUP** (one task per transfer type:
  SXUP_CTR control, SXUP_BIN/BOT bulk in/out, SXUP_IIN/IOT interrupt in/out, SXUP_ISO isoc),
  **SXUP_ALC** (keep-alive: "No reply! … [s]", sends RST on timeout), **USBUPTP** (binds USB interfaces to SXUPTP ports).
- Connect payload (EXEC SCANNER CONNECT data, handler 0x2FA478):
  `u8 addr_type(1) | u8 addr_len(6) | hub MAC[6]` (must equal the hub's own MAC, check 0x2FA0A0)
  `| u32 client IP | name[≤16]\0 | u16 client port (0 → 19540) | u8 crypt`
  → open_job(0x302C58): records client IP/port/crypt and logs "Open(Req)…with crypt(%d)".
- After opening, the hub **sends the USB descriptors over UDP from port 19540** to client IP:port (default 19540),
  with retries ("Sent USB Desc(%s) to %I… %d time(s)" / "Gave up…"). That's why the Windows installer opens inbound UDP 19540.
- Optional encryption flag ("crypt"). Algorithm not yet looked at.
- Unknowns: data-plane packet format on TCP 19540 (per-transfer headers, URB mapping), the crypt algorithm,
  how a hub USB port (vs the "scn1" scanner name) is selected. Best resolved with a Windows capture.

## Tools added
tools/jcp.py (JCP client), tools/xref.py (literal xrefs), tools/tdis.py (annotated Thumb disasm), tools/callers.py (BL xrefs).

### USB works (after replugging the stick post-reset)
- Web devstat: `TransMemory$KIOXIA$Hi-Speed$Not Connected$--`.
- JCP `GET USB_DEVICE_LIST` reply (captures/usb_devlist_0.bin), data after the 8-byte header:
  `u8 count=1 | "dev01\0" (port name) | "KIOXIA TransMemory\0" | u32 client IP (0 = not connected) | 80 81 (flags?)
   | u16 VID 0x30DE | u16 PID 0x6545 | "H15\0" (location?) | … | 0x08 (class: mass storage) …`
- One query during device setup returned 3072 bytes of raw RAM (garbage header, heap pointers 0x3Axxxx). Reply buffers aren't sanitised.

## SXUPTP session open — CONFIRMED on the live hub (tools/sxup_connect.py, log captures/sxup_dev01.log)
1. Client listens on UDP 19540.
2. JCP `EXEC SCANNER CONNECT` (cond 1, rule 0), data right after the command's NUL, packet padded to 0x58:
   `01 06 | hub MAC[6] | client IP[4] | "dev01\0" | u16 client port (BE) | u8 crypt(0)` → reply "OK".
   (Empty name → defaults to port "scn1". The name selects the hub's USB port, from GET USB_DEVICE_LIST.)
3. Hub sends a 1024-byte UDP packet from :19540 → client:port:
   `29 08 01 04 | hub IP | "0201" (location) … | 0x30 "H15" | 0x40 device descriptor (18) | 0x80 config descriptor (wTotalLength)`
   Descriptors have their 16-bit fields **byte-swapped to big-endian**.
4. Client connects TCP hub:19540 → accepted (job state 2 → 4). The hub sends nothing until the client does.
5. JCP `EXEC SCANNER DISCONNECT`: `01 06 | hub MAC | client IP | "dev01\0"` → "OK".
- TCP 19540 accept without a pending job → "Refuse port" (0x2FF3E6). The keep-alive receiver (SXUP_ALC) takes 4-byte UDP
  `u16 4 | u16 0x4253`.
- NEXT: the TCP data-plane format (VP_SXUP: control/bulk/intr/isoc tasks, "Unknown function<%x>" at 0x304A8C dispatch).

## Power (2026-12-07, bench PSU on the barrel jack)
- 5 V input, centre positive (per label/adapter). With a **0.5 A current limit the hub browns out** ~3–5 s into boot
  (right after the LOOP frames, when USB/PCI powers up). The link drops and the hub stays dead. **1.5 A works**: normal boot.
- Normal boot timeline: LOOP beacon ×3 (1 s apart) → DHCP Discover at ~+8 s → lease → mDNS (_printer._tcp, _http._tcp)
  → IGMP joins for 224.0.0.251 and 239.255.255.250 (SSDP). JCP search answers.
- Serial wires soldered to GND, T and R. Adapter not yet connected.

## Serial console (2026-12-07): wired, but silent in fw v1.2.0
- Wiring: hub T (yellow) → FT232R RXD, hub R (blue) → FT232R TXD, GND via the red wire to a plated hole near the board edge.
  FT232R = /dev/ttyUSB0. (First attempt had the adapter's TXD on T, so nothing could be read.)
- Hub powered: T idles at 3.2 V (UART TX idle level), R at 3.0 V (pulled up). So the pads are live.
- Baud is 9600 8N1 in both loader (0x1020934) and app (0x2F6984): URBD=0xA2C, 25 MHz/2604.
- Observed: only 1–3 noise bytes at power-on (00 ED / 00 00 FD). No banner, no reply to CR/space/ESC/^C/"DISH" etc.
  sent continuously through boot.
- Firmware: the DEBUG task (entry 0x30A6F0, created unconditionally in main 0x2F9614) prints "Hello, this is CREAM for FALCON!"
  and runs DISH (0x33295C). Output goes through 0x339700/0x33967C to a **list of attached console devices**
  (count 0x2F6220, array 0x2F62A0, enable bits 0x2F6240; fallback 0x2F6214), then a copy goes into the syslog ring (0x2F620C).
  Devices: null/@null, syslog/@syslog, flash/@flash (table 0x33A650), @sio0/@sio1 (0x358FCC, 0x359028, 0x3596BC).
- The iFixit commenter's banner said "CREAM for KS8695P!!", ours says "for FALCON". Theirs was a different (debug/older) build.
  Hypothesis: in v1.2.0 the console isn't attached to the UART. To confirm, find who populates 0x2F6220/0x2F62A0.

## ★ Hidden DISH debug shell over TELNET (2026-12-07)
- Telnet in (any user, blank password), then send **0x1F (Ctrl-_)**. The telnet char handler (0x2FE208) attaches the
  `@tdlink` console device (0x3100F0, all levels 0xF). Press Enter → `DISH>` prompt. Script: tools/dish.py.
- Modules (`help`): DISH[10] CAKE[20] HEDEB[4] TCPDEB[0] NIC[7] EHCIDEB[6] OHCIDEB[4] USBDEB[7] SXUPDEB[3].
- DISH commands: BYTE/WORD/DWORD <start> [TO end|LEN n] (display) · same with `= data` (FILL!) · EDIT/EW/ED (modify) ·
  PORT/PW/PD (I/O write) · WM*/WP* (watch) · GO <addr> (call) · LOAD (intel/motorola hex) · HELP <module> <cmd> · Quit.
  Read-only: BYTE/WORD/DWORD without '=', HELP, HEAP/HEAPQ, SXJOB/SXPORT/SXDRV.
- **Flash readable**: `BYTE 3000000 LEN 40` shows the bootloader vectors (reset 0x480, handlers ~0x0004B5xx).
  tools/flash_dump.py dumps arbitrary memory (4 KB chunks, under 1 s each).
- SXUPDEB prints the per-transfer control block: HeaderP{FuncNum, FrameNum, BusNum, DevAddr, EpAddr, VerNum, DatSize,
  MaxPktSz, PollIntvl}, ResponseP{Result}, Status, Buffer/Sbuf, WriteLen/ReadLen/ActLen, NAK T/O, setup{bReqType,bReq,
  wValue,wIndex,wLength}. Queues: CTRL, BIN, BOUT, IIN, IOUT, ISOC, IEP, RESPN. Likely mirrors the TCP data-plane header.
- Why serial is silent: the console only goes to attached devices. @sio0/@sio1 attach (0x3086C8) needs a state-3 sio
  device bound to the UART, which doesn't happen on this build. DISH itself always runs (DEBUG task 0x30A6F0).

## ★ Full flash backup (2026-12-07): fw/dump/flash_full_A.bin == flash_full_B.bin
- sha256 `85f29693d657b88b16538fc21dabf6188b1d262695a83e4f8845ef75bad929b5`, 2 MiB, read via DISH (tools/flash_dump.py).
- 0x20000–0x8E9A0 matches fw/flash_03020000.bin (decoded from the .VUP) **byte-for-byte**.
- Layout (flash base 0x03000000):
  | 0x000000–0x002000 | 8 KiB  | boot code ("ARM922T", "FLDARM9-AY", "Copyright (C) 2007 silex technology") |
  | 0x004000–0x006000 | 8 KiB  | settings copy 1 (boot log "03004000:Erase", "EEP1") |
  | 0x008000–0x00A000 | 8 KiB  | settings copy 2 ("EEP2") |
  | 0x010000–0x01E000 | 56 KiB | second program (probably the recovery/FTP loader: "EXEC REBOOT LOADER", VPFTPLDR) |
  | 0x020000–0x08F000 | 444 KiB| application (the .VUP contents) |
  | 0x08F000–0x200000 | 1.4 MiB| erased / free |

## ★ Recovery loader on SERIAL (2026-12-07)
- Wiring: hub T (yellow) → adapter RX, hub R (blue) → adapter TX, GND. 9600 8N1, 3.3 V.
- **Short reset press at power-on (~0.5 s) → boot code (0x800–0x8A0, GPIO 0x03FFE608 bit 15, ~1 s timer) runs the loader at flash 0x10000**
  instead of the app. A 5 s hold boots the app and factory-resets.
- Loader banner: "Hello, this is CREAM for KS8695P!!" (the build iFixit saw), CAKE, HeDEB, DISH 2.5.0, then `DISH>`.
  Boot log: SYSLOG level 4, "EEPROM WriteCount: EEP1=11 EEP2=11", MAC, NIC/PHY init (KS8695P PHY 86950001, 100Full).
- **Interactive DISH over serial works** (`help` → DISH[10] CAKE[18] HEDEB[4] NIC[7]). No IP stack; it sends 0x9000 raw-Ethernet
  beacons (mode byte 0) and presumably accepts raw-Ethernet flash commands (BROWSEREQ / ADSETREQ / EEPSETREQ, "Erase flash memory...").
- Log: captures/loader_serial_boot_ok.log

## Loader raw-Ethernet protocol "FLDP" (EtherType 0x8813) — partial
- Request: dst hub MAC (broadcast OK for BROWSE) | src | 88 13 | u16 BE cmd | args. Reply: 88 13 | u16 BE (0x80|cmd) | data, min 60 B.
- Rx filter 0x48D50, queue to FLDP task, handler 0x480F0, dispatcher 0x4804C, jump table 0x52674 (cmds 0..11).
- 1 BROWSE (0x47928): reply 01 06 MAC + "Network USB Hub" "Belkin" "Network USB Hub" "1.2.0" (16 B each) + 01 00. **Confirmed live.**
- 2 ADSETREQ (0x479D8), 3 flash erase/write + checksum (0x47AA0), 4-8 (0x47D00..0x47E40, small), 9 EEPSETREQ (0x47E78).
- **10 = WRITE MEMORY** (0x47F80): args u8 ? | u32 addr | u32 len | data → memcpy(addr, data, len), reply 00 8a 00 00.
- 11 (0x47FF4): args u8 ? | u32 addr → after reply, delay then jump to addr (GO).
- ⚠ 2026-12-07: cmd 10 was mistaken for READ and sent 3×(≤1 KB) to flash 0x03000000, 0x01000000, 0x03010000.
  NOR ignores writes without unlock cycles; serial DISH readback of 0x03000000/0x03010000 (+0x80) matched backup.
  Full re-dump pending to confirm.
- ✅ Full re-dump after power-cycle (fw/dump/flash_verify_C.bin, sha256 dda1be18…6e45c3d): code areas identical to backup A.
  Only 66 bytes differ, all in the settings sectors, all explained by the 5 s factory-reset hold (see below). Stray writes had no effect.

## Settings sectors (EEP1 0x4000, EEP2 0x8000; stored bit-inverted, XOR 0xFF)
- +0x200: u16 ?, …, +0x207 / +0x20B write counter (EEP1 9→11, EEP2 10→11 after factory reset; loader prints "EEPROM WriteCount").
- +0x020 "Belkin"; +0x030 "Network USB Hub" …
- +0x224 static IP, +0x228 netmask, +0x22C gateway, +0x230.. DNS (cleared to 0 = DHCP by factory reset).
- +0x830 and +0x1510 hostname ("BKXXXXXX" old → "BK-NUHXXXXXX" default); +0x1920.. more IPs (old config).
- Backup A (flash_full_A.bin) = ORIGINAL user config; flash_verify_C.bin = factory defaults. Keep both.

## FLDP command map (static analysis of loader, 2026-12-07)
Args start right after the u16 cmd. Replies: u16 (0x80|cmd) + fields below (all BE). "flag" = post-reply action.
| cmd | handler | args | reply | effect |
|---|---|---|---|---|
| 1 BROWSE | 0x47928 | – | 01 06 MAC + 4×16 B strings + u8 *0x45A00 + 00 | read-only ✅ live |
| 2 ADSET  | 0x479D8 | 01 06 MAC[6] u16 bytesum(MAC) | u16 status | **writes MAC to settings** (0 ok,1 NG,2 csum,3 bad type) |
| 3 FLASH  | 0x47AA0 | u16 seq, then (seq≥1) u32 addr u16 len data u16 bytesum(data) | u16 last_ok_seq u16 status | seq0 = **erase** region; seq=expected → range-check [*0x45160..*0x45380], write; seq 0xFFFF = finish + word-sum check (must be 0xFFFF); other seq → "ENQ" status. status 0 ok,1 NG,2 csum,3 range |
| 4 RUNAPP | 0x47D00 | – | u16 0 | after reply: if *0x03020000≠-1, stop NIC and jump boot 0x01000200 (run app) |
| 5 RESET  | 0x47D3C | – | u16 0 | after reply: stop NIC, jump boot 0x01000100 (restart) |
| 6 VER    | 0x47D78 | – | u16 4 | read-only (protocol version?) |
| 7 STATUS | 0x47DAC | – | u16 bits: 1=image csum≠0xFFFF, 2=*0x45100≠0, 4=no app (*0x45504=-1), 8=settings csum bad | read-only |
| 8 ?      | 0x47E40 | – | u16 *(u8*)0x45128 | read-only |
| 9 EEPSET | 0x47E78 | u16 len, data[len≤0x200], u16 bytesum | (0x89) u16 status | **rewrites settings block (keeps MAC)** |
| 10 WRITE | 0x47F80 | u8 ?, u32 addr, u32 len, data | u16 0 | **memcpy(addr, data, len)** |
| 11 GO    | 0x47FF4 | u8 ?, u32 addr | u16 0 | after reply: jump to addr |
- bytesum = 16-bit sum of bytes (0x50C7C). Image check (0x50C9C) = 16-bit sum of LE halfwords.
- **App region 0x20000–0x100000 word-sums to exactly 0xFFFF** in the stock flash → custom images need a fix-up word.
- The .VUP record (csum|type 3|seq|addr|len|XOR data) mirrors the cmd-3 packet: the update file is a recorded cmd-3 stream.
  The VUP's leading csum is NOT the plain byte/word sum of the raw or decrypted data (tested); still unknown.
- RAM test path for our own code: 10 WRITE into free RAM, then 11 GO. No flash involved.

## ★ First custom code executed on the hub (2026-12-07)
- payloads/hello.S (ARM, 136 B): polls UART LSR 0x03FFE014 bit 0x40, writes THR 0x03FFE004, returns via bx lr.
- Loaded in recovery mode with tools/fldp_run.py: FLDP cmd 10 WRITE to 0x02F00000 (uncached RAM alias, phys 15 MB),
  verified by serial `BYTE 2F00000 LEN 88`, then cmd 11 GO. Serial printed
  "*** Hello from our own code running on the Belkin F5L009! ***"; the loader kept running (status still 0).
- Live confirmed: cmd 6 VER = 4, cmd 7 STATUS = 0 (all healthy), cmd 8 = 0. Loader DISH has no HEAP command output.
- Target RAM before load held a RAM-test fill pattern (u16 = addr/2), i.e. unused.
- Build: arm-none-eabi-gcc -mcpu=arm922t -nostdlib -Wl,-Ttext=0x02F00000; objcopy -O binary.
- fldp_run.py refuses addresses outside 0x02800000–0x02FFFFFF.

## Linux-on-hub feasibility (2026-12-07)
- Mainline Linux has KS8695 support up to **v5.3** (removed in 5.4): arch/arm/mach-ks8695 (+pci.c), serial_ks8695 (ttyAM0),
  ks8695net. Reference board file board-micrel.c (MACH_KS8695, PCI mode MINIPCI, map_irq → EXTERN0).
- Board facts (live registers, captures/regs_live.txt, stock fw running):
  - Ethernet jack = **WAN MAC 0x03FF6000** (Linux: ks8695_add_device_wan → eth0). No LAN/HPNA refs in firmware.
  - INTEN 0x03FFE204 = 0xF80002DC → EXTERN0/1/2 (IRQ 2,3,4), TIMER0/1, UART_RX, WAN irqs.
  - IOPC 0x03FFE604 = 0x888 → EINT0..2 enabled, level active-low. IOPM = 0x7FF8 (GPIO0-2 inputs, 3-14 outputs), IOPD = 0xE0FF.
  - NEC µPD720101 = 3 PCI functions (OHCI, OHCI, EHCI) → INTA/B/C → **EXTERN0/1/2**. 5 root ports = the 5 jacks.
  - PCI bridge CRCFID 0x869516C6 (Micrel 16C6:8695), host mode. PBM 0x80000000 (Silex; Linux writes mode<<29 = 0 for
    MODE_PCI — bit 31 difference to watch), PBCS 0x40000000, PCI mem 0x60000000, PCI io 0x80000000 (same as Linux).
  - Boot MMU table also maps 0x60000000/0x70000000 regions (PCI).
- Board file needed: copy board-micrel.c, mode KS8695_MODE_PCI, map_irq: pin A/B/C → KS8695_IRQ_EXTERN0/1/2, add WAN only.

## ★★ Linux 4.19.325 boots on the F5L009 from RAM (2026-12-07) — captures/linux_boot1.log
- Kernel: linux/linux-4.19.325 + arch/arm/mach-ks8695/board-f5l009.c (MACH_F5L009, reuses mach type 180),
  arch/arm/configs/f5l009_defconfig (no MTD → can't touch flash). Built with Debian arm-none-eabi-gcc 14.2, no patches needed:
  `ARCH=arm CROSS_COMPILE=arm-none-eabi- make f5l009_defconfig && nice make -j4 zImage`
- Boot: recovery loader → tools/boot_linux.py: uncompressed Image → 0x02800000 (phys 8 MB) via FLDP WRITE (3.4 MB in ~2 s),
  payloads/linuxboot.S shim → 0x02F00000, GO. Shim: IRQs off, timers off (TMCON=0), I+D cache invalidate,
  jump to identity alias, MMU/caches off, ATAGs (CORE, MEM 16 MB@0) at 0x100, copy Image → 0x8000, r0=0 r1=180 r2=0x100.
  Prints "BLCJ" on serial.
- zImage does NOT show output: decompressor's __setup_mmu marks 0..256 MB cacheable incl. the UART at 0x03FFE000,
  so its prints vanish into the D-cache (only a stray "." escapes). Use the uncompressed Image instead.
- Result: CPU ARM922T [41029220], 61.84 BogoMIPS, 12.7 MB free; PCI host bridge OK (PBM bit31 difference irrelevant);
  NEC 01.0 OHCI (3 ports, INTA→irq2), 01.1 OHCI (2 ports, INTB→irq3), 01.2 EHCI (5 ports, INTC→irq4);
  ks8695_ether WAN MAC 00:1c:df:xx:xx:xx; ttyAM0 console 9600. Ends in expected "VFS: Unable to mount root fs".

## ★★★ End-to-end USB/IP works (2026-12-07)
- Buildroot 2026.02.3 rootfs (uClibc-ng, BusyBox 1.37, eudev, usbip 6.12 userland; 3.4 MB, 1 MB xz) embedded as initramfs
  → Image 4.5 MB, RAM-booted via tools/boot_linux.py. Boot to `f5l009 login:` in ~19 s (9600-baud console).
- Hub: udhcpc lease from the laptop; S90usbip starts usbipd and auto-binds devices:
  Dell keyboard 413c:2003 on OHCI (3-2, low speed), Phison stick 13fe:6700 on EHCI (1-5, high speed).
- Laptop: stock Debian `usbip list -r 10.42.0.174` lists both; `sudo tools/hub_attach.sh` attaches them via vhci-hcd:
  **works**. Log: captures/linux_boot2_rootfs.log (not in git).
- Root login on serial: user root, no password (Buildroot default). TODO: set a password/ssh before any network exposure.

## ★ Flash image (zImage) dress rehearsal from RAM (2026-12-07)
- payloads/firmware-f5l009.bin = flashboot stub (≤0x200, "F5L9" at +4, zimage_len at +8), padded with 0xFF, then the zImage at +0x200.
  Built by tools/mkflash.py. It is the exact content written to mtd3 "firmware" (flash 0x20000, boot block jumps to 0x01020000).
- Two bugs found on hardware (the emulator ran clean both times):
  1. Decompressor output was invisible, because __setup_mmu makes 0..256 MB cacheable, including I/O at 0x03FF0000.
     Fix in head.S (CONFIG_MACH_F5L009): remap the 0x03F00000 section uncached after the RAM map. Stock putc works now.
  2. "XZ-compressed data is corrupt": the image in RAM was correct (payloads/memsum.S + tools/memsum.py: the on-hub sum
     matched the host sum), and the same failure happened with the D-cache off. Cause: the Silex loader leaves **KS8695 WAN
     DMA running** (0x03FF6000 DTXC / 0x03FF6004 DRXC), so received frames were landing in RAM during decompression.
     The shim and flash stub now write 0 to both registers first. After that, it boots to login.
- With Linux running from the flash image: /proc/mtd shows the 4 partitions; the silex-* flags are 0x800 (read-only), firmware is 0xc00.
  sha256 of /dev/mtd0..3 == the backup hashes (boot f96737db…, config 66d119f0…, loader 207fa29a…, stock fw 080f716f…).
- tools/sercmd.py runs commands on the serial root shell via the logger capture file.

## ★★★ Linux written to flash (2026-12-07)
- mtd3 "firmware" was written with flashcp from Linux itself (image downloaded over HTTP, its sha256 checked on the hub first).
  Readback hash == image hash. Silex boot/config/loader are unchanged (sha256 of mtd0+1+2 starts 7ff57c44…).
- First boot from flash: "Invalid ethernet MAC address", because the Silex loader is what normally programs the WAN MAC registers.
  Fix in board-f5l009.c: f5l009_set_mac() reads the MAC from the settings sector (EEP1 flash 0x4002, bit-inverted;
  falls back to EEP2 0x8002) and writes WAN MAH/MAL before ks8695net probes.
- Serial console output from the hub sometimes stops a few minutes into a session, while input still works
  (the commands still run). Not understood yet. Workaround for results: have the hub `wget` a URL that contains them.

## ★ Serial console fix, network updates, config block (2026-12-07)
- **Serial dropout cause:** in serial_ks8695.c the TX IRQ is edge-triggered ("FIFO became empty"), and the handler
  writes 16 bytes without checking the FIFO. The polled printk console shares the FIFO, so characters were lost
  (each printk ended up with its `\r\n` missing plus a duplicated tty byte). A lost edge leaves tx_enabled set
  with no IRQ ever coming back, so TX stalls for good while RX works.
  Fix: the handler only refills when LSR.THRE is set, and start_tx kicks the transmitter when it is idle.
  tools/serstress.py (printk interleaved with tty output): 300/300 tty lines intact, no stall.
- **kexec works** (CONFIG_KEXEC + ATAGS_PROC; kexec-tools needs `--atags`, as there is no device tree). eth0 must be
  taken down first (ks8695net has no .shutdown, and running RX DMA corrupts the decompression). Unpack → boot in ~10 s.
- **Network updates:** busybox telnetd (`-l /bin/sh`) + /usr/sbin/fwup (test = kexec, flash = flashcp + readback
  cmp) + tools/hub_update.py (serves the image over HTTP, drives the shell over telnet, waits for the reboot).
  The hub flashed and rebooted itself over the network.
- **Partitions:** firmware 0x20000–0x1F0000 (1.81 MB, image currently 91%), config 0x1F0000–0x200000.
  /usr/sbin/cfg stores a "F5CF"+len+tar.gz there (paths from /etc/cfg.list), and S01config restores it at boot.
- Size trims: SLOB, no wireless/inet_diag/coredump/AIO/fhandle/dnotify; vmcore-dmesg, getconf and libatomic removed.
  (SSH/dropbear was tried and dropped: +110 KB, not needed on a trusted LAN.)

## GPIO / LEDs (static analysis, 2026-12-07)
- Boot block reset (0x480): IOPD |= 0x70F8; IOPC = 0x888; IOPM = 0x7FF8 (GPIO 3–14 outputs); IOPD &= 0xE0FF (GPIO 8–12 low,
  front LED on during early boot). At 0x804, before handing over to the firmware/loader: IOPD |= 0x1F00 (GPIO 8–12 high = off).
  That's why our Linux starts with IOPD = 0xFFFF.
- Shared Silex LED library (main 0x2F83CC.., loader 0x4751C..): LED object {mode, ..., reg=IOPD @+0x1c, mask=0x600 @+0x20,
  on=0 @+0x24, off=0x600 @+0x28, state @+0x2c}; blink patterns via 0x2F843C(state, bits, nbits, ticks)
  (0x2F84CC: 100 ms on/off; 0x2F8510: a 50 ms off-blip). Only created if IOPM bit 9 is set (LED fitted).
  → GPIO 9 + 10 = Silex's generic "status LED". **On the F5L009 these light nothing** (checked on the hardware).
- 0x2F8538(on): clears GPIO 8+11 (on=1) or sets them (on=0). Only caller: the WAN PHY monitor (0x3094BE) after printing
  "100Base-TX / 100 / Full" on link-up. → **GPIO 8 + 11 = Ethernet link indication (jack LEDs, active-low).**
- GPIO 12: low at reset, then high before the firmware runs; no stock code clears it. A live stock read showed 0xE0FF,
  so something sets it low at runtime, through an unknown path. Unknown at first, so it was left alone (later found to be the front LED, see below). An LED blink test (which also pulsed
  GPIO 12 low) made the bench PSU whine and draw more current; with everything high, the hub draws 0.743 A / 3.71 W.
- GPIO 15 = reset button (input, low = pressed). GPIO 0–2 = PCI INTA–C inputs.
- **Hardware-confirmed (2026-12-07):** GPIO 12 low → **green front LED** on. GPIO 8 + 11 low → **both Ethernet jack LEDs** on.
  (The stock live value 0xE0FF = front LED + jack LEDs + the unused 9/10.) The PSU whine during the blink test was
  just the front LED pulsing on GPIO 12; steady states are fine.
- Implemented with leds-gpio: f5l009:green:power (GPIO 12, default-on), f5l009:lan-a/-b (GPIO 8/11, netdev trigger
  on the eth0 link, set by /etc/init.d/S41leds). Running IOPD = 0xE6FF.

## Status page + per-port power (2026-12-07)
- busybox httpd on :80, /www/cgi-bin/status (also index.cgi for `/`). In 16 MB, `fwup test` must delete the .bin
  once the zImage is extracted: with both copies in tmpfs, kexec got OOM-killed.
- NEC uPD720101 EHCI (PCI 01.2, BAR 0x64002000): HCSPARAMS 0x2395 = 5 ports, **PPC=1**, PRR=1, 2 companions.
  HCSP-PORTROUTE (cap+0x0C) = 0x00001010 → OHCI 01.0 owns EHCI ports 1,3,5 (its ports 1-3); OHCI 01.1 owns 2,4 (its 1-2).
  OHCI (01.0 BAR 0x64000000): RhDescriptorA 0x0F000903 (PSM = per-port switching), RhDescriptorB 0x000E0000.
- **Physical port power is switchable** (the board wires it). For full/low-speed devices, power belongs to the owning OHCI
  port: an EHCI ClearPortFeature(POWER) on a companion-owned port does nothing at the time, but leaves EHCI PP=0.
  The device then can't come back after it disconnects (ownership returns to EHCI, which is unpowered).
  Correct replug: power off OHCI port + EHCI port, wait 2 s, EHCI on, then OHCI on. buildroot/src/hubpower.c sends the
  hub-class Set/ClearPortFeature(PORT_POWER) via usbfs to the root hub; /usr/sbin/usbport maps bus IDs to ports.
- The kernel itself also uses it ("usb2-port2: attempt power cycle" when enumeration fails repeatedly).
