# /// script
# requires-python = ">=3.10,<3.13"
# dependencies = ["amulet-leveldb", "numpy", "pillow", "shapely"]
# ///
"""Доводит до готового целый город, который не влезает в память.

uv run tools/city.py <область>                все шаги подряд
uv run tools/city.py <область> split          распаковать arnis.mcworld и разложить OSM по окнам
uv run tools/city.py <область> windows [3_4]  обработать окна (все или названные)
uv run tools/city.py <область> seams          сверить стыки окон поблочно
uv run tools/city.py <область> merge          сложить окна в <область>.mcworld
uv run tools/city.py <область> verify         проверить готовый мир и сравнить с тем, что было у Arnis

Arnis строит город целиком, поэтому сетка и ноль высоты у всех окон общие. Окно это ядро CORE×CORE чанков
и поля вокруг. Дома на границе целиком строят оба соседа: случайности в генераторе зависят только от номера
дома, поэтому половины сходятся. В мир из каждого окна идёт только ядро. Сходятся ли половины, проверяет merge.
"""
import json
import os
import pickle
import shutil
import struct
import subprocess
import sys
import time
import zipfile
import zlib
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import leveldb
import numpy as np
from PIL import Image
from shapely.geometry import Polygon, box

from bedrock import World, _layer, apply, clone, pack, read_nbt
from finish import clock, name_world, work
from geo import ROOT, Frame
from osm import Osm

CORE = 128  # чанки
FIELD = 12  # поля окна, чанки
AROUND = 150  # данные OSM берём ещё на столько блоков шире полей
JOBS = 5  # сколько окон сразу: пять самых плотных вместе занимают до 32 ГБ
WORKERS = 5  # процессов внутри окна


