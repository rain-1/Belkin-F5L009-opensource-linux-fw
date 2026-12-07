#!/usr/bin/env python3
"""Emulate the F5L009 flash loader with Unicorn until it jumps into RAM,
then dump RAM so the decompressed main image can be analysed.

usage: emu_loader.py flash_03020000.bin out_ram.bin
"""
import sys
from unicorn import Uc, UcError, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE, UC_HOOK_MEM_UNMAPPED
from unicorn.arm_const import *

IMG_OFF = 0x20000            # image sits at flash offset 0x20000
FLASH_SZ = 0x200000          # 2 MB
RAM_SZ = 0x1000000           # 16 MB
IO = 0x03FF0000
ENTRY = 0x01020800           # after GPIO setup, sets SP and calls C init
STOP = 0x002F959C            # bx target (Thumb) = decompressed main

img = open(sys.argv[1], 'rb').read()
flash = bytearray(b'\xff' * FLASH_SZ)
flash[IMG_OFF:IMG_OFF + len(img)] = img

mu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
import ctypes
ram_buf = ctypes.create_string_buffer(RAM_SZ)
from unicorn import UC_PROT_ALL
for rbase in (0, 0x02000000):   # RAM is aliased at 0x02000000 (reset code strips bit 25)
    mu.mem_map_ptr(rbase, RAM_SZ, UC_PROT_ALL, ctypes.addressof(ram_buf))
for base in (0x01000000, 0x03000000):
    mu.mem_map(base, FLASH_SZ)
    mu.mem_write(base, bytes(flash))
mu.mem_map(IO, 0x10000)

uart = bytearray()
def mem_hook(uc, access, addr, size, value, _):
    if access == 16:  # write
        if addr == 0x03FFE004 and size in (1, 4):
            uart.append(value & 0xFF)
    else:  # read: make UART line status always "TX empty"
        if addr == 0x03FFE014:
            uc.mem_write(addr, (0x60).to_bytes(4, 'little'))
mu.hook_add(UC_HOOK_MEM_READ | UC_HOOK_MEM_WRITE, mem_hook, begin=IO, end=IO + 0xFFFF)

def unmapped(uc, access, addr, size, value, _):
    print(f'unmapped access type={access} addr=0x{addr:08x} pc=0x{uc.reg_read(UC_ARM_REG_PC):08x}')
    return False
mu.hook_add(UC_HOOK_MEM_UNMAPPED, unmapped)

calls = []
def code_hook(uc, addr, size, _):
    if addr in (0x01021970, 0x01021764, 0x0102155C):
        calls.append(addr)
        print(f'-> call 0x{addr:08x}  r0..r3=' + ' '.join(f'{uc.reg_read(r):08x}' for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)))
    # skip CP15 control-register writes (MMU/cache enable) - not needed for decompression
    if size == 4:
        ins = int.from_bytes(uc.mem_read(addr, 4), 'little')
        if (ins & 0x0F100F10) == 0x0E000F10 and ((ins >> 16) & 0xF) == 1:
            uc.reg_write(UC_ARM_REG_PC, addr + 4)
mu.hook_add(UC_HOOK_CODE, code_hook, begin=0x01000000, end=0x011FFFFF)

mu.reg_write(UC_ARM_REG_CPSR, 0xD3)
try:
    mu.emu_start(ENTRY, STOP, count=500_000_000)
except UcError as e:
    print('emu error', e, 'pc=0x%08x' % mu.reg_read(UC_ARM_REG_PC))
pc = mu.reg_read(UC_ARM_REG_PC)
print(f'stopped pc=0x{pc:08x} lr=0x{mu.reg_read(UC_ARM_REG_LR):08x}')
print('UART:', uart.decode('latin1'))
ram = bytes(mu.mem_read(0, RAM_SZ))
open(sys.argv[2], 'wb').write(ram)
nz = [i for i in range(0, RAM_SZ, 0x1000) if any(ram[i:i + 0x1000])]
if nz:
    print(f'nonzero RAM pages: {len(nz)}  first 0x{nz[0]:x} last 0x{nz[-1] + 0xfff:x}')
