@ Boot shim: hand the KS8695 from the Silex recovery loader to a Linux zImage already loaded in RAM.
@ Loaded/run at 0x02F00000 (uncached alias of phys 0x00F00000) by FLDP cmd 10/11.
@ Kernel image must already be at phys 0x00800000 (written via alias 0x02800000).
@ If IMAGE_LEN (header word at +8) is non-zero, it is an uncompressed Image: copy it to
@ phys 0x8000 (TEXT_OFFSET) with caches off and jump there. If zero, jump to the zImage at 0x00800000.
    .arm
    .equ KERNEL_PA,  0x00800000
    .equ ATAGS_PA,   0x00000100
    .equ MACH_TYPE,  180              @ MACH_TYPE_KS8695 (our board file reuses it)
    .equ ALIAS_OFF,  0x02000000       @ uncached alias -> identity (cached) mapping
    .equ TMCON,      0x03FFE400
    .equ UART_THR,   0x03FFE004
    .equ UART_LSR,   0x03FFE014
    .global _start
_start:
    b       start
    .ascii  "F5RB"                    @ header, patched by tools/boot_linux.py (no toolchain needed):
image_len:
    .word 0                           @ +8:  Image length, or 0 for a zImage / flash image run in place
entry_pa:
    .word KERNEL_PA                   @ +12: physical entry point when image_len == 0
start:
    msr     cpsr_c, #0xD3             @ SVC mode, IRQ+FIQ off
    ldr     r4, =UART_THR
    ldr     r5, =UART_LSR
    mov     r0, #'B'
    bl      putc
    ldr     r1, =TMCON                @ stop timer0 (watchdog-capable) and timer1
    mov     r0, #0
    str     r0, [r1]
    ldr     r1, =0x03FF6000           @ KS8695 WAN MAC: stop TX/RX DMA. The Silex loader leaves RX DMA running,
    str     r0, [r1]                  @ so incoming packets would keep landing in RAM while Linux decompresses.
    str     r0, [r1, #4]
    mcr     p15, 0, r0, c7, c10, 4    @ drain write buffer
    mcr     p15, 0, r0, c7, c7, 0     @ invalidate I+D caches (loader state is discarded)
    adr     r1, phase2
    sub     r1, r1, #ALIAS_OFF        @ continue at the identity-mapped address (VA == PA)
    bx      r1
phase2:
    mrc     p15, 0, r1, c1, c0, 0
    bic     r1, r1, #0x1000           @ I-cache off
    bic     r1, r1, #0x0005           @ D-cache, MMU off
    mcr     p15, 0, r1, c1, c0, 0
    nop
    nop
    mov     r0, #0
    mcr     p15, 0, r0, c8, c7, 0     @ invalidate TLBs
    mov     r0, #'L'
    bl      putc
    adr     r1, atags                 @ copy boot tags to 0x100
    ldr     r2, =ATAGS_PA
    mov     r3, #(atags_end - atags) / 4
1:  ldr     r0, [r1], #4
    str     r0, [r2], #4
    subs    r3, r3, #1
    bne     1b
    ldr     r6, entry_pa              @ entry when image_len == 0 (zImage / flash image in place)
    ldr     r3, image_len
    cmp     r3, #0
    beq     3f
    ldr     r1, =KERNEL_PA            @ copy Image 0x00800000 -> 0x00008000
    mov     r2, #0x8000
    mov     r6, r2
4:  ldr     r0, [r1], #4
    str     r0, [r2], #4
    subs    r3, r3, #4
    bgt     4b
    mov     r0, #'C'
    bl      putc
3:  mov     r0, #'J'
    bl      putc
    mov     r0, #'\r'
    bl      putc
    mov     r0, #'\n'
    bl      putc
    mov     r0, #0
    ldr     r1, =MACH_TYPE
    ldr     r2, =ATAGS_PA
    mov     pc, r6

putc:                                 @ r0 = char; r4 = THR, r5 = LSR
2:  ldr     r1, [r5]
    tst     r1, #0x40
    beq     2b
    strb    r0, [r4]
    bx      lr

    .align 2
atags:
    .word 5, 0x54410001, 1, 4096, 0           @ ATAG_CORE
    .word 4, 0x54410002, 0x01000000, 0        @ ATAG_MEM: 16 MB at 0
    .word 0, 0                                @ ATAG_NONE
atags_end:
    .ltorg
