"""Assembles the multi-game ROM: menu code + config + assets + games (512 KB blocks, SSF mapper)."""
import os, struct, re, unicodedata
from PIL import Image, ImageDraw, ImageFont
from . import gfx, vgmconv

HERE = os.path.dirname(os.path.abspath(__file__))
BLOCK = 0x80000
MAX_CART_BLOCKS = 64               # SSF mapper: 6-bit bank number x 512 KB = 32 MB (block 0 is the menu)
MAX_GAME_BLOCKS = 8                # one game must fit in the 8 mapper windows (4 MB)
CFG_ADDR = 0x8000
CFG_SIZE = 272
GAME_SIZE = 48
MAX_NAME = 35

# Cartridge (output ROM) sizes: (MB, label, note). Block 0 holds the menu, the rest is for games.
CART_SIZES = [
    (1, '1 MB (8 Mbit)', 'Cartucho original pequeno'),
    (2, '2 MB (16 Mbit)', 'Cartucho original médio'),
    (4, '4 MB (32 Mbit)', 'Maior cartucho original (limite do mapa do Mega Drive); aceito por praticamente todo flash cart'),
    (7, '7 MB (56 Mbit)', 'Limite do Mega EverDrive X3 / X5'),
    (15, '15 MB (120 Mbit)', 'Mega EverDrive X7 / Pro (capacidade divulgada pelos fabricantes e desenvolvedores)'),
    (32, '32 MB (256 Mbit)', 'Máximo do mapper SSF; só emuladores e cartuchos com suporte estendido'),
]


def cart_blocks(cart_mb):
    """Capacity in 512 KB blocks for a chosen cartridge size (None = automatic = SSF maximum)."""
    return MAX_CART_BLOCKS if not cart_mb else int(cart_mb) * 2


def max_game_blocks(cart_mb):
    return cart_blocks(cart_mb) - 1


def smallest_cart(blocks_used):
    """Smallest standard cartridge size (MB) that holds that many game blocks, or None."""
    for mb, _, _ in CART_SIZES:
        if blocks_used <= mb * 2 - 1: return mb
    return None


DEFAULT_COLORS = dict(text='#FFFFFF', accent='#FFDB00', pulse1='#FFFFFF', pulse2='#FFB600', shadow='#000000')
DEFAULT_TEXT = dict(title='SELECT YOUR GAME', press='PRESS START', help1='LEFT/RIGHT: CHOOSE',
                    help2='START / A / B / C: PLAY', footer='')


def data_path(*p):
    return os.path.join(HERE, 'data', *p)


def ascii_up(s, n):
    s = unicodedata.normalize('NFKD', s or '')
    s = ''.join(ch for ch in s if not unicodedata.combining(ch)).upper()
    s = ''.join(ch if 0x20 <= ord(ch) <= 0x5F else ('?' if ord(ch) > 0x7F or ch == '\n' else ch.upper()) for ch in s)
    return s[:n]


def clean_filename(fn):
    base = os.path.splitext(os.path.basename(fn))[0]
    base = re.sub(r'\s*[\(\[][^\)\]]*[\)\]]', '', base).replace('_', ' ').strip()
    return base or os.path.splitext(os.path.basename(fn))[0]


def load_rom(data):
    """Accepts raw .bin/.md/.gen, and SMD (interleaved, 512-byte header). Returns (bytes, notes)."""
    notes = []
    if len(data) % 16384 == 512 and data[8] == 0xAA and data[9] == 0xBB:
        body = data[512:]
        out = bytearray(len(body))
        for b in range(0, len(body), 16384):
            blk = body[b:b + 16384]
            out[b + 1:b + 16384:2] = blk[:8192]
            out[b:b + 16384:2] = blk[8192:]
        data = bytes(out); notes.append('formato SMD convertido para BIN')
    elif len(data) % 0x4000 == 512 and data[0x100 + 512:0x104 + 512] in (b'SEGA',):
        data = data[512:]; notes.append('cabeçalho de 512 bytes removido')
    if data[0x100:0x104] != b'SEGA':
        notes.append('aviso: cabeçalho "SEGA" não encontrado em 0x100 (pode não ser ROM de Mega Drive)')
    data, np_ = patch_sram_ctrl(data)
    if np_: notes.append('%d escrita(s) em $A130F1 (controle de SRAM) neutralizada(s) para não remapear o menu' % np_)
    return data, notes


