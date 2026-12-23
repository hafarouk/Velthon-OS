#!/bin/sh
# Builds velthon-imwatch (tools/velthon-imwatch.c) against the Wayland input-method-v2 protocol.
# Usage: tools/build-imwatch.sh <output file>. Needs gcc, libwayland-dev and wayland-scanner. Exit 0 when built.
out=$1; d=$(dirname "$0"); t=$(mktemp -d)
curl -fsSL -o "$t/im.xml" https://gitlab.freedesktop.org/wlroots/wlroots/-/raw/0.18/protocol/input-method-unstable-v2.xml \
  && wayland-scanner client-header "$t/im.xml" "$t/input-method-unstable-v2-client-protocol.h" \
  && wayland-scanner private-code "$t/im.xml" "$t/input-method-unstable-v2-protocol.c" \
  && gcc -O2 -s -I"$t" -o "$out" "$d/velthon-imwatch.c" "$t/input-method-unstable-v2-protocol.c" -lwayland-client
r=$?; rm -rf "$t"; exit $r
