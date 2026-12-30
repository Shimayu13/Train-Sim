#!/bin/sh
# Both apps use this phase after SwiftPM copies TrainSimGraphics, before signing.
set -eu
base="$SRCROOT/Packages/TrainSimKit/Sources/TrainSimGraphics/Resources/OfunaTraffic.bin"
private="$SRCROOT/Local/M3/Passing/E257-E259"
raw="$private/OfunaTraffic.bin"
finished="$private/Furnished.bin"
source="$base"
if [ -f "$raw" ]; then
    source="$raw"
    if [ -f "$finished" ] && ! [ "$raw" -nt "$finished" ] &&
       [ "$(stat -f %z "$raw")" = "$(stat -f %z "$finished")" ]; then
        source="$finished"
    else
        echo "warning: Refresh express materials with Tools/m3_express_finish.py"
    fi
else
    echo "warning: Local express pack absent, using standard rolling stock"
fi

bundle="$TARGET_BUILD_DIR/$UNLOCALIZED_RESOURCES_FOLDER_PATH/TrainSimKit_TrainSimGraphics.bundle"
case "$PLATFORM_NAME" in
    macosx) bundle="$bundle/Contents/Resources" ;;
esac
dest="$bundle/OfunaTraffic.bin"
[ -d "$bundle" ] || { echo "error: Missing graphics bundle $bundle"; exit 1; }
[ "$(head -c 4 "$source")" = M3V1 ] || { echo "error: Invalid traffic pack: $source"; exit 1; }
if ! cmp -s "$source" "$dest"; then
    tmp=$(mktemp "$bundle/.traffic.XXXXXX")
    trap 'rm -f "$tmp"' EXIT
    cp -c "$source" "$tmp" || cp "$source" "$tmp"
    chmod 644 "$tmp"
    cmp "$source" "$tmp"
    mv -f "$tmp" "$dest"
    trap - EXIT
fi
echo "TrainSim traffic: $source ($(stat -f %z "$dest") bytes)"

# Replace only copies in the app. SwiftPM and the generation tools keep their raw inputs.
/usr/bin/python3 "$SRCROOT/Tools/bundle_routes.py" "$(dirname "$base")" "$bundle"
