# Animação de troca de capas (modelo: 6-Pak)

Estudada rodando uma ROM 6-Pak no emulador de teste (para isso o harness ganhou DMA 68k→VDP) e reproduzida de forma original.

## Como o 6-Pak faz
* As capas são **tiles do plano A** (blocos de 10×10 tiles), sem sprites e sem rolagem por capa.
* Move **um bloco por vez**, reescrevendo a nametable com **1 coluna de tiles (8 px) por quadro**, em cascata.
* Passo entre posições: 13 colunas; cada bloco anda 13 quadros.
* Direita: o bloco da direita sai → o central ocupa o lugar dele → o da esquerda vai ao centro → um bloco novo entra pela esquerda.
  Esquerda é o espelho.
* Durante a animação o título some; “PRESS START” volta depois.
* Fundo (plano B): hscroll por linha e HInt.

## Como o MDMS faz (`menu.c`)
* Posições X das 3 capas visíveis: `XSLOT = {4, 15, 26}` colunas; ordem de saída/entrada em tabelas `ORD`, `EXITC`, `ENTERC`.
* Atraso entre blocos `STAG = 7` quadros; a animação inteira dura ~35 quadros (o original, ~52).
* Funções: `draw_cover_cols` (desenha colunas de uma capa), `load_cover_buf`, `draw_title`, `show_game`, `anim_begin(dir)`,
  `req_move`, `preload_slice`, `anim_step`.
* O laço principal chama `anim_step()` a cada VBlank; se houver pedido pendente, inicia outro movimento ao terminar.
* Mapeamento: direita/baixo = `req_move(0)`, esquerda/cima = `req_move(1)`.

![quadros](animacao_cascata_quadros.png)
