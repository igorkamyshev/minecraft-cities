# /// script
# requires-python = ">=3.10,<3.13"
# dependencies = ["amulet-leveldb", "numpy", "pillow", "shapely"]
# ///
"""Сверяет собранный мир с исходными данными OSM.

uv run tools/verify.py belgrade-pilot
"""
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import LineString, MultiPolygon, Polygon
from shapely.ops import polygonize, unary_union

sys.path.insert(0, str(Path(__file__).parent))
from bedrock import MIN_Y, World  # noqa: E402

ROOT = Path(__file__).parent.parent
VEG = re.compile(r"leaves|_log$|_wood$|grass$|fern|flower|azalea|bush|tulip|poppy|dandelion|daisy|bluet|orchid|allium"
                 r"|vine|mushroom$|sapling|snow_layer|petals|cornflower|lilac|peony|leaf_litter|carpet$|rose|web|light_block")
NOT_GROUND = re.compile(r"air$|water|seagrass|kelp|sea_pickle|lantern|fence|wall$|bars|chain|_pane|torch|banner|button"
                        r"|pressure|rail|door|end_rod|campfire|candle|lever|sign|hook|pot$|skull|head$")
CARRIAGEWAY = re.compile(r"^(gray_concrete_powder|cyan_terracotta|white_concrete|yellow_concrete|cobblestone)$")
FOOTWAY = re.compile(CARRIAGEWAY.pattern + r"|^(smooth_stone|polished_andesite|stone_bricks|stone|gravel|andesite|light_gray_concrete"
                     r"|red_terracotta|red_concrete|dirt|grass_path|brick_block)$|stairs$")
ROOFLIKE = re.compile(r"slab$|stairs$")
WALK = {"footway", "path", "pedestrian", "steps", "cycleway"}


def load(area):
    env = dict(re.findall(r"^(\w+)=(.+)$", (ROOT / f"areas/{area}.env").read_text(), re.M))
    s, w, n, e = map(float, env["BBOX"].split(","))
    return env, (s, w, n, e)


class Osm:
    def __init__(self, path, bbox, size):
        self.s, self.w, self.n, self.e = bbox
        self.X, self.Z = size
        els = json.loads(path.read_text())["elements"]
        self.nodes = {x["id"]: self.xz(x["lat"], x["lon"]) for x in els if x["type"] == "node"}
        self.point_tags = [(x["id"], x["tags"]) for x in els if x["type"] == "node" and x.get("tags")]
        self.ways = {x["id"]: x for x in els if x["type"] == "way"}
        self.rels = [x for x in els if x["type"] == "relation"]

    def xz(self, lat, lon):
        return ((lon - self.w) / (self.e - self.w) * self.X, (self.n - lat) / (self.n - self.s) * self.Z)

    def line(self, way):
        return [self.nodes[i] for i in way["nodes"] if i in self.nodes]

    def area(self, el):
        """Полигон в блоках для пути или мультиполигона."""
        if el["type"] == "way":
            p = self.line(el)
            return Polygon(p).buffer(0) if len(p) > 3 and p[0] == p[-1] else None
        rings = {"outer": [], "inner": []}
        for m in el.get("members", []):
            if m["type"] == "way" and m["ref"] in self.ways:
                p = self.line(self.ways[m["ref"]])
                if len(p) > 1:
                    rings["inner" if m.get("role") == "inner" else "outer"].append(LineString(p))
        a = unary_union(list(polygonize(unary_union(rings["outer"])))) if rings["outer"] else None
        if a and rings["inner"]:
            a = a.difference(unary_union(list(polygonize(unary_union(rings["inner"])))))
        return a or None

    def tagged(self, key):
        members = set()
        for r in self.rels:
            if key in r.get("tags", {}) and (a := self.area(r)):
                members |= {m["ref"] for m in r["members"]}
                yield r, a
        for w in self.ways.values():
            if key in w.get("tags", {}) and w["id"] not in members and (a := self.area(w)):
                yield w, a


def raster(geom, shape):
    """Маска блоков, чей центр лежит внутри геометрии."""
    out = np.zeros(shape, bool)
    if geom is None or geom.is_empty:
        return out
    x0, z0, x1, z1 = (int(math.floor(v)) for v in geom.bounds)
    x0, z0, x1, z1 = max(x0, 0), max(z0, 0), min(x1 + 1, shape[0] - 1), min(z1 + 1, shape[1] - 1)
    if x0 > x1 or z0 > z1:
        return out
    gx, gz = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(z0, z1 + 1) + 0.5, indexing="ij")
    out[x0 : x1 + 1, z0 : z1 + 1] = shapely.contains_xy(geom, gx, gz)
    return out


