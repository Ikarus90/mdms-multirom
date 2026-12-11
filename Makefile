# Atalhos de desenvolvimento
.PHONY: menu harness appimage test clean web
menu:            ## recompila o menu (C -> 68000) e copia menu.bin para o app
	sh menu/build.sh && cp menu/menu.bin app/mdms/data/menu.bin
harness:         ## compila o emulador de teste (precisa de harness/musashi)
	$(MAKE) -C harness
appimage:        ## empacota o AppImage (precisa do appimagetool)
	sh app/packaging/build_appimage.sh $(APPIMAGETOOL)
test: harness    ## ROM sintetica -> emulador -> imagem do menu
	cd harness && python3 mkt1.py 3 && ./harness --rom t1.bin --frames 120 --out t1 && python3 render.py t1 t1.png
clean:
	rm -rf dist; $(MAKE) -C harness clean
web:             ## regenera o site (docs/) da versao no navegador
	python3 web/build_web.py docs
