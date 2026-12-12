#!/usr/bin/env bash
set -euo pipefail

# Keep the installed skill unchanged and reuse the recorder across sessions.
scripts="$(cd "$(dirname "$0")" && pwd)"
src="$scripts/recorder"
arch="$(uname -m)"
digest="$(cat "$src/main.swift" "$src/Info.plist" "$scripts/record.sh" | shasum -a 256 | cut -d ' ' -f 1)"
cache="${XDG_CACHE_HOME:-$HOME/Library/Caches}/ableton-ear/$arch-$digest"
binary="$cache/ableton-ear"

if [[ ! -x "$binary" ]]; then
    mkdir -p "$cache"
    temp="$(mktemp "$cache/build.XXXXXXXX")"
    trap 'rm -f "$temp"' EXIT
    swiftc -O -target "$arch-apple-macosx14.2" "$src/main.swift" -o "$temp" \
        -framework CoreAudio -framework AudioToolbox -framework AVFoundation \
        -Xlinker -sectcreate -Xlinker __TEXT -Xlinker __info_plist -Xlinker "$src/Info.plist"
    mv -f "$temp" "$binary"
fi

exec "$binary" "$@"
