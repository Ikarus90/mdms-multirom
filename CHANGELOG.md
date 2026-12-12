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
