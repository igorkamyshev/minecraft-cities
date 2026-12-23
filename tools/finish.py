# /// script
# requires-python = ">=3.10,<3.13"
# dependencies = ["amulet-leveldb", "numpy", "shapely"]
# ///
"""Доводит мир от Arnis до готового: полублоки, свои здания, детали, имя.

uv run tools/finish.py <область>     arnis.mcworld -> <область>.mcworld

Целый город в память не влезает, его теми же шагами по окнам доводит city.py.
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


def clock():
    began = time.time()
    return lambda text: print(f"[{time.time() - began:.0f} с] {text}", flush=True)


def work(w, osm, step, names, shift, core=None, workers=10):
    """Все шаги над миром в памяти. core: x0, z0, x1, z1 в блоках мира, детали и проверка пустот считаются только там."""
    shape = (w.blocks.shape[0], w.blocks.shape[2])
    buildings = [(e, a) for e, a in osm.tagged("building") if e["tags"]["building"] not in ("no", "roof")]
    step("мир прочитан")
    label = label_map(buildings, shape)
    outdoors = label == 0
    walk, drive, keep, axes = street_zones(osm, shape)
    pave(w, walk, outdoors)
    N, D, road = smooth(w, outdoors)
    step("полублоки готовы")
    site, replaced = build(w, osm, N, D, road, names, shift)
    D &= ~site.own
    step("свои здания готовы")
    rooms, shops, city = houses(w, osm, site, label, buildings, replaced, road, workers=workers)
    step("типовые дома готовы")
    d = details(w, osm, N, D, road, buildings, label, keep, drive, axes, site.own, replaced, shops, city.gates, core)
    step("детали готовы")
    seal(w)
    orphans(w, city.done)
    errors = check(site)
    step("свои здания проверены")
    lost, found = sweep(w, city.feet, label, road, rooms, full=True, workers=workers, core=core)
    step("типовые дома проверены")
    return {"errors": errors, "rooms": rooms, "lost": lost, "found": found, "city": city, "buildings": buildings, "shops": shops, "details": d.count, "own": site.own}


def name_world(root, name):
    (root / "levelname.txt").write_text(name, "utf-8")
    (root / "level.dat").write_bytes(rename((root / "level.dat").read_bytes(), name))


def main(area):
    step = clock()
    out = ROOT / "out" / area
    frame = Frame(area)
    w = World(out / "arnis.mcworld")
    r = work(w, Osm(out / "osm-fixed.json", frame, w), step, frame.env.get("BUILDINGS", ""), frame.env.get("SHIFT", "0 0 0"))
    if r["errors"]:
        sys.exit("здания не прошли проверку:\n  " + "\n  ".join(r["errors"]))
    rooms, lost, found = r["rooms"], r["lost"], r["found"]
    print(f"типовые дома после деталей: помещений {len(rooms)}, недоступных {len(lost)}; " + ", ".join(f"{k} {v}" for k, v in found.items()))
    if lost:
        print("  недоступны, например:", *lost[:12])
    if len(lost) > len(rooms) / 500 or found["мест у дыры в пустоту"]:
        sys.exit("типовые дома не прошли проверку")
    name_world(w.root, frame.env["WORLD_NAME"])
    n = w.save(out / f"{area}.mcworld")
    step(f"{area}.mcworld: «{frame.env['WORLD_NAME']}», записано {n} записей")


if __name__ == "__main__":
    main(sys.argv[1])
