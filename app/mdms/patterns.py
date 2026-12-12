"""Built-in seamless background patterns (generated, no external files)."""
import numpy as np
from PIL import Image

# id -> (label, default c1, default c2)
PATTERNS = {
    'losangos':   ('Losangos',               (8, 24, 80),  (30, 80, 190)),
    'xadrez':     ('Xadrez',                 (20, 20, 40), (60, 60, 120)),
    'diagonal':   ('Listras diagonais ↗',    (10, 40, 30), (30, 120, 80)),
    'diagonal2':  ('Listras diagonais ↖',    (50, 16, 24), (140, 40, 60)),
    'horizontal': ('Listras horizontais',    (16, 16, 48), (40, 40, 130)),
    'vertical':   ('Listras verticais',      (24, 8, 48),  (80, 30, 140)),
    'pontos':     ('Bolinhas',               (8, 8, 24),   (50, 70, 170)),
    'grade':      ('Grade',                  (8, 16, 32),  (30, 70, 130)),
    'tijolos':    ('Tijolos',                (30, 20, 20), (130, 60, 40)),
    'ondas':      ('Ondas',                  (6, 30, 70),  (20, 110, 170)),
    'zigzag':     ('Zigue-zague',            (40, 10, 50), (150, 50, 140)),
    'aneis':      ('Anéis',                  (10, 20, 20), (40, 150, 130)),
    'estrelas':   ('Estrelas',               (0, 0, 16),   (200, 200, 120)),
    'degrade':    ('Degradê vertical',       (4, 8, 40),   (60, 110, 220)),
    'degrade2':   ('Degradê diagonal',       (40, 8, 40),  (220, 120, 60)),
    'esferas':    ('Esferas sombreadas',     (6, 10, 30),  (90, 140, 240)),
}


def _frac(a): return a - np.floor(a)


def _mask(name, s):
    px = (np.arange(s) + 0.5) / s
    u, v = np.meshgrid(px, px)            # u = x, v = y
    d = np.hypot(u - .5, v - .5)
    one = max(1.0, s / 32.0) / s * 1.0    # about 1 px at s<=32
    if name == 'losangos':
        dd = np.abs(u - .5) + np.abs(v - .5)
        m = np.where(dd < .27, 1.0, np.where(dd < .5, .55, 0.0))
        # corner diamonds so it tiles into a lattice
        dc = np.minimum(u, 1 - u) + np.minimum(v, 1 - v)
        return np.maximum(m, np.where(dc < .27, 1.0, np.where(dc < .5, .55, 0.0)))
    if name == 'xadrez': return ((u < .5) ^ (v < .5)).astype(float)
    if name == 'diagonal': return (_frac(u + v) < .5).astype(float)
    if name == 'diagonal2': return (_frac(u - v) < .5).astype(float)
    if name == 'horizontal': return (v < .5).astype(float)
    if name == 'vertical': return (u < .5).astype(float)
    if name == 'pontos': return (d < .28).astype(float)
    if name == 'grade': return ((u < one * 1.5) | (v < one * 1.5)).astype(float)
    if name == 'tijolos':
        row = np.floor(v * 4).astype(int)
        uu = _frac(u + np.where(row % 2 == 1, .5, 0.0))
        mortar = (_frac(v * 4) < min(.4, 1.5 * 4 / s)) | (uu < min(.2, 1.5 / s * 1))
        return (~mortar).astype(float)
    if name == 'ondas': return (_frac(v + .18 * np.sin(2 * np.pi * u)) < .5).astype(float)
    if name == 'zigzag':
        tri = np.abs(2 * _frac(u * 2) - 1) * .25
        return (_frac(v * 2 + tri) < .5).astype(float)
    if name == 'aneis': return (np.abs(d - .33) < .11).astype(float)
    if name == 'estrelas':
        m = np.zeros((s, s))
        def star(cx, cy, r):
            for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
                x = int(cx * s) + dx * r; y = int(cy * s) + dy * r
                if 0 <= x < s and 0 <= y < s: m[y, x] = 1.0
        star(.25, .25, 1); star(.75, .62, 1); star(.45, .85, 0); star(.9, .1, 0)
        if s >= 16: star(.1, .6, 0)
        return m
    if name == 'degrade': return 1 - np.abs(2 * v - 1)
    if name == 'degrade2': return np.abs(2 * _frac(u + v) - 1)
    if name == 'esferas': return np.where(d < .46, np.clip(1 - d / .46, 0, 1) ** .8, 0.0)
    raise ValueError('padrão desconhecido: ' + name)


def parse(c, default):
    if c is None: return default
    if isinstance(c, str):
        c = c.lstrip('#')
        return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))
    return tuple(c)


def generate(name, size=32, c1=None, c2=None):
    if name not in PATTERNS: name = 'losangos'
    _, d1, d2 = PATTERNS[name]
    c1 = np.array(parse(c1, d1), float); c2 = np.array(parse(c2, d2), float)
    m = _mask(name, size)[..., None]
    arr = (c1 * (1 - m) + c2 * m).round().clip(0, 255).astype(np.uint8)
    return Image.fromarray(arr, 'RGB')
