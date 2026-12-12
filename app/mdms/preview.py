"""Approximate 320x224 preview of the menu (same layout as the 68000 menu)."""
from PIL import Image
from . import builder, gfx

_font = None


def _glyphs():
    global _font
    if _font is None:
        _font = open(builder.data_path('font.bin'), 'rb').read()
    return _font


def draw_text(img, x, y, s, fill, shadow=(0, 0, 0)):
    g = _glyphs(); px = img.load()
    for i, ch in enumerate(builder.ascii_up(s, 40)):
        gi = ord(ch) - 0x20
        if not 0 <= gi < 64: continue
        rows = g[gi*8:(gi+1)*8]
        for yy in range(8):
            for xx in range(8):
                if rows[yy] & (0x80 >> xx):
                    X, Y = x + i*8 + xx, y + yy
                    if X+1 < 320 and Y+1 < 224: px[X+1, Y+1] = shadow
        for yy in range(8):
            for xx in range(8):
                if rows[yy] & (0x80 >> xx):
                    X, Y = x + i*8 + xx, y + yy
                    if X < 320 and Y < 224: px[X, Y] = fill


def ctext(img, row, s, fill, shadow):
    n = len(builder.ascii_up(s, 40))
    if n: draw_text(img, ((40 - n) // 2) * 8, row * 8, s, fill, shadow)


def render(project, sel=0):
    col = {k: gfx.word_rgb(gfx.cram_word(gfx.parse_color(v))) for k, v in project.colors.items()}
    img = Image.new('RGB', (320, 224), (0, 0, 0))
    if project.bg_mode != 'none':
        if project.bg_mode == 'custom' and project.bg.get('image') is not None:
            b = project.bg
            r = gfx.convert_background(b['image'], b['mode'], b['size'], b['fit'], b['dither'], dim=b['dim'])
        else:
            r = gfx.convert_background(builder.default_background(), 'pattern', 32)
        pv = r['preview']
        if r['full']: img.paste(pv, (0, 0))
        else:
            for y in range(0, 224, pv.height):
                for x in range(0, 320, pv.width): img.paste(pv, (x, y))
    t = dict(builder.DEFAULT_TEXT); t.update(project.text)
    ctext(img, 1, t['title'], col['text'], col['shadow'])
    n = len(project.games)
    if n:
        sel %= n
        ctext(img, 3, project.games[sel]['name'], col['accent'], col['shadow'])
        slots = [(15, sel)]
        if n >= 3: slots += [(4, (sel - 1) % n), (26, (sel + 1) % n)]
        elif n == 2: slots += [(26, (sel + 1) % n)]
        for x0, gi in slots:
            img.paste(project.cover_preview(project.games[gi]), (x0 * 8, 64))
        ring = col['accent']; px = img.load()
        for k in range(2):
            for x in range(14*8 + 5, 26*8 - 5):
                px[x, 7*8 + 5 + k] = ring; px[x, 19*8 - 6 - k] = ring
            for y in range(7*8 + 5, 19*8 - 4):
                px[14*8 + 5 + k, y] = ring; px[26*8 - 6 - k, y] = ring
        ctext(img, 20, '%02d/%02d' % (sel + 1, n), col['text'], col['shadow'])
    else:
        ctext(img, 3, 'NO GAMES', col['accent'], col['shadow'])
    ctext(img, 22, t['press'], col['pulse1'], col['shadow'])
    ctext(img, 24, t['help1'], col['text'], col['shadow'])
    ctext(img, 26, t['help2'], col['text'], col['shadow'])
    ctext(img, 27, t['footer'], col['text'], col['shadow'])
    return img


# ---- separate layers for the animated preview (the page composes and animates them) ----
def _cols(project):
    return {k: gfx.word_rgb(gfx.cram_word(gfx.parse_color(v))) for k, v in project.colors.items()}


def bg_layer(project):
    """-> (image, info): 'pattern' = one tile of the repeating pattern (scrolls); 'full' = 320x224; 'none' = nothing."""
    if project.bg_mode == 'none':
        return Image.new('RGB', (8, 8), (0, 0, 0)), dict(mode='none', sx=0, sy=0)
    if project.bg_mode == 'custom' and project.bg.get('image') is not None:
        b = project.bg
        r = gfx.convert_background(b['image'], b['mode'], b['size'], b['fit'], b['dither'], dim=b['dim'])
    else:
        r = gfx.convert_background(builder.default_background(), 'pattern', 32)
    full = bool(r['full'])
    return r['preview'], dict(mode='full' if full else 'pattern', sx=0 if full else int(project.bg.get('scroll_x', 6)),
                              sy=0 if full else int(project.bg.get('scroll_y', 6)))


def ui_layer(project):
    """Transparent 320x224: title, focus frame, 'press start', help lines, footer."""
    col = _cols(project)
    img = Image.new('RGBA', (320, 224), (0, 0, 0, 0))
    t = dict(builder.DEFAULT_TEXT); t.update(project.text)
    ctext(img, 1, t['title'], col['text'], col['shadow'])
    if project.games:
        ring = col['accent']; px = img.load()
        for k in range(2):
            for x in range(14*8 + 5, 26*8 - 5):
                px[x, 7*8 + 5 + k] = ring; px[x, 19*8 - 6 - k] = ring
            for y in range(7*8 + 5, 19*8 - 4):
                px[14*8 + 5 + k, y] = ring; px[26*8 - 6 - k, y] = ring
    ctext(img, 22, t['press'], col['pulse1'], col['shadow'])
    ctext(img, 24, t['help1'], col['text'], col['shadow'])
    ctext(img, 26, t['help2'], col['text'], col['shadow'])
    ctext(img, 27, t['footer'], col['text'], col['shadow'])
    return img


def info_layer(project, sel=0):
    """Transparent 320x224: name of the selected game and the 01/05 counter (hidden while covers move)."""
    col = _cols(project)
    img = Image.new('RGBA', (320, 224), (0, 0, 0, 0))
    n = len(project.games)
    if n:
        sel %= n
        ctext(img, 3, project.games[sel]['name'], col['accent'], col['shadow'])
        ctext(img, 20, '%02d/%02d' % (sel + 1, n), col['text'], col['shadow'])
    else:
        ctext(img, 3, 'NO GAMES', col['accent'], col['shadow'])
    return img
