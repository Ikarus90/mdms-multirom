# Changelog

## 6 (web + abas)
* Interface em **abas** (Jogos, Fundo, Textos e cores, Música e sons, Conversor, Cartucho e gerar).
* Prévia **animada**: fundo rolando e cascata de capas, igual ao menu da ROM (camadas servidas pelo backend, composição em canvas).
* **Seletor de tamanho do cartucho** (1/2/4/7/15/32 MB ou automático) com verificação do que cabe, preenchimento 0xFF e avisos.
* Versão **web** (Pyodide + GitHub Pages) e roteador independente do HTTP (`server.Router`, `mdms.webapi`).


## 5
* Neutraliza escritas em `$A130F1` dos jogos (S&K/Sonic 3), que remapeavam o menu no mapper SSF.
* Conversor: salvar PNG em pasta e aplicar a imagem convertida em um jogo ou no fundo, sem salvar no PC.
* Empacotamento corrigido (a interface do v4 estava desatualizada).
## 4
* Animação em cascata das capas, modelada no 6-Pak (baseada no tempo do VBlank).
## 3
* Rolagem de fundo corrigida (hscroll por célula tem passo de 32 bytes).
## 1–2
* Primeira versão: GUI AppImage, menu em C, capas 80×80, fundo, música VGM, sons, conversor.

## 6.1 (web: tela de carregamento)
- Versão web: tela de carregamento bloqueante; o programa só abre depois de baixar o motor, carregar o código e passar num autoteste (imagens, ROM e prévia).
- Corrigido: a interceptação de `fetch` quebrava os downloads do próprio Pyodide (chamados com objeto URL), travando em "Carregando motor Python".
- Mensagem de erro com a etapa que falhou e botão "Tentar de novo"; cache-busting de `web.js` e `mdms.zip`.

## 6.2 (aba Fundo)
- 16 padrões prontos (losangos, xadrez, listras, bolinhas, grade, tijolos, ondas, zigue-zague, anéis, estrelas, degradês, esferas) com 2 cores editáveis.
- Rolagem por direção (parado, lateral, subindo, descendo, diagonais) + velocidade, no lugar dos números X/Y.
- Corrigido: tamanho, escurecer, dither e rolagem não afetavam o padrão padrão nem a prévia; agora prévia e ROM usam a mesma fonte (`Project.bg_source`).
- Explicação do dither na interface.

## 6.3
- Dither de verdade: não reduz mais à paleta de 9 bits antes de pontilhar (fundo, conversor e capas).
- README principal só com a versão online. Notas completas em `releases/README.md`.
