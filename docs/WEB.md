# Versão web (GitHub Pages)

O site publicado é **estático**: `docs/index.html` (a mesma interface do app), `docs/web.js` e `docs/mdms.zip` (o código Python).
Ao abrir, `web.js` carrega o **Pyodide** (Python em WebAssembly, pela CDN jsDelivr) com Pillow e numpy, extrai `mdms.zip` e passa a
responder às chamadas `fetch('/api/...')` da interface chamando `mdms.webapi.handle()` — o mesmo roteador (`server.Router`) que o
servidor local usa. Nada vai para a rede além do download do Pyodide.

## Publicar (uma vez)

1. No GitHub: **Settings → Pages → Build and deployment → Source: "Deploy from a branch"**, branch `main`, pasta **`/docs`** → Save.
2. Em ~1 minuto o site fica em `https://<usuario>.github.io/mdms-multirom/`.

## Atualizar o site depois de mudar o código

```sh
python3 web/build_web.py docs     # regenera docs/index.html, web.js e mdms.zip
git add docs && git commit -m "Atualiza site" && git push
```

## Diferenças em relação ao app local

* Não há “salvar em pasta”: o PNG convertido e a ROM são **baixados** pelo navegador.
* O trabalho pesado roda na thread da página: gerar ROM e converter imagens grandes pode travar a janela por alguns segundos.
* O projeto fica na memória da aba; recarregar a página zera tudo.
* Sem os áudios de exemplo (veja `docs/AUDIO.md`): envie seus VGMs.
* Primeiro carregamento: ~15 MB (Pyodide + Pillow + numpy), depois em cache.

## Limitações conhecidas

Esta versão foi **testada só com um Pyodide simulado** (a interface, as chamadas e os downloads funcionam; o Python é o mesmo do app local).
O carregamento real do Pyodide pela CDN ainda precisa ser conferido em um navegador. Se falhar, abra o console (F12) e relate o erro.
