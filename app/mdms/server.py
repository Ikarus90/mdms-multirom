"""Local web UI server (stdlib only)."""
import io, json, os, sys, threading, time, traceback, webbrowser, shutil, subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs
from PIL import Image
from . import builder, gfx, vgmconv, preview, patterns
from .project import Project, PRESETS

HERE = os.path.dirname(os.path.abspath(__file__))
P = Project()
LAST = dict(rom=None, report=None, name='rom.bin')
LOCK = threading.Lock()
LAST_PING = [time.time()]
IMG_EXT = ('png', 'jpg', 'jpeg', 'bmp', 'gif', 'webp', 'tif', 'tiff')


def open_image(data):
    im = Image.open(io.BytesIO(data)); im.load()
    return im


def img_bytes(im, fmt='PNG'):
    b = io.BytesIO(); im.save(b, fmt); return b.getvalue()


BG_VER = [0]


def cart_info():
    used = P.blocks_used()
    fits = [mb for mb, _, _ in builder.CART_SIZES if used <= mb * 2 - 1]
    eff = P.cart_mb or builder.smallest_cart(used)
    return dict(mb=P.cart_mb or 'auto', auto_suggest=builder.smallest_cart(used), fits=fits,
                blocks_max=(builder.max_game_blocks(eff) if eff else builder.MAX_CART_BLOCKS - 1),
                sizes=[dict(mb=mb, label=l, note=n) for mb, l, n in builder.CART_SIZES])


def state():
    gl = []
    for g in P.games:
        gl.append(dict(id=g['id'], name=g['name'], filename=g['filename'], size=g['size'], blocks=g['blocks'],
                       notes=g['notes'], has_cover=bool(g['cover'] and g['cover'].get('image') is not None),
                       cover_mode=(g['cover'] or {}).get('mode', 'crop'), cover_dither=(g['cover'] or {}).get('dither', False)))
    a = {k: dict(source=v['source'], name=v['name'], loop=v.get('loop', True)) for k, v in P.audio.items()}
    return dict(games=gl, blocks_used=P.blocks_used(), blocks_max=cart_info()['blocks_max'], cart=cart_info(), bg_ver=BG_VER[0], text=P.text, colors=P.colors,
                bg_mode=P.bg_mode, bg={k: v for k, v in P.bg.items() if k != 'image'}, bg_has_image=P.bg.get('image') is not None, patterns=[dict(id=k, label=v[0], c1='#%02x%02x%02x' % v[1], c2='#%02x%02x%02x' % v[2]) for k, v in patterns.PATTERNS.items()],
                audio=a, mirror_small=P.mirror_small, presets={k: v[1] for k, v in PRESETS.items()},
                spec=dict(cover_w=gfx.COVER_W, cover_h=gfx.COVER_H, cover_colors=15, screen_w=gfx.SCREEN_W, screen_h=gfx.SCREEN_H,
                          bg_colors=gfx.BG_COLORS, bg_max_tiles=gfx.BG_MAX_TILES, formats=list(IMG_EXT),
                          cover_bytes=gfx.COVER_TILES * 32 + 32),
                has_rom=LAST['rom'] is not None, report=LAST['report'])


