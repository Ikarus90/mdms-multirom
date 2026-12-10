# MDMS — Criador de ROMs multi-jogos para Mega Drive / Genesis

**MDMS** (Mega Drive Multi-ROM Studio) é um programa com interface gráfica (abre no navegador, empacotado como **AppImage**
para Linux) que junta vários jogos de Mega Drive numa só ROM, com um **menu próprio** no estilo do 6-Pak / multirom do KRIKzz:
fundo animado, capas de 80×80 por jogo, música de menu, som de mover/confirmar e animação em cascata ao trocar de jogo.

> English summary: a GUI tool (Linux AppImage + CLI) that builds multi-game Mega Drive/Genesis ROMs using the **SSF mapper**
> (512 KB windows). The 68000 menu is written in C, with background, per-game covers, VGM music/SFX and a cascading cover animation.
> Docs are in Portuguese; code comments are mostly English.

## O que o criador de ROMs faz

| Recurso | Detalhes |
|---|---|
| **Jogos** | Adiciona `.bin .md .gen .smd` (SMD é convertido). Blocos de 512 KB, até **13 blocos** no total e **4 MB por jogo**. Jogos pequenos (potência de 2) são espelhados no bloco. |
| **Capas** | **80×80 px**, 15 cores + transparente (paleta de 9 bits). Aceita PNG/JPG/BMP/GIF/WebP de qualquer tamanho (cortar / caber / esticar, dither opcional). Sem capa, gera uma capa provisória com o nome. |
| **Fundo** | *Padrão repetido* (8/16/32/64 px, rola na diagonal, velocidade ajustável) ou *tela inteira* 320×224 (12 cores, até 848 tiles únicos, “Escurecer” para legibilidade) ou nenhum. |
| **Textos e cores** | Título, “PRESS START”, linhas de ajuda, rodapé; 5 cores (texto, destaque, 2 de pulso, sombra). |
| **Música e sons** | VGM/VGZ (YM2612 + SN76489) tocados por um player 68000 no próprio menu, sem driver Z80. Música com loop, som de mover e de confirmar (silenciam só os canais FM5/FM6 da música enquanto tocam). PAL corrigido. |
| **Animação** | Ao trocar de jogo, os blocos de capa saem e entram **em cascata** (um por vez, 1 coluna de tiles por quadro), como no 6-Pak. |
| **Conversor de imagens** | Mostra como a imagem ficará no Mega Drive, permite **salvar o PNG em uma pasta** e **aplicar direto** como capa de um jogo escolhido ou como fundo do menu, sem salvar no computador. |
| **Pré-visualização** | Renderiza o menu (fundo, capas, textos) na própria interface antes de gerar. |
| **Gerar** | Baixa a ROM (`N_in_1.bin`) e mostra relatório (blocos usados, avisos). Também há **CLI** (`mdms cli`). |
| **Compatibilidade de jogos** | Escritas em `$A130F1` (controle de SRAM, usado por Sonic & Knuckles / Sonic 3) são neutralizadas automaticamente, pois no mapper SSF esse registrador é a janela 0 (o menu). |

## Download

* **Linux (AppImage v5):** em [`releases/linux-v5/`](releases/linux-v5/) (em partes de 8 MB; instruções no `LEIA-ME.md` da pasta).
* **Windows:** gere o pacote com a ação *windows* do GitHub (Actions → windows → Run workflow) ou com `windows\build_portable.ps1`.

## Uso rápido

```sh
chmod +x MDMS-x86_64.AppImage
./MDMS-x86_64.AppImage                      # abre a interface
./MDMS-x86_64.AppImage cli -o saida.bin jogo1.bin jogo2.bin --cover 1=capa.png --bg fundo.png
./MDMS-x86_64.AppImage cli --help
```

Requer Linux x86_64 com glibc ≥ 2.39 (Ubuntu 24.04+, Fedora 40+…). Sem FUSE: `--appimage-extract-and-run`.
Rodando direto do código (Python 3.11+, Pillow, numpy):

```sh
pip install pillow numpy
PYTHONPATH=app python3 -m mdms            # interface
PYTHONPATH=app python3 -m mdms cli --help
```

