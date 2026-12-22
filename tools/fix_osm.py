"""Правит данные OSM перед сборкой.

python3 tools/fix_osm.py <osm.json> <osm-fixed.json>
Положительный layer без моста это порядок отрисовки на карте, а Arnis поднимает такие
дорожки и дома в воздух. Убираем его, мосты и тоннели не трогаем.
"""
import json
import sys


def main(src, dst):
    data = json.load(open(src))
    n = 0
    for e in data["elements"]:
        t = e.get("tags", {})
        layer = t.get("layer", "")
        if layer.isdigit() and int(layer) > 0 and not any(k in t for k in ("bridge", "tunnel", "bridge:support")) and t.get("man_made") != "bridge":
            del t["layer"]
            n += 1
    json.dump(data, open(dst, "w"), ensure_ascii=False)
    print(f"layer убран у {n} объектов")


if __name__ == "__main__":
    main(*sys.argv[1:3])
