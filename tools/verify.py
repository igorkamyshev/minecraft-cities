# /// script
# requires-python = ">=3.10,<3.13"
# dependencies = ["amulet-leveldb", "numpy", "pillow", "shapely"]
# ///
"""Сверяет собранный мир с исходными данными OSM.

uv run tools/verify.py belgrade-pilot                 готовый мир
uv run tools/verify.py belgrade-pilot arnis.mcworld   мир сразу после Arnis, для сравнения

Город, собранный по окнам, проверяет tools/city.py: он берёт отсюда counts().
"""
import multiprocessing
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from shapely.affinity import translate
from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union

sys.path.insert(0, str(Path(__file__).parent))
from bedrock import MIN_Y, World  # noqa: E402
from geo import ROOT, Frame  # noqa: E402
from osm import Osm, components, cover, raster  # noqa: E402
from smooth import surface  # noqa: E402

VEG = re.compile(r"leaves|_log$|_wood$|grass$|fern|flower|azalea|bush|tulip|poppy|dandelion|daisy|bluet|orchid|allium"
                 r"|vine|mushroom$|sapling|snow_layer|petals|cornflower|lilac|peony|leaf_litter|carpet$|rose|web|light_block")
NOT_GROUND = re.compile(r"air$|water|seagrass|kelp|sea_pickle|lantern|fence|wall$|bars|chain|_pane|torch|banner|button"
                        r"|pressure|rail|door|end_rod|campfire|candle|lever|sign|hook|pot$|skull|head$")
CARRIAGEWAY = re.compile(r"^(gray_concrete_powder|cyan_terracotta|white_concrete|yellow_concrete|cobblestone)$")
FOOTWAY = re.compile(CARRIAGEWAY.pattern + r"|^(smooth_stone|polished_andesite|stone_bricks|stone|gravel|andesite|light_gray_concrete"
                     r"|red_terracotta|red_concrete|dirt|grass_path|brick_block)$|stairs$")
ROOFLIKE = re.compile(r"slab$|stairs$")
WALK = {"footway", "path", "pedestrian", "steps", "cycleway"}


PASS = re.compile(r"^air$|carpet$|_door$|^wooden_door$|light_block|torch|banner|button|pressure|sign$|short_grass|tall_grass"
                  r"|^fern|snow_layer|ladder|tulip|poppy|dandelion|petals|leaf_litter|^web$|vine|candle|hook|item_frame|rail$|frame$")


JOB = None  # мир и таблицы блоков для дочерних процессов


def walk_house(a):
    """Какие этажи дома доступны пешком от улицы: список да/нет снизу вверх. None, если стоять негде."""
    w, shape, ok, ladder, nostand = JOB
    x0, z0, x1, z1 = (int(v) for v in a.bounds)
    x0, z0, x1, z1 = max(x0 - 4, 0), max(z0 - 4, 0), min(x1 + 5, shape[0]), min(z1 + 5, shape[1])
    sub = w.blocks[x0:x1, :, z0:z1]
    free, lad = ok[sub], ladder[sub]
    stand = np.zeros_like(free)
    stand[:, 1:-1] = free[:, 1:-1] & free[:, 2:] & ((~free[:, :-2] & ~nostand[sub[:, :-2]]) | lad[:, 1:-1] | lad[:, :-2])
    stand[:, :3] = False
    roofed = np.cumsum(~free[:, ::-1], axis=1)[:, ::-1] > 0
    here, size = translate(a, -x0, -z0), (x1 - x0, z1 - z0)
    inner, outer = raster(here.buffer(-1), size), ~raster(here.buffer(1.5), size)
    inside = stand & roofed & inner[:, None, :]
    if not inside.any():
        return None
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
    # мебель даёт мелкие «уровни»; порог низкий, потому что перегородки и мебель занимают больше половины дома
    floors = [y for y in range(Y) if per[y] >= 0.12 * inner.sum()]
    if not floors:
        return None
    got = [(seen & inside)[:, y].sum() >= 0.2 * per[y] for y in floors]
    return got


