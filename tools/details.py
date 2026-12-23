"""Уличные детали по данным OSM: мостовая, вывески, названия улиц, террасы кафе, машины,
клумбы, пушки, танки, фигуры памятников.

Всё ставится только на свободное ровное место. Проходы шириной 4 блока по осям пешеходных
улиц и проезжая часть остаются пустыми.
"""
import math
import re
import zlib

import numpy as np
from shapely.geometry import LineString, Point

from bedrock import MIN_Y, write_nbt
from craft import wrap
from osm import cover
from smooth import surface

OUT = {(0, -1): 2, (0, 1): 3, (-1, 0): 4, (1, 0): 5}  # facing_direction таблички на стене
STAIRS = {(1, 0): 0, (-1, 0): 1, (0, 1): 2, (0, -1): 3}  # weirdo_direction: где высокая сторона
FORMS = {"statue", "bust", "sculpture"}
BRONZE = ("polished_blackstone", "polished_blackstone_stairs", "polished_blackstone_wall")
MARBLE = ("quartz_block", "quartz_stairs", "diorite_wall")
STONE = ("polished_andesite", "polished_andesite_stairs", "andesite_wall")
PARKING = {"residential", "unclassified", "tertiary", "living_street", "secondary"}
FOOD = {"cafe", "restaurant", "bar", "pub", "fast_food", "ice_cream", "biergarten"}
VEHICLES = {"primary", "secondary", "tertiary", "residential", "unclassified", "living_street", "service", "trunk", "primary_link", "secondary_link", "tertiary_link"}
WIDTH = {"primary": 7, "secondary": 6, "tertiary": 5, "trunk": 8}
NOT_WALL = re.compile(r"air$|door|slab|stairs|pane|fence|leaves|sign|banner|carpet|lantern|_wall$|bars|light_block|pot$|vine|torch|chain|water|ladder|button")
PLANTS = re.compile(r"^air$|light_block|short_grass|tall_grass|fern|tulip|poppy|dandelion|daisy|bluet|allium|cornflower|lily|lilac|peony|rose_bush|bush$|petals|mushroom$|leaf_litter")
PAVING = re.compile(r"^(stone_bricks|cracked_stone_bricks|polished_andesite|andesite|smooth_stone|stone|cobblestone|light_gray_concrete|gravel)$")


def pick(key, options):
    """Постоянный выбор по имени: при пересборке результат тот же."""
    return options[zlib.crc32(str(key).encode()) % len(options)]


def street_zones(osm, shape):
    """Маски: пешеходные зоны, проезжая часть с запасом, проходы, которые нельзя занимать, и оси всех путей."""
    walk, drive, keep, axes = [], [], [], []
    for w in osm.ways.values():
        t = w.get("tags", {})
        kind = t.get("highway")
        if not kind or "tunnel" in t:
            continue
        p = osm.line(w)
        if len(p) < 2:
            continue
        if kind == "pedestrian":
            area = osm.area(w) if t.get("area") == "yes" or p[0] == p[-1] else None
            if area:
                walk.append(area)
            else:
                walk.append(LineString(p).buffer(8))
                keep.append(LineString(p).buffer(2.2))
        elif kind in VEHICLES:
            drive.append(LineString(p).buffer(WIDTH.get(kind, 4)))
            axes.append(LineString(p).buffer(0.9))
        elif kind in ("footway", "path", "steps", "cycleway"):
            keep.append(LineString(p).buffer(1.3))
            axes.append(LineString(p).buffer(1.3))
    for r in osm.rels:
        if r.get("tags", {}).get("highway") == "pedestrian" and (a := osm.area(r)):
            walk.append(a)
    drive = cover(drive, shape)
    return cover(walk, shape) & ~drive, drive, cover(keep, shape) | drive, cover(axes, shape)


