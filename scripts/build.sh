#!/usr/bin/env bash
# Использование: scripts/build.sh <область> [prewarm|offline]
# В файле области можно задать массив EXTRA с дополнительными флагами Arnis.
#   prewarm  только скачать данные в cache/
#   offline  собрать мир из cache/ (по умолчанию)
set -euo pipefail
cd "$(dirname "$0")/.."
AREA=${1:?укажите область из areas/, например belgrade-pilot}
STEP=${2:-offline}
source "areas/$AREA.env"
scripts/check-arnis.sh

export ARNIS_CACHE_ROOT=./cache
OUT=out/$AREA
mkdir -p "$ARNIS_CACHE_ROOT" "$OUT"
rm -rf "$OUT/raw" && mkdir "$OUT/raw"

ARGS=(
  --bbox "$BBOX"
  --bedrock --interior --map-preview --christmas off --vanilla-height
  --no-update-check --no-cache-sweep
  --output-dir "$OUT/raw"
  --spawn-lat "$SPAWN_LAT" --spawn-lng "$SPAWN_LNG"
)
ARGS+=(${EXTRA[@]+"${EXTRA[@]}"})
case $STEP in
  prewarm) ARGS+=(--prewarm --save-json-file "$OUT/osm.json") ;;
  offline)
    [[ -f $OUT/osm.json ]] || { echo "Сначала: scripts/build.sh $AREA prewarm" >&2; exit 1; }
    python3 tools/fix_osm.py "$OUT/osm.json" "$OUT/osm-fixed.json"
    ARGS+=(--offline --file "$OUT/osm-fixed.json") ;;
  *) echo "Неизвестный шаг: $STEP" >&2; exit 2 ;;
esac
time bin/arnis-mac-universal "${ARGS[@]}" 2>&1 | tee "$OUT/$STEP.log"

if [[ $STEP == offline ]]; then
  python3 tools/package.py "$OUT"/raw/*.mcworld "$OUT/$AREA.mcworld" "$WORLD_NAME"
  mv "$OUT"/raw/*.png "$OUT/preview.png"
fi
