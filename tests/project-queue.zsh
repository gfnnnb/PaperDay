#!/bin/zsh
set -eu
setopt extendedglob
cd "$(dirname "$0")/.."
build=$(mktemp -d)
trap 'rm -f "$build/ProjectQueueTests"; rmdir "$build"' EXIT
swiftc -swift-version 5 -target arm64-apple-macosx14.0 src/Native/*.swift~src/Native/main.swift tests/ProjectQueueTests.swift -o "$build/ProjectQueueTests"
"$build/ProjectQueueTests"
