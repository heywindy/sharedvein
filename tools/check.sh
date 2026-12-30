#!/bin/sh
# Everything that must pass before a commit. CI runs the same file.
set -eu
cd "$(dirname "$0")/.."
blood check </dev/null
blood test </dev/null
blood lint </dev/null
mkdir -p build
blood build sharedvein.main --release -o build/sharedvein </dev/null
python3 bench/e2e.py build/sharedvein
