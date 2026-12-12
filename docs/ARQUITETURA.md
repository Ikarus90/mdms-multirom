# Arquitetura

```
 imagens/ROMs/VGMs ──► app/mdms (Python) ──► ROM .bin
                         │  gfx.py        conversão de capas/fundos (quantização 9 bits, tiles 4bpp)
                         │  vgmconv.py    VGM -> stream YM2612/PSG por VBlank
                         │  builder.py    layout da ROM, cabeçalho, CFG, recursos, patch de $A130F1
                         │  project.py    estado editável (jogos, textos, cores, áudio)
                         │  preview.py    prévia do menu na interface
                         │  server.py     servidor HTTP local (stdlib) + API da interface
                         │  cli.py        linha de comando
                         └  static/index.html   interface (HTML/JS único)
 menu/menu.c ──► clang m68k ──► ccfix.py ──► mklink.py ──► menu.bin ──► app/mdms/data/menu.bin
```

## Aplicativo (`app/mdms`)

* **Servidor local**: `python -m mdms` sobe um `ThreadingHTTPServer` em `127.0.0.1`, abre o navegador e se encerra ~20 s depois que a
  página para de enviar `ping`. Endpoints principais: `/api/state`, `/api/game`, `/api/bg`, `/api/settings`, `/api/convert`,
  `/api/img/{bg,ui,info}.png` e `/api/img/cover/N.png` (camadas da prévia animada), `/api/save_file` (salva o PNG do conversor numa pasta), `/api/build`, `/api/rom`, `/api/save`.
* **Conversor de imagens**: usa as mesmas funções que a geração da ROM (`gfx.convert_cover` / `convert_background`), então a
  prévia é exatamente o que vai para o Mega Drive. A interface pode aplicar o resultado a um jogo (`cvapply`) ou ao fundo
  (`cvapplybg`) sem gravar em disco.
* **Prévia animada** (`static/index.html`, objeto `PV`): o backend entrega camadas (fundo, UI, nome/contador, capas) e a página as compõe num `<canvas>` a 60 fps, com a mesma cascata do `menu.c` (`XSLOT/ORD/EXITC/ENTERC/STAG`) e a rolagem do fundo (`bgx += scroll_x`, deslocamento `>>4`).
* **Builder**: coloca os jogos em blocos de 512 KB, empacota recursos após o CFG, escreve a tabela de jogos e o cabeçalho.

## Menu (`menu/menu.c`)

Código C freestanding para 68000, executado da janela 0 do mapper.

* **Vídeo**: H40 (320×224). Plano A (0xC000, 64 colunas) = capas, textos e moldura; plano B (0xE000) = fundo com rolagem
  diagonal; tabela de sprites em 0xB000 (anel lateral/seletor); hscroll em 0xB800 no modo por células de 8 linhas — **cada
  entrada ocupa 32 bytes**, não 4 (`reg 15 = 32`; erro clássico). CRAM: linha 0 = fundo/UI, linhas 1–3 = três capas.
* **Cascata de capas**: 3 buffers de tiles rotativos em VRAM, cada um com linha de paleta fixa; movimento baseado no contador de
  VBlank (não em contagem de quadros, para não pular se um quadro atrasar); no máximo um movimento pendente é guardado; com 4+ jogos
  a capa que vai entrar é pré-carregada em fatias. Veja [MENU-ANIMACAO.md](MENU-ANIMACAO.md).
* **Áudio**: player no VBlank que escreve nos registradores YM2612/PSG; o efeito de mover usa FM5/FM6 e o player mantém um
  *shadow* dos registradores para restaurar a música depois.
* **Entrada**: D-pad (esquerda/direita/cima/baixo para navegar), START/A/B/C confirma.

## Toolchain própria do menu

O backend m68k do LLVM 18 é usado só como compilador. O resto é nosso:

* `ccfix.py` — corrige sequências em que o LLVM sobrescreve o CCR entre o teste e o desvio.
* `mklink.py` — linkeditor mínimo (relocações, seção `.stub` copiada para a RAM, símbolos).
* `hazard.py` — varre o binário final (via `harness/dasm`) procurando o padrão perigoso restante.
* `build.sh` — encadeia tudo e **recusa** `Scc`, `btst Dn`, `subx`, `addx` (miscompilados). Use tabelas, `if/else` e o macro
  `REPEAT(n)`; evite laços `while(n--)` com `u16` e multiplicações (`__mulsi3` é lento).
