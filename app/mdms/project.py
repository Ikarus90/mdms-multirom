"""Project state (what the GUI edits) -> builder input."""
import io, os
from PIL import Image
from . import builder, gfx, vgmconv, patterns

PRESETS = {
    'music': ('musica_estilo_6pak.vgm', 'Música do menu (estilo 6-Pak)'),
    'move': ('sfx_mover_estilo_6pak.vgm', 'Som de mover (estilo 6-Pak)'),
    'confirm': ('sfx_confirmar_estilo_6pak.vgm', 'Som de confirmar (estilo 6-Pak)'),
}


def preset_path(kind):
    return builder.data_path('presets', PRESETS[kind][0])


def preset_bytes(kind):
    """Optional bundled VGM preset; None when the repository ships without it (see docs/AUDIO.md)."""
    p = preset_path(kind)
    return open(p, 'rb').read() if os.path.exists(p) else None


class Project:
    def __init__(self):
        self.games = []
        self.text = dict(builder.DEFAULT_TEXT)
        self.colors = dict(builder.DEFAULT_COLORS)
        self.bg_mode = 'default'          # default (built-in pattern) | none | custom
        self.bg = dict(image=None, mode='pattern', size=32, fit='crop', dither=False, scroll_x=6, scroll_y=6, dim=0.0,
                       preset='losangos', c1=None, c2=None)
        self.audio = {k: dict(source='preset' if os.path.exists(preset_path(k)) else 'none', name=PRESETS[k][1], data=None) for k in PRESETS}
        self.audio['music']['loop'] = True
        self.mirror_small = True
        self.cart_mb = None               # None = automatic (just what is needed)
        self._next = 1

    # ---- games
    def add_game(self, filename, data):
        rom, notes = builder.load_rom(data)
        nb = -(-len(rom) // builder.BLOCK)
        g = dict(id=self._next, filename=filename, name=builder.clean_filename(filename).upper()[:builder.MAX_NAME],
                 rom=data, size=len(rom), blocks=nb, notes=notes, cover=None)
        self._next += 1
        self.games.append(g)
        return g

    def game(self, gid):
        return next(g for g in self.games if g['id'] == gid)

    def blocks_used(self):
        return sum(g['blocks'] for g in self.games)

    # ---- covers
    def cover_preview(self, g):
        c = g['cover']
        if c and c.get('image') is not None:
            return gfx.convert_cover(c['image'], c.get('mode', 'crop'), c.get('dither', False))['preview']
        idx = self.games.index(g)
        return gfx.convert_cover(builder.placeholder_cover(g['name'], idx), 'stretch', False)['preview']

    # ---- build
    def bg_source(self):
        """Single source of truth for the background (ROM build and preview): dict for gfx.convert_background + scroll, or None."""
        if self.bg_mode == 'none': return None
        b = self.bg
        if self.bg_mode == 'custom' and b.get('image') is not None:
            return dict(image=b['image'], mode=b['mode'], size=b['size'], fit=b['fit'], dither=b['dither'],
                        scroll=(b['scroll_x'], b['scroll_y']), dim=b['dim'])
        size = b['size'] if b['size'] in (8, 16, 32, 64) else 32
        return dict(image=patterns.generate(b.get('preset', 'losangos'), size, b.get('c1'), b.get('c2')), mode='pattern',
                    size=size, fit='crop', dither=b['dither'], scroll=(b['scroll_x'], b['scroll_y']), dim=b['dim'])

    def to_build(self):
        src = self.bg_source()
        bg = False if src is None else src
        def aud(k):
            a = self.audio[k]
            if a['source'] == 'none': return None
            data = preset_bytes(k) if a['source'] == 'preset' else a['data']
            if data is None: return None
            return dict(data=data, loop=a.get('loop', True)) if k == 'music' else data
        return dict(games=[dict(name=g['name'], rom=g['rom'], cover=g['cover']) for g in self.games],
                    text=self.text, colors=self.colors, bg=bg, music=aud('music'), sfx_move=aud('move'),
                    sfx_confirm=aud('confirm'), mirror_small=self.mirror_small, cart_mb=self.cart_mb)

    def build(self):
        return builder.build_rom(self.to_build())