def patch_sram_ctrl(data):
    """Games like Sonic & Knuckles write the SRAM-control register $A130F1, which in the SSF mapper is
    window 0 (the menu block). Replace those writes (move.b #imm / Dn,$A130F1) with NOPs."""
    b = bytearray(data); n = 0; pos = 0
    pat = b'\x00\xa1\x30\xf1'
    while True:
        i = b.find(pat, pos)
        if i < 0: break
        pos = i + 1
        if i >= 4 and b[i - 4] == 0x13 and b[i - 3] == 0xFC and i % 2 == 0:      # move.b #imm,abs.l (10 bytes)
            st = i - 4
            b[st:st + 10] = b'\x4e\x71' * 5; n += 1; pos = st + 10
        elif i >= 2 and b[i - 2] == 0x13 and 0xC0 <= b[i - 1] <= 0xC7 and i % 2 == 0:   # move.b Dn,abs.l (6 bytes)
            st = i - 2
            b[st:st + 6] = b'\x4e\x71' * 3; n += 1; pos = st + 6
    return bytes(b), n


# --------------------------------------------------------------------------- UI tiles
def font_tiles(fill, shadow=15):
    g = open(data_path('font.bin'), 'rb').read()
    out = bytearray()
    for i in range(64):
        rows = g[i*8:(i+1)*8]
        px = [[0]*8 for _ in range(8)]
        for y in range(8):
            for x in range(8):
                if rows[y] & (0x80 >> x):
                    if y+1 < 8 and x+1 < 8 and px[y+1][x+1] == 0: px[y+1][x+1] = shadow
        for y in range(8):
            for x in range(8):
                if rows[y] & (0x80 >> x): px[y][x] = fill
        for y in range(8):
            for x in range(0, 8, 2): out.append((px[y][x] << 4) | px[y][x+1])
    return bytes(out)


def frame_tiles(col=14):
    def mk(f):
        px = [[col if f(x, y) else 0 for x in range(8)] for y in range(8)]
        return b''.join(bytes((px[y][x] << 4) | px[y][x+1] for x in range(0, 8, 2)) for y in range(8))
    top = lambda x, y: y in (5, 6)
    bot = lambda x, y: y in (1, 2)
    lef = lambda x, y: x in (5, 6)
    rig = lambda x, y: x in (1, 2)
    tl = lambda x, y: (y in (5, 6) and x >= 5) or (x in (5, 6) and y >= 5)
    tr = lambda x, y: (y in (5, 6) and x <= 2) or (x in (1, 2) and y >= 5)
    bl = lambda x, y: (y in (1, 2) and x >= 5) or (x in (5, 6) and y <= 2)
    br = lambda x, y: (y in (1, 2) and x <= 2) or (x in (1, 2) and y <= 2)
    return b''.join(mk(f) for f in (tl, top, tr, lef, rig, bl, bot, br))


def ui_tiles():
    return bytes(32) + font_tiles(13) + font_tiles(12) + font_tiles(14) + frame_tiles(14)


# --------------------------------------------------------------------------- placeholders
def placeholder_cover(name, idx=0):
    hue = [(30, 60, 140), (140, 40, 40), (30, 120, 70), (120, 80, 20), (90, 40, 130), (20, 110, 120)][idx % 6]
    im = Image.new('RGB', (80, 80))
    d = ImageDraw.Draw(im)
    for y in range(80):
        k = y / 79.0
        d.line([(0, y), (79, y)], fill=tuple(int(c * (1.0 - 0.5 * k)) for c in hue))
    d.rectangle([2, 2, 77, 77], outline=(230, 230, 230))
    try:
        f = ImageFont.load_default(size=11)
    except TypeError:
        f = ImageFont.load_default()
    words, lines, cur = (name or '?').split(), [], ''
    for w in words:
        t = (cur + ' ' + w).strip()
        if d.textlength(t, font=f) <= 70: cur = t
        else:
            if cur: lines.append(cur)
            cur = w
    if cur: lines.append(cur)
    lines = lines[:5]
    y = 40 - len(lines) * 7
    for l in lines:
        d.text((40 - d.textlength(l, font=f) / 2, y), l, font=f, fill=(255, 255, 255)); y += 14
    return im


def default_background():
    im = Image.new('RGB', (32, 32), (8, 24, 80))
    d = ImageDraw.Draw(im)
    for (cx, cy) in ((16, 16), (0, 0), (32, 0), (0, 32), (32, 32)):
        d.polygon([(cx, cy - 15), (cx + 15, cy), (cx, cy + 15), (cx - 15, cy)], fill=(16, 48, 140))
        d.polygon([(cx, cy - 8), (cx + 8, cy), (cx, cy + 8), (cx - 8, cy)], fill=(30, 80, 190))
    return im


# --------------------------------------------------------------------------- build
class Packer:
    def __init__(self, base):
        self.buf = bytearray(); self.base = base

    def add(self, data, align=4):
        while (self.base + len(self.buf)) % align: self.buf.append(0)
        a = self.base + len(self.buf); self.buf.extend(data); return a


