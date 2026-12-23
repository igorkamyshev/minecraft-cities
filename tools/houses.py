"""Типовые дома: вместо коробок Arnis фасад по времени постройки, подъезд с лестницей, квартиры,
магазины там, где они есть в OSM, школы, конторы и гостиницы.

Каждый дом считается отдельно и ничего не знает о мире, кроме своего участка, поэтому дома
собираются параллельно. В мир их вклеивает основной процесс.
"""
import itertools
import math
import multiprocessing
import random
import re
import time
import zlib
from collections import Counter

import numpy as np
import shapely
import shapely.affinity
from shapely.geometry import box as rect

from bedrock import MIN_Y, write_nbt
from craft import FACING, OPP, STEP, wrap
from furnish import AIR, KITS, SHOP_OF, P, Space, door, slab, stair
from plan import COMMON, FIRST, STAIRS, SIDE, cut_rooms, flats, grow, inner, links, mask, place_core, route, sections
from walk import sweep
from styles import FLATS, HALL, HOUSE, KEEP, KEEP_AMENITY, KEEP_TOURISM, style, use_of

PAD = 4
STOREY = 4  # пол и три блока воздуха
RU = {"bedroom": "спальня", "kids": "детская", "living": "гостиная", "dining": "столовая", "entry": "прихожая", "kitchen": "кухня", "bath": "ванная", "pantry": "кладовая",
      "studio": "квартира-студия", "study": "кабинет", "classroom": "класс", "playroom": "группа", "office": "контора", "hotel": "номер", "ward": "палата", "toilets": "туалет",
      "library": "библиотека", "gym": "спортзал", "reception": "приёмная", "storage": "склад"}
# вывеска, если у заведения в OSM нет имени
NAMELESS = {"food": "Продавница", "bakery": "Пекара", "cafe": "Кафић", "clothes": "Бутик", "books": "Књижара", "pharmacy": "Апотека", "salon": "Фризер", "bank": "Мењачница",
            "tech": "Техника", "florist": "Цвећара", "clinic": "Ординација", "sport": "Теретана", "empty": "Издаје се", "office": "Канцеларија", "storage": "Магацин", "reception": "Рецепција"}
AWNING = {"food": "green", "bakery": "orange", "cafe": "red", "clothes": "black", "books": "blue", "pharmacy": "lime", "salon": "pink", "bank": "blue", "tech": "gray", "florist": "green",
          "clinic": "white", "sport": "yellow"}
SIGN = {"cafe": ("darkoak_wall_sign", 0xFFFFC65C), "pharmacy": ("bamboo_wall_sign", 0xFF1E8C2F), "bank": ("warped_wall_sign", 0xFFFFFFFF), "bakery": ("spruce_wall_sign", 0xFFFFE9B0)}
WET = {"bath", "kitchen", "toilets", "ward"}
LANE = {"flats": (23, 88, 10), "house": (22, 400, 10), "office": (22, 0, 9), "school": (44, 0, 12), "university": (44, 0, 12), "kindergarten": (38, 0, 11), "hospital": (24, 0, 9),
        "hotel": (20, 0, 8), "hall": (400, 0, 60)}  # площадь комнаты, площадь квартиры, предел длины комнаты
WIDE = {"office", "school", "university", "kindergarten", "hospital", "hotel"}  # дома с коридором во всю длину


class Front:
    """Клетка наружной стены и всё, что про неё надо знать фасаду."""
    __slots__ = ("c", "d", "q", "t", "size", "aligned", "bay", "bays", "off", "open", "street", "feet", "near", "yard", "zone")


