# /// script
# requires-python = ">=3.10,<3.13"
# dependencies = ["amulet-leveldb", "numpy", "shapely"]
# ///
"""Доводит мир от Arnis до готового: полублоки, свои здания, детали, имя.

uv run tools/finish.py <область>     arnis.mcworld -> <область>.mcworld
"""
import sys

from shapely.ops import unary_union

from bedrock import World
from craft import build
from details import details, pave, street_zones
from geo import ROOT, Frame
from osm import Osm, raster
from package import rename
from smooth import smooth
from walk import check


def main(area):
    out = ROOT / "out" / area
    frame = Frame(area)
    w = World(out / "arnis.mcworld")
    osm = Osm(out / "osm-fixed.json", frame, w)
    shape = (w.blocks.shape[0], w.blocks.shape[2])
    buildings = [(e, a) for e, a in osm.tagged("building") if e["tags"]["building"] not in ("no", "roof")]
    outdoors = ~raster(unary_union([a.buffer(0.6) for _, a in buildings]), shape)
    walk, drive, keep, axes = street_zones(osm, shape)
    pave(w, walk, outdoors)
    N, D, road = smooth(w, outdoors)
    site, replaced = build(w, osm, N, D, road, frame.env.get("BUILDINGS", "").strip('"'))
    D &= ~site.own
    details(w, osm, N, D, road, buildings, keep, drive, axes, site.own, replaced)
    if errors := check(site):
        sys.exit("здания не прошли проверку:\n  " + "\n  ".join(errors))
    name = frame.env["WORLD_NAME"]
    (w.root / "levelname.txt").write_text(name, "utf-8")
    (w.root / "level.dat").write_bytes(rename((w.root / "level.dat").read_bytes(), name))
    n = w.save(out / f"{area}.mcworld")
    print(f"{area}.mcworld: «{name}», записано {n} записей")


if __name__ == "__main__":
    main(sys.argv[1])