def components(mask):
    """Связные области маски (4-связность): массив меток и размеры."""
    label = np.zeros(mask.shape, np.int32)
    sizes = [0]
    for sx, sz in zip(*np.nonzero(mask)):
        if label[sx, sz]:
            continue
        k, stack, n = len(sizes), [(sx, sz)], 0
        label[sx, sz] = k
        while stack:
            x, z = stack.pop()
            n += 1
            for a, b in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
                if 0 <= a < mask.shape[0] and 0 <= b < mask.shape[1] and mask[a, b] and not label[a, b]:
                    label[a, b] = k
                    stack.append((a, b))
        sizes.append(n)
    return label, sizes


PASS = re.compile(r"^air$|carpet$|_door$|^wooden_door$|light_block|torch|banner|button|pressure|sign$|short_grass|tall_grass"
                  r"|^fern|snow_layer|ladder|tulip|poppy|dandelion|petals|leaf_litter|^web$|vine|candle|hook|item_frame|rail$|frame$")


def walk_check(w, rows, shape):
    """Проходит по домам пешком от улицы: шаг вверх на блок, вниз до трёх, двери открыты, лестницы и стремянки."""
    ok = w.ids(lambda n: bool(PASS.search(n)) and "iron_door" not in n)
    ladder = w.ids(lambda n: n == "ladder")
    nostand = w.ids(lambda n: bool(re.search(r"fence|_wall$|^wall|iron_bars|_pane$|lava|water", n)))
    total = ground = multi = upper = every = 0
    shut = []
    for e, a, *_ in rows:
        x0, z0, x1, z1 = (int(v) for v in a.bounds)
        x0, z0, x1, z1 = max(x0 - 4, 0), max(z0 - 4, 0), min(x1 + 5, shape[0]), min(z1 + 5, shape[1])
        sub = w.blocks[x0:x1, :150, z0:z1]
        free, lad = ok[sub], ladder[sub]
        stand = np.zeros_like(free)
        stand[:, 1:-1] = free[:, 1:-1] & free[:, 2:] & ((~free[:, :-2] & ~nostand[sub[:, :-2]]) | lad[:, 1:-1] | lad[:, :-2])
        stand[:, :3] = False
        roofed = np.cumsum(~free[:, ::-1], axis=1)[:, ::-1] > 0
        inner = raster(a.buffer(-1), shape)[x0:x1, z0:z1]
        outer = ~raster(a.buffer(1.5), shape)[x0:x1, z0:z1]
        inside = stand & roofed & inner[:, None, :]
        if not inside.any():
            continue
        first = np.where(stand.any(axis=1), np.argmax(stand, axis=1), -1)
        seen = np.zeros_like(stand)
        stack = [(x, first[x, z], z) for x, z in zip(*np.nonzero(outer & (first > 0)))]
        for c in stack:
            seen[c] = True
        X, Y, Z = stand.shape
        while stack:
            x, y, z = stack.pop()
            nxt = []
            if lad[x, y, z] or lad[x, y - 1, z]:
                nxt += [(x, y + 1, z), (x, y - 1, z)]
            for a2, b2 in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
                if not (0 <= a2 < X and 0 <= b2 < Z):
                    continue
                if stand[a2, y, b2]:
                    nxt.append((a2, y, b2))
                    continue
                if y + 2 < Y and free[x, y + 2, z] and stand[a2, y + 1, b2]:
                    nxt.append((a2, y + 1, b2))
                if free[a2, y, b2] and free[a2, y + 1, b2]:
                    for d in (1, 2, 3):
                        if y - d > 0 and stand[a2, y - d, b2]:
                            nxt.append((a2, y - d, b2))
                            break
            for c in nxt:
                if 0 < c[1] < Y and stand[c] and not seen[c]:
                    seen[c] = True
                    stack.append(c)
        per = inside.sum(axis=(0, 2))
        # мебель даёт мелкие «уровни», этажом считаем уровень, где можно стоять на трети площади дома
        floors = [y for y in range(Y) if per[y] >= 0.33 * inner.sum()]
        if not floors:
            continue
        got = [(seen & inside)[:, y].sum() >= 0.2 * per[y] for y in floors]
        total += 1
        ground += got[0]
        if len(floors) > 1:
            multi += 1
            upper += any(got[1:])
            every += all(got)
        if not got[0]:
            shut.append(f"{e['id']} {e['tags'].get('name') or e['tags'].get('addr:housenumber') or ''} x={int(a.centroid.x)} z={int(a.centroid.y)}")
    print(f"пешком с улицы: на первый этаж можно войти в {ground} из {total} домов")
    print(f"домов с несколькими этажами {multi}: на второй этаж или выше пройти можно в {upper}, на все этажи в {every}")
    if shut:
        print("  не войти:", "; ".join(shut))