def walk_all(w, homes, shape, workers=9):
    """Проходит по домам пешком от улицы: шаг вверх на блок, вниз до трёх, двери открыты, лестницы и стремянки."""
    global JOB
    ok = w.ids(lambda n: bool(PASS.search(n)) and "iron_door" not in n)
    ladder = w.ids(lambda n: n == "ladder")
    nostand = w.ids(lambda n: bool(re.search(r"fence|_wall$|^wall|iron_bars|_pane$|lava|water", n)))
    JOB = w, shape, ok, ladder, nostand
    with multiprocessing.get_context("fork").Pool(workers) as pool:
        return pool.map(walk_house, homes, 16)


def walk_check(w, rows, shape):
    result = walk_all(w, [r[1] for r in rows], shape)
    seen = [(r, got) for r, got in zip(rows, result) if got]
    high = [got for _, got in seen if len(got) > 1]
    shut = [(e, a) for (e, a, *_), got in seen if not got[0]]
    full = [(e, a) for (e, a, *_), got in zip(rows, result) if not got and a.area >= 60]
    print(f"домов от 60 м², где внутри негде стоять: {len(full)}", [(e["id"], int(a.centroid.x) + w.ox, int(a.centroid.y) + w.oz) for e, a in full[:12]])
    print(f"пешком с улицы: на первый этаж можно войти в {len(seen) - len(shut)} из {len(seen)} домов")
    print(f"домов с несколькими этажами {len(high)}: на второй этаж или выше пройти можно в {sum(any(g[1:]) for g in high)}, на все этажи в {sum(all(g) for g in high)}")
    if shut:
        print(f"  не войти ({len(shut)}, первые 40):", "; ".join(f"{e['id']} {e['tags'].get('name') or e['tags'].get('addr:housenumber') or ''} x={int(a.centroid.x) + w.ox} z={int(a.centroid.y) + w.oz}" for e, a in shut[:40]))


def counts(w, osm, core, land, workers):
    """Числа для одного окна города. core: x0, z0, x1, z1 в блоках мира, land: граница города там же."""
    shape = (w.blocks.shape[0], w.blocks.shape[2])
    out = Counter()
    inside = lambda x, z: core[0] <= x + w.ox < core[2] and core[1] <= z + w.oz < core[3]
    field = translate(land, -w.ox, -w.oz)
    buildings = [(e, a) for e, a in osm.tagged("building") if e["tags"]["building"] not in ("no", "roof")]
    homes = [(e, a) for e, a in buildings if a.area >= 12 and inside(a.centroid.x, a.centroid.y) and field.contains(a)]
    for (_, a), got in zip(homes, walk_all(w, [a for _, a in homes], shape, workers)):
        out["домов"] += 1
        if not got:
            out["негде стоять, от 60 м²"] += a.area >= 60
            continue
        out["с полом внутри"] += 1
        out["можно войти"] += got[0]
        if len(got) > 1:
            out["многоэтажных"] += 1
            out["можно на второй этаж или выше"] += any(got[1:])
            out["можно на все этажи"] += all(got)
    bmask = cover([a for _, a in buildings], shape)
    for kind, (n, bad, _) in road_steps(w, osm, shape, bmask, inside).items():
        out[f"шагов, {kind}"] += n
        out[f"прыжков, {kind}"] += bad
    i, k = max(core[0] - w.ox, 0), max(core[1] - w.oz, 0)
    cut = np.s_[i : core[2] - w.ox, k : core[3] - w.oz]
    here = raster(field.buffer(-2), shape)[cut]
    bare = (w.blocks[cut[0], 1:, cut[1]] == w.air).all(1)
    out["столбцов"] += here.sum()
    out["пустых столбцов"] += (bare & here).sum()
    have, data = sign_data(w)
    ours = lambda p: core[0] <= p[0] < core[2] and core[1] <= p[2] < core[3]
    out["табличек"] += sum(map(ours, have))
    out["табличек с текстом"] += sum(bool(data.get(p)) for p in have if ours(p))
    out["надписей без таблички"] += sum(map(ours, set(data) - have))
    return Counter({k: int(v) for k, v in out.items()})