class House:
    def __init__(self, job):
        self.__dict__.update(job)
        self.rnd = random.Random(self.seed + self.attempt)
        self.st = style(self.seed, self.tags, self.use, self.floors)
        self.ents, self.rooms, self.shops, self.signs, self.used, self.links, self.gates, self.note = [], [], [], [], [], [], [], Counter()
        self.edges = self.outline()

    # --- фасад

    def outline(self):
        out = []
        for poly in getattr(self.poly, "geoms", [self.poly]):
            for ring in (poly.exterior, *poly.interiors):
                p = np.array(ring.simplify(0.6).coords)
                for a, b in zip(p[:-1], p[1:]):
                    size = math.dist(a, b)
                    if size > 0.5:
                        out.append((*a, *b, size))
        return np.array(out)

    def fronts(self, m, whole):
        """Наружные клетки секции m: ближайшее ребро контура, место вдоль него, окно это или простенок."""
        st, out = self.st, []
        W = m & ~inner(m)
        e = self.edges
        for d, (dx, dz) in STEP.items():
            for x, z in np.argwhere(W):
                x, z = int(x), int(z)
                q = x + dx, z + dz
                if whole[q]:
                    continue
                f = Front()
                px, pz = x + 0.5, z + 0.5
                ux, uz = (e[:, 2] - e[:, 0]) / e[:, 4], (e[:, 3] - e[:, 1]) / e[:, 4]
                t = (px - e[:, 0]) * ux + (pz - e[:, 1]) * uz
                k = np.clip(t, 0, e[:, 4])
                far = np.hypot(e[:, 0] + ux * k - px, e[:, 1] + uz * k - pz) + 3 * (np.abs(ux * dx + uz * dz) > 0.8)
                i = int(np.argmin(far))
                size = float(e[i, 4])
                f.c, f.d, f.q, f.t, f.size = (x, z), d, q, float(t[i]), size
                f.aligned = min(abs(ux[i]), abs(uz[i])) < 0.03
                f.open = not self.others[q]
                f.feet = float(self.feet[q])
                f.near = float(self.far[q])
                f.yard, f.zone = int(self.depth[q]), int(self.zone[q])
                f.street = f.near < 17
                f.bays = max(1, int((size - 1) // st.step)) if size >= 3 else 0
                f.bay, f.off = -1, None
                if f.bays:
                    wide = size / f.bays
                    f.bay = min(max(int(f.t // wide), 0), f.bays - 1)
                    mid = (f.bay + 0.5) * wide
                    left = math.floor(mid) - st.wide // 2 if st.wide % 2 else round(mid) - st.wide // 2
                    off = math.floor(f.t) - left
                    if 0 <= off < st.wide and 1 <= math.floor(f.t) < size - 1:
                        f.off = off
                out.append(f)
        return out

    def face(self, f, k, r, h, last):
        """Блок фасада: этаж k, ряд r (0 это перекрытие), высота этажа h."""
        st = self.st
        glass = f.off is not None and f.open and 2 <= r < 2 + st.high and self.y + r > f.feet
        if not f.open:
            return P(st.wall) if st.kind in ("postwar", "block") else P("brick_block" if self.seed % 3 == 0 else st.wall)
        if last and st.mansard and k:
            return self.pane(f) if glass else P(st.tile) if r else P(st.trim)
        if glass:
            return self.pane(f)
        if not f.street:
            return P(st.base if k == 0 and r <= 1 else st.wall)
        if k == 0:
            if r <= 1:
                return P(st.base)
            if st.kind == "old" and r % 2 == 0:
                return P(st.trim)
        if r == 0 and st.kind in ("old", "interwar", "new", "school", "office"):
            return P(st.trim)
        if st.kind in ("postwar", "block", "office") and f.off is not None and r < 2:
            return P(st.trim)  # подоконный пояс
        if st.kind in ("old", "school") and (f.t < 1.01 or f.t > f.size - 1.01):
            return P(st.trim)
        if st.kind == "block" and r == 0:
            return P(st.trim)
        return P(st.wall)

    def pane(self, f):
        if self.st.kind == "office":
            return P("light_blue_stained_glass_pane" if f.aligned else "light_blue_stained_glass")
        return P("glass_pane" if f.aligned else "glass")

    # --- холст

    def start(self, bottom, top):
        self.yb = bottom
        self.a = np.zeros((*self.mask.shape, top - bottom), np.uint16)

    def put(self, x, y, z, b):
        if 0 <= y - self.yb < self.a.shape[2]:
            self.a[x, z, y - self.yb] = b

    def soft_put(self, q, y, b):
        """Накладная деталь перед стеной: только там, где нет чужого дома и не мешает прохожим."""
        if not self.others[q] and not self.mask[q] and y >= self.feet[q] + 2.4:
            self.put(q[0], y, q[1], b)

    def layer(self, m, y, b):
        if 0 <= y - self.yb < self.a.shape[2]:
            self.a[:, :, y - self.yb][m] = b

    # --- весь дом

    def build(self):
        whole = self.mask
        limit = 900 if self.use in WIDE or self.use == HALL else 460
        self.parts = sections(whole, limit)
        if not self.parts:
            return None
        ring = grow(whole) & ~whole & ~self.others
        around = self.feet[ring] if ring.any() else self.feet[whole]
        self.start(int(min(self.base[grow(whole)].min(), around.min() - 3)) - 1, int(around.max()) + 8 + (self.floors + 1) * STOREY + 16)
        left = whole.copy()
        for m in self.parts:
            left &= ~m
        for n, m in enumerate(self.parts):
            self.n = n
            self.section(m, whole)
        if left.any():  # узкие хвосты контура: просто стена
            y = int(np.median(around))
            for h in range(self.yb, min(self.eaves, y + self.floors * STOREY)):
                self.layer(left, h, P(self.st.base if h <= y else self.st.wall))
        return self

    def entrance(self, fronts, I):
        """Где подъезд: ровное место у стены, куда можно дойти с дороги, ближе к улице или к входу из OSM."""
        best = None
        line = {(f.c, f.d) for f in fronts}
        for f in fronts:
            p = f.c[0] - STEP[f.d][0], f.c[1] - STEP[f.d][1]
            if not f.open or not I[p] or f.yard > 50:
                continue
            tx, tz = STEP[SIDE[f.d]]
            side = sum(((f.c[0] + tx * s, f.c[1] + tz * s), f.d) in line for s in (1, -1))
            if side < 1:
                continue
            cost = 60 * f.yard + f.near + 3 * (2 - side) + 2 * abs(f.t / f.size - 0.5) + 2 * abs(f.feet - self.usual)
            if self.entries:
                d, main = min((math.dist(e[:2], (f.c[0] + 0.5, f.c[1] + 0.5)), e[2]) for e in self.entries)
                if d < 3.5:
                    cost -= 40 + 10 * main - 4 * d
            if any(abs(f.c[0] - c[0]) + abs(f.c[1] - c[1]) < 4 for c in self.ban):  # в прошлый раз через этот вход пройти не вышло
                cost += 100
            if best is None or cost < best[0]:
                best = cost, f, p
        return best and best[1:]

    def yard_doors(self, I, fronts, spot, core, ground):
        """Чёрный ход: во двор, куда с улицы иначе не попасть. Коридор до него дописывается в ground."""
        out = []
        home = spot[0].yard
        for zone in dict.fromkeys(f.zone for f in fronts if home < f.yard < 50):  # по порядку фасадов: номера дворов в соседних окнах города разные
            best = None
            line = {(f.c, f.d) for f in fronts}
            for f in fronts:
                if f.zone != zone:
                    continue
                p = f.c[0] - STEP[f.d][0], f.c[1] - STEP[f.d][1]
                level = math.ceil(f.feet)
                tx, tz = STEP[SIDE[f.d]]
                if not I[p] or core and core.stairs & {p} or abs(level - self.y) > 1 or level != self.y and level != f.feet:
                    continue
                if not all(((f.c[0] + tx * s, f.c[1] + tz * s), f.d) in line for s in (1, -1)) or any(abs(f.c[0] - c[0]) + abs(f.c[1] - c[1]) < 3 for c in self.taken):
                    continue
                goal = min(abs(p[0] - x) + abs(p[1] - z) for x, z in core.hall) if core else 0
                cost = goal + 6 * (level != self.y)
                if best is None or cost < best[0]:
                    best = cost, f, p, level
            if not best:
                self.note["дворов без чёрного хода"] += 1
                continue
            _, f, p, level = best
            if core:
                goal = {(int(a), int(b)) for a, b in np.argwhere(ground)}
                avoid = {(int(a), int(b)) for a, b in np.argwhere(grow(mask(core.stairs, I.shape)))} - goal
                way = [p] if p in goal else route(I, p, goal, avoid) or route(I, p, goal, core.stairs)
                if not way:
                    self.note["дворов без чёрного хода"] += 1
                    continue
                for c in way:
                    ground[c] = True
            self.taken.append(f.c)
            out.append((f, p, level))
        return out

    def back_door(self, f, p, level, y):
        c, q = f.c, f.q
        self.gates.append(q)
        self.put(c[0], level - 1, c[1], P(self.st.hall[0]))
        self.put(c[0], level, c[1], door(self.st.door, f.d))
        self.put(c[0], level + 1, c[1], door(self.st.door, f.d, upper=True))
        self.put(c[0], level + 2, c[1], P(self.st.trim))
        for j in (0, 1):
            self.put(q[0], level + j, q[1], AIR)
        if level < y:  # двор ниже: ступень снаружи
            self.put(c[0], y - 1, c[1], P(self.st.hall[0]))
            self.put(c[0], y, c[1], door(self.st.door, f.d))
            self.put(c[0], y + 1, c[1], door(self.st.door, f.d, upper=True))
            self.put(c[0], y + 2, c[1], P(self.st.trim))
            self.put(q[0], level, q[1], stair("polished_andesite", OPP[f.d]))
            self.put(q[0], level + 1, q[1], AIR)
            self.put(q[0], level + 2, q[1], AIR)
        elif level > y:  # двор выше: ступень внутри
            self.put(p[0], y, p[1], stair("polished_andesite", f.d))
            for cell in (p, (p[0] - STEP[f.d][0], p[1] - STEP[f.d][1])):
                if self.a[cell[0], cell[1], y + 2 - self.yb] == P("lantern", hanging=True):
                    self.put(cell[0], y + 2, cell[1], AIR)
        self.note["чёрных ходов"] += 1

    def section(self, m, whole):
        st = self.st
        X, Z = m.shape
        I = inner(m)
        fronts = self.fronts(m, whole)
        openings = [f for f in fronts if f.open]
        ring = [f.feet for f in openings] or [float(np.median(self.feet[m]))]
        self.usual, self.taken = float(np.median(ring)), []
        spot = self.entrance(openings, I) if I.sum() >= 12 else None
        self.y = y0 = math.ceil(spot[0].feet if spot else self.usual)
        shops = [p for p in self.pois if m[p["cell"]]]
        high = STOREY + (1 if shops and self.floors > 1 or self.use in ("school", "university", HALL) or st.kind == "old" and self.floors > 2 else 0)
        hs = [high + 1 if self.use == HALL and self.floors == 1 else high] + [STOREY] * (self.floors - 1)
        ys = [y0 + sum(hs[:k]) for k in range(self.floors + 1)]  # высота ног на каждом этаже и на крыше
        self.eaves = ys[-1]
        roofed = st.flat and self.floors > 2
        # фундамент: заливка от нижнего края земли вокруг, чтобы под домом не было пустоты
        for y in range(self.yb, y0 - 1):
            self.layer(m & (self.low <= y), y, P("stone"))
            self.layer(m & ~I & (self.low <= y), y, P(st.base))
        self.layer(m, y0 - 2, P("stone"))
        self.front0 = openings

        w = 2 if I.sum() > 170 and self.use != HOUSE or self.use in WIDE and I.sum() > 110 else 1
        core = None
        if self.floors > 1 and I.sum() >= 26 and spot:
            door_at = spot[1]
            far = 2 if max(hs) > STOREY else 1
            for width in dict.fromkeys((w, 1)):
                free = I.copy()
                free[door_at] = False
                if core := place_core(free, width, far, door_at, (X, Z)):
                    break
        way = []
        if spot and core:
            avoid = {(int(a), int(b)) for a, b in np.argwhere(grow(mask(core.stairs, (X, Z))))} - core.hall
            way = route(I, spot[1], core.hall, avoid) or route(I, spot[1], core.hall, core.stairs)
            if not way:
                core = None
        if spot and not core and self.floors > 1:
            self.note["без лестницы"] += 1
        if not spot:
            self.note["без входа"] += 1

        mu, up_fronts = m, fronts
        if st.erker and self.floors > 2:
            mu = self.bow(m, fronts, ys[1])
            if mu is not m:
                up_fronts = self.fronts(mu, whole | mu)
        Iu = inner(mu)

        stairs = mask(core.stairs, (X, Z)) if core else np.zeros((X, Z), bool)
        hall = mask(core.hall, (X, Z)) if core else np.zeros((X, Z), bool)
        lane = self.lane(I, core, stairs, hall) if core and self.use in WIDE else hall
        ground = lane | mask(way, (X, Z)) if core else hall
        self.taken = [spot[0].c] if spot else []
        self.used += self.taken
        self.backs = self.yard_doors(I, openings, spot, core, ground) if spot and (core or self.floors == 1) else []
        if spot:
            self.links.append((spot[0].zone, [f.zone for f, *_ in self.backs]))

        for k in range(self.floors):
            self.y = ys[k]
            if k == 0:
                plan = self.scheme(I, ground, stairs, openings, shops, k, spot, core) if spot or shops else None
                if plan and not core and not plan.kind and not plan.shops:  # ни одной комнаты: иначе дом вышел бы сплошным
                    self.note["без комнат"] += 1
                    plan = None
                self.storey(m, I, plan, openings + [f for f in fronts if not f.open], hs[0], k, 0, bool(core or self.floors == 1))
                for s in plan.shops if plan else ():
                    self.shop(plan, s, y0, hs[0])
                continue
            if k == 1:
                typical = self.scheme(Iu, lane, stairs, up_fronts, [], 1, None, core) if core else None
                if typical:
                    self.balconies(typical, up_fronts)
                cache = {}
            last = k == self.floors - 1
            key = (k % 2, last and st.mansard)
            if key not in cache:
                cache[key] = self.draw(mu, Iu, typical, up_fronts, hs[k], k, k % 2, last)
            self.stamp(cache[key], ys[k], k)
            self.trims(typical, up_fronts, hs[k], ys[k], k, last)
        self.roof(mu, whole, ys[-1], core if roofed else None, up_fronts)
        if core:
            for k in range(self.floors - (0 if roofed else 1)):
                self.flight(core, ys[k], hs[k])
            for j in range(core.w):  # перила у верхнего края лестницы
                c = core.cell(0, j)
                self.put(c[0], ys[self.floors - (0 if roofed else 1)], c[1], P("spruce_fence"))
        if spot:
            self.porch(spot[0], y0)
        for f, q, level in self.backs:
            self.back_door(f, q, level, y0)

    # --- планировка

    def lane(self, I, core, stairs, hall):
        """Коридор от площадки вдоль всего дома."""
        xs, zs = np.nonzero(I)
        ax = 0 if np.ptp(xs) >= np.ptp(zs) else 1
        out = hall.copy()
        cells = sorted(core.hall, key=lambda c: c[1 - ax])
        rows = sorted({c[1 - ax] for c in cells})[:2]
        for row in rows:
            here = [c for c in cells if c[1 - ax] == row]
            for step in (1, -1):
                c = max(here, key=lambda c: c[ax] * step)
                run = []
                while True:
                    c = (c[0] + step, c[1]) if ax == 0 else (c[0], c[1] + step)
                    if not I[c] or stairs[c]:
                        break
                    run.append(c)
                for c in run[:-4]:
                    out[c] = True
        return out

    def scheme(self, I, common, stairs, fronts, shops, k, spot, core):
        """План этажа: комнаты, двери и что где находится."""
        rnd, use = self.rnd, self.use
        p = Scheme()
        p.common, p.stairs, p.shops, p.doors, p.kind, p.unit, p.balcony = common, stairs, [], [], {}, {}, []
        used = common | stairs
        R = I & ~grow(used) if used.any() else I.copy()
        target, flat, longest = LANE[use]
        if k and use == HALL:
            target, flat, longest = LANE["office"]
        if shops:
            target = min(target, max(16, min(46, int(R.sum() / (len(shops) + 0.5)))))
            longest = max(longest, 12)
        light = {(f.c[0] - STEP[f.d][0], f.c[1] - STEP[f.d][1]) for f in fronts if f.off is not None}
        plan = np.zeros(I.shape, np.int32)
        plan[common], plan[stairs] = COMMON, STAIRS
        rooms = {}
        cut = cut_rooms(R, target * rnd.uniform(0.85, 1.15), light, rnd, longest)
        for more in range(1, 13):  # вход попал в перегородку: режем заново, комнаты всё крупнее
            if core or not spot or any(spot[1] in c for c in cut):
                break
            cut = cut_rooms(R, target * (1 + more / 4), light, rnd, longest + more)
        for c in cut:
            n = FIRST + len(rooms)
            rooms[n] = c
            for q in c:
                plan[q] = n
        p.plan, p.rooms = plan, rooms
        gaps = {pair: sorted(v) for pair, v in links(plan, I).items()}
        near = {}
        for a, b in gaps:
            near.setdefault(a, set()).add(b)
            near.setdefault(b, set()).add(a)
        size = {r: len(c) for r, c in rooms.items()}
        # магазины занимают комнаты со своим выходом на улицу
        free = dict(size)
        if shops:
            options = []
            for f in fronts:
                q = f.c[0] - STEP[f.d][0], f.c[1] - STEP[f.d][1]
                r = int(plan[q]) if I[q] else 0
                level = math.ceil(f.feet)
                if r >= FIRST and f.open and f.yard < 50 and -2 <= level - self.y <= 1 and all(abs(f.c[0] - c[0]) + abs(f.c[1] - c[1]) > 2 for c in self.taken):
                    beside = STEP[SIDE[f.d]]
                    inside = sum(plan[q[0] + beside[0] * s, q[1] + beside[1] * s] == r for s in (1, -1))
                    for i, s in enumerate(shops):
                        options.append((math.dist(s["at"], f.c) + 2 * (2 - inside), i, r, (f.c, f.d), f, q, level))
            done = set()
            for _, i, r, _, f, q, level in sorted(options, key=lambda o: o[:4]):
                if i not in done and r in free:
                    done.add(i)
                    del free[r]
                    p.shops.append({"poi": shops[i], "room": r, "front": f, "inside": q, "level": level})
        root = None
        if not core:
            root = int(plan[spot[1]]) if spot and I[spot[1]] and plan[spot[1]] >= FIRST else None
            if root and root not in free:
                root = None
            p.entry = spot if root else None
            starts = [root] if root else []
        else:
            starts = [r for r in free if (COMMON, r) in gaps]
        units = []
        if starts:
            count = max(1, round(sum(free.values()) / flat)) if flat and core else len(starts)
            units = flats(free, near, starts, min(count, 12) if flat else len(starts), rnd)
        got = {r for u in units for r in u}
        for s in p.shops:  # подсобки: комнаты, до которых иначе не дойти
            s["back"] = []
            for r in sorted(r for r in near.get(s["room"], ()) if r in free and r not in got)[:2]:
                got.add(r)
                s["back"].append((r, *self.gap(gaps, s["room"], r, plan)))
        for u in units:
            wins = {r: sum(1 for c in rooms[r] if c in light) for r in u}
            p.kind |= self.kinds(u, size, wins, k)
            for r, frm in u.items():
                p.unit[r] = min(u)
                if frm != COMMON or core:
                    p.doors.append(self.gap(gaps, frm, r, plan) + (frm == COMMON,))
        p.lost = [r for r in free if r not in got]
        self.note["глухих комнат"] += len(p.lost)
        p.light = light
        return p

    def gap(self, gaps, a, b, plan):
        """Дверной проём между помещениями a и b: клетка, куда смотрит дверь, две клетки по сторонам."""
        opts = gaps[min(a, b), max(a, b)]
        best = opts[0][0]
        opts = [o for o in opts if o[0] == best]
        _, c, ax = opts[len(opts) // 2] if a == COMMON else self.rnd.choice(opts)
        d = "e" if ax == 0 else "s"
        q = c[0] + STEP[d][0], c[1] + STEP[d][1]
        if plan[q] != a:
            d = OPP[d]
        return c, d

    def kinds(self, unit, size, wins, k):
        """Назначает комнаты. unit: {комната: из какой в неё вход}."""
        use = self.use
        ids = list(unit)
        root = ids[0]
        passage = set(unit.values())
        if use in WIDE or use == HALL:
            main = {"office": "office", "school": "classroom", "university": "classroom", "kindergarten": "playroom", "hospital": "ward", "hotel": "hotel", HALL: "office" if k else "storage"}[use]
            out = {}
            for r in ids:
                out[r] = main if r == root or size[r] > 14 else "pantry"
            n = root + self.n
            if size[root] <= 16 and n % 3 == 0:
                out[root] = "toilets"
            elif use in ("school", "university") and n % 6 == 0:
                out[root] = "library"
            elif use in ("school",) and k == 0 and size[root] > 60:
                out[root] = "gym"
            elif use in ("hospital", "university", "kindergarten") and n % 5 == 0:
                out[root] = "office"
            elif k == 0 and n % 4 == 1 and use in ("hotel", "office", "hospital"):
                out[root] = "reception"
            return out
        if len(ids) == 1:
            return {root: "studio"}
        out, rest = {}, [r for r in ids if r != root]
        dead_ends = [r for r in rest if r not in passage]
        if len(ids) == 2 and size[rest[0]] > 14:
            return {root: "kitchen" if size[root] < 16 else "dining", rest[0]: "studio"}
        wet = min(dead_ends, key=lambda r: (min(wins[r], 1) * 12 + size[r]))
        out[wet] = "bath"
        rest.remove(wet)
        if len(rest) >= 2:
            cook = min(rest, key=lambda r: (r in passage) * 20 + size[r] + (wins[r] == 0) * 8)
            out[cook] = "kitchen"
            rest.remove(cook)
            out[root] = "entry" if size[root] < 11 else "dining"
        else:
            out[root] = "kitchen" if size[root] < 20 else "dining"
        if rest:
            best = max(rest, key=lambda r: wins[r] * 4 + size[r])
            out[best] = "living" if len(rest) > 1 else "bedroom"
            rest.remove(best)
        order = ["bedroom", "kids", "study", "bedroom", "kids", "bedroom"]
        for i, r in enumerate(sorted(rest, key=lambda r: -size[r])):
            out[r] = "pantry" if size[r] < 7 or not wins[r] and size[r] < 12 else order[i % len(order)]
        return out

    # --- этаж

    def draw(self, m, I, p, fronts, h, k, v, last):
        """Рисует этаж в массив [x, z, ряд]: ряд 0 это перекрытие, дальше воздух, стены и мебель."""
        st = self.st
        a = np.zeros((*m.shape, h), np.uint16)
        a[m & ~I] = P(st.wall)
        ents, spots = [], []
        a[I, 0] = P(st.floor)
        a[I, 1:] = P(st.inner) if p else AIR
        if not p:  # сюда не войти: пустой освещённый этаж, видный через окна
            for x, z in np.argwhere(I):
                if x % 6 == 3 and z % 6 == 3:
                    a[x, z, h - 1] = P("lantern", hanging=True)
        for f in fronts:
            for r in range(h):
                a[f.c][r] = self.face(f, k, r, h, last)
        if not p:
            return a, ents, spots
        xs, zs = np.nonzero(p.common)
        for x, z in zip(xs, zs):
            a[x, z, 0] = P(st.hall[(x + z) % 2])
        a[p.common, 1:] = AIR
        a[p.stairs, 0 if k else 1 :] = AIR
        rnd = random.Random(self.seed * 31 + v + k * 7 * (k == 0))
        doors = {}
        for item in p.doors:
            c, d = item[:2]
            front = len(item) > 2 and item[2]
            a[c][0] = P(st.floor)
            a[c][1] = door(st.door if front else st.indoor, d)
            a[c][2] = door(st.door if front else st.indoor, d, upper=True)
            for s in (d, OPP[d]):
                doors.setdefault((c[0] + STEP[s][0], c[1] + STEP[s][1]), set()).add(c)
        for c, d in p.balcony:
            a[c][1:] = P(st.wall)
            a[c][1], a[c][2] = door("birch_door", d), door("birch_door", d, upper=True)
            doors.setdefault((c[0] - STEP[d][0], c[1] - STEP[d][1]), set()).add(c)
        if p.entry:
            f, q = p.entry
            doors.setdefault(q, set()).add(f.c)
            for f, q, _ in self.backs:
                doors.setdefault(q, set()).add(f.c)
        shops = {s["room"] for s in p.shops}
        glass = {f.c for f in fronts if f.off is not None and f.open and self.y + 2 > f.feet}
        beds = set()
        for r, cells in p.rooms.items():
            if r in shops:
                continue
            kind = p.kind.get(r)
            if not kind:
                continue  # комната без двери остаётся заложенной
            if kind in WET:
                for c in cells:
                    a[c][0] = P("polished_diorite" if (c[0] + c[1]) % 2 else "smooth_quartz")
            for c in cells:
                a[c][1:] = AIR
            real = v == 0 and self.use in (FLATS, HOUSE) and p.unit.get(r) not in beds
            sp = self.furnish(cells, kind, doors, glass, h - 1, rnd, k + v, real)
            if real and not sp.real:
                beds.add(p.unit.get(r))
            for x, dy, z, b in sp.items:
                if dy < h - 1:
                    a[x, z, 1 + dy] = b
            ents += sp.ents
            c = sp.stand()
            spots.append((RU.get(kind, kind), *c))
        # свет на площадке и в коридоре
        hall = Space([(int(x), int(z)) for x, z in zip(xs, zs)], {}, [], h - 1, rnd) if len(xs) else None
        if hall:
            hall.lamps(5)
            for x, dy, z, b in hall.items:
                a[x, z, 1 + dy] = b
            spots.append(("лестничная площадка", *hall.stand()))
        return a, ents, spots

    def furnish(self, cells, kind, doors, glass, h, rnd, v, real=False):
        cells = set(cells)
        wall, keep = {}, []
        for c in sorted(cells):
            for s, (dx, dz) in STEP.items():
                q = c[0] + dx, c[1] + dz
                if q in cells:
                    continue
                if q in doors.get(c, ()):
                    keep.append(c)
                else:
                    wall[c, s] = "g" if q in glass else "w"
        sp = Space(cells, wall, keep, h, rnd, real)
        KITS[kind](sp, v, self.st.wood)
        sp.lamps(6)
        return sp

    def stamp(self, drawn, y, k):
        a, ents, spots = drawn
        r = y - 1 - self.yb
        view = self.a[:, :, r : r + a.shape[2]]
        np.copyto(view, a, where=a > 0)
        self.ents += [(x, y + dy, z, kind, data) for x, dy, z, kind, data in ents]
        self.rooms += [(name, x, y, z) for name, x, z in spots]

    def storey(self, m, I, p, fronts, h, k, v, plain):
        """Первый этаж: рисуется прямо на холст."""
        self.stamp(self.draw(m, I, p, fronts, h, k, v, self.floors == 1), self.y, k)

    # --- магазин

    def shop(self, p, s, y0, h):
        f, y, poi, st = s["front"], s["level"], s["poi"], self.st
        cells = p.rooms[s["room"]]
        top = y0 + h - 1  # первый ряд перекрытия
        tile = P(self.rnd.choice(["smooth_stone", "polished_diorite", "smooth_quartz", "spruce_planks", "polished_granite"]))
        for x, z in cells:
            for j in range(min(y, y0) - 2, top):
                self.put(x, j, z, AIR if j >= y else tile if j == y - 1 else P("stone"))
        color = AWNING.get(poi["kit"], "white") if poi["kit"] != "clothes" else self.rnd.choice(["black", "purple", "cyan", "pink"])
        show = set()
        for g in self.front0:
            q = g.c[0] - STEP[g.d][0], g.c[1] - STEP[g.d][1]
            if q not in cells or not g.open:
                continue
            for j in range(y - 1, top):
                b = P(st.base) if j < y + 1 else self.pane(g) if j < y + 3 and j >= g.feet else P(st.trim)
                self.put(g.c[0], j, g.c[1], b)
            show.add(g.c)
            if g.near < 40:
                self.soft_put(g.q, y + 3, P(f"{color}_wool" if (g.c[0] + g.c[1]) % 2 or color in ("black", "gray") else "white_wool"))
        self.put(f.c[0], y - 1, f.c[1], tile)
        for up in (False, True):
            self.put(f.c[0], y + up, f.c[1], door(self.rnd.choice(["birch_door", "spruce_door", "dark_oak_door", "warped_door"]), f.d, upper=up))
        self.put(f.c[0], y + 2, f.c[1], P(st.trim))
        self.put(f.q[0], y + 2, f.q[1], P(SIGN.get(poi["kit"], (self.rnd.choice(["spruce_wall_sign", "darkoak_wall_sign", "mangrove_wall_sign", "warped_wall_sign"]),))[0], facing_direction=FACING[f.d]))
        self.signs.append((f.q[0], y + 2, f.q[1], wrap(poi["name"] or NAMELESS[poi["kit"]]), SIGN.get(poi["kit"], (0, 0xFFFFFFFF))[1]))
        for j in (y, y + 1):
            self.put(f.q[0], j, f.q[1], AIR)
        self.gates.append(f.q)
        doors = {s["inside"]: {f.c}}
        for r, c, d in s["back"]:  # подсобка на том же уровне, что и магазин
            for x, z in [*p.rooms[r], c]:
                for j in range(min(y, y0) - 2, top):
                    self.put(x, j, z, AIR if j >= y else tile if j == y - 1 else P("stone"))
            for j in range(y + 2, top):
                self.put(c[0], j, c[1], P(st.inner))
            for up in (False, True):
                self.put(c[0], y + up, c[1], door(st.indoor, d, upper=up))
            side = {}
            for e in (d, OPP[d]):
                side[c[0] + STEP[e][0], c[1] + STEP[e][1]] = {c}
            doors |= {q: v for q, v in side.items() if q in cells}
            sp = self.furnish(p.rooms[r], "storage", side, show, top - y, self.rnd, 0)
            for x, dy, z, b in sp.items:
                if y + dy < top:
                    self.put(x, y + dy, z, b)
            x, z = sp.stand()
            self.rooms.append(("склад магазина", x, y, z))
        sp = self.furnish(cells, poi["kit"], doors, show, top - y, self.rnd, self.seed % 5)
        for x, dy, z, b in sp.items:
            if y + dy < top:
                self.put(x, y + dy, z, b)
        self.ents += [(x, y + dy, z, kind, data) for x, dy, z, kind, data in sp.ents]
        x, z = sp.stand()
        self.rooms.append((f"магазин {poi['name'] or NAMELESS[poi['kit']]}", x, y, z))
        self.shops.append((poi["key"], f.q, f.d, poi["tags"]))
        self.taken.append(f.c)

    # --- снаружи

    def bow(self, m, fronts, y1):
        """Эркер: середина уличного фасада выступает на блок со второго этажа."""
        sides = {}
        for f in fronts:
            if f.open and f.aligned and f.street and f.size >= 9 and abs(f.t - f.size / 2) < 2.6 + (f.size > 16):
                sides.setdefault((f.d, round(f.size, 1), f.c[0] if f.d in "ew" else f.c[1]), []).append(f)
        if not sides:
            return m
        best = max(sides.values(), key=lambda s: (len(s), -min(f.near for f in s)))
        if len(best) < 4 or any(self.others[f.q] or self.mask[f.q] or f.feet > y1 - 4 or min(f.q) < 1 for f in best):
            return m
        out = m.copy()
        for f in best:
            out[f.q] = True
        return out

    def balconies(self, p, fronts):
        """Балконы с дверью из комнаты на ровных фасадах."""
        st = self.st
        p.decks = []
        row = {(f.c, f.d): f for f in fronts}
        step = max(1, round(1 / st.balcony)) if st.balcony else 0
        if not step or self.use not in (FLATS, HOUSE, "hotel"):
            return
        for f in fronts:
            if f.off != 0 or not f.open or not f.aligned or st.wide < 2 or (f.bay + self.seed) % step:
                continue
            dx, dz = STEP[f.d]
            tx, tz = STEP[SIDE[f.d]]
            mate = next((s for s in (1, -1) if (g := row.get(((f.c[0] + tx * s, f.c[1] + tz * s), f.d))) and g.off == 1), None)
            if not mate:
                continue
            span = [(f.c[0] + tx * mate * i, f.c[1] + tz * mate * i) for i in (-1, 0, 1, 2)]
            if any((c, f.d) not in row for c in span):
                continue
            deck = [(c[0] + dx * v, c[1] + dz * v) for c in span for v in (1, 2)]
            wide = [(c[0] + dx * 3, c[1] + dz * 3) for c in span]
            if any(self.others[q] or self.mask[q] or self.feet[q] > self.y - 3 for q in deck) or any(self.others[q] for q in wide):
                continue
            q = f.c[0] - dx, f.c[1] - dz
            if p.plan[q] < FIRST or p.kind.get(int(p.plan[q])) in (None, "bath", "pantry"):
                continue
            p.balcony.append((f.c, f.d))
            p.decks.append((span, f.d))

    def trims(self, p, fronts, h, y, k, last):
        """Накладные детали: карниз, сандрики, подоконники, балконы."""
        st = self.st
        for f in fronts:
            if not f.open or not f.street:
                continue
            if st.kind == "old" and f.off is not None and f.aligned and not (last and st.mansard):
                self.soft_put(f.q, y, slab(st.edge, True))
                if k == 1:
                    self.soft_put(f.q, y + 1 + st.high, slab(st.edge))
            elif st.kind == "interwar" and f.aligned and f.off is not None and k % 2:
                self.soft_put(f.q, y, slab(st.edge, True))
        if not p:
            return
        for span, d in getattr(p, "decks", ()):
            dx, dz = STEP[d]
            for i, c in enumerate(span):
                for v in (1, 2):
                    q = c[0] + dx * v, c[1] + dz * v
                    self.put(q[0], y - 1, q[1], slab("smooth_stone", True))
                    rail = v == 2 or i in (0, len(span) - 1)
                    self.put(q[0], y, q[1], P(st.rail) if rail else AIR)
                    self.put(q[0], y + 1, q[1], AIR)
            self.note["балконов"] += 1

    def porch(self, f, y):
        st = self.st
        c, q = f.c, f.q
        self.gates.append(q)
        self.put(c[0], y - 1, c[1], P(st.hall[0]))
        self.put(c[0], y, c[1], door(st.door, f.d))
        self.put(c[0], y + 1, c[1], door(st.door, f.d, upper=True))
        self.put(c[0], y + 2, c[1], P(st.trim))
        self.put(q[0], y, q[1], AIR)
        self.put(q[0], y + 1, q[1], AIR)
        text = self.tags.get("name") if self.use not in (FLATS, HOUSE) else None
        if text or self.number:
            self.put(q[0], y + 2, q[1], P("warped_wall_sign", facing_direction=FACING[f.d]))
            self.signs.append((q[0], y + 2, q[1], wrap(text or self.number), 0xFFFFFFFF))
        tx, tz = STEP[SIDE[f.d]]
        for s in (-1, 0, 1):
            e = q[0] + tx * s, q[1] + tz * s
            self.soft_put(e, y + 3, slab(st.edge))
        self.note["входов"] += 1

    def flight(self, core, y, h):
        """Лестница на один этаж: марш вверх, площадка, марш обратно."""
        first, second = h - h // 2, h // 2
        up, back, w = core.up, OPP[core.up], core.w
        for j in range(2 * w):
            for i in range(core.far + 2):
                x, z = core.cell(i, j)
                if j < w and i < first:
                    self.put(x, y + i, z, stair("polished_andesite", up))
                elif j >= w and i < second:
                    self.put(x, y + h - 1 - i, z, stair("polished_andesite", back))
                else:
                    self.put(x, y + first - 1, z, P("polished_andesite"))

    def roof(self, m, whole, y, core, fronts):
        st, rnd = self.st, self.rnd
        I = inner(m)
        self.layer(m, y - 1, P("smooth_stone" if st.flat else st.trim))
        for f in fronts:
            if f.open:
                if st.kind in ("old", "interwar", "school", "house") and f.street:
                    self.soft_put(f.q, y - 1, stair(st.edge, OPP[f.d], True))
                self.put(f.c[0], y - 1, f.c[1], P(st.trim))
        if st.flat:
            self.layer(m & ~I, y, P(st.trim))
            cover = P(rnd.choice(["light_gray_concrete", "smooth_stone", "gray_concrete"]))
            self.layer(I, y - 1, cover)
            if core:
                self.hut(core, I, y)
            for _ in range(int(I.sum()) // 70):  # вентиляция и антенны
                x, z = (int(v) for v in rnd.choice(np.argwhere(I)))
                if self.a[x, z, y - self.yb] == 0 and self.a[x, z, y - 1 - self.yb] == cover:
                    self.put(x, y, z, P("light_gray_concrete"))
                    self.put(x, y + 1, z, P(rnd.choice(["iron_bars", "smooth_stone_slab"])) if rnd.random() < 0.5 else slab("smooth_stone"))
            return
        depth, cur = np.zeros(m.shape, int), m.copy()
        while cur.any():
            depth += cur
            cur = cur & ~grow(~cur)
        rise = np.minimum(depth, 11 if st.kind != "new" else 8)
        for half in range(1, int(rise.max()) + 1):
            row = y + (half - 1) // 2
            if half % 2:
                self.layer(rise == half, row, slab(st.tile_slab))
                self.layer(rise > half, row, P(st.tile))
        spots = np.argwhere((rise >= 2) & (rise <= 6))
        for _ in range(1 + int(I.sum()) // 160):
            if len(spots):
                x, z = (int(v) for v in rnd.choice(spots))
                for j in range(y, y + rise[x, z] // 2 + 2):
                    self.put(x, j, z, P("brick_block"))

    def hut(self, core, I, y):
        """Будка над лестницей с выходом на плоскую крышу."""
        shape = I.shape
        room = mask(core.stairs | core.hall, shape)
        shell = grow(room) & ~room
        for j in range(3):
            self.layer(shell, y + j, P(self.st.trim))
            self.layer(room, y + j, AIR)
        self.layer(room, y - 1, AIR)
        for x, z in core.hall:
            self.put(x, y - 1, z, P("smooth_stone"))
        self.layer(grow(room), y + 3, slab("smooth_stone"))
        for x, z in core.hall:
            for d, (dx, dz) in STEP.items():
                e, out = (x + dx, z + dz), (x + 2 * dx, z + 2 * dz)
                if shell[e] and I[out] and not grow(room)[out]:
                    self.put(e[0], y, e[1], door("spruce_door", d))
                    self.put(e[0], y + 1, e[1], door("spruce_door", d, upper=True))
                    for j in (0, 1):
                        self.put(out[0], y + j, out[1], AIR)
                    self.rooms.append(("крыша", out[0], y, out[1]))
                    self.note["выходов на крышу"] += 1
                    return


class Scheme:
    entry = None


# --- весь город

SOFT = re.compile(r"^air$|carpet$|light_block|short_grass|tall_grass|fern$|tulip|poppy|dandelion|daisy|bluet|allium|cornflower|petals|leaf_litter|bush$|pressure_plate|snow_layer|torch|rail$")
TREE = re.compile(r"_log$|_wood$|leaves|vine|lantern|fence|lamp|_wall$|chain")
LOOSE = re.compile(r"leaves|_log$|_wood$|vine|light_block|^web$|lantern$|lamp$")  # деревья и фонари: сами не падают, но и на них ничего не держится
STREETS = {"primary", "secondary", "tertiary", "residential", "unclassified", "living_street", "pedestrian", "trunk"}
LANES = {"service", "footway", "steps", "path"}
DATA = None  # общее для дочерних процессов


def label_map(buildings, shape):
    """Карта домов: в клетке номер дома, 0 улица."""
    out = np.zeros(shape, np.int32)
    for n, (_, a) in enumerate(buildings, 1):
        g = a.buffer(0.6)
        x0, z0, x1, z1 = (int(math.floor(v)) for v in g.bounds)
        x0, z0, x1, z1 = max(x0, 0), max(z0, 0), min(x1 + 1, shape[0] - 1), min(z1 + 1, shape[1] - 1)
        if x0 <= x1 and z0 <= z1:
            shapely.prepare(g)
            gx, gz = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(z0, z1 + 1) + 0.5, indexing="ij")
            out[x0 : x1 + 1, z0 : z1 + 1][shapely.contains_xy(g, gx, gz)] = n
    return out


def reachable(w, feet, closed, road):
    """Делит улицу на области, по которым можно ходить без прыжков. closed: дома.

    Возвращает карту областей (0 не пройти) и таблицу: какие области связаны с дорогами."""
    soft = w.ids(lambda n: bool(SOFT.search(n)))
    wet = w.ids(lambda n: n in ("water", "lava", "air") or "leaves" in n)
    i, k = np.indices(feet.shape)
    y = np.clip(np.ceil(feet).astype(int), 2, w.blocks.shape[1] - 3)
    ok = ~closed & soft[w.blocks[i, y, k]] & soft[w.blocks[i, y + 1, k]] & ~wet[w.blocks[i, y - 1, k]]
    along = ok[:, 1:] & ok[:, :-1] & (np.abs(feet[:, 1:] - feet[:, :-1]) <= 0.5)
    across = ok[1:] & ok[:-1] & (np.abs(feet[1:] - feet[:-1]) <= 0.5)
    first = np.ones(feet.shape, bool)
    first[:, 1:] = ~along
    run = (np.cumsum(first.ravel()) - 1).reshape(feet.shape)
    pairs = np.unique(np.column_stack([run[:-1][across], run[1:][across]]), axis=0)
    a, b = pairs[:, 0], pairs[:, 1]
    top = np.arange(run.max() + 1)
    while True:
        pa, pb = top[a], top[b]
        m = pa != pb
        if not m.any():
            break
        a, b, pa, pb = a[m], b[m], pa[m], pb[m]
        np.minimum.at(top, np.maximum(pa, pb), np.minimum(pa, pb))
        while (top[top] != top).any():
            top = top[top]
    group = np.where(ok, top[run] + 1, 0)
    count = np.bincount(group[road & ok], minlength=len(top) + 1)
    return group, count > 300


def number(v):
    m = re.search(r"\d+(\.\d+)?", str(v or ""))
    return float(m[0]) if m else None


class City:
    """Собирает задания: какие дома перестраиваем и что про них известно."""

    def __init__(self, w, osm, site, label, buildings, skip, road):
        self.w, self.osm, self.label, self.buildings = w, osm, label, buildings
        self.shape = label.shape
        self.feet = site.level - MIN_Y
        solid = w.blocks[:, 1:, :] != w.air
        self.base = np.argmax(solid, axis=1) + 1
        self.own, self.again = site.own, {}
        self.zone, public = reachable(w, self.feet, (label > 0) | site.own, road)
        self.streets = self.lines(STREETS), self.lines(LANES)
        self.levels(skip)
        self.yards(public)
        self.points()

    def lines(self, kinds):
        out = []
        for way in self.osm.ways.values():
            t = way.get("tags", {})
            if t.get("highway") in kinds and "tunnel" not in t and len(p := self.osm.line(way)) > 1:
                out.append(shapely.LineString(p))
        return shapely.STRtree(out)

    def levels(self, skip):
        """Отбор домов и этажность: из OSM, а если её нет, как у соседей."""
        lots = [(e["tags"]["amenity"], a) for e, a in self.osm.tagged("amenity") if e["tags"]["amenity"] in ("school", "kindergarten", "university", "college", "hospital")]
        lot_tree = shapely.STRtree([a for _, a in lots])
        parts = shapely.STRtree([a.representative_point() for _, a in self.osm.tagged("building:part")])
        middle = [a.representative_point() for _, a in self.buildings]
        floors = []
        for e, a in self.buildings:
            t = e["tags"]
            v = number(t.get("building:levels")) or (number(t.get("height")) or 0) / 3.3
            floors.append(max(1, round(v)) if v else 0)
        known = [i for i, v in enumerate(floors) if v]
        tree = shapely.STRtree([middle[i] for i in known])
        self.floors, self.use, self.why = {}, {}, {}  # why: почему дом остался от Arnis
        for n, (e, a) in enumerate(self.buildings, 1):
            t, i = e["tags"], n - 1
            size = a.area
            if e["id"] in skip:
                self.why[n] = "свои"
                continue
            if t["building"] in KEEP or t.get("amenity") in KEEP_AMENITY or t.get("tourism") in KEEP_TOURISM or t.get("historic") in ("castle", "ruins", "fort", "monument", "city_gate"):
                self.why[n] = "особые"
                continue
            if t.get("location") == "underground" or number(t.get("building:min_level")) or "min_height" in t or size < 42 or size > 7000:
                self.why[n] = "мелкие, огромные и подземные"
                continue
            if len(parts.query(a, "contains")) >= 3:
                self.why[n] = "с подробной формой в OSM"
                continue
            levels = floors[i]
            if not levels:
                near = tree.query(middle[i].buffer(70))
                values = sorted(floors[known[j]] for j in near)
                levels = min(values[len(values) // 2], 6) if values else 2
                if size < 90:
                    levels = min(levels, 2)
            elif number(t.get("roof:levels")) and t["building"] != "house":
                levels += 1
            if t["building"] in ("retail", "supermarket", "warehouse", "industrial", "sports_centre") and not floors[i]:
                levels = 1
            around = next((lots[j][0] for j in lot_tree.query(middle[i], "within")), None)
            self.floors[n], self.use[n] = levels, use_of(t, around, levels, size)

    def yards(self, public):
        """Закрытые дворы: сколько домов надо пройти насквозь, чтобы туда попасть. 0 это улица, 99 никак."""
        pairs = []
        for d in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            near = np.roll(self.zone, d, (0, 1))
            m = (self.label > 0) & (near > 0)
            pairs.append(np.column_stack([self.label[m], near[m]]))
        pairs, count = np.unique(np.concatenate(pairs), axis=0, return_counts=True)
        size = np.bincount(self.zone.ravel())
        around, homes = {}, {}
        for (n, g), c in zip(pairs.tolist(), count.tolist()):
            if c >= 3 and n in self.floors and (public[g] or size[g] >= 10):
                around.setdefault(n, []).append(g)
                homes.setdefault(g, []).append(n)
        depth = np.where(public, 0, 99)
        front = [g for g in homes if public[g]]
        step = 0
        while front:
            step += 1
            houses = {n for g in front for n in homes[g]}
            front = sorted({g for n in houses for g in around[n] if depth[g] == 99})
            depth[front] = step
        depth[0] = 99
        self.public, self.steps, self.depth = public, depth, depth[self.zone]
        self.why_yards = int((depth[list(homes)] > 0).sum()) if homes else 0

    def shut(self, done):
        """Дворы, куда ни один дом хода так и не открыл, входами больше не считаются."""
        real, links = {0} | set(np.flatnonzero(self.public).tolist()), [k for r in done.values() for k in r["links"]]
        front = True
        while front:
            front = {z for home, yards in links if home in real for z in yards} - real
            real |= front
        self.steps[[g for g in range(len(self.steps)) if g not in real]] = 99
        self.depth = self.steps[self.zone]

    def points(self):
        """Заведения, входы и номера домов из точек OSM."""
        self.pois, self.entries, self.numbers = {}, {}, {}
        X, Z = self.shape
        for i, t in self.osm.point_tags:
            x, z = self.osm.nodes[i]
            if not (6 <= x < X - 6 and 6 <= z < Z - 6):
                continue
            cx, cz = int(x), int(z)
            n = int(self.label[cx, cz])
            if not n:
                near = self.label[cx - 4 : cx + 5, cz - 4 : cz + 5]
                if near.any():
                    a, b = min(((a, b) for a, b in np.argwhere(near)), key=lambda q: (q[0] - 4) ** 2 + (q[1] - 4) ** 2)
                    n = int(near[a, b])
            if n not in self.floors:
                continue
            if "entrance" in t and t["entrance"] not in ("garage", "service", "exit", "shop"):
                self.entries.setdefault(n, []).append((x, z, t["entrance"] in ("main", "staircase")))
            if "addr:housenumber" in t:
                self.numbers.setdefault(n, (t.get("addr:street"), t["addr:housenumber"]))
            if kit := self.kit(t):
                self.pois.setdefault(n, []).append((i, x, z, kit, t))
        for n in self.floors:
            e, a = self.buildings[n - 1]
            if self.use[n] in (FLATS, HOUSE, HALL) and (kit := self.kit(e["tags"])):
                p = a.representative_point()
                self.pois.setdefault(n, []).append((("дом", n), p.x, p.y, kit, e["tags"]))
            if "addr:housenumber" in e["tags"]:
                self.numbers[n] = e["tags"].get("addr:street"), e["tags"]["addr:housenumber"]

    @staticmethod
    def kit(t):
        if (number(t.get("level")) or 0) >= 1 or number(t.get("level")) and str(t["level"]).startswith("-"):
            return None
        for key in ("shop", "amenity", "craft", "leisure", "office", "tourism"):
            v = t.get(key)
            if not v or v == "no":
                continue
            if v in SHOP_OF:
                return SHOP_OF[v]
            if key == "shop":
                return "food" if v == "yes" else "tech"
            if key in ("craft", "office"):
                return "office"
        return None

    def job(self, n):
        e, a = self.buildings[n - 1]
        X, Z = self.shape
        x0, z0, x1, z1 = a.buffer(0.6).bounds
        x0, z0, x1, z1 = int(x0) - PAD, int(z0) - PAD, int(x1) + PAD + 2, int(z1) + PAD + 2
        if x0 < 0 or z0 < 0 or x1 > X or z1 > Z:  # у самого края мира или окна: балконам и крыльцу нет места
            return None
        cut = np.s_[x0:x1, z0:z1]
        lab = self.label[cut]
        own = self.own[cut]
        m = (lab == n) & ~own
        if m.sum() < 36 or m[0].any() or m[-1].any() or m[:, 0].any() or m[:, -1].any() or own[lab == n].any():
            return None
        base = self.base[cut]
        p = np.pad(base, 1, mode="edge")
        low = np.minimum.reduce([p[1 + i : p.shape[0] - 1 + i, 1 + j : p.shape[1] - 1 + j] for i in (-1, 0, 1) for j in (-1, 0, 1)])
        xs, zs = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(z0, z1) + 0.5, indexing="ij")
        ring = grow(m) & ~m
        far = np.full(m.shape, 99.0)
        pts = shapely.points(xs[ring], zs[ring])
        dist = np.full(len(pts), 99.0)
        zone = rect(x0, z0, x1, z1).buffer(60)
        for tree, more in zip(self.streets, (0, 13)):
            near = tree.geometries[tree.query(zone, "intersects")]
            if len(near):
                dist = np.minimum(dist, shapely.distance(pts[:, None], near[None, :]).min(1) + more)
        far[ring] = dist
        cells = np.argwhere(m)
        pois = []
        for key, x, z, kit, t in self.pois.get(n, ())[:24]:
            x, z = x - x0, z - z0
            c = cells[np.argmin(np.hypot(cells[:, 0] + 0.5 - x, cells[:, 1] + 0.5 - z))]
            pois.append({"key": key, "at": (x, z), "cell": (int(c[0]), int(c[1])), "kit": kit, "tags": t, "name": t.get("name")})
        street, num = self.numbers.get(n, (None, None))
        seed = zlib.crc32(str(e["id"]).encode())
        room = (self.w.height - 24 - int(self.feet[cut][m].max())) // STOREY
        return {"mask": m, "others": ((lab > 0) & (lab != n)) | own, "feet": self.feet[cut], "base": base, "low": low, "depth": self.depth[cut], "zone": self.zone[cut], "far": far,
                "poly": shapely.affinity.translate(a, -x0, -z0), "tags": e["tags"], "pois": pois, "entries": [(x - x0, z - z0, main) for x, z, main in self.entries.get(n, ())],
                "floors": max(1, min(self.floors[n], room)), "use": self.use[n], "seed": seed, "number": num and (f"{street} {num}" if street else f"бр. {num}"), "x0": x0, "z0": z0}


def run(n):
    job = DATA.job(n)
    if not job:
        return n, None
    before = DATA.again.get(n)
    job |= {"attempt": before["attempt"] + 1, "ban": before["ban"]} if before else {"attempt": 0, "ban": []}
    h = House(job).build()
    if not h:
        return n, None
    ids = np.unique(h.a)
    small = np.searchsorted(ids, h.a).astype(np.uint16)
    return n, {"at": (job["x0"], h.yb, job["z0"]), "shape": h.a.shape, "blocks": zlib.compress(small.tobytes(), 1), "keys": [P.keys[i] for i in ids], "ents": h.ents,
               "rooms": h.rooms, "signs": h.signs, "shops": h.shops, "note": h.note, "style": h.st.kind, "use": h.use, "floors": h.floors,
               "attempt": job["attempt"], "ban": job["ban"] + h.used, "links": h.links, "gates": h.gates}


def houses(w, osm, site, label, buildings, skip, road, only=None, workers=10):
    """Перестраивает типовые дома. only: прямоугольник x0, z0, x1, z1 в клетках массива, чтобы проверить один квартал.

    Возвращает комнаты [(дом, название, x, y, z)], витрины и сводку."""
    global DATA
    began = time.time()
    DATA = city = City(w, osm, site, label, buildings, skip, road)
    here = set(np.unique(label).tolist())
    todo = sorted(here & set(city.floors), key=lambda n: -buildings[n - 1][1].area * city.floors[n])
    if only:
        todo = [n for n in todo if rect(*only).contains(buildings[n - 1][1])]
    with multiprocessing.get_context("fork").Pool(workers) as pool:
        done = {n: r for n, r in pool.imap_unordered(run, todo, 4)}
    done = {n: done[n] for n in sorted(done) if done[n]}
    print(f"  {time.time() - began:.0f} с, дома посчитаны")
    paste(w, city, done)
    print(f"  {time.time() - began:.0f} с, дома в мире")
    bad = done
    for attempt in range(3):
        bad = Counter(r[0] for r in sweep(w, city.feet, label, road, places(w, {n: done[n] for n in bad}), workers=workers)[0])
        print(f"  {time.time() - began:.0f} с, проход {attempt + 1}: недоступных комнат {sum(bad.values())} в домах {len(bad)}")
        if not bad or attempt == 2:
            break
        city.again = {n: done[n] for n in bad}
        city.shut(done)
        with multiprocessing.get_context("fork").Pool(workers) as pool:
            new = {n: r for n, r in pool.map(run, sorted(bad)) if r}
        paste(w, city, new, done)
        done |= new
    city.stuck, city.done = bad, done
    rooms, shops, note, kinds = places(w, done), [], Counter(), Counter()
    city.gates = np.zeros(city.shape, bool)  # место перед дверями: там ничего не ставить
    for n, r in done.items():
        x0, _, z0 = r["at"]
        for x, z in r["gates"]:
            x, z = x + x0, z + z0
            city.gates[max(x - 1, 0) : x + 2, max(z - 1, 0) : z + 2] = True
        shops += [(key, n, q[0] + x0, q[1] + z0, *STEP[d], t) for key, q, d, t in r["shops"]]
        note += r["note"]
        kinds[r["style"]] += 1
    print(f"типовые дома: перестроено {len(done)} из {len(todo)}, помещений {len(rooms)}, магазинов и кафе {len(shops)}")
    print("  " + ", ".join(f"{k} {v}" for k, v in note.most_common()))
    print("  стили: " + ", ".join(f"{k} {v}" for k, v in kinds.most_common()) + "; не трогали: " + ", ".join(f"{k} {v}" for k, v in Counter(city.why.values()).most_common()))
    return rooms, shops, city


def places(w, done):
    """Все комнаты в координатах игры: (дом, название, x, y, z)."""
    return [(n, name, x + r["at"][0] + w.ox, y + MIN_Y, z + r["at"][2] + w.oz) for n, r in done.items() for name, x, y, z in r["rooms"]]


def orphans(w, done):
    """Таблички и прочее, чьё место занял сосед или уличная деталь: записи без блока игре не нужны."""
    n = 0
    for r in done.values():
        (x0, _, z0) = r["at"]
        for x, y, z, kind in [(*s[:3], "sign") for s in r["signs"]] + [(*e[:3], "bed" if e[3] == "Bed" else "flower_pot") for e in r["ents"]]:
            p = x + x0 + w.ox, y + MIN_Y, z + z0 + w.oz
            if p in w.entities and kind not in w.names[w.blocks[w.at(*p)]]:
                del w.entities[p]
                n += 1
    print(f"убрано записей без блока {n}")


def paste(w, city, done, before=None):
    """Сносит дома Arnis и ставит новые. before: прошлая попытка тех же домов, её балконы и вывески убираем."""
    gone = np.zeros(city.shape, bool)
    for n, r in done.items():
        (x0, _, z0), (X, Z, _) = r["at"], r["shape"]
        gone[x0 : x0 + X, z0 : z0 + Z] |= city.label[x0 : x0 + X, z0 : z0 + Z] == n
    xs, zs = np.nonzero(gone)
    w.blocks[xs, 1:, zs] = w.air
    for n in done if before else ():
        r = before[n]
        (x0, yb, z0), (X, Z, H) = r["at"], r["shape"]
        old = np.frombuffer(zlib.decompress(r["blocks"]), np.uint16).reshape(X, Z, H) != r["keys"].index(None)
        old = old.transpose(0, 2, 1)[:, : w.blocks.shape[1] - yb]
        w.blocks[x0 : x0 + X, yb : yb + old.shape[1], z0 : z0 + Z][old] = w.air
        for x, y, z, *_ in r["signs"]:
            w.entities.pop((x + x0 + w.ox, y + MIN_Y, z + z0 + w.oz), None)
    tree = w.ids(lambda n: bool(TREE.search(n)))
    ring = grow(gone) & (city.label == 0) & ~city.own if not before else np.zeros_like(gone)
    xs, zs = np.nonzero(ring)
    cols = w.blocks[xs, :, zs]
    high = np.arange(cols.shape[1])[None, :] >= city.feet[xs, zs][:, None] + 2.9
    cols[high & ~tree[cols]] = w.air
    hung = np.array([n == "lantern" and bool(s.get("hanging")) for n, s in zip(w.names, w.states)])
    lone = hung[cols]
    lone[:, :-1] &= cols[:, 1:] == w.air
    cols[lone] = w.air  # фонари, висевшие на снесённых навесах
    w.blocks[xs, :, zs] = cols
    if not before:
        print(f"  от снесённых балконов и карнизов убрано висящих блоков: {drop(w, city, gone)}")
    w.entities = {p: e for p, e in w.entities.items() if not gone[p[0] - w.ox, p[2] - w.oz]}
    index = {None: 0}
    for n, r in done.items():
        for key in r["keys"]:
            if key not in index:
                index[key] = w.block(key[0], **dict(key[1]))
        lut = np.array([index[k] for k in r["keys"]], np.uint16)
        (x0, yb, z0), (X, Z, H) = r["at"], r["shape"]
        small = np.frombuffer(zlib.decompress(r["blocks"]), np.uint16).reshape(X, Z, H)
        some = np.array([k is not None for k in r["keys"]])[small].transpose(0, 2, 1)
        H = min(H, w.blocks.shape[1] - yb)
        np.copyto(w.blocks[x0 : x0 + X, yb : yb + H, z0 : z0 + Z], lut[small].transpose(0, 2, 1)[:, :H], where=some[:, :H])
        for x, y, z, kind, data in r["ents"]:
            p = x + x0 + w.ox, y + MIN_Y, z + z0 + w.oz
            more = {"color": np.int8(data)} if kind == "Bed" else {"PlantBlock": {"name": f"minecraft:{data}", "states": {}, "version": w.version}}
            w.entities[p] = (None, write_nbt({"id": kind, "isMovable": True, "x": p[0], "y": p[1], "z": p[2]} | more))
        for x, y, z, text, color in r["signs"]:
            p = x + x0 + w.ox, y + MIN_Y, z + z0 + w.oz
            w.entities[p] = (None, sign_nbt(*p, text, color))


def drop(w, city, gone):
    """Карнизы и балконы Arnis выступают за стену до трёх блоков. Убирает то, что после сноса висит в воздухе само по себе."""
    prop = w.ids(lambda n: n != "air" and not LOOSE.search(n))
    wide = grow(grow(grow(gone))) & (city.label == 0) & ~city.own
    wide[[0, -1]] = wide[:, [0, -1]] = False
    X, H, Z = w.blocks.shape
    xs, zs = np.nonzero(wide)
    cols = w.blocks[xs, :, zs]
    i, y = np.nonzero(prop[cols] & (np.arange(H)[None, :] >= city.feet[xs, zs][:, None] + 0.9))  # что стоит на земле, держится за неё
    x, z = xs[i], zs[i]
    code = (x.astype(np.int64) * Z + z) * H + y
    order = np.argsort(code)
    x, y, z, code = x[order], y[order], z[order], code[order]
    held, near = np.zeros(len(code), bool), []
    for a, b, c in itertools.product((-1, 0, 1), repeat=3):
        t = np.clip(y + b, 0, H - 1)
        want = ((x + a).astype(np.int64) * Z + z + c) * H + t
        at = np.minimum(np.searchsorted(code, want), len(code) - 1) if len(code) else want
        mine = code[at] == want  # сосед тоже под вопросом
        held |= ~mine & prop[w.blocks[x + a, t, z + c]]
        near.append(np.where(mine, at, -1))
    while len(code):  # опора передаётся соседям
        more = held | np.any([(q >= 0) & held[q] for q in near], axis=0)
        if (more == held).all():
            break
        held = more
    w.blocks[x[~held], y[~held], z[~held]] = w.air
    return int((~held).sum())


def sign_nbt(x, y, z, text, color):
    side = {"FilteredText": "", "HideGlowOutline": False, "IgnoreLighting": True, "PersistFormatting": True, "SignTextColor": color - (1 << 32), "Text": text, "TextOwner": ""}
    return write_nbt({"BackText": side | {"Text": ""}, "FrontText": side, "IsWaxed": True, "LockedForEditingBy": 0, "id": "Sign", "isMovable": True, "x": x, "y": y, "z": z})
