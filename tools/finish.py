# /// script
# requires-python = ">=3.10,<3.13"
# dependencies = ["amulet-leveldb", "numpy", "shapely"]
# ///
"""Доводит мир от Arnis до готового: полублоки, свои здания, детали, имя.

uv run tools/finish.py <область>     arnis.mcworld -> <область>.mcworld
"""
import sys
import time

from bedrock import World
from craft import build
from details import details, pave, street_zones
from geo import ROOT, Frame
from houses import houses, label_map, orphans
from osm import Osm
from package import rename
from smooth import seal, smooth
from walk import check, sweep


def main(area):
    began = time.time()

    def step(text):
        print(f"[{time.time() - began:.0f} с] {text}", flush=True)

    out = ROOT / "out" / area
    frame = Frame(area)
    w = World(out / "arnis.mcworld")
    osm = Osm(out / "osm-fixed.json", frame, w)
    shape = (w.blocks.shape[0], w.blocks.shape[2])
    buildings = [(e, a) for e, a in osm.tagged("building") if e["tags"]["building"] not in ("no", "roof")]
    step("мир прочитан")
    label = label_map(buildings, shape)
    outdoors = label == 0
    walk, drive, keep, axes = street_zones(osm, shape)
    pave(w, walk, outdoors)
    N, D, road = smooth(w, outdoors)
    step("полублоки готовы")
    site, replaced = build(w, osm, N, D, road, frame.env.get("BUILDINGS", ""), frame.env.get("SHIFT", "0 0 0"))
    D &= ~site.own
    step("свои здания готовы")
    rooms, shops, city = houses(w, osm, site, label, buildings, replaced, road)
    step("типовые дома готовы")
    details(w, osm, N, D, road, buildings, label, keep, drive, axes, site.own, replaced, shops, city.gates)
    step("детали готовы")
    seal(w)
    orphans(w, city.done)
    if errors := check(site):
        sys.exit("здания не прошли проверку:\n  " + "\n  ".join(errors))
    step("свои здания проверены")
    lost, found = sweep(w, city.feet, label, road, rooms, full=True)
    print(f"типовые дома после деталей: помещений {len(rooms)}, недоступных {len(lost)}; " + ", ".join(f"{k} {v}" for k, v in found.items()))
    if lost:
        print("  недоступны, например:", *lost[:12])
    if len(lost) > len(rooms) / 500 or found["мест у дыры в пустоту"]:
        sys.exit("типовые дома не прошли проверку")
    step("типовые дома проверены")
    name = frame.env["WORLD_NAME"]
    (w.root / "levelname.txt").write_text(name, "utf-8")
    (w.root / "level.dat").write_bytes(rename((w.root / "level.dat").read_bytes(), name))
    n = w.save(out / f"{area}.mcworld")
    step(f"{area}.mcworld: «{name}», записано {n} записей")


if __name__ == "__main__":
    main(sys.argv[1])
