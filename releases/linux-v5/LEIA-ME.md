# MDMS v5 para Linux (AppImage em partes)

O arquivo foi dividido em partes de 8 MB para caber no repositório. Para montar, o jeito mais fácil é rodar `sh juntar.sh` (junta, confere o hash e dá permissão). Ou manualmente:

```sh
cat MDMS-x86_64.AppImage.parte* > MDMS-x86_64.AppImage
sha256sum -c SHA256SUMS --ignore-missing     # conferência (opcional)
chmod +x MDMS-x86_64.AppImage
./MDMS-x86_64.AppImage
```

Requer Linux x86_64 com glibc ≥ 2.39 (Ubuntu 24.04+, Fedora 40+…). Sem FUSE: `./MDMS-x86_64.AppImage --appimage-extract-and-run`.
Esta compilação foi gerada a partir do código deste repositório e **não inclui** os áudios de exemplo "estilo 6-Pak" (veja `docs/AUDIO.md`).
