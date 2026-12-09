#!/usr/bin/env python3
"""Scan the linked ROM for the LLVM-m68k CCR-clobber pattern: <flag setter>; move/moveq (copy); Bcc."""
import subprocess, re, sys, os
binf = sys.argv[1]; end = int(sys.argv[2], 16)
txt = subprocess.run([os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'harness', 'dasm'), binf, '200', '%x' % end], capture_output=True, text=True).stdout.split('\n')
ins = []
for l in txt:
    m = re.match(r'([0-9a-f]+):\s+(\S+)\s*(.*)', l)
    if m: ins.append((int(m.group(1), 16), m.group(2), m.group(3)))
cons = re.compile(r'^(b(hi|ls|cc|cs|ne|eq|vc|vs|pl|mi|ge|lt|gt|le)|s(hi|ls|cc|cs|ne|eq|vc|vs|pl|mi|ge|lt|gt|le)|db(hi|ls|cc|cs|ne|eq|vc|vs|pl|mi|ge|lt|gt|le))(\.\w)?$')
setter = re.compile(r'^(cmp|cmpi|tst|btst|add|addi|addq|sub|subi|subq|and|andi|or|ori|eor|eori|neg|not|clr|ext|lsl|lsr|asl|asr|rol|ror|mulu|muls)(\.\w)?$')
bad = 0
for i, (a, mn, ops) in enumerate(ins):
    if cons.match(mn) and mn not in ('bra', 'bsr'):
        j = i - 1; moves = []
        while j >= 0 and (ins[j][1].startswith('move') and not ins[j][1].startswith('movea') and not ins[j][1].startswith('movem')) :
            moves.append(ins[j]); j -= 1
        if moves and j >= 0 and setter.match(ins[j][1]):
            bad += 1
            print('HAZARD at %06x: %s %s | %s' % (ins[j][0], ins[j][1], ins[j][2], ' ; '.join('%s %s' % (m[1], m[2]) for m in reversed(moves))), '->', mn, ops)
print('hazards:', bad)
