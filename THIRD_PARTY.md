# Componentes de terceiros

* **Musashi** (emulador 68000, MIT) — usado só no `harness/` de testes; não está incluído, clone de https://github.com/kstenerud/Musashi em `harness/musashi`.
* **Pillow** e **numpy** — dependências do aplicativo (licenças HPND e BSD), empacotadas no AppImage.
* **appimagetool** — usado só para empacotar.
* **LLVM/clang** (backend m68k) — compila o menu.
* **Fonte do menu** — `app/mdms/data/font.bin` foi gerada por `app/tools/bakefont.py` a partir da DejaVu Sans Mono Bold (licença Bitstream Vera/DejaVu, redistribuição livre).
* O formato do mapper SSF e o protocolo de lançamento seguem a documentação pública do mapper SSF (menu multirom do KRIKzz como referência de comportamento); nenhum código desses projetos foi copiado.
* **Presets de áudio “estilo 6-Pak”**: a versão do autor trazia VGMs capturados de uma ROM da Sega. Eles **não** fazem parte deste repositório. Veja `docs/AUDIO.md`.
