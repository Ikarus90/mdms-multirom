#!/bin/sh
# Build menu.bin:  C -> asm -> CCR-hazard fix -> object -> own linker
set -e
cd "$(dirname "$0")"
CF="-target m68k-unknown-elf -mcpu=M68000 -Os -ffreestanding -fno-pic -fno-builtin -fomit-frame-pointer -fno-stack-protector -Wall -Wno-unused-function -Wno-empty-body"
clang $CF -S menu.c -o menu.s
python3 ccfix.py menu.s menu_fixed.s
clang -target m68k-unknown-elf -mcpu=M68000 -c menu_fixed.s -o menu.o
python3 mklink.py menu.o menu.bin menu.sym
python3 hazard.py menu.bin $(python3 -c "import os;print('%x'%os.path.getsize('menu.bin'))") | tail -3
# guard rails for known LLVM-m68k miscompilations
if grep -n -E "^\s(s(hi|ls|cc|cs|ne|eq|vc|vs|pl|mi|ge|lt|gt|le))\s|btst\s+%d|subx|addx" menu_fixed.s; then echo "FORBIDDEN instruction pattern (Scc / btst Dn) present - rewrite the C source"; exit 1; fi
