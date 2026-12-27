#!/bin/bash
set -euo pipefail
p="$(python -c 'import sys; print(sys.prefix)')"
flags=()
if [ "$1" = xml ]; then flags=(--ro-bind "$PWD/xmlpkg" /xml); fi
ulimit -t 10 -v 262144 -f 2048
exec unshare --user --map-root-user --net --fork -- bwrap --unshare-pid --unshare-uts --unshare-ipc --unshare-user --uid 65534 --gid 65534 --cap-drop ALL --new-session --clearenv --ro-bind /usr /usr --symlink usr/lib /lib --symlink usr/lib64 /lib64 --symlink usr/bin /bin --ro-bind "$p" /runtime --dev /dev --proc /proc --tmpfs /tmp --chdir /tmp "${flags[@]}" --remount-ro / --die-with-parent /runtime/bin/python -I -B -S -c "$2"