def pave(w, walk, outdoors):
    """Пешеходные улицы и площади: плиты с швами по сетке вместо серой каши."""
    top, _ = surface(w)
    i, k = np.indices(top.shape)
    here = w.blocks[i, top, k]
    m = walk & outdoors & w.ids(lambda n: bool(PAVING.search(n)))[here] & (w.blocks[i, top + 1, k] == w.air)
    x, z = i + w.ox, k + w.oz
    seam = (x % 6 == 0) | (z % 6 == 0)
    knot = (x % 6 == 0) & (z % 6 == 0)
    tile = (x // 6 + z // 6) % 2 == 0
    new = np.where(knot, w.block("polished_deepslate"), np.where(seam, w.block("smooth_stone"), np.where(tile, w.block("polished_andesite"), w.block("andesite"))))
    w.blocks[i[m], top[m], k[m]] = new[m]
    print(f"мостовая: {m.sum()} блоков")


class Details:
    def __init__(self, w, osm, N, D, buildings, label, keep, drive, axes, own, replaced, shops, gates, core=None):
        self.core, self.last = core, None
        self.w, self.osm, self.N, self.D, self.keep, self.drive, self.axes = w, osm, N, D, keep, drive, axes
        self.shape = N.shape
        self.label = label
        self.buildings, self.own, self.replaced, self.shops = buildings, own, replaced, shops
        self.top, _ = surface(w)
        self.used = own | gates
        self.block_doors()
        self.signs = set()
        self.solid = w.ids(lambda n: not NOT_WALL.search(n))
        self.glass = w.ids(lambda n: "glass" in n)
        self.soft = w.ids(lambda n: bool(PLANTS.search(n)))
        self.count = {}
        # клетки у фасадов: снаружи дома, а сосед внутри
        self.front = []
        for (dx, dz), face in OUT.items():
            inner = np.roll(self.label, (dx, dz), (0, 1))
            xs, zs = np.nonzero((self.label == 0) & (inner > 0) & (self.top > 0))
            self.front.append(np.column_stack([xs, zs, np.full(len(xs), dx), np.full(len(xs), dz), inner[xs, zs]]))
        self.front = np.concatenate(self.front)
        self.front = self.front[((self.front[:, :2] > 3) & (self.front[:, :2] < np.array(self.shape) - 4)).all(1)]  # у края мира или окна стены может не быть
        # на своих зданиях вывески уже есть
        self.front = self.front[~own[self.front[:, 0], self.front[:, 1]]]
        self.front = self.front[[buildings[n - 1][0]["id"] not in replaced for n in self.front[:, 4]]]
        self.by_house, self.by_tile = {}, {}
        for i, (x, z, _, _, n) in enumerate(self.front.tolist()):
            self.by_house.setdefault(n, []).append(i)
            self.by_tile.setdefault((x // 32, z // 32), []).append(i)

    def block_doors(self):
        """Перед входами ничего не ставим: два блока вокруг каждой двери у земли."""
        x, y, z = np.nonzero(self.w.ids(lambda n: n.endswith("_door"))[self.w.blocks])
        for a in range(-2, 3):
            for c in range(-2, 3):
                i, k = np.clip(x + a, 0, self.shape[0] - 1), np.clip(z + c, 0, self.shape[1] - 1)
                near = np.abs(y - self.top[i, k]) <= 2
                self.used[i[near], k[near]] = True

    def add(self, what, n=1):
        """Считает поставленное. Если город делается по окнам, чужое не считаем: место узнаём по последнему блоку."""
        if self.core and self.last and not (self.core[0] <= self.last[0] + self.w.ox < self.core[2] and self.core[1] <= self.last[1] + self.w.oz < self.core[3]):
            return
        self.count[what] = self.count.get(what, 0) + n

    def b(self, name, **states):
        i = self.w.block(name, **states)
        if i >= len(self.solid):  # палитра выросла
            names = self.w.names[len(self.solid) :]
            self.solid = np.append(self.solid, [not NOT_WALL.search(n) for n in names])
            self.glass = np.append(self.glass, ["glass" in n for n in names])
            self.soft = np.append(self.soft, [bool(PLANTS.search(n)) for n in names])
        return i

    def put(self, x, y, z, name, **states):
        self.last = x, z
        self.w.blocks[x, y, z] = self.b(name, **states)
        self.w.entities.pop((x + self.w.ox, y + MIN_Y, z + self.w.oz), None)  # табличка, которая тут была

    def floor(self, x, z):
        """Индекс первого свободного блока над землёй."""
        return self.N[x, z] // 2 + 1 + self.N[x, z] % 2 if self.D[x, z] else self.top[x, z] + 1

    def flat(self, x0, z0, x1, z1, height, paved=True):
        """Высота пола, если прямоугольник ровный и пустой, иначе None."""
        if x0 < 0 or z0 < 0 or x1 >= self.shape[0] or z1 >= self.shape[1]:
            return None
        s = np.s_[x0 : x1 + 1, z0 : z1 + 1]
        if self.used[s].any() or self.label[s].any() or self.drive[s].any() or self.axes[s].any():
            return None
        if paved:
            n = self.N[s]
            if not self.D[s].all() or self.keep[s].any() or (n != n[0, 0]).any() or n[0, 0] % 2:
                return None
            y = int(n[0, 0]) // 2 + 1
        else:
            t = np.array([[self.floor(x, z) for z in range(z0, z1 + 1)] for x in range(x0, x1 + 1)])
            if (t != t[0, 0]).any() or t[0, 0] < 5:
                return None
            y = int(t[0, 0])
        box = self.w.blocks[x0 : x1 + 1, y : y + height, z0 : z1 + 1]
        return y if self.soft[box].all() else None

    def take(self, x0, z0, x1, z1, y, height):
        self.w.blocks[x0 : x1 + 1, y : y + height, z0 : z1 + 1] = self.w.air
        self.used[x0 : x1 + 1, z0 : z1 + 1] = True

    def text(self, x, y, z, text, color):
        side = {"FilteredText": "", "HideGlowOutline": False, "IgnoreLighting": True, "PersistFormatting": True,
                "SignTextColor": color - (1 << 32) if color >= 1 << 31 else color, "Text": text, "TextOwner": ""}
        X, Y, Z = x + self.w.ox, y + MIN_Y, z + self.w.oz
        nbt = {"BackText": side | {"Text": ""}, "FrontText": side, "IsWaxed": True, "LockedForEditingBy": 0, "id": "Sign", "isMovable": True, "x": X, "y": Y, "z": Z}
        raw = write_nbt(nbt)
        self.w.entities[X, Y, Z] = (None, raw)

    def wall_sign(self, x, y, z, face, text, kind, color):
        self.put(x, y, z, kind, facing_direction=face)
        self.text(x, y, z, wrap(text), color)
        self.signs.add((x, z))

    def near_front(self, px, pz, reach, label=None):
        if label:
            near = self.by_house.get(label, [])
        else:
            a, b, c, d = (int(v) // 32 for v in (px - reach - 1, px + reach + 1, pz - reach - 1, pz + reach + 1))
            near = sorted(i for x in range(a, b + 1) for z in range(c, d + 1) for i in self.by_tile.get((x, z), ()))
        f = self.front[near] if near else self.front[:0]
        d = np.hypot(f[:, 0] + 0.5 - px, f[:, 1] + 0.5 - pz)
        order = np.argsort(d, kind="stable")
        return f[order[d[order] <= reach]]

    def slot(self, x, z, dx, dz, heights):
        """Высота, на которой на стене есть место для таблички."""
        if any((x + a, z + c) in self.signs for a in (-1, 0, 1) for c in (-1, 0, 1)):
            return None
        y0 = self.floor(x, z)
        for want_opaque in (True, False):
            for h in heights:
                y = y0 + h
                if y + 1 >= self.w.blocks.shape[1]:
                    continue
                wall = self.w.blocks[x - dx, y, z - dz]
                if self.solid[wall] and (not self.glass[wall] or not want_opaque) and self.w.blocks[x, y, z] == self.w.air:
                    return y
        return None

    # --- вывески и террасы

    def places(self):
        """Заведения с именем: точки и дома."""
        out = []
        done = {key for key, *_ in self.shops}  # у этих витрина уже есть
        for i, t in self.osm.point_tags:
            if i not in done:
                out.append((self.osm.nodes[i], t, None))
        for n, (e, a) in enumerate(self.buildings, 1):
            if ("дом", n) not in done:
                out.append(((a.centroid.x, a.centroid.y), e["tags"], n))
        keys = ("shop", "amenity", "tourism", "office", "craft", "leisure", "historic")
        skip = {"information", "artwork", "bench", "memorial", "monument", "archaeological_site", "cannon", "tank", "vehicle", "technical_monument"}
        for p, t, n in out:
            kind = next((t[k] for k in keys if t.get(k) not in (None, "yes", "no") and t[k] not in skip), None)
            inside = 0 <= p[0] < self.shape[0] and 0 <= p[1] < self.shape[1]
            if kind and t.get("name") and inside and not self.own[int(p[0]), int(p[1])]:
                yield p, t, kind, n

    def shop_signs(self):
        for _, _, x, z, *_ in self.shops:
            self.signs.add((x, z))
        for _, _, x, z, dx, dz, t in self.shops:
            if (t.get("amenity") in FOOD or t.get("shop") in FOOD) and t.get("outdoor_seating") != "no":
                self.terrace(x, z, dx, dz, t.get("name", "кафе"), 5 if t.get("outdoor_seating") == "yes" else 3)
        seen = set()
        style = {"museum": ("darkoak_wall_sign", 0xFFFFD75E), "theatre": ("crimson_wall_sign", 0xFFFFD75E), "gallery": ("darkoak_wall_sign", 0xFFFFFFFF),
                 "bank": ("warped_wall_sign", 0xFFFFFFFF), "pharmacy": ("bamboo_wall_sign", 0xFF1E8C2F), "hotel": ("mangrove_wall_sign", 0xFFFFE9B0)}
        for p, t, kind, label in sorted(self.places(), key=lambda r: (r[2] not in style, r[1]["name"])):
            label = label or int(self.label[int(p[0]), int(p[1])])
            key = (t["name"], label)
            if key in seen:
                continue
            food = kind in FOOD
            wood, color = style.get(kind, ("darkoak_wall_sign", 0xFFFFC65C) if food else (pick(t["name"], ["spruce_wall_sign", "darkoak_wall_sign", "mangrove_wall_sign", "warped_wall_sign"]), 0xFFFFFFFF))
            cand = self.near_front(*p, 40 if label else 6, label or None)
            for paved in (True, False):  # сначала стена у мостовой, потом любая
                hit = next(((c, y) for c in cand if (self.D[c[0], c[1]] or not paved) and (y := self.slot(*c[:4], (2, 3, 4)))), None)
                if hit:
                    break
            if not hit:
                self.add("вывески без места")
                continue
            seen.add(key)
            (x, z, dx, dz, _), y = hit
            self.wall_sign(x, y, z, OUT[dx, dz], t["name"], wood, color)
            self.add("вывески")
            if food and t.get("outdoor_seating") != "no":
                self.terrace(x, z, dx, dz, t["name"], 5 if t.get("outdoor_seating") == "yes" else 3)

    def table(self, cx, cz, along_x, seed, wood, parasol, free_walk=False):
        """Стол с двумя стульями 3×3, иногда под зонтом."""
        if free_walk:
            keep, self.keep = self.keep, self.drive
        y = self.flat(cx - 1, cz - 1, cx + 1, cz + 1, 5)
        if free_walk:
            self.keep = keep
        if y is None:
            return False
        self.take(cx - 1, cz - 1, cx + 1, cz + 1, y, 4)
        ends = (((-1, 0), 1), ((1, 0), 0)) if along_x else (((0, -1), 3), ((0, 1), 2))
        for (dx, dz), d in ends:
            self.put(cx + dx, y, cz + dz, f"{wood}_stairs", upside_down_bit=False, weirdo_direction=d)
        self.put(cx, y, cz, f"{wood}_fence")
        if parasol:
            self.put(cx, y + 1, cz, f"{wood}_fence")
            self.put(cx, y + 2, cz, f"{wood}_fence")
            main, trim = pick(seed, [("red_wool", "white_wool"), ("green_wool", "white_wool"), ("white_wool", "white_wool"), ("yellow_wool", "white_wool"), ("brown_wool", "white_wool"), ("blue_wool", "white_wool")])
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    self.put(cx + dx, y + 3, cz + dz, trim if dx and dz else main)
        else:
            self.put(cx, y + 1, cz, f"{wood}_pressure_plate", redstone_signal=0)
        self.add("столики")
        return True

    def terrace(self, x, z, dx, dz, name, limit):
        sx, sz = abs(dz), abs(dx)
        wood = pick(name, ["dark_oak", "spruce", "birch", "jungle"])
        got = 0
        for r in (2, 3, 6, 7):
            for s in (0, 4, -4, 8, -8):
                if got < limit and self.table(x + dx * r + sx * s, z + dz * r + sz * s, bool(sx), name, wood, got % 2 == 0):
                    got += 1
        if got:
            self.add("террасы")

    def seating_areas(self):
        for w in self.osm.ways.values():
            t = w.get("tags", {})
            if t.get("leisure") != "outdoor_seating" or not (a := self.osm.area(w)):
                continue
            x0, z0, x1, z1 = (int(v) for v in a.bounds)
            for n, x in enumerate(range(x0 + 1, x1, 4)):
                for m, z in enumerate(range(z0 + 1, z1, 4)):
                    if a.contains(Point(x + 0.5, z + 0.5)):
                        self.table(x, z, True, t.get("name", w["id"]), "spruce", (n + m) % 2 == 0, free_walk=True)

    # --- названия улиц и таблички

    def street_names(self):
        streets = {}
        for w in self.osm.ways.values():
            t = w.get("tags", {})
            if t.get("highway") in VEHICLES | {"pedestrian"} and t.get("name"):
                p = self.osm.line(w)
                if len(p) > 1:
                    streets.setdefault(t["name"], []).append(LineString(p))
        for name, lines in sorted(streets.items()):
            placed = []
            for ln in lines:
                for d in np.arange(4, max(5, ln.length), 12):
                    p = ln.interpolate(d)
                    if not (0 <= p.x < self.shape[0] and 0 <= p.y < self.shape[1]) or any(math.dist(q, (p.x, p.y)) < 55 for q in placed):
                        continue
                    for x, z, dx, dz, _ in self.near_front(p.x, p.y, 15):
                        if (p.x - x) * dx + (p.y - z) * dz > 1 and (y := self.slot(x, z, dx, dz, (3, 4))):
                            self.wall_sign(x, y, z, OUT[dx, dz], name, "warped_wall_sign", 0xFFFFFFFF)
                            placed.append((p.x, p.y))
                            self.add("названия улиц")
                            break

    def plaques(self):
        """Таблички на столбиках у памятников, стендов и раскопок."""
        items = [(self.osm.nodes[i], t) for i, t in self.osm.point_tags]
        for w in self.osm.ways.values():
            if "tags" in w and "building" not in w["tags"] and (a := self.osm.area(w)) and a.area < 3000:
                x0, z0, x1, z1 = a.bounds
                items.append(((a.centroid.x, z1 + 1), w["tags"]))
        for p, t in items:
            what = t.get("historic") or t.get("tourism")
            if not t.get("name") or what not in ("memorial", "monument", "artwork", "information", "archaeological_site", "viewpoint", "attraction", "city_gate", "castle", "ruins", "cannon", "tank", "vehicle"):
                continue
            cx, cz = int(p[0]), int(p[1])
            ring = sorted(((a, c) for a in range(-4, 5) for c in range(-4, 5)), key=lambda q: math.hypot(*q))
            for a, c in ring:
                x, z = cx + a, cz + c
                if 0 <= x < self.shape[0] and 0 <= z < self.shape[1] and not self.keep[x, z] and self.N[x, z] % 2 == 0 and (y := self.flat(x, z, x, z, 2, paved=False)):
                    self.take(x, z, x, z, y, 2)
                    turn = round((math.degrees(math.atan2(-a, c)) % 360) / 22.5) % 16
                    self.put(x, y, z, "spruce_standing_sign", ground_sign_direction=turn)
                    self.text(x, y, z, wrap(t["name"]), 0xFFFFFFFF)
                    self.add("таблички у памятников")
                    break

    # --- предметы

    def spot(self, p, half_x, half_z, height, reach=5):
        """Ближайшее к точке ровное место нужного размера на любой земле."""
        cx, cz = int(p[0]), int(p[1])
        for a, c in sorted(((a, c) for a in range(-reach, reach + 1) for c in range(-reach, reach + 1)), key=lambda q: math.hypot(*q)):
            y = self.flat(cx + a - half_x, cz + c - half_z, cx + a + half_x, cz + c + half_z, height, paved=False)
            if y:
                self.take(cx + a - half_x, cz + c - half_z, cx + a + half_x, cz + c + half_z, y, height)
                return cx + a, y, cz + c
        return None

    def cannon(self, p, seed):
        if not (s := self.spot(p, 1, 1, 2, reach=8)):
            return
        x, y, z = s
        f = pick(seed, [1, -1])
        self.put(x, y, z, "polished_blackstone")
        self.put(x + f, y, z, "polished_blackstone_slab", minecraft__vertical_half="top")
        self.put(x - f, y, z, "spruce_stairs", upside_down_bit=False, weirdo_direction=0 if f > 0 else 1)
        self.put(x, y, z - 1, "dark_oak_trapdoor", direction=3, open_bit=True, upside_down_bit=False)
        self.put(x, y, z + 1, "dark_oak_trapdoor", direction=2, open_bit=True, upside_down_bit=False)
        self.add("пушки")

    def tank(self, p, seed):
        if not (s := self.spot(p, 3, 1, 3, reach=11)):
            return
        x, y, z = s
        f = pick(seed, [1, -1])
        hull = pick(seed, ["green_concrete", "green_terracotta", "gray_concrete"])
        for dx in (-2, -1, 0, 1):
            self.put(x + dx * f, y, z - 1, "black_concrete")
            self.put(x + dx * f, y, z + 1, "black_concrete")
            self.put(x + dx * f, y, z, hull)
        for dx in (-1, 0):
            for dz in (-1, 0, 1):
                self.put(x + dx * f, y + 1, z + dz, hull)
        for dx in (1, 2, 3):
            self.put(x + dx * f, y + 1, z, "lightning_rod", facing_direction=5 if f > 0 else 4, powered_bit=False)
        self.put(x - f, y + 2, z, "polished_deepslate_slab", minecraft__vertical_half="bottom")
        self.add("танки")

    def kiosk(self, p, name):
        if not (s := self.spot(p, 2, 1, 4, reach=4)):
            return
        x, y, z = s
        for dx in range(-1, 2):
            for dz in range(-1, 2):
                edge = dx or dz
                self.put(x + dx, y + 3, z + dz, "smooth_stone_slab", minecraft__vertical_half="bottom")
                if edge:
                    self.put(x + dx, y, z + dz, "yellow_concrete")
                    self.put(x + dx, y + 1, z + dz, "yellow_concrete" if dx and dz else "glass")
                    self.put(x + dx, y + 2, z + dz, "yellow_concrete")
        self.put(x, y, z, "light_gray_concrete")
        for side, face in ((-2, 4), (2, 5)):
            self.wall_sign(x + side, y + 2, z, face, name, "darkoak_wall_sign", 0xFFFFC65C)
        self.add("киоски")

    # --- фигуры памятников: в Bedrock Arnis ставит вместо них столбик из трёх блоков

    def wall(self, x, y, z, name):
        self.put(x, y, z, name, wall_connection_type_east="none", wall_connection_type_north="none", wall_connection_type_south="none", wall_connection_type_west="none", wall_post_bit=True)

    def person(self, x, y, z, face, cast, sword=False):
        """Фигура в три блока лицом по face: (dx, dz)."""
        block, stairs, post = cast
        sx, sz = -face[1], face[0]
        for h in (0, 1):
            self.put(x, y + h, z, block)
        self.wall(x, y + 2, z, post)
        for side in (1, -1):  # плечи: высокая сторона ступеньки у тела
            ax, az = sx * side, sz * side
            self.put(x + ax, y + 1, z + az, stairs, upside_down_bit=True, weirdo_direction=STAIRS[-ax, -az])
        if sword:
            self.put(x + sx, y + 2, z + sz, "lightning_rod", facing_direction=1, powered_bit=False)

    def rider(self, x, y, z, face, cast):
        """Всадник на высоком постаменте, рука указывает вперёд."""
        block, stairs, post = cast
        fx, fz = face
        sx, sz = -fz, fx
        for a in range(-2, 3):
            for c in (-1, 0, 1):
                for h in range(3):
                    self.put(x + fx * a + sx * c, y + h, z + fz * a + sz * c, "polished_diorite" if h < 2 else "polished_andesite")
        y += 3
        at = lambda a: (x + fx * a, z + fz * a)
        for a in (-1, 1):
            px, pz = at(a)
            self.wall(px, y, pz, post)
        for a in (-1, 0, 1):
            px, pz = at(a)
            self.put(px, y + 1, pz, block)
        px, pz = at(-2)
        self.put(px, y + 1, pz, stairs, upside_down_bit=True, weirdo_direction=STAIRS[fx, fz])
        px, pz = at(2)
        self.put(px, y + 1, pz, stairs, upside_down_bit=True, weirdo_direction=STAIRS[-fx, -fz])
        self.put(px, y + 2, pz, block)
        px, pz = at(3)
        self.put(px, y + 2, pz, stairs, upside_down_bit=True, weirdo_direction=STAIRS[-fx, -fz])
        self.put(x, y + 2, z, block)
        self.put(x, y + 3, z, block)
        self.wall(x, y + 4, z, post)
        px, pz = at(1)
        self.put(px, y + 3, pz, "lightning_rod", facing_direction=OUT[fx, fz], powered_bit=False)

    def figures(self):
        items = [(self.osm.nodes[i], t, i) for i, t in self.osm.point_tags]
        for w in self.osm.ways.values():
            t = w.get("tags", {})
            if t.get("memorial") in FORMS or t.get("artwork_type") in FORMS:
                ring = self.osm.line(w)
                ring = ring[:-1] if len(ring) > 2 and ring[0] == ring[-1] else ring
                items.append((np.mean(ring, axis=0), t, w["id"]))
        for p, t, seed in items:
            form = t.get("artwork_type") if t.get("tourism") == "artwork" else t.get("memorial") if t.get("historic") == "memorial" else None
            if form not in FORMS or not (6 <= p[0] < self.shape[0] - 6 and 6 <= p[1] < self.shape[1] - 6):
                continue
            cx, cz = round(p[0]), round(p[1])
            tops = {(x, z): self.top[x, z] for x in range(cx - 2, cx + 3) for z in range(cz - 2, cz + 3) if not self.label[x, z]}
            ground = min(tops.values(), default=0)
            (x, z), top = max(tops.items(), key=lambda q: q[1] - 0.01 * math.dist(q[0], (cx, cz)), default=((0, 0), 0))
            if not ground or not 3 <= top - ground <= 34:
                self.add("памятники без пьедестала")
                continue
            made = t.get("material", "")
            cast = MARBLE if "marble" in made else STONE if re.search("stone|concrete|granite", made) else BRONZE
            face = pick(seed, [(0, 1), (1, 0), (0, -1), (-1, 0)])
            if t.get("statue") == "equestrian":
                self.w.blocks[x - 2 : x + 3, ground + 2 : ground + 8, z - 2 : z + 3] = self.w.air
                self.rider(x, ground + 2, z, (0, 1), cast)
            elif form == "bust":
                self.put(x, top, z, cast[0])
                self.wall(x, top + 1, z, cast[2])
            elif form == "statue":
                column = "slab" in self.w.names[self.w.blocks[x, top, z]]
                self.person(x, top if column else top - 2, z, face, cast, sword=column)
            else:  # абстрактная скульптура
                self.wall(x, top - 1, z, cast[2])
                self.put(x, top + 1, z, cast[1], upside_down_bit=False, weirdo_direction=pick(seed, [0, 1, 2, 3]))
            self.used[x - 2 : x + 3, z - 2 : z + 3] = True
            self.add({"bust": "бюсты", "statue": "статуи"}.get(form, "скульптуры"))

    # --- машины у бордюров

    def car(self, cells, y, ux, uz, seed):
        """Машина 2×5: cells[длина][ширина], нос по направлению (ux, uz)."""
        paint = pick(seed, ["white", "white", "light_gray", "gray", "black", "red", "blue", "light_blue", "green", "yellow"])
        van = seed % 7 == 0
        for a, row in enumerate(cells):
            for x, z in row:
                self.put(x, y, z, "black_concrete" if a in (1, 3) else f"{paint}_concrete")
                if a in (1, 2, 3) or (van and a == 0):
                    self.put(x, y + 1, z, f"{paint}_concrete" if van and a < 2 else "gray_stained_glass")
                    self.put(x, y + 2, z, f"{paint}_carpet")
                self.used[x, z] = True
        self.add("машины")

    def parked_cars(self, road):
        uses, blocked = {}, []
        for w in self.osm.ways.values():
            if "highway" in w.get("tags", {}):
                for n in set(w["nodes"]):
                    uses.setdefault(n, []).append(w["tags"]["highway"])
        for n, kinds in uses.items():
            if n in self.osm.nodes and len(kinds) > 1:
                blocked.append((*self.osm.nodes[n], 8 if sum(k in VEHICLES for k in kinds) > 2 else 4))
        for i, t in self.osm.point_tags:
            if t.get("highway") in ("crossing", "bus_stop", "traffic_signals", "stop"):
                blocked.append((*self.osm.nodes[i], 6))
        blocked = np.array(blocked)
        for w in self.osm.ways.values():
            t = w.get("tags", {})
            if t.get("highway") not in PARKING or "tunnel" in t or "bridge" in t or len(line := self.osm.line(w)) < 2:
                continue
            ln = LineString(line)
            free = {1: 3.0, -1: 3.0}
            for d in np.arange(4, ln.length - 4, 1.0):
                if d % 56 == 0:  # каждые 56 м ряд начинается заново: иначе в соседних окнах города машины на границе встанут по-разному
                    free = {1: d + 5, -1: d + 5}
                p, q = ln.interpolate(d), ln.interpolate(d + 1)
                tx, tz = q.x - p.x, q.y - p.y
                if max(abs(tx), abs(tz)) < 0.93 or not (14 < p.x < self.shape[0] - 14 and 14 < p.y < self.shape[1] - 14):
                    continue
                if (np.hypot(blocked[:, 0] - p.x, blocked[:, 1] - p.y) < blocked[:, 2] - 0.01).any():  # допуск: ровно на границе соседние окна округлят по-разному
                    continue
                ux, uz = (1 if tx > 0 else -1, 0) if abs(tx) > abs(tz) else (0, 1 if tz > 0 else -1)
                cx, cz = int(p.x), int(p.y)
                reach = {}
                for side in (1, -1):
                    k = 0
                    while k < 12 and road[cx - uz * side * k, cz + ux * side * k]:
                        k += 1
                    reach[side] = k
                wide = reach[1] + reach[-1] - 1
                for side in (1, -1):
                    k = reach[side]
                    if d < free[side] or not 3 <= k < 12 or wide < 5 or (wide < 7 and side != pick(w["id"], [1, -1])):
                        continue
                    nose = side if "oneway" not in t else 1
                    cells = [[(cx - uz * side * c + ux * a * nose, cz + ux * side * c + uz * a * nose) for c in (k - 2, k - 1)] for a in range(-2, 3)]
                    flat = [c for row in cells for c in row]
                    n = [self.N[c] for c in flat]
                    if not all(road[c] and not self.used[c] and not self.axes[c] for c in flat) or max(n) - min(n) > 1:
                        continue
                    y = max(self.floor(*c) for c in flat)
                    if not all(self.soft[self.w.blocks[x, y : y + 3, z]].all() for x, z in flat):
                        continue
                    seed = zlib.crc32(f"{w['id']} {int(d)} {side}".encode())
                    free[side] = d + 6 + seed % 2
                    if seed % 10 < 7:
                        self.car(cells, y, ux, uz, seed // 10)

    def promenade(self):
        """Клумбы и скамейки двумя рядами вдоль пешеходных улиц."""
        for w in self.osm.ways.values():
            t = w.get("tags", {})
            if t.get("highway") != "pedestrian" or t.get("area") == "yes" or len(line := self.osm.line(w)) < 2:
                continue
            ln = LineString(line)
            for n, d in enumerate(np.arange(5, ln.length - 3, 7)):
                p, q = ln.interpolate(d), ln.interpolate(d + 1)
                tx, tz = q.x - p.x, q.y - p.y
                along_x = abs(tx) > abs(tz)
                for side in (1, -1):
                    for off in (4, 5):
                        x, z = int(p.x - tz * side * off), int(p.y + tx * side * off)
                        hx, hz = (1, 0) if along_x else (0, 1)
                        bench = (n + (side > 0)) % 2
                        y = self.flat(x - hx, z - hz, x + hx, z + hz, 3)
                        if y is None:
                            continue
                        self.take(x - hx, z - hz, x + hx, z + hz, y, 2)
                        back = (int(np.sign(x - p.x)), 0) if not along_x else (0, int(np.sign(z - p.y)))
                        for a in (-1, 0, 1):
                            if bench:
                                self.put(x + hx * a, y, z + hz * a, "spruce_stairs", upside_down_bit=False, weirdo_direction=STAIRS.get(back, 0))
                            else:
                                self.put(x + hx * a, y, z + hz * a, "moss_block")
                                self.put(x + hx * a, y + 1, z + hz * a, "flowering_azalea" if (a + n) % 2 else "azalea")
                        self.add("скамейки" if bench else "клумбы")
                        break

    def objects(self):
        for i, t in self.osm.point_tags:
            p = self.osm.nodes[i]
            if not (4 <= p[0] < self.shape[0] - 4 and 4 <= p[1] < self.shape[1] - 4):
                continue
            if t.get("historic") == "cannon":
                self.cannon(p, i)
            elif t.get("historic") in ("tank", "vehicle"):
                self.tank(p, i)
            elif t.get("shop") in ("kiosk", "newsagent") and not self.label[int(p[0]), int(p[1])]:
                self.kiosk(p, t.get("name", "Киоск"))
            elif t.get("emergency") == "fire_hydrant" and (s := self.spot(p, 0, 0, 2, reach=2)):
                self.put(*s, "red_concrete")
                self.add("гидранты")


def details(w, osm, N, D, road, buildings, label, keep, drive, axes, own, replaced, shops, gates, core=None):
    """core: x0, z0, x1, z1 окна в блоках мира, только там считаем поставленное. own: клетки своих зданий, replaced: id домов OSM, которые они заменили, shops: витрины типовых домов, gates: места перед дверями."""
    d = Details(w, osm, N, D, buildings, label, keep, drive, axes, own, replaced, shops, gates, core)
    d.figures()
    d.objects()
    d.seating_areas()
    d.shop_signs()
    d.street_names()
    d.promenade()
    d.plaques()
    d.parked_cars(road)
    print("детали: " + ", ".join(f"{k} {v}" for k, v in d.count.items()))
    return d
