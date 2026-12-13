#!/bin/bash
set -eu
cd "$(dirname "$0")/.."
mkdir -p Local
for target in Mac Pad Phone; do
    destination='generic/platform=iOS Simulator'
    if [ "$target" = Mac ]; then destination='platform=macOS,arch=arm64'; fi
    log="Local/TrainSim$target.log"
    echo "Building TrainSim$target"
    if ! xcodebuild -project TrainSim.xcodeproj -scheme "TrainSim$target" \
        -configuration Debug -destination "$destination" \
        -derivedDataPath Local/DerivedData CODE_SIGNING_ALLOWED=NO build >"$log" 2>&1; then
        tail -40 "$log"
        exit 1
    fi
    grep -E 'warning:|BUILD SUCCEEDED' "$log" || true
done
