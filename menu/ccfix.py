#!/usr/bin/env python3
"""Work around an LLVM 18 m68k backend bug: register copies (move.l) inserted between a
flag-setting instruction and its conditional consumer clobber CCR.  This pass rewrites such
copies into flag-preserving sequences (movem via the stack)."""
import re, sys

SETTERS = re.compile(r'^(cmp|cmpi|cmpa|cmpm|tst|btst|bchg|bclr|bset|add|addi|addq|sub|subi|subq|and|andi|or|ori|eor|eori|neg|not|clr|ext|swap|lsl|lsr|asl|asr|rol|ror|roxl|roxr|mulu|muls|divu|divs|negx|addx|subx|abcd|sbcd|nbcd|tas)(\.[bwl])?$')
CONS = re.compile(r'^(b(hi|ls|cc|hs|cs|lo|ne|eq|vc|vs|pl|mi|ge|lt|gt|le)|s(hi|ls|cc|hs|cs|lo|ne|eq|vc|vs|pl|mi|ge|lt|gt|le|t|f)|db(hi|ls|cc|hs|cs|lo|ne|eq|vc|vs|pl|mi|ge|lt|gt|le|t|f)|addx|subx)(\.[bwl])?$')
MOVE = re.compile(r'^move(\.[bwl])?$')

def main(src, dst):
    lines = open(src).read().split('\n')
    out = []; live = None; pending = []   # pending: indexes in out of moves after setter
    fixed = 0; unsure = 0
    for ln in lines:
        s = ln.strip()
        if not s or s.startswith(';') or s.startswith('#'):
            out.append(ln); continue
        if s.endswith(':') or s.startswith('.'):
            if s.endswith(':'): live = None; pending = []
            out.append(ln); continue
        mn = s.split(None, 1)[0]
        ops = s[len(mn):].strip()
        if CONS.match(mn) and mn not in ('addx', 'subx'):
            if live is not None and live != 'move':
                for idx in pending:
                    mnm, o = out[idx][0], out[idx][1]
                    if re.search(r',\s*%a\d$', o) or re.search(r',\s*%sp$', o):
                        out[idx] = (out[idx][2],); continue          # MOVEA does not touch CCR
                    m = re.match(r'^(%[ad]\d|%sp),\s*(%d\d)$', o)
                    if mnm == 'move.l' and m:
                        out[idx] = ('\tlea (-4,%%sp),%%sp\n\tmovem.l %s,(%%sp)\n\tmovem.l (%%sp),%s\n\tlea (4,%%sp),%%sp' % (m.group(1), m.group(2)),)
                        fixed += 1
                    elif mnm == 'move.w' and m:
                        out[idx] = ('\tlea (-4,%%sp),%%sp\n\tmovem.w %s,(%%sp)\n\tmovem.w (%%sp),%s\n\tlea (4,%%sp),%%sp' % (m.group(1), m.group(2)),)
                        fixed += 1
                    else:
                        unsure += 1; sys.stderr.write('UNHANDLED copy between setter and branch: %s %s\n' % (mnm, o))
            pending = []
            out.append(ln); continue
        if MOVE.match(mn):
            if live is not None and live != 'move':
                out.append((mn, ops, ln)); pending.append(len(out) - 1)
                continue
            live = 'move'; out.append(ln); continue
        if SETTERS.match(mn):
            live = mn; pending = []
        elif mn in ('jsr', 'bsr', 'rts', 'bra', 'jmp', 'rte'):
            live = None; pending = []
        out.append(ln)
    # flatten (pending tuples that were not rewritten are original lines)
    res = []
    for o in out:
        if isinstance(o, tuple):
            res.append(o[0] if len(o) == 1 else o[2])
        else: res.append(o)
    absre = re.compile(r'(?<![#\w])\$([0-9a-fA-F]+)\b')
    res2 = []
    for l in res:
        t = l.strip()
        if t and not t.startswith(('.', ';', '#')) and not t.endswith(':'):
            l = absre.sub(lambda m: 'ABS_%x' % int(m.group(1), 16), l)
        res2.append(l)
    open(dst, 'w').write('\n'.join(res2))
    print('ccfix: %d copies rewritten, %d unhandled' % (fixed, unsure))
    if unsure: sys.exit(1)

main(sys.argv[1], sys.argv[2])
