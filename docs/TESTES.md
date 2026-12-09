# Testes

Não há hardware nos testes automáticos; o `harness/` modela o necessário para o menu rodar:

* 68000 via **Musashi**, mapa de memória do Mega Drive, mapper SSF (janelas e `$A130F1`), RAM, registradores de E/S e controles;
* **VDP** (VRAM/CRAM/VSRAM, registradores, DMA 68k→VRAM/CRAM/VSRAM e fill, VBlank/HInt), **YM2612/PSG** gravando todas as escritas;
* TMSS opcional (`TMSS=1`: o registrador de versão indica TMSS e o harness avisa se o VDP for acessado antes do desbloqueio);
* amostragem de PC (`PROF=<quadro>`) para achar pontos lentos.

```sh
git clone https://github.com/kstenerud/Musashi harness/musashi
make -C harness
cd harness
python3 mkt1.py 3                                  # ROM sintética com 3 jogos falsos (t1.bin)
./harness --rom t1.bin --frames 120 --out t1       # roda e grava t1.{vram,cram,vsram,ev,ym,psg,regs,final}
python3 render.py t1 t1.png                        # renderiza o quadro final (planos A/B, hscroll por célula, sprites)
./harness --rom t1.bin --frames 400 --out t2 --press 60:R:2 --press 200:S:2   # simula botões F:BOTÕES:DURAÇÃO
python3 cmpmus.py t1 270 musica.vgm                # compara escritas YM/PSG com o esperado do VGM
```

Botões: `U D L R A B C S` (S = START). Variável `NOBG=1` no render oculta o fundo.

## Verificações feitas
* Menu renderiza (fundo, capas, anel, textos); navega com *wrap*; 1/2/3/6/13 jogos; fundo de tela inteira; cores/textos editáveis.
* Lançamento: janelas recebem `start…start+7`; PC/SP vêm dos vetores do jogo; jogos que escrevem em `$A130F1` não remapeiam o menu.
* Áudio: escritas YM2612/PSG idênticas ao stream esperado; o efeito de mover não deixa divergência nos canais reservados.
* Animação em cascata: sequência de quadros conferida por renderização.

## Ainda não verificado
Hardware real; PCM/DAC; VGMs maiores que ~64 KB; jogos com mapper ou SRAM próprios.