class Plan:
    """Нарезка города на окна. Угол одного из ядер задаёт WINDOW_ORIGIN (в чанках), от него сетка идёт во все стороны."""

    def __init__(self, area):
        self.area, self.out, self.frame = area, ROOT / "out" / area, Frame(area)
        self.parts = self.out / "parts"
        f = self.frame
        ox, oz = map(int, f.env["WINDOW_ORIGIN"].split())
        self.ox, self.oz = ox - -(-(ox - (f.x0 >> 4)) // CORE) * CORE, oz - -(-(oz - (f.z0 >> 4)) // CORE) * CORE
        self.nx, self.nz = -(-((f.x1 >> 4) + 1 - self.ox) // CORE), -(-((f.z1 >> 4) + 1 - self.oz) // CORE)

    def core(self, name):
        """Ядро окна в чанках: x0, z0, x1, z1 без правого края."""
        i, k = map(int, name.split("_"))
        x, z = self.ox + i * CORE, self.oz + k * CORE
        return x, z, x + CORE, z + CORE

    def names(self):
        return sorted(p.stem for p in (self.out / "osm").glob("*.json"))


def split(plan):
    """arnis.mcworld -> папка arnis, osm-fixed.json -> osm/<окно>.json."""
    shutil.rmtree(plan.out / "arnis", ignore_errors=True)
    with zipfile.ZipFile(plan.out / "arnis.mcworld") as z:
        z.extractall(plan.out / "arnis")
    split_osm(plan)


def split_osm(plan):
    out, frame = plan.out, plan.frame
    els = json.loads((out / "osm-fixed.json").read_text())["elements"]
    nodes = [e for e in els if e["type"] == "node"]
    ways = [e for e in els if e["type"] == "way"]
    rels = [e for e in els if e["type"] == "relation" and e.get("tags", {}).get("type") != "boundary"]
    x, z = frame.to_world(np.array([e["lat"] for e in nodes]), np.array([e["lon"] for e in nodes]))
    at = {e["id"]: i for i, e in enumerate(nodes)}
    of_way = [np.array([at[n] for n in w["nodes"] if n in at], int) for w in ways]
    big = 1e9
    way_box = np.array([(x[i].min(), z[i].min(), x[i].max(), z[i].max()) if len(i) else (big, big, -big, -big) for i in of_way])
    tagged = np.array([bool(e.get("tags")) for e in nodes])
    way_at = {w["id"]: i for i, w in enumerate(ways)}
    members = [[way_at[m["ref"]] for m in r.get("members", []) if m["type"] == "way" and m["ref"] in way_at] for r in rels]
    rel_box = np.array([(*way_box[m][:, :2].min(0), *way_box[m][:, 2:].max(0)) if m else (big, big, -big, -big) for m in members])
    houses = np.concatenate([way_box[[("building" in w.get("tags", {})) for w in ways]], rel_box[["building" in r.get("tags", {}) for r in rels]]])
    houses = houses[(houses[:, 2] - houses[:, 0] < 600) & (houses[:, 3] - houses[:, 1] < 600)]
    hits = lambda b, x0, z0, x1, z1: (b[:, 0] < x1) & (b[:, 2] > x0) & (b[:, 1] < z1) & (b[:, 3] > z0)
    land = [np.array(p) for p in [frame.to_world(*q) for q in frame.polygon]]
    shutil.rmtree(out / "osm", ignore_errors=True)
    (out / "osm").mkdir()
    boxes = {}
    for i in range(plan.nx):
        for k in range(plan.nz):
            name = f"{i}_{k}"
            core = plan.core(name)
            x0, z0, x1, z1 = (v * 16 for v in core)
            if not meets(land, x0, z0, x1, z1):
                continue
            # поля шире, если дом из ядра уходит далеко за край
            near = houses[hits(houses, x0 - 2, z0 - 2, x1 + 2, z1 + 2)]
            lo = np.minimum([x0 - FIELD * 16, z0 - FIELD * 16], near[:, :2].min(0) - 32 if len(near) else big)
            hi = np.maximum([x1 + FIELD * 16, z1 + FIELD * 16], near[:, 2:].max(0) + 32 if len(near) else -big)
            b = [int(lo[0]) >> 4, int(lo[1]) >> 4, (int(hi[0]) >> 4) + 1, (int(hi[1]) >> 4) + 1]
            boxes[name] = b
            wide = b[0] * 16 - AROUND, b[1] * 16 - AROUND, b[2] * 16 + AROUND, b[3] * 16 + AROUND
            take_way = hits(way_box, *wide)
            take_rel = hits(rel_box, *wide)
            for r in np.flatnonzero(take_rel):
                take_way[members[r]] = True
            take_node = tagged & (x > wide[0]) & (x < wide[2]) & (z > wide[1]) & (z < wide[3])
            for w in np.flatnonzero(take_way):
                take_node[of_way[w]] = True
            some = [nodes[i] for i in np.flatnonzero(take_node)] + [ways[i] for i in np.flatnonzero(take_way)] + [rels[i] for i in np.flatnonzero(take_rel)]
            (out / "osm" / f"{name}.json").write_text(json.dumps({"elements": some}, ensure_ascii=False))
    (out / "windows.json").write_text(json.dumps(boxes))
    print(f"окон {len(boxes)} по {CORE * 16}×{CORE * 16} блоков")


def meets(polygon, x0, z0, x1, z1):
    return Polygon(polygon).intersection(box(x0, z0, x1, z1)).area > 1


def one(plan, name):
    """Обрабатывает одно окно: parts/<окно>.bin с записями ядра и parts/<окно>.json с отчётом."""
    step, out, frame = clock(), plan.out, plan.frame
    core = plan.core(name)
    blocks = x0, z0, x1, z1 = tuple(v * 16 for v in core)
    w = World(out / "arnis", json.loads((out / "windows.json").read_text())[name])
    osm = Osm(out / "osm" / f"{name}.json", frame, w)
    sx, sz = frame.to_block(float(frame.env["SPAWN_LAT"]), float(frame.env["SPAWN_LNG"]))
    mine = x0 <= sx < x1 and z0 <= sz < z1  # все свои здания стоят в окне с точкой появления
    r = work(w, osm, step, frame.env.get("BUILDINGS", "") if mine else "", frame.env.get("SHIFT", "0 0 0"), blocks, WORKERS)
    city, buildings, done = r["city"], r["buildings"], r["city"].done
    if mine:
        i, k = np.nonzero(r["own"])
        gap = min(i.min() + w.ox - x0, k.min() + w.oz - z0, x1 - i.max() - w.ox, z1 - k.max() - w.oz)
        if gap < FIELD * 16 + 32:
            r["errors"].append(f"свои здания ближе {FIELD * 16 + 32} блоков к краю окна: {gap}")
    here = set()  # дом считает окно, в котором его середина
    for n, (e, a) in enumerate(buildings, 1):
        p = a.representative_point()
        if x0 <= p.x + w.ox < x1 and z0 <= p.y + w.oz < z1:
            here.add(n)
    note, kinds = Counter(), Counter()
    for n in here & done.keys():
        note += done[n]["note"]
        kinds[done[n]["style"]] += 1
    edge = {}  # дома на границе: соседнее окно должно построить такой же
    for n, h in done.items():
        a, _, c = h["at"]
        a, c = a + w.ox, c + w.oz
        b, d = a + h["shape"][0], c + h["shape"][1]
        if a < x1 and b > x0 and c < z1 and d > z0 and not (a >= x0 and b <= x1 and c >= z0 and d <= z1):
            keys = np.array([zlib.crc32(repr(key).encode()) for key in h["keys"]], np.uint32)  # порядок палитры в окнах разный
            same = keys[np.frombuffer(zlib.decompress(h["blocks"]), np.uint16)].tobytes()
            edge[buildings[n - 1][0]["id"]] = (zlib.crc32(repr((h["at"][1], h["shape"], a, c)).encode() + same), h["attempt"], a, c, b, d)
    report = {
        "errors": r["errors"], "box": [w.ox, w.oz, *(v for v in (w.blocks.shape[0], w.blocks.shape[2]))], "homes": len(here), "done": len(here & done.keys()),
        "rooms": sum(q[0] in here for q in r["rooms"]), "lost": [q[1:] for q in r["lost"] if q[0] in here], "lost homes": len({q[0] for q in r["lost"]} & here), "found": r["found"],
        "note": note, "kinds": kinds, "shops": sum(s[1] in here for s in r["shops"]), "why": Counter(v for n, v in city.why.items() if n in here), "details": r["details"], "edge": edge,
    }
    inside = lambda cx, cz: core[0] <= cx < core[2] and core[1] <= cz < core[3]
    ring = lambda cx, cz: not inside(cx, cz) and core[0] - 1 <= cx <= core[2] and core[1] - 1 <= cz <= core[3]
    put, halo = w.changes(inside), w.changes(ring)
    plan.parts.mkdir(exist_ok=True)
    (plan.parts / f"{name}.bin.tmp").write_bytes(pickle.dumps((put, halo)))
    (plan.parts / f"{name}.json").write_text(json.dumps(report, ensure_ascii=False, default=int))
    os.replace(plan.parts / f"{name}.bin.tmp", plan.parts / f"{name}.bin")
    step(f"окно {name}: записей {len(put)}")


def count(plan, name, source):
    """Проверяет одно окно готового мира (merged) или мира от Arnis (arnis)."""
    from render import overview
    from verify import counts

    w = World(plan.out / source, json.loads((plan.out / "windows.json").read_text())[name])
    osm = Osm(plan.out / "osm" / f"{name}.json", plan.frame, w)
    got = counts(w, osm, tuple(v * 16 for v in plan.core(name)), Polygon([plan.frame.to_world(*q) for q in plan.frame.polygon]), WORKERS)
    if source == "merged":
        top = overview(w, tuple(v * 16 for v in plan.core(name)))
        np.save(plan.parts / f"{name}.map.npy", top.reshape(CORE * 4, 4, CORE * 4, 4, 3).mean((1, 3)).astype(np.uint8))
    (plan.parts / f"{name}.{source}.json").write_text(json.dumps(got, ensure_ascii=False))


def verify(plan, source, names):
    """Проверка независимым обходом, см. verify.py. Считает и готовый мир, и мир от Arnis, чтобы сравнить."""
    run(plan, names, "count", f".{source}.json", source)
    total = sum((Counter(json.loads((plan.parts / f"{n}.{source}.json").read_text())) for n in names), Counter())
    print(f"проверка {source}:")
    for k, v in total.items():
        print(f"  {k}: {v}")
    (plan.out / f"verify-{source}.json").write_text(json.dumps(total, ensure_ascii=False, indent=1))


def picture(plan):
    """Карта готового города, один пиксель на 4 блока."""
    img = np.full((plan.nx * CORE * 4, plan.nz * CORE * 4, 3), 255, np.uint8)
    for f in plan.parts.glob("*.map.npy"):
        i, k = map(int, f.name.split(".")[0].split("_"))
        img[i * CORE * 4 : (i + 1) * CORE * 4, k * CORE * 4 : (k + 1) * CORE * 4] = np.load(f)
    Image.fromarray(img.transpose(1, 0, 2)).save(plan.out / "map.png")


def windows(plan, names):
    run(plan, names, "one", ".bin")


def run(plan, names, what, suffix, *more):
    """Запускает окна по JOBS штук, каждое своим процессом: так память возвращается системе целиком."""
    plan.parts.mkdir(exist_ok=True)
    began, bad = time.time(), []
    size = {n: (plan.out / "osm" / f"{n}.json").stat().st_size for n in names}

    def job(name):
        (plan.parts / f"{name}{suffix}").unlink(missing_ok=True)
        with open(plan.parts / f"{name}.{what}.log", "w") as log:
            # порядок строк в множествах Python случайный, а соседние окна должны построить дом на границе одинаково
            code = subprocess.run([sys.executable, __file__, plan.area, what, name, *more], stdout=log, stderr=subprocess.STDOUT, env=os.environ | {"PYTHONHASHSEED": "0"}).returncode
        if code:
            bad.append(name)
        ready = sum((plan.parts / f"{n}{suffix}").exists() for n in names)
        print(f"[{time.time() - began:.0f} с] {name}: {'готово' if not code else f'КОД {code}'}, {ready} из {len(names)}", flush=True)

    with ThreadPoolExecutor(JOBS) as pool:
        list(pool.map(job, sorted(names, key=lambda n: -size[n])))
    if bad:
        sys.exit(f"не собрались окна: {bad}")


def mend(plan, names):
    """Дома на границе, которые окна построили по-разному, берём целиком у одного окна.

    Возвращает {(окно, чанк): чьи блоки туда положить} и все чанки таких домов.
    """
    homes, whole, fixed = {}, {}, set()
    for n in names:
        for home, (crc, _, *at) in json.loads((plan.parts / f"{n}.json").read_text())["edge"].items():
            homes.setdefault(home, []).append((n, crc, at))
    todo = []
    for home, seen in homes.items():
        if len({crc for _, crc, _ in seen}) > 1:
            x0, z0, x1, z1 = seen[0][2]
            spot = {(cx, cz) for cx in range(x0 >> 4, (x1 - 1 >> 4) + 1) for cz in range(z0 >> 4, (z1 - 1 >> 4) + 1)}
            cores = {n: plan.core(n) for n, _, _ in seen}
            # окно хранит полосу в один чанк за своим краем, дом должен в неё уместиться
            fit = [n for n, (a, b, c, d) in cores.items() if all(a - 1 <= x <= c and b - 1 <= z <= d for x, z in spot)]
            todo.append((len(fit), home, fit, spot, cores))
    for _, home, fit, spot, cores in sorted(todo, key=lambda q: q[:2]):  # сначала дома, у которых выбор меньше
        for n in fit:
            new = {(o, q): n for o, (a, b, c, d) in cores.items() if o != n for q in spot if a <= q[0] < c and b <= q[1] < d}
            if all(whole.get(k, n) == n for k in new) and not any(o == n and q in spot for o, q in whole):
                whole |= new
                fixed |= spot
                print(f"дом {home} на границе целиком из окна {n}, у соседей заменено чанков: {len(new)}")
                break
        else:
            print(f"дом {home} на границе остался из двух половин: {sorted(spot)[0]}")
    return whole, fixed


def merge(plan):
    step, out = clock(), plan.out
    names = plan.names()
    if missing := [n for n in names if not (plan.parts / f"{n}.bin").exists()]:
        sys.exit(f"нет окон: {missing}")
    report(plan, names)
    root = out / "merged"
    shutil.rmtree(root, ignore_errors=True)
    root.mkdir()
    clone(out / "arnis", root)
    db = leveldb.LevelDB(str(root / "db"))
    total, (whole, _) = 0, mend(plan, names)
    for name in names:
        put, _ = pickle.loads((plan.parts / f"{name}.bin").read_bytes())
        for owner in {o for (n, _), o in whole.items() if n == name}:
            theirs = {c for (n, c), o in whole.items() if n == name and o == owner}
            halo = pickle.loads((plan.parts / f"{owner}.bin").read_bytes())[1]
            put = {k: v for k, v in put.items() if struct.unpack_from("<ii", k) not in theirs} | {k: v for k, v in halo.items() if struct.unpack_from("<ii", k) in theirs}
        apply(db, put)
        total += len(put)
    step(f"записано {total} записей")
    db.close(compact=True)
    step("база сжата")
    name_world(root, plan.frame.env["WORLD_NAME"])
    pack(root, out / f"{plan.area}.mcworld")
    step(f"{plan.area}.mcworld: «{plan.frame.env['WORLD_NAME']}», {(out / f'{plan.area}.mcworld').stat().st_size / 1e6:.0f} МБ")


def report(plan, names):
    """Сводка по всем окнам и сверка домов на границах."""
    all_ = {n: json.loads((plan.parts / f"{n}.json").read_text()) for n in names}
    total = lambda key: sum((Counter(r[key]) for r in all_.values()), Counter())
    add = lambda key: sum(r[key] for r in all_.values())
    lost = [q for r in all_.values() for q in r["lost"]]
    print(f"построек в данных вместе с теми, что за краем карты, {add('homes')}, перестроено {add('done')}, помещений {add('rooms')}, магазинов и кафе {add('shops')}")
    print(f"недоступных помещений {len(lost)} в домах {add('lost homes')}, например:", *map(tuple, lost[:: max(1, len(lost) // 8)][:8]))
    for title, key in (("дома", "note"), ("стили", "kinds"), ("не трогали", "why"), ("детали", "details"), ("проверка", "found")):
        print(f"  {title}: " + ", ".join(f"{k} {v}" for k, v in total(key).most_common()))
    seen, same, differ = {}, 0, []
    for n, r in all_.items():
        for home, (crc, attempt, *at) in r["edge"].items():
            if home in seen:
                same += seen[home][0] == crc
                if seen[home][0] != crc:
                    differ.append((home, seen[home][1], n, at))
            seen[home] = crc, n
    print(f"дома на границах окон: сошлись {same}, разошлись {len(differ)}", differ[:10])
    errors = [f"{n}: {e}" for n, r in all_.items() for e in r["errors"]]
    if errors:
        print("ОШИБКИ:\n  " + "\n  ".join(errors))
    (plan.out / "report.json").write_text(json.dumps({k: total(k) for k in ("note", "kinds", "why", "details", "found")} | {k: add(k) for k in ("homes", "done", "rooms", "shops")}
                                                     | {"lost": lost, "differ": differ, "errors": errors}, ensure_ascii=False, indent=1))
    return errors


def seams(plan, names):
    """Сверяет стыки поблочно: полосу в один чанк за краем окна строили и оно само, и сосед."""
    parts = {}
    for n in names:  # в памяти держим только блоки у края, весь город туда не влезет
        put, halo = pickle.loads((plan.parts / f"{n}.bin").read_bytes())
        x0, z0, x1, z1 = plan.core(n)
        rim = lambda k: len(k) == 10 and k[8] == 47 and not (x0 < struct.unpack_from("<i", k)[0] < x1 - 1 and z0 < struct.unpack_from("<i", k, 4)[0] < z1 - 1)
        parts[n] = {k: v for k, v in put.items() if rim(k)}, {k: v for k, v in halo.items() if len(k) == 10 and k[8] == 47}
    ids, blocks, spots, total = {}, Counter(), Counter(), 0

    def cube(val):
        idx, palette, _ = _layer(val, 3)
        lut = []
        for raw in palette:
            if raw not in ids:
                tag = read_nbt(raw)[0]
                ids[raw] = (tag["name"], tuple(sorted(tag.get("states", {}).items())))
            lut.append(ids[raw])
        return idx, lut

    root = plan.out / "seams"
    shutil.rmtree(root, ignore_errors=True)
    root.mkdir()
    clone(plan.out / "arnis", root)
    db = leveldb.LevelDB(str(root / "db"))
    for a in names:
        halo = parts[a][1]
        for b in names:
            if a == b:
                continue
            x0, z0, x1, z1 = plan.core(b)
            put = parts[b][0]
            theirs = lambda k: x0 <= struct.unpack_from("<i", k)[0] < x1 and z0 <= struct.unpack_from("<i", k, 4)[0] < z1
            i, k = map(int, a.split("_"))
            m, n = map(int, b.split("_"))
            if max(abs(i - m), abs(k - n)) != 1:
                continue
            ring = plan.core(a)
            near = lambda k: ring[0] - 1 <= struct.unpack_from("<i", k)[0] <= ring[2] and ring[1] - 1 <= struct.unpack_from("<i", k, 4)[0] <= ring[3]
            for key in {k for k in halo if theirs(k)} | {k for k in put if near(k)}:
                if len(key) != 10 or key[8] != 47:
                    continue
                u, v = (part.get(key) or (db.get(key) if key in db else None) for part in (halo, put))
                total += 4096
                if u == v:
                    continue
                if not u or not v:
                    blocks["подчанк только у одного"] += 1
                    continue
                (iu, pu), (iv, pv) = cube(u), cube(v)
                same = np.array([[p == q for q in pv] for p in pu])
                for at in np.flatnonzero(~same[iu, iv]):
                    cx, cz = struct.unpack_from("<ii", key)
                    x, z = cx * 16 + (at >> 8), cz * 16 + (at >> 4 & 15)
                    blocks[f"{pu[iu[at]][0]} / {pv[iv[at]][0]}".replace("minecraft:", "")] += 1
                    spots[int(x) // 12 * 12, int(z) // 12 * 12] += 1
    db.close()
    shutil.rmtree(root)
    _, mended = mend(plan, names)
    rest = {q: n for q, n in spots.items() if not any((q[0] + a >> 4, q[1] + b >> 4) in mended for a in (0, 11) for b in (0, 11))}
    print(f"вне домов, которые склейка берёт целиком: разных {sum(rest.values())} в {len(rest)} местах", sorted(rest.items(), key=lambda q: -q[1])[:12])
    print(f"стыки: сверено {total / 1e6:.1f} млн блоков, разных {sum(blocks.values())} в {len(spots)} местах")
    print("  чаще всего:", dict(blocks.most_common(12)))
    print("  где:", spots.most_common(12))


def main(area, what="all", *names):
    plan = Plan(area)
    if what in ("one", "count"):
        return {"one": one, "count": count}[what](plan, *names)
    if what in ("all", "split"):
        split(plan)
    if what in ("all", "windows"):
        windows(plan, list(names) or plan.names())
    if what in ("all", "seams"):
        seams(plan, list(names) or plan.names())
    if what in ("all", "merge"):
        merge(plan)
    if what in ("all", "verify"):
        for source in ("merged", "arnis"):
            verify(plan, source, list(names) or plan.names())
        picture(plan)


if __name__ == "__main__":
    main(*sys.argv[1:])
