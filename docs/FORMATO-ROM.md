# Formato da ROM gerada

```
Bloco 0  (0x000000–0x07FFFF)  menu: vetores + cabeçalho + código 68000 + stub de lançamento + CFG (0x8000) + recursos
Bloco 1…N (512 KB cada)       jogos, um após o outro (cada jogo ocupa ceil(tamanho/512 KB) blocos)
```

* Tamanho total = (1 + blocos usados) × 512 KB no modo *Automático*, ou o tamanho de cartucho escolhido (1, 2, 4, 7, 15 ou 32 MB; o resto é preenchido com `0xFF`). O limite de jogos é `capacidade − 1` bloco (o bloco 0 é o menu); máximo do mapper SSF = 64 blocos (32 MB). **8 blocos (4 MB) por jogo.**
* Capacidades: 4 MB = limite do mapa do Mega Drive padrão; 7 MB = Mega EverDrive X3/X5; 15 MB = X7/Pro (valores divulgados por fabricante/desenvolvedores; confira o manual do seu cartucho).
* Cabeçalho (0x100): `SEGA SSF`, título, região `JUE`, checksum e faixa de ROM (`builder.build_header`). O texto `SEGA SSF` faz
  emuladores como o BlastEm ativarem o mapper SSF.
* Jogos com menos de 512 KB e tamanho potência de 2 podem ser **espelhados** dentro do bloco (opção `mirror_small`), para que
  leituras fora do tamanho original continuem válidas.

## Bloco de configuração (CFG) — `menu/cfg.h`, 272 bytes em 0x8000

| Campo | Significado |
|---|---|
| `magic` = `'MDMS'`, `version`, `ngames`, `flags`, `conf_delay` | identificação e opções (`F_BG`, `F_BGFULL`, `F_MUSIC`, `F_SFXMOVE`, `F_SFXCONF`) |
| `ui_tiles`, `ui_ntiles` | tiles de fonte/moldura (UI) |
| `bg_tiles`, `bg_ntiles`, `bg_w`, `bg_h`, `bg_map`, `bg_pal` | fundo (padrão repetido ou tela inteira) |
| `scroll_x`, `scroll_y` | velocidade do fundo |
| `ui_col[5]` | cores CRAM: texto, destaque, pulso 1, pulso 2, sombra |
| `title`, `press`, `help1`, `help2`, `footer` | textos (40 bytes cada) |
| `music`, `music_loop`, `sfx_move`, `sfx_conf` | endereços dos streams de áudio |
| `games` | endereço da tabela de jogos |

Tabela de jogos (`Game`, 48 bytes cada): `start` (primeiro bloco), `nblk`, endereço dos 100 tiles da capa, endereço da paleta
de 16 palavras CRAM, nome (36 bytes).

## Recursos

| Item | Formato |
|---|---|
| Capa | 80×80 px = 10×10 tiles 4 bpp (3 200 bytes) + paleta de 16 cores 9 bits (índice 0 = transparente) |
| Fundo padrão | tile único repetido (8/16/32/64 px), 12 cores |
| Fundo inteiro | 320×224, mapa 40×28, até 848 tiles únicos (tiles parecidos são fundidos), 12 cores |
| Áudio | stream de escritas YM2612/PSG derivado do VGM (`vgmconv.py`), 1 passo por VBlank (60 Hz; PAL: 6 passos a cada 5 quadros) |

## Protocolo de lançamento (mapper SSF)

O mapper SSF divide o mapa de ROM em 8 janelas de 512 KB. Cada janela *i* é controlada por um registrador de 16 bits em
`$A130F0 + 2i`; gravar `0x8000 | bloco` seleciona o bloco. Ao confirmar um jogo, o menu:

1. desliga interrupções, silencia o Z80/áudio e desliga o vídeo (VDP reg 1);
2. grava em RAM (`$FF0000`) um **stub** curto e salta para ele (o stub roda da RAM porque a janela 0 vai trocar);
3. o stub grava a janela 0 = bloco inicial do jogo, e as janelas 1…7 já foram gravadas antes com `start+1…start+7`;
4. zera as portas de controle, lê SP e PC dos vetores do jogo (agora visíveis em `$000000`) e salta para o reset do jogo.

**Atenção:** como `$A130F1` é a janela 0 no SSF, jogos que escrevem ali (controle de SRAM do Sonic & Knuckles/Sonic 3)
remapeariam o menu por cima do jogo. O construtor troca essas instruções (`move.b #imm/Dn,$A130F1`) por `NOP`
(`builder.patch_sram_ctrl`) e avisa no relatório.