def walls(osm, buildings):
    """Доля длины стен, идущих вдоль сетки: ровно и с отклонением до 3 градусов."""
    total = exact = near = 0.0
    for _, a in buildings:
        for poly in getattr(a, "geoms", [a]):
            p = np.array(poly.exterior.coords)
            d = np.abs(np.diff(p, axis=0))
            n = np.hypot(*d.T)
            off = np.degrees(np.arctan2(d.min(axis=1), d.max(axis=1)))
            total += n.sum()
            exact += n[d.min(axis=1) < 0.5].sum()
            near += n[off <= 3].sum()
    return exact / total, near / total


def road_steps(w, osm, shape, bmask, inside=lambda x, z: True):
    """Идёт по осям улиц блок за блоком и считает места, где без прыжка не пройти (выше полублока)."""
    top, _ = surface(w)
    i, k = np.indices(top.shape)
    here = w.blocks[i, top, k]
    half = w.ids(lambda n: n.endswith("_slab") or n.endswith("stairs"))
    flat = w.ids(lambda n: n == "rail" or n.endswith(("_carpet", "_pressure_plate")))
    height = 2 * top - half[here] - 2 * flat[here]
    stat = {}
    for way in osm.ways.values():
        t = way.get("tags", {})
        kind = t.get("highway")
        p = osm.line(way)
        if not kind or len(p) < 2 or {"tunnel", "bridge", "area"} & set(t) or kind in ("elevator", "corridor", "steps"):
            continue
        ln = LineString(p)
        prev = None
        for d in np.arange(0, ln.length, 0.5):
            q = ln.interpolate(d)
            c = (int(q.x), int(q.y))
            if not (0 <= q.x < shape[0] and 0 <= q.y < shape[1]) or bmask[c] or top[c] <= 0 or not inside(*c):
                prev = None
                continue
            if prev and c != prev:
                st = stat.setdefault("тротуары и дорожки" if kind in WALK - {"pedestrian"} else "пешеходные улицы" if kind == "pedestrian" else "проезжая часть", [0, 0, []])
                st[0] += 1
                if 2 <= abs(height[c] - height[prev]) <= 4:
                    st[1] += 1
                    st[2].append((c[0] + w.ox, c[1] + w.oz))
            prev = c
    return stat


def sign_data(w):
    """Места табличек и их тексты."""
    blocks = w.ids(lambda n: n.endswith("wall_sign") or n.endswith("standing_sign"))[w.blocks]
    have = {(int(x) + w.ox, int(y) + MIN_Y, int(z) + w.oz) for x, y, z in np.argwhere(blocks)}
    data = {}
    for pos, (_, raw) in w.entities.items():
        if b"\x02\x00id\x04\x00Sign" in raw:
            m = re.search(rb"FrontText.*?\x08\x04\x00Text(..)", raw, re.S)
            n = int.from_bytes(m[1], "little")
            data[tuple(map(int, pos))] = raw[m.end() : m.end() + n].decode()
    return have, data