A ROM gerada funciona em Mega EverDrive e em emuladores com mapper SSF (ex.: BlastEm, com a ROM carregada como SSF pelo cabeçalho
`SEGA SSF`). O BlastEm precisa estar configurado para um modelo sem TMSS (ou com `tmss.md` ao lado do executável).

## Windows

Há uma versão para **Windows 10/11 (64 bits)**, com o mesmo código Python (só o abridor de janela, a saída do console e os
curingas do `cmd` foram adaptados):

* **Pacote portátil** (`MDMS-windows-x64.zip`): extraia e dê dois cliques em `MDMS.bat`. Traz Python, Pillow e numpy embutidos;
  não instala nada. Linha de comando: `mdms-cli.bat`. Detalhes em [windows/LEIA-ME-WINDOWS.txt](windows/LEIA-ME-WINDOWS.txt).
* **Gerar o zip:** rode `windows\build_portable.ps1` num Windows (ou use a ação *windows* do GitHub, que publica o zip como artefato/release).
* **Rodar do código:** com Python instalado, `windows\run_from_source.bat`.

O menu da ROM já vem compilado (`app/mdms/data/menu.bin`); só quem for alterar `menu/menu.c` precisa de Linux (clang m68k).
A versão Windows **ainda não foi testada em uma máquina Windows real** pelo autor desta geração de código; relate problemas.

## Estrutura do repositório

```
app/mdms/        aplicativo Python (gfx, vgmconv, builder, project, preview, server, cli, static/index.html)
app/packaging/   script e arquivos do AppImage (Linux)
windows/         pacote portátil para Windows (scripts .bat/.ps1)
app/tools/       utilitários (ex.: bakefont.py gera a fonte do menu)
menu/            código do menu em C para 68000 + toolchain própria (build.sh, ccfix.py, mklink.py, hazard.py)
harness/         emulador de teste (Musashi + modelo de VDP/mapper/YM/PSG/DMA/TMSS), render e comparação de áudio
docs/            documentação técnica
```

## Desenvolver

```sh
make menu        # recompila menu/menu.c -> app/mdms/data/menu.bin (clang m68k)
git clone https://github.com/kstenerud/Musashi harness/musashi
make test        # ROM sintética -> emulador -> harness/t1.png (imagem do menu)
make appimage APPIMAGETOOL=/caminho/appimagetool
```

Leia [docs/ARQUITETURA.md](docs/ARQUITETURA.md), [docs/FORMATO-ROM.md](docs/FORMATO-ROM.md),
[docs/MENU-ANIMACAO.md](docs/MENU-ANIMACAO.md), [docs/TESTES.md](docs/TESTES.md) e [CONTRIBUTING.md](CONTRIBUTING.md).

## Limitações conhecidas

* Testado em emulador próprio (Musashi + modelo de Mega Drive) e no BlastEm pelo autor; **não validado em hardware real**.
* Jogos com mapper próprio (SSF2, Phantasy Star…) ou dependentes de SRAM não são tratados; SRAM não é suportada.
* PCM/DAC dos VGMs é ignorado; música até ~64 KB testada.
* O compilador LLVM 18 para m68k tem bugs conhecidos; `menu/build.sh` os contorna e **recusa** certos padrões (veja CONTRIBUTING).
* AppImage depende de glibc ≥ 2.39.

## Quer continuar o projeto?

**Fique à vontade.** O projeto é livre (licença MIT): você pode fazer *fork*, corrigir, melhorar e publicar a sua versão, com ou sem
avisar. Pull requests e issues são bem-vindos; o autor original não precisa aprovar nada para você seguir em frente com o seu fork.
Boas frentes para quem quiser pegar: testes em hardware real, suporte a SRAM, ajustar a cascata ao 6-Pak, `MDMS.exe` único para
Windows, app para macOS e novos formatos de capa/fundo. Veja [CONTRIBUTING.md](CONTRIBUTING.md) e os documentos em `docs/`.

## Aviso legal

Este projeto **não inclui nenhuma ROM comercial, BIOS ou áudio da Sega**. Use apenas ROMs que você tem direito de usar
(backups próprios, homebrew, jogos de domínio público). “Sega”, “Mega Drive”, “Genesis” e “Sonic” são marcas dos seus donos;
o projeto não é afiliado a eles. Veja [THIRD_PARTY.md](THIRD_PARTY.md).

Licença: [MIT](LICENSE).
