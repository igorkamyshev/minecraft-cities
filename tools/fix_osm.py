# /// script
# requires-python = ">=3.10"
# dependencies = ["shapely"]
# ///
"""Правит данные OSM перед сборкой: out/<область>/osm.json -> osm-fixed.json.

uv run tools/fix_osm.py <область>
1. Положительный layer без моста это порядок отрисовки на карте, а Arnis поднимает такие
   дорожки и дома в воздух. Убираем его, мосты и тоннели не трогаем.
2. Стены домов выпрямляются вдоль блоков, см. straighten.py.
"""
import json
import sys

from geo import ROOT, Frame
from straighten import straighten


def main(area):
    out = ROOT / "out" / area
    data = json.loads((out / "osm.json").read_text())
    n = 0
    for e in data["elements"]:
        t = e.get("tags", {})
        layer = t.get("layer", "")
        if layer.isdigit() and int(layer) > 0 and not any(k in t for k in ("bridge", "tunnel", "bridge:support")) and t.get("man_made") != "bridge":
            del t["layer"]
            n += 1
    print(f"layer убран у {n} объектов")
    patch = straighten(data["elements"], Frame(area))
    (out / "osm-fixed.json").write_text(json.dumps(data, ensure_ascii=False))
    (out / "corners.json").write_text(json.dumps(patch))


if __name__ == "__main__":
    main(sys.argv[1])