class Router:
    """Request router independent of any transport: the local HTTP server and the in-browser (Pyodide) build both use it."""

    def __init__(self, body=b''):
        self.body = body; self.result = None

    def _body(self): return self.body

    def _send(self, code, body, ctype='application/json', extra=None):
        if isinstance(body, (dict, list)): body = json.dumps(body).encode()
        elif isinstance(body, str): body = body.encode()
        self.result = (code, body, ctype, dict(extra or {}))

    def dispatch(self, m, p, q):
        if m == 'GET' and p in ('/', '/index.html'):
            return self._send(200, open(os.path.join(HERE, 'static', 'index.html'), 'rb').read(), 'text/html; charset=utf-8')
        if p == '/api/ping':
            LAST_PING[0] = time.time(); return self._send(200, dict(ok=1))
        if p == '/api/state': return self._send(200, state())
        if p == '/api/game' and m == 'POST':
            g = P.add_game(q.get('filename', 'game.bin'), self._body()); return self._send(200, dict(id=g['id'], notes=g['notes']))
        parts = p.strip('/').split('/')
        if parts[:2] == ['api', 'game'] and len(parts) >= 4:
            g = P.game(int(parts[2])); act = parts[3]; i = P.games.index(g)
            if act == 'delete': P.games.remove(g)
            elif act == 'name': g['name'] = builder.ascii_up(self._body().decode('utf8', 'ignore'), builder.MAX_NAME)
            elif act == 'move':
                j = i + int(q.get('d', '0'))
                if 0 <= j < len(P.games): P.games[i], P.games[j] = P.games[j], P.games[i]
            elif act == 'cover':
                data = self._body()
                if data:
                    g['cover'] = dict(image=open_image(data), mode=q.get('mode', 'crop'), dither=q.get('dither') == '1')
                elif g['cover']:
                    g['cover']['mode'] = q.get('mode', g['cover']['mode']); g['cover']['dither'] = q.get('dither') == '1'
            elif act == 'cover_clear': g['cover'] = None
            return self._send(200, state())
        if p == '/api/bg' and m == 'POST':
            BG_VER[0] += 1
            data = self._body()
            b = P.bg
            if data: b['image'] = open_image(data); P.bg_mode = 'custom'
            for k in ('mode', 'fit', 'preset'):
                if k in q: b[k] = q[k]
            for k in ('c1', 'c2'):
                if k in q: b[k] = q[k] or None
            for k in ('size', 'scroll_x', 'scroll_y'):
                if k in q: b[k] = int(q[k])
            if 'dim' in q: b['dim'] = float(q['dim'])
            if 'dither' in q: b['dither'] = q['dither'] == '1'
            if 'bg_mode' in q: P.bg_mode = q['bg_mode']
            return self._send(200, state())
        if parts[:2] == ['api', 'audio'] and len(parts) == 3 and m == 'POST':
            k = parts[2]; a = P.audio[k]; src = q.get('source', a['source'])
            if src == 'custom':
                data = self._body()
                if data:
                    r = vgmconv.convert(data, loop=(k == 'music'), trim_end=(k != 'music'), max_seconds=None if k == 'music' else 6)
                    a['data'] = data; a['name'] = q.get('filename', 'custom.vgm')
                    a['info'] = dict(seconds=round(r['seconds'], 1), bytes=len(r['stream']), warnings=r['warnings'])
                elif a['data'] is None: raise ValueError('envie um arquivo .vgm/.vgz')
            elif src == 'preset': a['name'] = PRESETS[k][1]
            a['source'] = src
            if 'loop' in q: a['loop'] = q['loop'] == '1'
            return self._send(200, state())
        if p == '/api/settings' and m == 'POST':
            d = json.loads(self._body() or b'{}')
            for k, v in (d.get('text') or {}).items():
                if k in P.text: P.text[k] = v[:39]
            for k, v in (d.get('colors') or {}).items():
                if k in P.colors: P.colors[k] = v
            if 'mirror_small' in d: P.mirror_small = bool(d['mirror_small'])
            if 'cart_mb' in d:
                c = d['cart_mb']; c = None if c in (None, '', 'auto') else int(c)
                if c is not None and c not in [x[0] for x in builder.CART_SIZES]: raise ValueError('tamanho de cartucho inválido')
                P.cart_mb = c
            return self._send(200, state())
        if m == 'GET' and p.startswith('/api/img/'):
            what = parts[2]
            if what == 'screen.png':
                return self._send(200, img_bytes(preview.render(P, int(q.get('sel', 0))).resize((640, 448), Image.NEAREST)), 'image/png')
            if what == 'bg.png':
                im, info = preview.bg_layer(P)
                return self._send(200, img_bytes(im), 'image/png', {'X-Bg': json.dumps(info)})
            if what == 'pattern':
                t = patterns.generate(parts[3].split('.')[0], 16, q.get('c1') or None, q.get('c2') or None)
                th = Image.new('RGB', (64, 64))
                for yy in range(0, 64, 16):
                    for xx in range(0, 64, 16): th.paste(t, (xx, yy))
                return self._send(200, img_bytes(th), 'image/png')
            if what == 'ui.png': return self._send(200, img_bytes(preview.ui_layer(P)), 'image/png')
            if what == 'info.png': return self._send(200, img_bytes(preview.info_layer(P, int(q.get('sel', 0)))), 'image/png')
            if what.startswith('cover'):
                g = P.game(int(parts[3].split('.')[0]))
                return self._send(200, img_bytes(P.cover_preview(g).resize((160, 160), Image.NEAREST)), 'image/png')
        if p == '/api/convert' and m == 'POST':
            im = open_image(self._body()); kind = q.get('kind', 'cover')
            if kind == 'cover':
                r = gfx.convert_cover(im, q.get('fit', 'crop'), q.get('dither') == '1'); out = r['preview']
                info = 'Capa %dx%d, 15 cores + transparente, %d bytes na ROM' % (gfx.COVER_W, gfx.COVER_H, len(r['tiles']) + 32)
            else:
                r = gfx.convert_background(im, 'full' if kind == 'bg-full' else 'pattern', int(q.get('size', 32)), q.get('fit', 'crop'),
                                           q.get('dither') == '1', dim=float(q.get('dim', 0)))
                out = r['preview']; info = 'Fundo %dx%d, %d cores, %d tiles' % (out.width, out.height, gfx.BG_COLORS, r['ntiles'])
            pal = out.quantize(colors=16, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
            return self._send(200, img_bytes(out), 'image/png', {'X-Info': info.encode('ascii', 'ignore').decode()})
        if p == '/api/save_file' and m == 'POST':
            data = self._body(); path = os.path.expanduser(q.get('path', '')); name = os.path.basename(q.get('name', 'imagem.png')) or 'imagem.png'
            if not path: raise ValueError('informe a pasta ou o nome do arquivo')
            if os.path.isdir(path): path = os.path.join(path, name)
            elif not os.path.isdir(os.path.dirname(os.path.abspath(path))): raise ValueError('pasta não existe')
            open(path, 'wb').write(data); return self._send(200, dict(saved=path))
        if p == '/api/build' and m == 'POST':
            rom, rep = P.build()
            n = len(P.games)
            LAST.update(rom=rom, report=dict(warnings=rep['warnings'], games=rep['games'], total_bytes=rep['total_bytes'],
                        blocks_used=rep['blocks_used'], blocks_max=rep['blocks_max'], music=rep.get('music'),
                        menu_assets_bytes=rep['menu_assets_bytes'], bg_tiles=rep.get('bg_tiles')), name='%d_in_1.bin' % n)
            return self._send(200, state())
        if p == '/api/rom' and m == 'GET':
            if LAST['rom'] is None: raise ValueError('gere a ROM primeiro')
            return self._send(200, LAST['rom'], 'application/octet-stream', {'Content-Disposition': 'attachment; filename="%s"' % LAST['name']})
        if p == '/api/save' and m == 'POST':
            d = json.loads(self._body() or b'{}'); path = os.path.expanduser(d.get('path', ''))
            if not path: raise ValueError('caminho vazio')
            if os.path.isdir(path): path = os.path.join(path, LAST['name'])
            open(path, 'wb').write(LAST['rom']); return self._send(200, dict(saved=path))
        self._send(404, dict(error='not found'))


def handle(method, path, query, body=b''):
    """-> (status, body bytes, content-type, extra headers)"""
    r = Router(body)
    try:
        with LOCK: r.dispatch(method, path, query)
    except Exception as e:
        traceback.print_exc(); return 400, json.dumps(dict(error=str(e))).encode(), 'application/json', {}
    return r.result


class H(BaseHTTPRequestHandler):
    server_version = 'MDMS/1.0'

    def log_message(self, *a): pass

    def do_GET(self): self._route('GET')
    def do_POST(self): self._route('POST')

    def _route(self, method):
        u = urlparse(self.path); q = {k: v[0] for k, v in parse_qs(u.query).items()}; p = u.path
        n = int(self.headers.get('Content-Length') or 0)
        body = self.rfile.read(n) if n else b''
        try:
            code, out, ctype, extra = handle(method, p, q, body)
            self.send_response(code)
            self.send_header('Content-Type', ctype); self.send_header('Content-Length', str(len(out)))
            self.send_header('Cache-Control', 'no-store')
            for k, v in extra.items(): self.send_header(k, v)
            self.end_headers(); self.wfile.write(out)
        except (BrokenPipeError, ConnectionResetError):
            pass


def free_port():
    import socket
    s = socket.socket(); s.bind(('127.0.0.1', 0)); port = s.getsockname()[1]; s.close(); return port


def _browser_candidates():
    """Chromium-family browsers, which can open the UI as a bare app window (--app=)."""
    if os.name == 'nt':
        roots = [os.environ.get(k) for k in ('ProgramFiles', 'ProgramFiles(x86)', 'LOCALAPPDATA')]
        rel = [r'Microsoft\Edge\Application\msedge.exe', r'Google\Chrome\Application\chrome.exe',
               r'BraveSoftware\Brave-Browser\Application\brave.exe', r'Chromium\Application\chrome.exe']
        return [os.path.join(r, x) for x in rel for r in roots if r and os.path.exists(os.path.join(r, x))]
    names = ('chromium', 'chromium-browser', 'google-chrome', 'google-chrome-stable', 'brave-browser', 'microsoft-edge')
    return [e for e in (shutil.which(b) for b in names) if e]


def open_browser(url):
    for exe in _browser_candidates():
        try:
            subprocess.Popen([exe, '--app=' + url, '--window-size=1280,860'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); return
        except Exception: pass
    webbrowser.open(url)


def main(argv=None):
    argv = argv or sys.argv[1:]
    port = free_port()
    srv = ThreadingHTTPServer(('127.0.0.1', port), H)
    url = 'http://127.0.0.1:%d/' % port
    print('MDMS rodando em', url, flush=True)
    if '--no-browser' not in argv: threading.Timer(0.4, open_browser, [url]).start()
    if '--keep' not in argv:
        def watchdog():
            time.sleep(25)
            while True:
                time.sleep(3)
                if time.time() - LAST_PING[0] > 20: print('janela fechada, encerrando'); os._exit(0)
        threading.Thread(target=watchdog, daemon=True).start()
    try: srv.serve_forever()
    except KeyboardInterrupt: pass


if __name__ == '__main__':
    main()
