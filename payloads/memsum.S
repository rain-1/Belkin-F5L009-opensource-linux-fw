@ Print "S<addr>,<len>=<sum>" over UART: 32-bit sum of little-endian words in [addr, addr+len).
@ Parameters patched at +8 (addr) and +12 (len). Returns to the loader (called via FLDP GO).
    .arm
    .global _start
_start:
    b       go
    .ascii  "MSUM"
p_addr: .word 0
p_len:  .word 0
go:
    push    {r4-r8, lr}
    ldr     r4, =0x03FFE004
    ldr     r5, =0x03FFE014
    ldr     r6, p_addr
    ldr     r7, p_len
    mov     r8, #0
1:  ldr     r0, [r6], #4
    add     r8, r8, r0
    subs    r7, r7, #4
    bgt     1b
    mov     r0, #'S'
    bl      putc
    ldr     r0, p_addr
    bl      puthex
    mov     r0, #','
    bl      putc
    ldr     r0, p_len
    bl      puthex
    mov     r0, #'='
    bl      putc
    mov     r0, r8
    bl      puthex
    mov     r0, #'\r'
    bl      putc
    mov     r0, #'\n'
    bl      putc
    pop     {r4-r8, lr}
    bx      lr
puthex:                               @ r0 -> 8 hex digits
    push    {r6, r7, lr}
    mov     r6, r0
    mov     r7, #28
2:  mov     r0, r6, lsr r7
    and     r0, r0, #15
    cmp     r0, #10
    addlo   r0, r0, #'0'
    addhs   r0, r0, #'A' - 10
    bl      putc
    subs    r7, r7, #4
    bpl     2b
    pop     {r6, r7, lr}
    bx      lr
putc:
3:  ldr     r1, [r5]
    tst     r1, #0x40
    beq     3b
    strb    r0, [r4]
    bx      lr
    .ltorg