def main(area):
    env, bbox = load(area)
    out = ROOT / "out" / area
    mcworld = next(out.glob("*.mcworld"))
    meta = json.loads(__import__("zipfile").ZipFile(mcworld).read("metadata.json"))
    X, Z = meta["maxMcX"] + 1, meta["maxMcZ"] + 1
    w = World(mcworld, X, Z)
    B = w.blocks[:X, :, :Z]
    osm = Osm(out / "osm.json", bbox, (X, Z))
    shape = (X, Z)
    print(f"== Мир: {mcworld.name}, {mcworld.stat().st_size / 1e6:.1f} МБ, {X}×{Z} блоков")
    print(f"имя «{w.level_name}», версия {w.level['InventoryVersion']}, записей {w.records}, вне области {w.outside}")

    solid = w.ids(lambda n: not VEG.search(n) and not NOT_GROUND.search(n))
    water = w.ids(lambda n: bool(re.search(r"water|seagrass|kelp|sea_pickle", n)))
    air = w.ids(lambda n: n == "air")
    w.blocks = B
    top_any, top_solid, top_water = w.top(~air), w.top(solid), w.top(water)

    buildings = [(e, a) for e, a in osm.tagged("building") if e["tags"]["building"] not in ("no", "roof")]
    bmask = raster(unary_union([a for _, a in buildings]), shape)
    river_poly = unary_union([a for e, a in osm.tagged("natural") if e["tags"]["natural"] == "water"])
    river_osm = raster(river_poly, shape)
    river_mc = top_water > top_solid

    print("\n== Рельеф")
    print("столбцов без единого блока:", int((top_any == -999).sum()))
    land = ~river_mc & ~bmask
    hollow = np.argmax(~air[B[:, 1:, :]], axis=1)
    # Arnis кладёт корку в 3 блока над пустотой, её верх и есть земля (даже под домами и деревьями)
    ground = np.where(hollow > 0, hollow + 1 + MIN_Y + 2, top_solid)
    g = ground[~river_mc & (hollow > 0)]
    print("земля, Y: мин %d, 5%% %d, медиана %d, 95%% %d, макс %d" % (g.min(), *np.percentile(g, [5, 50, 95]), g.max()))
    both = (hollow[1:] > 0) & (hollow[:-1] > 0)
    print("обрывов земли в 4+ блока между соседними столбцами:", int((np.abs(np.diff(ground, axis=0))[both] >= 4).sum()))
    print(f"пустота между бедроком и грунтом: {np.mean(hollow > 0):.0%} столбцов, медиана {np.median(hollow[hollow > 0]):.0f} блоков")

    print("\n== Река")
    levels = Counter(top_water[river_mc].tolist())
    print("уровни воды (Y: столбцов):", levels.most_common(6))
    main_y = levels.most_common(1)[0][0]
    bed = np.where(river_mc, top_water - top_solid, 0)[river_mc & (top_water == main_y)]
    print(f"глубина: медиана {np.median(bed):.0f}, макс {bed.max()}")
    print(f"вода внутри реки по OSM: {np.mean(river_mc[river_osm]):.1%} из {river_osm.sum()} столбцов")
    stray = river_mc & (top_water == main_y) & ~raster(river_poly.buffer(2), shape)
    lab, sizes = components(stray)
    print(f"вода на уровне реки там, где по OSM суша: {stray.sum()} столбцов")
    for k in sorted(range(1, len(sizes)), key=lambda k: -sizes[k])[:8]:
        if sizes[k] >= 20:
            xs, zs = np.nonzero(lab == k)
            print(f"  лужа {sizes[k]} блоков около x={int(xs.mean())} z={int(zs.mean())}")

    print("\n== Дороги")
    stat = {}
    for way in osm.ways.values():
        kind = way.get("tags", {}).get("highway")
        p = osm.line(way)
        if not kind or len(p) < 2 or way["tags"].get("area") == "yes" or "tunnel" in way["tags"] or "bridge" in way["tags"]:
            continue
        ln = LineString(p)
        prev = None
        for d in np.arange(0, ln.length, 2.0):
            pt = ln.interpolate(d)
            x, z = int(pt.x), int(pt.y)
            if not (0 <= x < X and 0 <= z < Z):
                prev = None
                continue
            if kind in ("crossing", "traffic_signals", "bus_stop"):
                break
            st = stat.setdefault(kind, Counter())
            st["n"] += 1
            if river_mc[x, z]:
                st["вода"] += 1
            elif bmask[x, z]:
                st["здание"] += 1
            elif (FOOTWAY if kind in WALK else CARRIAGEWAY).search(name := w.names[B[x, top_solid[x, z] - MIN_Y, z]]):
                st["ок"] += 1
            elif ROOFLIKE.search(name):
                st["крыша"] += 1
            else:
                st["прочее"] += 1
            y = top_solid[x, z]
            if prev is not None and not bmask[x, z] and abs(y - prev) >= 3 and kind not in ("steps",):
                st["скачок"] += 1
            prev = None if bmask[x, z] else y
    for k, c in sorted(stat.items(), key=lambda kv: -kv[1]["n"]):
        n = c["n"]
        print(f"  {k:13} точек {n:5}  покрытие {c['ок'] / n:4.0%}  под крышей {c['крыша'] / n:4.0%}  прочее {c['прочее'] / n:4.0%}  в здании {c['здание'] / n:4.0%}  вода {c['вода'] / n:4.0%}  скачки ≥3 бл. {c['скачок']}")

    print("\n== Здания")
    door = w.ids(lambda n: n.endswith("door") and "trap" not in n)
    has_door = door[B].any(axis=1)
    rows = []
    for e, a in buildings:
        m = raster(a, shape)
        if m.sum() < 12 or not Polygon([(0, 0), (X, 0), (X, Z), (0, Z)]).contains(a):
            continue
        ring = raster(a.buffer(4).difference(a.buffer(1)), shape) & ~bmask & ~river_mc
        base = np.median(top_solid[ring]) if ring.any() else np.median(top_solid[m])
        wall = np.percentile(top_solid[m], 50) - base
        near = raster(a.buffer(1.5), shape)
        rows.append((e, a, m.sum(), float(wall), float(top_solid[m].max() - base), bool(has_door[near].any())))
    print(f"целиком внутри области: {len(rows)}, без двери: {sum(not r[5] for r in rows)}, плоских (выше земли меньше 2 блоков): {sum(r[3] < 2 for r in rows)}")
    by = {}
    for e, a, n, h, hm, dr in rows:
        lv = e["tags"].get("building:levels")
        by.setdefault(int(float(lv)) if lv and re.fullmatch(r"[\d.]+", lv) else 0, []).append(h)
    for lv in sorted(by):
        h = np.array(by[lv])
        per = f", {np.median(h) / lv:.1f} блока на этаж" if lv else ""
        print(f"  {'этажность не указана' if not lv else f'{lv} эт.':22} домов {len(h):3}  высота медиана {np.median(h):4.1f}  от {h.min():.0f} до {h.max():.0f}{per}")

    named = [r for r in rows if r[0]["tags"].get("name")]
    for e, a, n, h, hm, dr in sorted(named, key=lambda r: -r[2])[:14]:
        print(f"    {e['tags']['name'][:48]:48} этажей в OSM {e['tags'].get('building:levels', '?'):>2}  высота {h:.0f}  x={a.centroid.x:.0f} z={a.centroid.y:.0f}")
    walk_check(w, rows, shape)

    print("\n== Точка появления")
    sx, sy, sz = (w.level[k] for k in ("SpawnX", "SpawnY", "SpawnZ"))
    colnames = [w.names[i] for i in B[sx, :, sz]]
    body = [colnames[sy - MIN_Y + i] for i in (0, 1)]
    roof = [n for n in colnames[sy - MIN_Y + 2 :] if n != "air" and not VEG.search(n)]
    print(f"({sx}, {sy}, {sz}); блоки на месте игрока: {body}; сверху: {roof[:3] or 'открытое небо'}; грунт Y={top_solid[sx, sz]}")
    ok = all(b == "air" or VEG.search(b) for b in body) and not roof and not bmask[sx, sz]
    print("точка появления свободна:", "да" if ok else "НЕТ")

    print("\n== Ориентиры")
    for e, a in list(osm.tagged("name")) + []:
        nm = e["tags"]["name"]
        if re.search(env["LANDMARKS"].strip('"'), nm):
            m = raster(a, shape)
            if not m.any():
                continue
            ring = raster(a.buffer(4).difference(a.buffer(1)), shape) & ~river_mc
            base = np.median(top_solid[ring])
            c = a.centroid
            mats = Counter(w.names[B[x, top_solid[x, z] - MIN_Y, z]] for x, z in zip(*np.nonzero(m))).most_common(3)
            print(f"  {nm}: x={c.x:.0f} z={c.y:.0f}, площадь {m.sum()}, высота {top_solid[m].max() - base:.0f}, верх: {mats}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "belgrade-pilot")
