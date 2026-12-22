# /// script
# requires-python = ">=3.10"
# dependencies = ["shapely"]
# ///
"""Правит данные OSM перед сборкой: out/<область>/osm.json -> osm-fixed.json.

uv run tools/fix_osm.py <область>
1. Положительный layer без моста это порядок отрисовки на карте, а Arnis поднимает такие
   дорожки и дома в воздух. Убираем его, мосты и тоннели не трогаем.
2. Тонкий участок крепостной стены с building=yes получался домом с окнами и крышей.
   Делаем его глухой каменной стеной высотой WALL.
3. Стены домов выпрямляются вдоль блоков, см. straighten.py.
"""
import json
import math
import sys

from geo import ROOT, Frame
from straighten import straighten

THIN = 3  # метры: участок тоньше не может быть домом
WALL = {"building": "wall", "historic": "citywalls", "height": "6", "colour": "#8a8a84", "material": "stone", "roof:shape": "flat"}


def thickness(way, nodes):
    """Средняя толщина вытянутого контура в метрах: две площади на периметр."""
    p = [nodes[n] for n in way["nodes"]]
    k = math.cos(math.radians(p[0][1]))
    p = [((x - p[0][0]) * 111_320 * k, (y - p[0][1]) * 111_320) for x, y in p]
    pairs = list(zip(p, p[1:]))
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in pairs)) / max(sum(math.dist(a, b) for a, b in pairs), 1)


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
    nodes = {e["id"]: (e["lon"], e["lat"]) for e in data["elements"] if e["type"] == "node"}
    for e in data["elements"]:
        t = e.get("tags", {})
        if e["type"] == "way" and t.get("barrier") == "city_wall" and t.get("building") == "yes" and "name" not in t and all(i in nodes for i in e["nodes"]):
            if thickness(e, nodes) < THIN:
                t |= WALL
                print(f"крепостная стена, а не дом: {e['id']}")
    patch = straighten(data["elements"], Frame(area))
    (out / "osm-fixed.json").write_text(json.dumps(data, ensure_ascii=False))
    (out / "corners.json").write_text(json.dumps(patch))


if __name__ == "__main__":
    main(sys.argv[1])
