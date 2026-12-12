# Versões e notas de lançamento

**Use a versão online:** https://ikarus90.github.io/mdms-multirom/ — sempre a mais recente, sem instalar nada.
Seus jogos e imagens ficam no seu computador; nada é enviado a nenhum servidor.

## 6.3 — dither visível e página principal só online
- **Dither funciona de verdade:** antes as cores eram reduzidas à paleta de 9 bits *antes* do pontilhado, então ele não tinha efeito em padrões e degradês. Agora, com dither ligado, a imagem é pontilhada na conversão (vale para fundo, conversor e capas), e a prévia mostra a diferença.
- README principal: removidas as seções de download Linux/Windows; o foco é a versão online.

## 6.2 — aba Fundo
- **16 padrões prontos** (losangos, xadrez, listras diagonais/horizontais/verticais, bolinhas, grade, tijolos, ondas, zigue-zague, anéis, estrelas, degradê vertical e diagonal, esferas sombreadas), com miniaturas e **2 cores editáveis** (+ "cores originais").
- **Rolagem por direção:** parado, lateral (esq./dir.), subindo, descendo e 4 diagonais, com controle de velocidade (no lugar dos números X/Y).
- **Explicação do dither** na própria aba.
- **Corrigido:** tamanho do padrão, escurecer, dither e rolagem não afetavam o padrão padrão nem a prévia. Prévia e ROM agora usam a mesma fonte (`Project.bg_source`).
- **Corrigido (web):** miniaturas dos padrões não carregavam (imagens passam pelo motor Python via `fetch`).
- Página web: mostra o número da versão, pede ao navegador para não guardar cópia antiga e se recarrega sozinha se estiver desatualizada.

## 6.1 — versão web estável
- **Tela de carregamento** que bloqueia o uso até o motor Python, Pillow/numpy e o código do MDMS estarem carregados e passarem num **autoteste** (imagens, ROM e prévia).
- **Corrigido:** a interceptação de `fetch` quebrava os downloads do próprio Pyodide, travando em "Carregando motor Python" (e causando ROMs não carregadas e prévia preta).
- Mensagem de erro com a etapa que falhou e botão "Tentar de novo".

## 6 — abas, prévia animada e cartucho
- Interface em **abas** (Jogos, Fundo, Textos e cores, Música e sons, Conversor, Cartucho e gerar).
- **Prévia animada**: fundo rolando e cascata de capas, como no menu da ROM.
- **Seletor de tamanho do cartucho** (1/2/4/7/15/32 MB ou automático), com verificação do que cabe, preenchimento 0xFF e avisos.
- Primeira **versão web** (Pyodide + GitHub Pages).

## 5
- Neutraliza escritas em `$A130F1` (S&K/Sonic 3), que remapeavam o menu no mapper SSF.
- Conversor: salvar PNG em pasta e aplicar a imagem convertida em um jogo ou no fundo.

## Versões 1–4
- Primeira versão (menu em C, capas 80×80, fundo, música VGM, sons, conversor) e animação em cascata das capas.

---
### Builds antigos (arquivados)
Os pacotes em `linux-v6/` (AppImage) e `windows/` (código Python) são da versão 6 e **não** têm as melhorias 6.1–6.3. Não são mais o caminho recomendado; ficam aqui só como arquivo.
