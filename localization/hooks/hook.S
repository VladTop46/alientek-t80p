    .text
    .globl _start
_start:
hook:
    lui   t1,0xe
    bltu  a0,t1,orig
1:  beqz  a2,2f
    lbu   t1,0(a0)
    sb    t1,0(a1)
    addi  a0,a0,1
    addi  a1,a1,1
    addi  a2,a2,-1
    j     1b
2:  ret
orig:
    lui   t0,5
    addi  t0,t0,0x6be
    j     0x3cb0
