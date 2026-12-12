"""Entry point used by the browser build (Pyodide): the page calls handle(method, url, body) instead of doing HTTP."""
from urllib.parse import urlparse, parse_qs
from . import server


def handle(method, url, body=b''):
    u = urlparse(url)
    q = {k: v[0] for k, v in parse_qs(u.query).items()}
    if hasattr(body, 'to_py'): body = body.to_py()      # JS Uint8Array -> memoryview
    code, out, ctype, extra = server.handle(method, u.path, q, bytes(body))
    # [status, content-type, [[header, value], ...], body]
    return [code, ctype, [[k, v] for k, v in extra.items()], out]


def selftest():
    """Run once after loading in the browser: proves Pillow, numpy, the ROM builder and the preview layers work."""
    import numpy, PIL
    from . import builder
    d = bytearray(0x20000); d[0x100:0x110] = b'SEGA MEGA DRIVE '
    rom, _ = builder.build_rom(dict(games=[dict(name='TEST', rom=bytes(d), cover=None)]))
    assert len(rom) == 2 * builder.BLOCK, 'tamanho de ROM inesperado'
    for path in ('/api/state', '/api/img/bg.png', '/api/img/ui.png', '/api/img/info.png'):
        code, out, _, _ = server.handle('GET', path, {}, b'')
        assert code == 200 and len(out) > 10, 'falha em ' + path
    return 'Pillow %s, numpy %s, ROM de teste %d KB' % (PIL.__version__, numpy.__version__, len(rom) // 1024)
