    .option norvc
    .text
    .globl _start
_start:
    bnez a0,1f
    sh   s5,6(s2)
    lui  a0,0xf
    addi a0,a0,-0x290
1:  j    0x3cca
