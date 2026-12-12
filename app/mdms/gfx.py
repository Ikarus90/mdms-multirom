"""Genesis graphics helpers + image converters (covers and backgrounds)."""
from PIL import Image
import numpy as np

COVER_W, COVER_H = 80, 80            # pixels (10 x 10 tiles)
COVER_TILES = (COVER_W // 8) * (COVER_H // 8)
SCREEN_W, SCREEN_H = 320, 224
BG_COLORS = 12                       # palette indices 0..11 belong to the background
BG_MAX_TILES = 848                   # VRAM budget for background tiles
LEVELS = [0, 36, 73, 109, 146, 182, 219, 255]   # real DAC output of the 3-bit channels


def snap(v):
    """8-bit channel -> nearest Genesis level index 0..7."""
    return min(7, max(0, int(round(v / 255.0 * 7))))


def cram_word(rgb):
    r, g, b = (snap(c) for c in rgb[:3])
    return (b << 9) | (g << 5) | (r << 1)


def word_rgb(w):
    return (LEVELS[(w >> 1) & 7], LEVELS[(w >> 5) & 7], LEVELS[(w >> 9) & 7])


def parse_color(s, default=(255, 255, 255)):
    s = (s or '').strip().lstrip('#')
    try:
        return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))
    except Exception:
        return default


