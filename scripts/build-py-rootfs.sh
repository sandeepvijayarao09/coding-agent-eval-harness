#!/usr/bin/env bash
# Build a read-only cellblock rootfs that contains busybox + the host's CPython 3.12
# and the shared libraries it (and its extension modules) link against.
# Run as root inside the Linux VM (or CI runner):
#   sudo bash scripts/build-py-rootfs.sh [dest]
set -euo pipefail
DEST=${1:-/var/lib/cellblock/rootfs-py}
PY=$(readlink -f "$(command -v python3)")
PYVER=$("$PY" -c 'import sys; print(f"{sys.version_info[0]}.{sys.version_info[1]}")')
STDLIB=/usr/lib/python$PYVER

rm -rf "$DEST"
mkdir -p "$DEST"/{bin,etc,proc,dev,tmp,usr/bin,usr/lib}

cp /bin/busybox "$DEST/bin/busybox"   # busybox-static
for app in $("$DEST/bin/busybox" --list); do
  [ "$app" = busybox ] || ln -sf busybox "$DEST/bin/$app"
done

cp "$PY" "$DEST/usr/bin/python3"
# Stdlib without the test suite, idle and tkinter (not needed to grade code).
tar -C / --exclude="python$PYVER/test" --exclude="python$PYVER/idlelib" \
    --exclude="python$PYVER/tkinter" --exclude="__pycache__" --exclude="python$PYVER/ensurepip" \
    -cf - "${STDLIB#/}" | tar -C "$DEST" -xf -

copy_deps() {
  ldd "$1" 2>/dev/null | awk '/=>/ {print $3} /^\t\/lib/ {print $1}' | while read -r lib; do
    [ -n "$lib" ] && [ -e "$lib" ] || continue
    mkdir -p "$DEST$(dirname "$lib")"
    cp --update=none -L "$lib" "$DEST$lib"
  done
}
copy_deps "$PY"
for so in "$STDLIB"/lib-dynload/*.so; do copy_deps "$so"; done
# ld.so is referenced through /lib -> usr/lib on Ubuntu; keep both paths valid.
for l in /lib/ld-linux-*.so.* /lib64/ld-linux-*.so.*; do
  [ -e "$l" ] || continue
  mkdir -p "$DEST$(dirname "$l")"
  cp --update=none -L "$l" "$DEST$l"
done

# Precompile the stdlib so sandboxed runs never try to write .pyc files.
"$PY" -m compileall -q -j 0 "$DEST$STDLIB" >/dev/null 2>&1 || true

echo "sandbox:x:1000:1000:sandbox:/tmp:/bin/sh" > "$DEST/etc/passwd"
echo "sandbox:x:1000:" > "$DEST/etc/group"
echo "rootfs ready at $DEST ($(du -sh "$DEST" | cut -f1)), python $PYVER"
