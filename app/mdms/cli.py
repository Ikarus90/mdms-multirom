"""Command-line interface:  mdms cli build -o out.bin game1.bin game2.bin [options]"""
import argparse, os, sys
from PIL import Image
from . import builder, gfx
from .project import Project, preset_bytes


def main(argv=None):
    ap = argparse.ArgumentParser(prog='mdms cli', description='Gera uma ROM multi-jogos de Mega Drive (menu MDMS, mapper SSF).')
    ap.add_argument('games', nargs='+', help='ROMs (.bin/.md/.gen/.smd)')
    ap.add_argument('-o', '--output', help='arquivo de saída (padrão: N_in_1.bin)')
    ap.add_argument('--cover', action='append', default=[], metavar='N=IMAGEM', help='capa do jogo N (1..): ex. 1=sonic.png')
    ap.add_argument('--cover-fit', default='crop', choices=['crop', 'fit', 'stretch'])
    ap.add_argument('--name', action='append', default=[], metavar='N=NOME')
    ap.add_argument('--bg', help='imagem de fundo'); ap.add_argument('--bg-mode', default='pattern', choices=['pattern', 'full'])
    ap.add_argument('--bg-size', type=int, default=32); ap.add_argument('--bg-dim', type=float, default=0.0)
    ap.add_argument('--no-bg', action='store_true')
    ap.add_argument('--cart-mb', default='auto', choices=['auto'] + [str(x[0]) for x in builder.CART_SIZES], help='tamanho do cartucho em MB (auto = só o necessário)')
    ap.add_argument('--music', help='.vgm/.vgz (ou "none")'); ap.add_argument('--sfx-move'); ap.add_argument('--sfx-confirm')
    ap.add_argument('--title'); ap.add_argument('--press'); ap.add_argument('--footer')
    ap.add_argument('--spec', action='store_true', help='mostra o formato exigido para capas e fundo')
    a = ap.parse_args(argv)
    if a.spec:
        print('Capa: %dx%d px, 15 cores + transparente (paleta 9 bits), PNG/JPG/BMP/GIF/WebP de qualquer tamanho' % (gfx.COVER_W, gfx.COVER_H))
    P = Project()
    for g in a.games:
        P.add_game(os.path.basename(g), open(g, 'rb').read())
    for c in a.cover:
        n, f = c.split('=', 1); P.games[int(n) - 1]['cover'] = dict(image=Image.open(f), mode=a.cover_fit, dither=False)
    for c in a.name:
        n, v = c.split('=', 1); P.games[int(n) - 1]['name'] = builder.ascii_up(v, builder.MAX_NAME)
    if a.cart_mb != 'auto': P.cart_mb = int(a.cart_mb)
    if a.no_bg: P.bg_mode = 'none'
    elif a.bg:
        P.bg_mode = 'custom'; P.bg.update(image=Image.open(a.bg), mode=a.bg_mode, size=a.bg_size, dim=a.bg_dim)
    for k, v in (('music', a.music), ('move', a.sfx_move), ('confirm', a.sfx_confirm)):
        if v == 'none': P.audio[k]['source'] = 'none'
        elif v: P.audio[k].update(source='custom', data=open(v, 'rb').read(), name=os.path.basename(v))
    for k in ('title', 'press', 'footer'):
        if getattr(a, k): P.text[k] = getattr(a, k)
    try: rom, rep = P.build()
    except ValueError as e: raise SystemExit('erro: %s' % e)
    out = a.output or '%d_in_1.bin' % len(P.games)
    open(out, 'wb').write(rom)
    print('ROM gerada: %s (%.2f MB, %d/%d blocos)' % (out, len(rom) / 1048576, rep['blocks_used'], rep['blocks_max']))
    for g in rep['games']: print('  - %-35s bloco %d (+%d)' % (g['name'], g['start'], g['blocks']))
    for w in rep['warnings']: print('  aviso:', w)


if __name__ == '__main__':
    main()
