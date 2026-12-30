#!/bin/sh
# Run from project root. No writes to route resources or user media.
set -eu
app="$PWD/Local/DerivedData/Build/Products/Debug/TrainSimMac.app/Contents/MacOS/TrainSimMac"
mkdir -p Local/Route100
xcodebuild -project TrainSim.xcodeproj -scheme TrainSimMac -configuration Debug -destination 'platform=macOS' -derivedDataPath Local/DerivedData CODE_SIGNING_ALLOWED=NO build >Local/Route100/build.log 2>&1
for line in JT JO; do
  mkdir -p "Local/Route100/$line/Local/M458"
  (cd "Local/Route100/$line" && M4513_LINE="${line}_FULL" M458_CHECK=1 "$app" >capture.log 2>&1)
done
