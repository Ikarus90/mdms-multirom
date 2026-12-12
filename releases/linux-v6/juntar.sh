#!/bin/sh
# Junta as partes em MDMS-x86_64.AppImage, confere o hash e deixa executável.
set -e
cd "$(dirname "$0")"
cat MDMS-x86_64.AppImage.parte* > MDMS-x86_64.AppImage
want=$(awk '/ MDMS-x86_64.AppImage$/{print $1}' SHA256SUMS)
got=$(sha256sum MDMS-x86_64.AppImage | awk '{print $1}')
[ "$want" = "$got" ] && echo "Hash OK" || { echo "ERRO: hash diferente, baixe as partes de novo"; exit 1; }
chmod +x MDMS-x86_64.AppImage
echo "Pronto: ./MDMS-x86_64.AppImage"