def build_header(title, total_size):
    t = ascii_up(title, 48).ljust(48)
    h = bytearray(b' ' * 256)
    def put(o, s): h[o:o + len(s)] = s.encode('latin1')
    put(0x00, 'SEGA SSF        '); put(0x10, '(C)MDMS 2026.NOV'); put(0x20, t); put(0x50, t)
    put(0x80, 'GM 00000000-00'); put(0x90, 'J6'); put(0xB0, ' ' * 12)
    h[0xA0:0xA8] = struct.pack('>II', 0, total_size - 1)
    h[0xA8:0xB0] = struct.pack('>II', 0xFF0000, 0xFFFFFF)
    put(0xF0, 'JUE')
    return bytes(h)


def build_rom(proj):
    report = dict(warnings=[], games=[], previews={})
    W = report['warnings']
    menu = bytearray(open(data_path('menu.bin'), 'rb').read())
    games = proj.get('games', [])
    if not games: W.append('Nenhum jogo adicionado.')
    cart_mb = proj.get('cart_mb') or None
    maxb = max_game_blocks(cart_mb)
    # ---- place games
    blocks_used = 0
    placed = []
    for gi, g in enumerate(games):
        rom, notes = load_rom(g['rom'])
        for n in notes: W.append('%s: %s' % (g.get('name', '?'), n))
        nb = -(-len(rom) // BLOCK)
        if nb > MAX_GAME_BLOCKS:
            raise ValueError('"%s" tem %.1f MB; o limite por jogo é 4 MB (8 janelas de 512 KB do mapper SSF).' % (g.get('name'), len(rom) / 1048576))
        if blocks_used + nb > maxb:
            raise ValueError('Espaço esgotado no cartucho%s: %d blocos de 512 KB usados + %d de "%s" > %d. Remova jogos ou escolha um cartucho maior.' % (
                ' de %d MB' % cart_mb if cart_mb else '', blocks_used, nb, g.get('name'), maxb))
        placed.append((rom, blocks_used + 1, nb)); blocks_used += nb
    total = (1 + blocks_used) * BLOCK
    if cart_mb: total = cart_blocks(cart_mb) * BLOCK                      # fixed cartridge size: pad the rest
    if total > 4 * 1048576: W.append('ROM de %.1f MB: acima de 4 MB só funciona com o mapper SSF (Mega EverDrive X3/X5/X7/Pro, BlastEm...).' % (total / 1048576))
    if total > 7 * 1048576: W.append('ROM acima de 7 MB: não roda em Mega EverDrive X3/X5 (limite de 7 MB).')
    # ---- assets area
    pk = Packer(CFG_ADDR + CFG_SIZE)
    uit = ui_tiles(); ui_addr = pk.add(uit)
    flags = 0
    # background
    bg = proj.get('bg')
    c = dict(DEFAULT_COLORS); c.update(proj.get('colors') or {})
    colw = {k: gfx.cram_word(gfx.parse_color(v)) for k, v in c.items()}
    if bg is None:
        bg = dict(image=default_background(), mode='pattern', size=32, fit='crop', dither=False, scroll=(6, 6))
    if bg is not False and bg.get('image') is not None:
        r = gfx.convert_background(bg['image'], bg.get('mode', 'pattern'), bg.get('size', 32), bg.get('fit', 'crop'),
                                   bg.get('dither', False), dim=bg.get('dim', 0.0))
        W.extend(r['info'])
        bgt = pk.add(r['tiles']); bgm = pk.add(struct.pack('>%dH' % len(r['map']), *r['map']))
        bgp = pk.add(struct.pack('>16H', *r['pal']))
        flags |= 1 | (2 if r['full'] else 0)
        bgcfg = (bgt, r['ntiles'], r['w'], r['h'], bgm, bgp)
        sc = bg.get('scroll', (6, 6)) if not r['full'] else (0, 0)
        report['previews']['bg'] = r['preview']
        report['bg_tiles'] = r['ntiles']
    else:
        bgcfg = (0, 0, 0, 0, 0, pk.add(struct.pack('>16H', *([0] * 16)))); sc = (0, 0)
    # games table + covers
    gt_entries = []
    for gi, (g, (rom, start, nb)) in enumerate(zip(games, placed)):
        cov = g.get('cover')
        if cov and cov.get('image') is not None:
            r = gfx.convert_cover(cov['image'], cov.get('mode', 'crop'), cov.get('dither', False))
        else:
            r = gfx.convert_cover(placeholder_cover(g.get('name', ''), gi), 'stretch', False)
        report['previews']['cover%d' % gi] = r['preview']
        ct = pk.add(r['tiles']); cp = pk.add(struct.pack('>16H', *r['pal']))
        nm = ascii_up(g.get('name') or 'GAME %d' % (gi + 1), MAX_NAME)
        gt_entries.append(struct.pack('>BBHII36s', start, nb, 0, ct, cp, nm.encode('ascii')))
        report['games'].append(dict(name=nm, start=start, blocks=nb, size=len(rom)))
    gtab = pk.add(b''.join(gt_entries))
    # audio
    def conv(spec, loop, trim):
        if not spec: return None
        r = vgmconv.convert(spec if isinstance(spec, bytes) else spec['data'], loop=loop, trim_end=trim,
                            max_seconds=None if loop else 6)
        W.extend(r['warnings']); return r
    mus = conv(proj.get('music'), proj.get('music', {}).get('loop', True) if isinstance(proj.get('music'), dict) else True, False)
    sm = conv(proj.get('sfx_move'), False, True)
    sc_ = conv(proj.get('sfx_confirm'), False, True)
    music_a = loop_a = sm_a = sc_a = 0
    conf_delay = 6
    if mus:
        music_a = pk.add(mus['stream'], 2); loop_a = (music_a + mus['loop_off']) if mus['loop_off'] is not None else 0
        flags |= 4; report['music'] = dict(bytes=len(mus['stream']), seconds=round(mus['seconds'], 1))
    if sm:
        sm_a = pk.add(bytes((sm['ym_mask'], sm['psg_mask'])) + sm['stream'], 2); flags |= 8
    if sc_:
        sc_a = pk.add(bytes((sc_['ym_mask'], sc_['psg_mask'])) + sc_['stream'], 2); flags |= 16
        conf_delay = min(240, sc_['ticks'] + 6)
    # config
    txt = dict(DEFAULT_TEXT); txt.update({k: v for k, v in (proj.get('text') or {}).items() if v is not None})
    def s40(v): return ascii_up(v, 39).encode('ascii').ljust(40, b'\0')
    cfg = struct.pack('>IHHHH', 0x4D444D53, 1, len(games), flags, conf_delay)
    cfg += struct.pack('>IHH', ui_addr, len(uit) // 32, 0)
    cfg += struct.pack('>IHHHHII', bgcfg[0], bgcfg[1], bgcfg[2], bgcfg[3], 0, bgcfg[4], bgcfg[5])
    cfg += struct.pack('>bb5H', sc[0], sc[1], colw['text'], colw['accent'], colw['pulse1'], colw['pulse2'], colw['shadow'])
    cfg += b''.join(s40(txt[k]) for k in ('title', 'press', 'help1', 'help2', 'footer'))
    cfg += struct.pack('>IIIII', music_a, loop_a, sm_a, sc_a, gtab)
    assert len(cfg) == CFG_SIZE, len(cfg)
    if CFG_ADDR + CFG_SIZE + len(pk.buf) > BLOCK:
        raise ValueError('Os recursos do menu (%d KB) excedem o bloco de 512 KB.' % ((len(pk.buf)) // 1024))
    block0 = bytearray(BLOCK)
    block0[:len(menu)] = menu
    block0[0x100:0x200] = build_header(txt['title'], total)
    block0[CFG_ADDR:CFG_ADDR + CFG_SIZE] = cfg
    block0[CFG_ADDR + CFG_SIZE:CFG_ADDR + CFG_SIZE + len(pk.buf)] = pk.buf
    report['menu_assets_bytes'] = len(pk.buf)
    rom = bytearray(total)
    if cart_mb: rom[(1 + blocks_used) * BLOCK:] = b'\xff' * (total - (1 + blocks_used) * BLOCK)   # empty flash reads 0xFF
    rom[:BLOCK] = block0
    for g, (data, start, nb) in zip(games, placed):
        span = nb * BLOCK
        if proj.get('mirror_small', True) and len(data) < span and len(data) & (len(data) - 1) == 0 and nb == 1:
            for o in range(0, span, len(data)): rom[start * BLOCK + o: start * BLOCK + o + len(data)] = data
        else:
            rom[start * BLOCK: start * BLOCK + len(data)] = data
    # checksum of the menu block (words from 0x200)
    s = sum(struct.unpack('>%dH' % ((BLOCK - 0x200) // 2), bytes(rom[0x200:BLOCK]))) & 0xFFFF
    rom[0x18E:0x190] = struct.pack('>H', s)
    report['total_bytes'] = total; report['blocks_used'] = blocks_used; report['blocks_max'] = maxb; report['cart_mb'] = cart_mb
    return bytes(rom), report