def tile_bytes(idx):
    """idx: (h, w) uint8 array of 0..15, h and w multiples of 8 -> 4bpp tiles, row-major tile order."""
    h, w = idx.shape
    out = bytearray()
    for ty in range(h // 8):
        for tx in range(w // 8):
            t = idx[ty*8:(ty+1)*8, tx*8:(tx+1)*8]
            for r in range(8):
                row = t[r]
                for c in range(0, 8, 2):
                    out.append(((int(row[c]) & 15) << 4) | (int(row[c+1]) & 15))
    return bytes(out)


def tile_from_bytes(b):
    a = np.frombuffer(b, dtype=np.uint8).reshape(8, 4)
    t = np.zeros((8, 8), np.uint8)
    t[:, 0::2] = a >> 4; t[:, 1::2] = a & 15
    return t


def _prepare(img, w, h, mode, bg=(0, 0, 0)):
    img = img.convert('RGBA')
    flat = Image.new('RGBA', img.size, bg + (255,))
    flat.alpha_composite(img)
    img = flat.convert('RGB')
    iw, ih = img.size
    if mode == 'stretch':
        return img.resize((w, h), Image.LANCZOS)
    if mode == 'fit':
        s = min(w / iw, h / ih)
        nw, nh = max(1, round(iw * s)), max(1, round(ih * s))
        r = img.resize((nw, nh), Image.LANCZOS)
        canvas = Image.new('RGB', (w, h), bg)
        canvas.paste(r, ((w - nw) // 2, (h - nh) // 2))
        return canvas
    # crop (cover)
    s = max(w / iw, h / ih)
    nw, nh = max(w, round(iw * s)), max(h, round(ih * s))
    r = img.resize((nw, nh), Image.LANCZOS)
    l, t = (nw - w) // 2, (nh - h) // 2
    return r.crop((l, t, l + w, t + h))


def _quantize(img, ncolors, dither):
    q = img.quantize(colors=ncolors, method=Image.Quantize.MEDIANCUT,
                     dither=Image.Dither.FLOYDSTEINBERG if dither else Image.Dither.NONE)
    pal = q.getpalette()[:ncolors * 3]
    pal += [0] * (ncolors * 3 - len(pal))
    cols = [cram_word(tuple(pal[i*3:i*3+3])) for i in range(ncolors)]
    return np.array(q, dtype=np.uint8), cols


def _snap_image(img):
    a = np.asarray(img.convert('RGB'), dtype=np.float32)
    s = np.clip(np.rint(a / 255.0 * 7), 0, 7)
    return Image.fromarray((s / 7 * 255).astype(np.uint8))


def convert_cover(img, mode='crop', dither=False, bg=(0, 0, 0)):
    """Returns dict(tiles=bytes(3200), pal=[16 words], preview=PIL image 80x80 (as it will look on the Genesis))."""
    src = _prepare(img, COVER_W, COVER_H, mode, bg); src = src if dither else _snap_image(src)
    idx, cols = _quantize(src, 15, dither)
    idx = idx + 1                                       # colour 0 is transparent -> use 1..15
    pal = [0] + cols[:15]
    prev = Image.new('RGB', (COVER_W, COVER_H))
    px = prev.load()
    for y in range(COVER_H):
        for x in range(COVER_W):
            px[x, y] = word_rgb(pal[int(idx[y, x])])
    return dict(tiles=tile_bytes(idx), pal=pal + [0] * (16 - len(pal)), preview=prev)


# ------------------------------------------------------------------ background
def _flip_variants(t):
    return [(t, 0), (t[:, ::-1], 0x0800), (t[::-1, :], 0x1000), (t[::-1, ::-1], 0x1800)]


def _tilize(idx):
    """idx (h,w) -> list of 8x8 arrays (row-major)."""
    h, w = idx.shape
    return [idx[y:y+8, x:x+8] for y in range(0, h, 8) for x in range(0, w, 8)]


def _dedupe(tiles):
    uniq, lookup, entries = [], {}, []
    for t in tiles:
        found = None
        for v, fl in _flip_variants(t):
            k = v.tobytes()
            if k in lookup:
                found = (lookup[k], fl); break
        if found is None:
            k0 = t.tobytes()
            lookup[k0] = len(uniq); uniq.append(t.copy()); found = (len(uniq) - 1, 0)
            for v, fl in _flip_variants(t):
                lookup.setdefault(v.tobytes(), len(uniq) - 1)
            # remember the transform that maps unique tile -> variant
        entries.append(found)
    return uniq, entries


def _dedupe2(tiles):
    """Dedupe with flips. Returns uniq list and entries [(idx, flipbits)] such that
    flip(uniq[idx], flipbits) == tile."""
    uniq, lookup, entries = [], {}, []
    for t in tiles:
        k = t.tobytes()
        if k in lookup:
            entries.append(lookup[k]); continue
        ui = len(uniq); uniq.append(t.copy())
        for v, fl in _flip_variants(t):
            # v is t flipped by fl; so t == flip(v, fl) as flips are involutions -> uniq[ui]=t, variant v matches with fl
            lookup.setdefault(v.tobytes(), (ui, fl))
        entries.append((ui, 0))
    return uniq, entries


def _merge_tiles(uniq, entries, palrgb, limit):
    """Reduce number of unique tiles to `limit` by replacing the least used by their nearest neighbour."""
    n = len(uniq)
    if n <= limit:
        return uniq, entries
    cnt = np.zeros(n, np.int64)
    for ui, _ in entries: cnt[ui] += 1
    col = np.array(palrgb, dtype=np.float32)
    feats = np.stack([col[u.reshape(-1)].reshape(-1) for u in uniq]).astype(np.float32)   # n x 192
    alive = np.ones(n, bool)
    repl = np.arange(n); rflip = np.zeros(n, np.int64)
    # variants' features for flip-aware matching
    def vfeat(u, fl):
        t = u
        if fl & 0x0800: t = t[:, ::-1]
        if fl & 0x1000: t = t[::-1, :]
        return col[t.reshape(-1)].reshape(-1)
    order = np.argsort(cnt, kind='stable')
    remaining = n
    for i in order:
        if remaining <= limit: break
        alive[i] = False
        cand = np.where(alive)[0]
        d = ((feats[cand] - feats[i]) ** 2).sum(1)
        j = cand[int(np.argmin(d))]
        repl[i] = j; cnt[j] += cnt[i]; remaining -= 1
    # compact
    newidx = {}; out = []
    for i in range(n):
        if alive[i]:
            newidx[i] = len(out); out.append(uniq[i])
    def resolve(i):
        while not alive[i]: i = repl[i]
        return i
    ne = []
    for ui, fl in entries:
        r = resolve(ui)
        ne.append((newidx[r], fl if r == ui else 0))
    return out, ne


def convert_background(img, mode='pattern', size=32, fit='crop', dither=False, scroll=(1, 1), bgcol=(0, 0, 0), dim=0.0):
    """mode 'pattern': tiled pattern of size x size pixels (8/16/32/64), scrolls.
       mode 'full': a 320x224 picture. Returns dict with tiles/map/pal/w/h/ntiles/preview/info."""
    info = []
    if mode == 'pattern':
        size = min((8, 16, 32, 64), key=lambda s: abs(s - size))
        src = _prepare(img, size, size, fit, bgcol); src = src if dither else _snap_image(src); w = h = size // 8
    else:
        src = _prepare(img, SCREEN_W, SCREEN_H, fit, bgcol); src = src if dither else _snap_image(src); w, h = 40, 28
    if dim:
        src = Image.eval(src, lambda v: int(v * (1.0 - min(0.9, max(0.0, dim)))))
    idx, cols = _quantize(src, BG_COLORS, dither)
    pal = cols + [0] * (16 - len(cols))
    tiles = _tilize(idx)
    uniq, entries = _dedupe2(tiles)
    if len(uniq) > BG_MAX_TILES:
        info.append('Fundo tinha %d tiles únicos; reduzido para %d (aproximação de tiles parecidos).' % (len(uniq), BG_MAX_TILES))
        palrgb = [word_rgb(c) for c in pal[:BG_COLORS]] + [(0, 0, 0)] * 4
        uniq, entries = _merge_tiles(uniq, entries, palrgb, BG_MAX_TILES)
    tb = b''.join(tile_bytes(u) for u in uniq)
    mp = [ui | fl for ui, fl in entries]
    # preview (rebuild what the VDP will draw)
    pv = Image.new('RGB', (w * 8, h * 8))
    px = pv.load()
    for ti, (ui, fl) in enumerate(entries):
        t = uniq[ui]
        if fl & 0x0800: t = t[:, ::-1]
        if fl & 0x1000: t = t[::-1, :]
        for yy in range(8):
            for xx in range(8):
                px[(ti % w) * 8 + xx, (ti // w) * 8 + yy] = word_rgb(pal[int(t[yy, xx])])
    return dict(tiles=tb, ntiles=len(uniq), map=mp, w=w, h=h, pal=pal[:16], preview=pv, info=info,
                full=(mode != 'pattern'))