def signs(w):
    """Таблички: у каждой есть и блок, и текст."""
    have, data = sign_data(w)
    lines = [ln for t in data.values() for ln in t.split("\n")]
    print(f"табличек {len(have)}, с текстом {sum(bool(data.get(p)) for p in have)}, данных без блока {len(set(data) - have)}, самая длинная строка {max(map(len, lines), default=0)}")
    for p, t in list(data.items())[:: max(1, len(data) // 6)][:6]:
        print("  ", p, t.replace("\n", " / "))


def main(area, file=None):
    frame = Frame(area)
    env = frame.env
    out = ROOT / "out" / area
    mcworld = out / (file or f"{area}.mcworld")
    w = World(mcworld)
    B = w.blocks
    X, _, Z = B.shape
    shape = (X, Z)
    osm = Osm(out / "osm-fixed.json", frame, w)
    print(f"== Мир: {mcworld.name}, {mcworld.stat().st_size / 1e6:.1f} МБ, x {frame.x0}..{frame.x1}, z {frame.z0}..{frame.z1}")
    print(f"имя «{(w.root / 'levelname.txt').read_text('utf-8')}», блоков-сущностей {len(w.entities)}")

    solid = w.ids(lambda n: not VEG.search(n) and not NOT_GROUND.search(n))
    water = w.ids(lambda n: bool(re.search(r"water|seagrass|kelp|sea_pickle", n)))
    air = w.ids(lambda n: n == "air")
    top_any, top_solid, top_water = w.top(~air), w.top(solid), w.top(water)

    buildings = [(e, a) for e, a in osm.tagged("building") if e["tags"]["building"] not in ("no", "roof")]
    bmask = cover([a for _, a in buildings], shape)
    river_poly = unary_union([a for e, a in osm.tagged("natural") if e["tags"]["natural"] == "water"])
    river_osm = raster(river_poly, shape)
    river_mc = top_water > top_solid
    field = np.zeros(shape, bool)
    field[max(frame.x0 - w.ox, 0) : frame.x1 - w.ox + 1, max(frame.z0 - w.oz, 0) : frame.z1 - w.oz + 1] = True
    x0, z0, x1, z1 = frame.x0 - w.ox, frame.z0 - w.oz, frame.x1 - w.ox + 1, frame.z1 - w.oz + 1
    inner = Polygon([(x0, z0), (x1, z0), (x1, z1), (x0, z1)])
    exact, near = walls(osm, [b for b in buildings if inner.contains(b[1])])
    print(f"стены вдоль сетки: ровно {exact:.0%} длины, с отклонением до 3° {near:.0%}")

    print("\n== Рельеф")
    print("столбцов без единого блока:", int((top_any[field] == -999).sum()))
    hollow = np.argmax(~air[B[:, 1:, :]], axis=1)
    # Arnis кладёт корку в 3 блока над пустотой, её верх и есть земля (даже под домами и деревьями)
    ground = np.where(hollow > 0, hollow + 1 + MIN_Y + 2, top_solid)
    g = ground[~river_mc & (hollow > 0)]
    print("земля, Y: мин %d, 5%% %d, медиана %d, 95%% %d, макс %d" % (g.min(), *np.percentile(g, [5, 50, 95]), g.max()))
    both = (hollow[1:] > 0) & (hollow[:-1] > 0)
    print("обрывов земли в 4+ блока между соседними столбцами:", int((np.abs(np.diff(ground, axis=0))[both] >= 4).sum()))
    print(f"пустота между бедроком и грунтом: {np.mean(hollow[field] > 0):.0%} столбцов, медиана {np.median(hollow[hollow > 0]):.0f} блоков")

    print("\n== Река")
    levels = Counter(top_water[river_mc].tolist())
    print("уровни воды (Y: столбцов):", levels.most_common(6))
    main_y = levels.most_common(1)[0][0]
    bed = np.where(river_mc, top_water - top_solid, 0)[river_mc & (top_water == main_y)]
    print(f"глубина: медиана {np.median(bed):.0f}, макс {bed.max()}")
    print(f"вода внутри реки по OSM: {np.mean(river_mc[river_osm & field]):.1%} из {(river_osm & field).sum()} столбцов")
    stray = river_mc & (top_water == main_y) & ~raster(river_poly.buffer(2), shape)
    lab, sizes = components(stray)
    print(f"вода на уровне реки там, где по OSM суша: {stray.sum()} столбцов")
    for k in sorted(range(1, len(sizes)), key=lambda k: -sizes[k])[:8]:
        if sizes[k] >= 20:
            xs, zs = np.nonzero(lab == k)
            print(f"  лужа {sizes[k]} блоков около x={int(xs.mean()) + w.ox} z={int(zs.mean()) + w.oz}")

    print("\n== Дороги")
    crust, _ = surface(w)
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
            if not (0 <= x < X and 0 <= z < Z) or top_solid[x, z] == -999:
                prev = None
                continue
            if kind in ("crossing", "traffic_signals", "bus_stop"):
                break
            st = stat.setdefault(kind, Counter())
            st["n"] += 1
            y = top_solid[x, z]
            if river_mc[x, z]:
                st["вода"] += 1
            elif bmask[x, z]:
                st["здание"] += 1
            elif (FOOTWAY if kind in WALK else CARRIAGEWAY).search(name := w.names[B[x, top_solid[x, z] - MIN_Y, z]]):
                st["ок"] += 1
            elif ROOFLIKE.search(name) and y - MIN_Y > crust[x, z]:
                st["крыша"] += 1
            elif ROOFLIKE.search(name):
                st["ок"] += 1
            else:
                st["прочее"] += 1
            if prev is not None and not bmask[x, z] and abs(y - prev) >= 3 and kind not in ("steps",):
                st["скачок"] += 1
            prev = None if bmask[x, z] else y
    for k, c in sorted(stat.items(), key=lambda kv: -kv[1]["n"]):
        n = c["n"]
        print(f"  {k:13} точек {n:5}  покрытие {c['ок'] / n:4.0%}  под крышей {c['крыша'] / n:4.0%}  прочее {c['прочее'] / n:4.0%}  в здании {c['здание'] / n:4.0%}  вода {c['вода'] / n:4.0%}  скачки ≥3 бл. {c['скачок']}")

    print("прыжки по осям улиц:")
    for k, (n, bad, where) in road_steps(w, osm, shape, bmask).items():
        print(f"  {k:20} шагов {n:6}, из них прыжков {bad} ({bad / n:.2%})  {where[:6]}")

    print("\n== Таблички")
    signs(w)

    print("\n== Здания")
    door = w.ids(lambda n: n.endswith("door") and "trap" not in n)
    has_door = door[B].any(axis=1)
    rows = []
    for e, a in buildings:
        if not inner.contains(a):
            continue
        x0, z0, x1, z1 = (int(v) for v in a.buffer(6).bounds)
        cut = np.s_[max(x0, 0) : x1, max(z0, 0) : z1]
        here, tops = translate(a, -max(x0, 0), -max(z0, 0)), top_solid[cut]
        m = raster(here, tops.shape)
        if m.sum() < 12:
            continue
        ring = raster(here.buffer(4).difference(here.buffer(1)), tops.shape) & ~bmask[cut] & ~river_mc[cut]
        base = np.median(tops[ring]) if ring.any() else np.median(tops[m])
        wall = np.percentile(tops[m], 50) - base
        near = raster(here.buffer(1.5), tops.shape)
        rows.append((e, a, m.sum(), float(wall), float(tops[m].max() - base), bool(has_door[cut][near].any())))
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
        print(f"    {e['tags']['name'][:48]:48} этажей в OSM {e['tags'].get('building:levels', '?'):>2}  высота {h:.0f}  x={a.centroid.x + w.ox:.0f} z={a.centroid.y + w.oz:.0f}")
    walk_check(w, rows, shape)

    print("\n== Точка появления")
    sx, sy, sz = (w.level[k] for k in ("SpawnX", "SpawnY", "SpawnZ"))
    ax, az = sx - w.ox, sz - w.oz
    colnames = [w.names[i] for i in B[ax, :, az]]
    body = [colnames[sy - MIN_Y + i] for i in (0, 1)]
    roof = [n for n in colnames[sy - MIN_Y + 2 :] if n != "air" and not VEG.search(n)]
    print(f"({sx}, {sy}, {sz}); блоки на месте игрока: {body}; сверху: {roof[:3] or 'открытое небо'}; грунт Y={top_solid[ax, az]}")
    ok = all(b == "air" or VEG.search(b) for b in body) and not roof and not bmask[ax, az]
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
            print(f"  {nm}: x={c.x + w.ox:.0f} z={c.y + w.oz:.0f}, площадь {m.sum()}, высота {top_solid[m].max() - base:.0f}, верх: {mats}")


if __name__ == "__main__":
    main(*sys.argv[1:] or ["belgrade-pilot"])
