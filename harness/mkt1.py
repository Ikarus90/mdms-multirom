"""Builds a synthetic test ROM (fake games, no commercial code) into harness/t1.bin.
usage: python3 mkt1.py [n_games] [music.vgm sfx_move.vgm sfx_confirm.vgm]"""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'app'))
from mdms import builder


def fake(n, size):
    d = bytearray(size)
    d[0:8] = b'\x00\xff\xff\x00\x00\x00\x02\x00'; d[0x100:0x110] = b'SEGA MEGA DRIVE '
    d[0x200:0x210] = bytes([n]) * 16
    return bytes(d)


def proj(n=3, vgms=()):
    names = ['Sonic The Hedgehog (USA)', 'Columns', 'Alex Kidd in the Enchanted Castle', 'Golden Axe', 'Streets of Rage 2', 'Ecco the Dolphin']
    p = dict(games=[dict(name=names[i % 6] + (' ' + str(i) if i >= 6 else ''), rom=fake(i + 1, [0x80000, 0x40000, 0x80000, 0x80000, 0x40000, 0x80000][i % 6])) for i in range(n)])
    if len(vgms) == 3:
        p.update(music=open(vgms[0], 'rb').read(), sfx_move=open(vgms[1], 'rb').read(), sfx_confirm=open(vgms[2], 'rb').read())
    return p


if __name__ == '__main__':
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    rom, rep = builder.build_rom(proj(n, sys.argv[2:5]))
    open(os.path.join(HERE, 't1.bin'), 'wb').write(rom); print(len(rom), rep['games'])
