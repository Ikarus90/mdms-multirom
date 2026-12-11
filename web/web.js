/* MDMS no navegador: o mesmo código Python roda dentro da página (Pyodide). Nada é enviado a nenhum servidor.
   Intercepta fetch('/api/...') e responde chamando mdms.webapi.handle(). */
(function () {
  'use strict';
  window.MDMS_WEB = true;
  document.documentElement.classList.add('web');
  const PYODIDE = 'https://cdn.jsdelivr.net/pyodide/v0.26.4/full/';
  const origFetch = window.fetch.bind(window);
  let ready = null;

  function banner(msg, isErr) {
    let b = document.getElementById('webload');
    if (!b) {
      b = document.createElement('div'); b.id = 'webload';
      b.style.cssText = 'position:fixed;left:0;right:0;bottom:0;z-index:99;padding:10px 16px;background:#1c2330;color:#fff;font:14px system-ui,sans-serif;text-align:center';
      document.body.appendChild(b);
    }
    b.style.background = isErr ? '#8a1c1c' : '#1c2330';
    b.textContent = msg; b.hidden = !msg;
  }
  const loadScript = src => new Promise((ok, no) => {
    const s = document.createElement('script'); s.src = src; s.onload = ok; s.onerror = () => no(new Error('não foi possível carregar ' + src)); document.head.appendChild(s);
  });

  async function boot() {
    try {
      banner('Carregando o motor Python (só na primeira vez, ~15 MB)…');
      await loadScript(PYODIDE + 'pyodide.js');
      const py = await window.loadPyodide({ indexURL: PYODIDE });
      banner('Carregando Pillow e numpy…');
      await py.loadPackage(['pillow', 'numpy']);
      banner('Carregando o MDMS…');
      const zip = new Uint8Array(await (await origFetch('mdms.zip')).arrayBuffer());
      py.FS.writeFile('/mdms.zip', zip);
      py.runPython("import sys, zipfile\nzipfile.ZipFile('/mdms.zip').extractall('/app')\nsys.path.insert(0, '/app')");
      const api = py.pyimport('mdms.webapi');
      banner('');
      return (method, url, body) => {
        const r = api.handle(method, url, body);
        try {
          const code = r.get(0), ctype = r.get(1);
          const hp = r.get(2), headers = hp.toJs(); hp.destroy();
          const bp = r.get(3), buf = bp.getBuffer(); const data = buf.data.slice(); buf.release(); bp.destroy();
          return { code, ctype, headers, data };
        } finally { r.destroy(); }
      };
    } catch (e) {
      banner('Erro ao carregar: ' + e.message + ' — recarregue a página.', true);
      ready = null; throw e;
    }
  }

  window.fetch = async function (url, opt) {
    opt = opt || {};
    const u = typeof url === 'string' ? url : url.url;
    if (!u.startsWith('/api/')) return origFetch(url, opt);
    const run = await (ready || (ready = boot()));
    let body = new Uint8Array(0); const b = opt.body;
    if (b instanceof Blob) body = new Uint8Array(await b.arrayBuffer());
    else if (typeof b === 'string') body = new TextEncoder().encode(b);
    await new Promise(r => setTimeout(r, 30)); // deixa a interface repintar ("gerando…") antes do trabalho pesado
    const o = run((opt.method || 'GET').toUpperCase(), u, body);
    const h = new Headers({ 'Content-Type': o.ctype });
    o.headers.forEach(kv => h.set(kv[0], kv[1]));
    return new Response(o.data, { status: o.code, headers: h });
  };
})();
