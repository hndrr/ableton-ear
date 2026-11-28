#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p build
swiftc -O -target "$(uname -m)-apple-macosx14.2" src/main.swift -o build/ableton-ear \
    -framework CoreAudio -framework AudioToolbox -framework AVFoundation \
    -Xlinker -sectcreate -Xlinker __TEXT -Xlinker __info_plist -Xlinker src/Info.plist
echo "Built $(pwd)/build/ableton-ear"
