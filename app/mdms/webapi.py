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
