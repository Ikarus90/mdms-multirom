#!/usr/bin/env python3
"""Tiny static linker for the m68k ELF object produced by clang (lld 18 crashes on m68k).
usage: mklink.py menu.o menu.bin menu.sym"""
import struct, sys, json

def parse(path):
    d = open(path, 'rb').read()
    assert d[:4] == b'\x7fELF' and d[4] == 1 and d[5] == 2, 'need ELF32 big-endian'
    shoff, = struct.unpack('>I', d[0x20:0x24]); shentsize, shnum, shstrndx = struct.unpack('>HHH', d[0x2E:0x34])
    secs = []
    for i in range(shnum):
        n, t, fl, ad, off, sz, lk, inf, al, es = struct.unpack('>10I', d[shoff + i*shentsize: shoff + (i+1)*shentsize])
        secs.append(dict(name_off=n, type=t, flags=fl, off=off, size=sz, link=lk, info=inf, align=al, ent=es))
    def cstr(tab, o):
        e = tab.index(b'\0', o); return tab[o:e].decode()
    shstr = d[secs[shstrndx]['off']: secs[shstrndx]['off'] + secs[shstrndx]['size']]
    for s in secs: s['name'] = cstr(shstr, s['name_off']); s['data'] = d[s['off']: s['off'] + s['size']] if s['type'] != 8 else b'\0' * s['size']
    return secs

def main(obj, outbin, outsym):
    secs = parse(obj)
    symtab = next(s for s in secs if s['type'] == 2)
    strtab = secs[symtab['link']]['data']
    syms = []
    for i in range(len(symtab['data']) // 16):
        nm, val, sz, info, oth, shn = struct.unpack('>IIIBBH', symtab['data'][i*16:(i+1)*16])
        e = strtab.index(b'\0', nm)
        syms.append(dict(name=strtab[nm:e].decode(), value=val, shndx=shn, info=info))
    # layout
    base = {}
    def place(name, addr, al=2):
        s = next((x for x in secs if x['name'] == name), None)
        if s is None: return addr
        addr = (addr + al - 1) // al * al
        base[secs.index(s)] = addr
        return addr + s['size']
    place('.vectors', 0); place('.header', 0x100)
    a = 0x200
    for n in ('.text.start', '.text'): a = place(n, a, 4)
    stub_start = (a + 1) // 2 * 2
    a = place('.stub', a, 2); stub_end = a
    for s in secs:
        if s['name'].startswith('.rodata'): a = place(s['name'], a, 2)
    end = a
    assert end <= 0x8000, 'code too large: %x' % end
    img = bytearray(end)
    for idx, b in base.items():
        s = secs[idx]
        if s['type'] == 1: img[b:b+s['size']] = s['data']
    def symaddr(si):
        s = syms[si]
        if s['shndx'] == 0:
            if s['name'] == 'stub_start': return stub_start
            if s['name'] == 'stub_end': return stub_end
            if s['name'].startswith('ABS_'): return int(s['name'][4:], 16)
            raise SystemExit('undefined symbol ' + s['name'])
        if s['shndx'] >= 0xFF00: return s['value']
        if s['info'] & 0xF == 3 or s['name'] == '':      # section symbol
            return base[s['shndx']] + s['value']
        return base[s['shndx']] + s['value']
    nrel = 0
    for r in secs:
        if r['type'] != 4: continue
        tgt = r['info']
        if tgt not in base: continue
        for i in range(len(r['data']) // 12):
            off, info, add = struct.unpack('>IIi', r['data'][i*12:(i+1)*12])
            si, ty = info >> 8, info & 0xFF
            P = base[tgt] + off; S = symaddr(si)
            if ty in (1, 13):                  # abs32 / plt32 on absolute jsr/jmp
                if ty == 13:
                    op = struct.unpack('>H', img[P-2:P])[0]
                    assert op in (0x4EB9, 0x4EF9), 'PLT32 on unexpected insn %04x at %x' % (op, P)
                img[P:P+4] = struct.pack('>I', (S + add) & 0xFFFFFFFF)
            elif ty == 5:                      # pc16
                v = S + add - P
                assert -32768 <= v < 32768, 'PC16 overflow at %x -> %x' % (P, S)
                img[P:P+2] = struct.pack('>h', v)
            else:
                raise SystemExit('unsupported reloc type %d' % ty)
            nrel += 1
    open(outbin, 'wb').write(img)
    json.dump({s['name']: symaddr(i) for i, s in enumerate(syms) if s['name'] and s['shndx'] not in (0,) and s['shndx'] < 0xFF00 and (s['info'] >> 4) in (1, 0)  and s['info'] & 0xF in (0, 1, 2)}, open(outsym, 'w'), indent=0)
    print('linked %d relocs, image %d bytes, stub %x..%x' % (nrel, end, stub_start, stub_end))

main(*sys.argv[1:4])
