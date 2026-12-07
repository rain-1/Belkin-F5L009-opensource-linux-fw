@ F5L009 flash boot stub: sits at flash offset 0x20000 ("firmware" partition), followed at +0x200 by a zImage.
@ The Silex boot block jumps here (0x01020000, ARM, MMU off, SYS mode, IRQs off) when the reset button is not
@ pressed and the first word here is not 0xFFFFFFFF. Position-independent: also testable from RAM.
@ Copies the zImage to phys 0x00800000 (ascending copy, so overlapping is fine when running from RAM there),
@ writes ATAGs at 0x100 and enters Linux with r0=0, r1=180 (MACH_TYPE_KS8695), r2=0x100.
    .arm
    .equ ZIMAGE_OFF, 0x200
    .equ ZIMAGE_PA,  0x00800000
    .equ ATAGS_PA,   0x00000100
    .equ MACH_TYPE,  180
    .equ TMCON,      0x03FFE400
    .equ UART_THR,   0x03FFE004
    .equ UART_LSR,   0x03FFE014
    .global _start
_start:
    b       reset                     @ first word: never 0xFFFFFFFF
    .ascii  "F5L9"                    @ +4  magic
zimage_len:
    .word   0                         @ +8  patched by mkflash.py
    .word   1                         @ +12 header version
reset:
    msr     cpsr_c, #0xD3             @ SVC, IRQ+FIQ off
    ldr     r1, =TMCON
    mov     r0, #0
    str     r0, [r1]                  @ timers (incl. watchdog-capable T0) off
    ldr     r1, =0x03FF6000           @ KS8695 WAN MAC: stop TX/RX DMA. The Silex loader leaves RX DMA running,
    str     r0, [r1]                  @ so incoming packets would keep landing in RAM while Linux decompresses.
    str     r0, [r1, #4]
    mrc     p15, 0, r1, c1, c0, 0     @ make sure MMU and caches are off
    bic     r1, r1, #0x1000
    bic     r1, r1, #0x0005
    mcr     p15, 0, r1, c1, c0, 0
    mov     r0, #0
    mcr     p15, 0, r0, c7, c7, 0     @ invalidate I+D caches
    mcr     p15, 0, r0, c8, c7, 0     @ invalidate TLBs
    ldr     r4, =UART_THR
    ldr     r5, =UART_LSR
    mov     r0, #'F'
    bl      putc
    adr     r1, _start                @ src = zImage inside this image
    add     r1, r1, #ZIMAGE_OFF
    ldr     r3, zimage_len
    ldr     r2, =ZIMAGE_PA
1:  ldr     r0, [r1], #4
    str     r0, [r2], #4
    subs    r3, r3, #4
    bgt     1b
    mov     r0, #'Z'
    bl      putc
    adr     r1, atags
    ldr     r2, =ATAGS_PA
    mov     r3, #(atags_end - atags) / 4
2:  ldr     r0, [r1], #4
    str     r0, [r2], #4
    subs    r3, r3, #1
    bne     2b
    mov     r0, #'\r'
    bl      putc
    mov     r0, #'\n'
    bl      putc
    mov     r0, #0
    ldr     r1, =MACH_TYPE
    ldr     r2, =ATAGS_PA
    ldr     pc, =ZIMAGE_PA

putc:
3:  ldr     r1, [r5]
    tst     r1, #0x40
    beq     3b
    strb    r0, [r4]
    bx      lr

    .align 2
atags:
    .word 5, 0x54410001, 1, 4096, 0           @ ATAG_CORE
    .word 4, 0x54410002, 0x01000000, 0        @ ATAG_MEM: 16 MB at 0
    .word 0, 0                                @ ATAG_NONE
atags_end:
    .ltorg
