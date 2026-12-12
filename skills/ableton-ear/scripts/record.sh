#!/usr/bin/env bash
set -euo pipefail

# Keep the installed skill unchanged and reuse the recorder across sessions.
scripts="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
src="$scripts/recorder"
arch="$(uname -m)"
digest="$(cat "$src/main.swift" "$src/Info.plist" "$scripts/record.sh" | shasum -a 256 | cut -d ' ' -f 1)"
root="${XDG_CACHE_HOME:-$HOME/Library/Caches}/ableton-ear"
cache="$root/$arch-$digest"
binary="$cache/ableton-ear"

build_help() {
    echo "Recording requires Xcode or Command Line Tools with the macOS 14.2+ SDK. To install the tools, run xcode-select --install." >&2
}

if [[ ! -x "$binary" ]]; then
    if ! command -v swiftc >/dev/null; then
        build_help
        exit 127
    fi
    mkdir -p "$cache"
    temp="$(mktemp "$cache/build.XXXXXXXX")"
    trap 'rm -f "$temp"' EXIT
    swiftc -O -target "$arch-apple-macosx14.2" "$src/main.swift" -o "$temp" \
        -framework CoreAudio -framework AudioToolbox -framework AVFoundation \
        -Xlinker -sectcreate -Xlinker __TEXT -Xlinker __info_plist -Xlinker "$src/Info.plist" || {
        status=$?
        build_help
        exit "$status"
    }
    mv -f "$temp" "$binary"

    # Leave recent builds alone so simultaneous installs can finish launching.
    for dir in "$root/$arch-"*; do
        [[ -d "$dir" && ! -L "$dir" && ${dir##*/} =~ ^$arch-[0-9a-f]{64}$ ]] || continue
        if [[ "$dir" == "$cache" ]]; then
            find "$dir" -maxdepth 1 -type f -name 'build.????????' -mtime +1 -delete || true
            continue
        fi
        # Skip newly created directories while another compiler starts up.
        [[ -n "$(find "$dir" -maxdepth 0 -mtime +1 -print)" ]] || continue
        find "$dir" -maxdepth 1 -type f \( -name ableton-ear -o -name 'build.????????' \) -mtime +1 -delete || true
        rmdir "$dir" 2>/dev/null || true
    done
fi

exec "$binary" "$@"
