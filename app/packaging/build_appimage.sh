#!/bin/sh
# Builds MDMS-x86_64.AppImage (needs: python3.13 with Pillow + numpy, appimagetool, and network the first time).
# usage: packaging/build_appimage.sh [path/to/appimagetool]
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="${OUT:-$ROOT/dist}"
AT="${1:-appimagetool}"
PYBIN="$(command -v python3)"
PYVER="$($PYBIN -c 'import sys;print("%d.%d"%sys.version_info[:2])')"
PYLIB="$($PYBIN -c 'import sysconfig;print(sysconfig.get_path("stdlib"))')"
SITE="$($PYBIN -c 'import PIL,os;print(os.path.dirname(os.path.dirname(PIL.__file__)))')"
AD="$OUT/MDMS.AppDir"
rm -rf "$AD"; mkdir -p "$AD/usr/bin" "$AD/usr/lib/python$PYVER/site-packages" "$AD/usr/app"
cp "$(readlink -f "$PYBIN")" "$AD/usr/bin/python3"
# stdlib (no tests/GUI/pip) + the two third-party packages we need
( cd "$PYLIB" && tar cf - --exclude='__pycache__' --exclude='site-packages' --exclude='dist-packages' --exclude='test' --exclude='tests' \
   --exclude='idlelib' --exclude='tkinter' --exclude='turtledemo' --exclude='ensurepip' --exclude='lib2to3' . ) | ( cd "$AD/usr/lib/python$PYVER" && tar xf - )
for p in PIL numpy numpy.libs pillow.libs; do cp -r "$SITE/$p" "$AD/usr/lib/python$PYVER/site-packages/"; done
find "$AD" -name __pycache__ -prune -exec rm -rf {} + ; find "$AD" -type d \( -name tests -o -name test -o -name '*.dist-info' \) -prune -exec rm -rf {} + 2>/dev/null || true
rm -rf "$AD/usr/lib/python$PYVER/site-packages/numpy/f2py" "$AD/usr/lib/python$PYVER/site-packages/numpy/_core/include" 2>/dev/null || true
# non-glibc shared libs needed by the interpreter / stdlib extension modules
for f in "$AD/usr/bin/python3" "$AD"/usr/lib/python$PYVER/lib-dynload/*.so; do
  ldd "$f" 2>/dev/null | awk '/=> \/(usr\/local|opt)/{print $3}' ; done | sort -u | while read l; do cp -L "$l" "$AD/usr/lib/"; done
cp -r "$ROOT/mdms" "$AD/usr/app/"
cp "$ROOT/packaging/mdms.desktop" "$AD/"; cp "$ROOT/packaging/mdms.png" "$AD/mdms.png"
cp "$ROOT/packaging/AppRun" "$AD/AppRun"; chmod +x "$AD/AppRun"
mkdir -p "$OUT"
ARCH=x86_64 "$AT" --appimage-extract-and-run "$AD" "$OUT/MDMS-x86_64.AppImage" 2>&1 | tail -5 || ARCH=x86_64 "$AT" "$AD" "$OUT/MDMS-x86_64.AppImage"
ls -la "$OUT/MDMS-x86_64.AppImage"
