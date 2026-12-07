@ First custom code on the F5L009: print a banner on UART0 (KS8695 UART, 9600 8N1 already set up by the loader).
@ Loaded with FLDP cmd 10 (write) to 0x02F00000 (uncached RAM alias) and run with cmd 11 (GO), which calls us via
@ `bx r3` from the FLDP task; we return with bx lr so the loader keeps running.
    .arm
    .equ UART_THR, 0x03FFE004
    .equ UART_LSR, 0x03FFE014
    .equ LSR_THRE, 0x40
    .global _start
_start:
    push    {r4-r6, lr}
    ldr     r4, =UART_THR
    ldr     r5, =UART_LSR
    adr     r6, msg
1:  ldrb    r0, [r6], #1
    cmp     r0, #0
    beq     3f
2:  ldr     r1, [r5]
    tst     r1, #LSR_THRE
    beq     2b
    strb    r0, [r4]
    b       1b
3:  mov     r0, #0
    pop     {r4-r6, lr}
    bx      lr
msg:
    .asciz  "\r\n*** Hello from our own code running on the Belkin F5L009! ***\r\n"
    .align 2
    .ltorg
