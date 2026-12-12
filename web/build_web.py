"""Gera o site estático (versão que roda no navegador) em uma pasta.
usage: python3 web/build_web.py [pasta_de_saida=docs]"""
import os, re, shutil, sys, zipfile
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
out = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'docs'))
os.makedirs(out, exist_ok=True)

html = open(os.path.join(ROOT, 'app', 'mdms', 'static', 'index.html'), encoding='utf-8').read()
import time
ver = str(int(time.time()))
html = html.replace('<head>', '<head>\n<meta http-equiv="Cache-Control" content="no-cache, must-revalidate">', 1)
html = html.replace('</head>', '<script>window.MDMS_VER="%s"</script>\n<script src="web.js?v=%s"></script>\n</head>' % (ver, ver), 1)
note = ('<div style="background:#1c2330;color:#cfd6e4;font:13px system-ui,sans-serif;padding:6px 14px;text-align:center">'
        'Versão no navegador: seus jogos e imagens ficam no seu computador, nada é enviado a nenhum servidor. '
        '<a style="color:#8fb4ff" href="https://github.com/Ikarus90/mdms-multirom">código-fonte</a> · versão ' + ver + '</div>')
html = re.sub(r'(<body[^>]*>)', lambda m: m.group(1) + '\n' + note, html, count=1)
open(os.path.join(out, 'index.html'), 'w', encoding='utf-8').write(html)
open(os.path.join(out, 'version.txt'), 'w').write(ver)
shutil.copy(os.path.join(ROOT, 'web', 'web.js'), os.path.join(out, 'web.js'))

src = os.path.join(ROOT, 'app', 'mdms')
with zipfile.ZipFile(os.path.join(out, 'mdms.zip'), 'w', zipfile.ZIP_DEFLATED) as z:
    for d, dirs, files in os.walk(src):
        dirs[:] = [x for x in dirs if x not in ('__pycache__', 'static', 'presets')]
        for f in sorted(files):
            if f.endswith('.pyc'): continue
            full = os.path.join(d, f); z.write(full, os.path.join('mdms', os.path.relpath(full, src)))
open(os.path.join(out, '.nojekyll'), 'w').close()
print('site em', out, '| mdms.zip', os.path.getsize(os.path.join(out, 'mdms.zip')), 'bytes')
