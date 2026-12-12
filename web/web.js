/* MDMS no navegador: o mesmo código Python roda dentro da página (Pyodide). Nada é enviado a nenhum servidor.
   - Mostra uma TELA DE CARREGAMENTO que bloqueia o uso até tudo estar carregado e testado.
   - Intercepta fetch('/api/...') e responde chamando mdms.webapi.handle(). */
(function () {
  'use strict';
  window.MDMS_WEB = true;
  document.documentElement.classList.add('web');
  const PYODIDE = 'https://cdn.jsdelivr.net/pyodide/v0.26.4/full/';
  const origFetch = window.fetch.bind(window);
  // se a página em cache for antiga, recarrega uma vez para pegar a versão nova
  origFetch('version.txt?t=' + Date.now(), {cache: 'no-store'}).then(r => r.ok ? r.text() : '').then(v => {
    v = (v || '').trim();
    if (v && window.MDMS_VER && v !== String(window.MDMS_VER)) {
      let done = ''; try { done = sessionStorage.getItem('mdms_reload'); } catch (e) {}
      if (done !== v) { try { sessionStorage.setItem('mdms_reload', v); } catch (e) {} location.reload(); }
    }
  }).catch(() => {});
  const STEPS = ['Baixando o motor Python', 'Baixando Pillow e numpy', 'Carregando o código do MDMS', 'Testando (imagens, ROM e prévia)'];
  let ready = null, handler = null, ui = null, t0 = Date.now();
  const log = (...a) => { try { console.log('[MDMS]', ...a); } catch (e) {} };

  // ---------- tela de carregamento ----------
  function buildUI() {
    const st = document.createElement('style');
    st.textContent = '#boot{position:fixed;inset:0;z-index:1000;background:#10131a;color:#e8ecf4;display:flex;align-items:center;justify-content:center;font:15px/1.5 system-ui,Segoe UI,sans-serif}' +
      '#boot .box{width:min(520px,92vw);background:#181d28;border:1px solid #2a3142;border-radius:12px;padding:26px 28px}' +
      '#boot h1{font-size:19px;margin:0 0 4px}#boot p{margin:4px 0 14px;color:#93a0b8}' +
      '#boot ol{list-style:none;margin:0 0 16px;padding:0}#boot li{padding:5px 0;color:#93a0b8}#boot li.run{color:#ffc400}#boot li.done{color:#3ddc84}#boot li.fail{color:#ff6b6b}' +
      '#boot li::before{content:"○ "}#boot li.run::before{content:"◔ "}#boot li.done::before{content:"✔ "}#boot li.fail::before{content:"✖ "}' +
      '#boot .bar{height:8px;background:#0e1118;border:1px solid #2a3142;border-radius:6px;overflow:hidden}#boot .bar div{height:100%;width:0;background:#ffc400;transition:width .4s}' +
      '#boot .msg{margin-top:12px;color:#93a0b8;font-size:13px;min-height:20px;word-break:break-word}#boot .msg.err{color:#ff6b6b}' +
      '#boot button{margin-top:12px;background:#ffc400;color:#111;border:0;border-radius:6px;padding:8px 16px;font:inherit;font-weight:600;cursor:pointer}';
    document.head.appendChild(st);
    const el = document.createElement('div'); el.id = 'boot';
    el.innerHTML = '<div class="box"><h1>MDMS · carregando…</h1><p>Preparando o programa no seu navegador. Na primeira vez baixa cerca de 15 MB; depois fica em cache. ' +
      'O programa só abre quando tudo estiver carregado e testado.</p><ol>' + STEPS.map(s => '<li>' + s + '</li>').join('') +
      '</ol><div class="bar"><div></div></div><div class="msg"></div></div>';
    document.body.appendChild(el);
    ui = { el, li: [...el.querySelectorAll('li')], bar: el.querySelector('.bar div'), msg: el.querySelector('.msg'), box: el.querySelector('.box') };
  }
  function step(i, extra) {
    if (!ui) return;
    ui.li.forEach((l, k) => { l.className = k < i ? 'done' : k == i ? 'run' : ''; });
    ui.bar.style.width = (i / STEPS.length * 100 + 8) + '%';
    ui.msg.className = 'msg'; ui.msg.textContent = extra || '';
  }
  function fail(i, e) {
    const m = (e && e.message) || String(e);
    log('ERRO no passo', i, e);
    if (!ui) return;
    if (ui.li[i]) ui.li[i].className = 'fail';
    ui.msg.className = 'msg err';
    ui.msg.textContent = 'Falhou em "' + STEPS[i] + '": ' + m + '  (navegador: ' + navigator.userAgent.slice(0, 90) + ')';
    if (!ui.box.querySelector('button')) {
      const b = document.createElement('button'); b.textContent = 'Tentar de novo'; b.onclick = () => location.reload(); ui.box.appendChild(b);
    }
  }
  const withTimeout = (p, ms, what) => Promise.race([p, new Promise((_, no) => setTimeout(() => no(new Error('tempo esgotado (' + ms / 1000 + ' s) ' + what)), ms))]);
  const loadScript = src => new Promise((ok, no) => {
    const s = document.createElement('script'); s.src = src; s.onload = ok;
    s.onerror = () => no(new Error('não foi possível baixar ' + src + ' (internet bloqueada ou CDN fora do ar?)')); document.head.appendChild(s);
  });

  // ---------- carregamento ----------
  async function boot() {
    let i = 0;
    try {
      i = 0; step(0, 'Baixando de cdn.jsdelivr.net…');
      const tick = setInterval(() => { if (ui && i < 3) ui.msg.textContent = (ui.msg.textContent || '').replace(/ \(\d+ s\)$/, '') + ' (' + Math.round((Date.now() - t0) / 1000) + ' s)'; }, 1000);
      await withTimeout(loadScript(PYODIDE + 'pyodide.js'), 120000, 'ao baixar pyodide.js');
      const py = await withTimeout(window.loadPyodide({ indexURL: PYODIDE }), 240000, 'ao iniciar o motor Python');
      i = 1; step(1, 'Baixando Pillow e numpy…');
      await withTimeout(py.loadPackage(['pillow', 'numpy']), 240000, 'ao baixar Pillow/numpy');
      i = 2; step(2, 'Extraindo o código do MDMS…');
      const r = await origFetch('mdms.zip?v=' + (window.MDMS_VER || '')); if (!r.ok) throw new Error('mdms.zip não encontrado (HTTP ' + r.status + ')');
      py.FS.writeFile('/mdms.zip', new Uint8Array(await r.arrayBuffer()));
      py.runPython("import sys, zipfile\nzipfile.ZipFile('/mdms.zip').extractall('/app')\nsys.path.insert(0, '/app')");
      const api = py.pyimport('mdms.webapi');
      i = 3; step(3, 'Executando o autoteste…');
      const res = String(api.selftest()); log('autoteste:', res);
      clearInterval(tick);
      handler = (method, url, body) => {
        const r = api.handle(method, url, body);
        try {
          const code = r.get(0), ctype = r.get(1);
          const hp = r.get(2), headers = hp.toJs(); hp.destroy();
          const bp = r.get(3), buf = bp.getBuffer(); const data = buf.data.slice(); buf.release(); bp.destroy();
          return { code, ctype, headers, data };
        } finally { r.destroy(); }
      };
      step(4, 'Pronto: ' + res); ui.bar.style.width = '100%';
      await new Promise(r => setTimeout(r, 500));
      ui.el.remove(); ui = null;
    } catch (e) { fail(i, e); throw e; }
  }

  // ---------- ponte fetch('/api/...') -> Python ----------
  window.fetch = async function (url, opt) {
    opt = opt || {};
    // a URL pode ser string, URL ou Request (o Pyodide usa objetos URL)
    const u = typeof url === 'string' ? url : (url && (url.url || url.href)) || String(url);
    if (!u.startsWith('/api/')) return origFetch(url, opt);
    await ready;
    let body = new Uint8Array(0); const b = opt.body;
    if (b instanceof Blob) body = new Uint8Array(await b.arrayBuffer());
    else if (typeof b === 'string') body = new TextEncoder().encode(b);
    await new Promise(r => setTimeout(r, 0)); // deixa a interface repintar antes do trabalho pesado
    const o = handler((opt.method || 'GET').toUpperCase(), u, body);
    const h = new Headers({ 'Content-Type': o.ctype });
    o.headers.forEach(kv => h.set(kv[0], kv[1]));
    return new Response(o.data, { status: o.code, headers: h });
  };

  ready = new Promise((ok, no) => {
    const go = () => { buildUI(); boot().then(ok, no); };
    if (document.readyState == 'loading') document.addEventListener('DOMContentLoaded', go); else go();
  });
  ready.catch(() => {});
})();
