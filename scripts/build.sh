#!/usr/bin/env bash
# Использование: scripts/build.sh <область> [prewarm|offline|arnis]
#   prewarm  только скачать данные в cache/
#   offline  собрать мир из cache/ и доделать его: полублоки, детали, имя (по умолчанию)
#   arnis    то же без доделки: только arnis.mcworld
# Область с WINDOWS=1 слишком большая для памяти, её доделывает по окнам tools/city.py.
# В файле области можно задать массив EXTRA с дополнительными флагами Arnis.
set -euo pipefail
cd "$(dirname "$0")/.."
AREA=${1:?укажите область из areas/, например belgrade-pilot}
STEP=${2:-offline}
source "areas/$AREA.env"
scripts/check-arnis.sh

export ARNIS_CACHE_ROOT=./cache
export PYTHONHASHSEED=0  # иначе при каждой сборке в части домов другие комнаты
OUT=out/$AREA
mkdir -p "$ARNIS_CACHE_ROOT" "$OUT"
rm -rf "$OUT/raw" && mkdir "$OUT/raw"

ARGS=(
  --polygon "$(python3 tools/geo.py "$AREA" polygon)" --rotation "${ROTATION:-0}"
  --bedrock --interior --map-preview --christmas off --vanilla-height
  --no-update-check --no-cache-sweep
  --output-dir "$OUT/raw"
  --spawn-lat "$SPAWN_LAT" --spawn-lng "$SPAWN_LNG"
)
ARGS+=(${EXTRA[@]+"${EXTRA[@]}"})
case $STEP in
  prewarm) ARGS+=(--prewarm --save-json-file "$OUT/osm.json") ;;
  offline|arnis)
    [[ -f $OUT/osm.json ]] || { echo "Сначала: scripts/build.sh $AREA prewarm" >&2; exit 1; }
    uv run -q tools/fix_osm.py "$AREA"
    ARGS+=(--offline --file "$OUT/osm-fixed.json") ;;
  *) echo "Неизвестный шаг: $STEP" >&2; exit 2 ;;
esac
time bin/arnis-mac-universal "${ARGS[@]}" 2>&1 | tee "$OUT/$STEP.log"

[[ $STEP == prewarm ]] && exit
mv "$OUT"/raw/*.mcworld "$OUT/arnis.mcworld"
mv "$OUT"/raw/*.png "$OUT/preview.png"
[[ $STEP == arnis ]] && exit
if [[ -n ${WINDOWS:-} ]]; then
  uv run -q tools/city.py "$AREA"
else
  uv run -q tools/finish.py "$AREA"
fi
