"""Большие дома: фасады по осям окон, этажи с комнатами, лестницы, мебель по назначению комнаты.

Дом сначала заливается сплошняком (shell), потом в нём вырезаются комнаты (Plan): так стены получаются сами.
Порядок в скрипте дома: shell, комнаты, лестницы, Plan.open, фасады с окнами, Plan.furnish.
"""
import math

import numpy as np

from craft import LEFT, OPP, STEP, depth, dilate, erode
from osm import raster


class Face:
    """Стена в своих координатах: u вправо, если смотреть снаружи, v наружу (0 плоскость стены, -1 внутрь)."""

    def __init__(self, s, side, line, start):
        self.s, self.side, self.line, self.start = s, side, line, start
        self.right = OPP[LEFT[OPP[side]]]
        self.way = {"in": OPP[side], "out": side, "l": OPP[self.right], "r": self.right}

    def at(self, u, v=0):
        (ox, oz), (rx, rz) = STEP[self.side], STEP[self.right]
        x, z = (self.start, self.line) if self.side in "ns" else (self.line, self.start)
        return x + rx * u + ox * v, z + rz * u + oz * v

    def put(self, u, y, name, v=0, **st):
        x, z = self.at(u, v)
        self.s.put(x, y, z, name, **st)

    def box(self, u0, y0, u1, y1, name, v=0, v1=None, **st):
        (a, b), (c, d) = self.at(u0, v), self.at(u1, v if v1 is None else v1)
        self.s.box(a, y0, b, c, y1, d, name, **st)

    def mix(self, u0, y0, u1, y1, names, v=0):
        (a, b), (c, d) = self.at(u0, v), self.at(u1, v)
        self.s.mix(a, y0, b, c, y1, d, names)

    def stair(self, u, y, up, name, v=0, flip=False):
        x, z = self.at(u, v)
        self.s.stair(x, y, z, self.way[up], name, flip)

    def slab(self, u, y, name, v=0, top=False):
        x, z = self.at(u, v)
        self.s.slab(x, y, z, name, top)

    def sign(self, u, y, text, v=1, **kw):
        x, z = self.at(u, v)
        self.s.sign(x, y, z, self.side, text, **kw)

    def window(self, u, y, w, h, trim, arch=False, head=None, sill=True, glass="glass_pane", walls=2, v=0, blind="white_wool", frame=None, wide=1):
        """Окно шириной w и высотой h, левый нижний угол (u, y), стекло в плоскости v. walls это толщина стены за ней.

        Если внутри за окном перегородка, окно остаётся глухим, с белой шторой за стеклом.
        """
        u1, y1 = u + w - 1, y + h - 1
        if frame:
            self.box(u - 1, y - 1, u1 + 1, y1 + 1, frame, v=v)
        for a in range(u, u + w):
            hollow = all(self.s.name(*self.at3(a, b, -walls)) == "air" for b in (y, y1))
            self.box(a, y, a, y1, "air", v=v, v1=1 - walls if hollow else v)
            if not hollow:
                self.box(a, y, a, y1, blind, v=v - 1)
        self.box(u, y, u1, y1, glass, v=v)
        if arch and w > 1:
            for a, way in ((u, "l"), (u1, "r")):
                self.stair(a, y1, way, trim, v=v, flip=True)
        if sill:
            for a in range(u, u + w):
                self.slab(a, y - 1, trim, v=v + 1, top=True)
        if head in ("flat", "gable"):
            for a in range(u - wide, u + w + wide):
                self.slab(a, y + h, trim, v=v + 1, top=head == "gable")
        if head == "gable":
            for a in range(u, u + w):
                self.slab(a, y + h + 1, trim, v=v + 1)

    def at3(self, u, y, v):
        x, z = self.at(u, v)
        return x, y, z

    def column(self, u, y, y1, shaft, end, v=1):
        """Колонна с базой и капителью."""
        self.box(u, y, u, y1, shaft, v=v)
        self.put(u, y, end, v=v)
        self.put(u, y1, end, v=v)

    def balcony(self, u0, u1, y, trim, rail="iron_bars", out=1):
        """Балкон: плита на кронштейнах и ограда. y это плита."""
        for v in range(1, out + 1):
            for a in range(u0, u1 + 1):
                self.slab(a, y, trim, v=v, top=True)
        for a in (u0, u1):
            self.stair(a, y - 1, "in", trim, v=1, flip=True)
        self.box(u0, y + 1, u1, y + 1, rail, v=out)
        if out > 1:
            self.box(u0, y + 1, u0, y + 1, rail, v=1, v1=out)
            self.box(u1, y + 1, u1, y + 1, rail, v=1, v1=out)


def band(s, m, x0, z0, y, name, kind="cornice", v=1):
    """Пояс вокруг маски: cornice (перевёрнутые ступени), slab, top (плита вверху блока), block."""
    ring = dilate(m) & ~m
    for i, k in np.argwhere(ring):
        x, z = x0 + int(i), z0 + int(k)
        side = [d for d, (a, b) in STEP.items() if 0 <= i + a < m.shape[0] and 0 <= k + b < m.shape[1] and m[i + a, k + b]]
        if kind == "cornice" and side:
            s.stair(x, y, z, side[0], name, flip=True)
        elif kind == "block":
            s.put(x, y, z, name)
        else:
            s.slab(x, y, z, name, top=kind != "slab")


def hip(s, m, x0, z0, y, name, slope=1.0, cap=99, full=None):
    """Вальмовая крыша над маской: slope 1 ступенями, 0.5 плитами. cap ограничивает высоту."""
    d = depth(m)
    for i, k in np.argwhere(m):
        x, z = x0 + int(i), z0 + int(k)
        t = int(d[i, k])
        if slope >= 1:
            h = y + min(t - 1, cap)
            up = [w for w, (a, b) in STEP.items() if 0 <= i + a < m.shape[0] and 0 <= k + b < m.shape[1] and d[i + a, k + b] > t]
            if up and t - 1 < cap:
                s.stair(x, h, z, up[0], name)
            elif t - 1 < cap:
                s.slab(x, h, z, name)
            else:
                s.put(x, h, z, full or name)
        else:
            h = min((t - 1) * slope, cap)
            if h % 1 >= 0.5:
                s.put(x, y + int(h), z, full or name)
            else:
                s.slab(x, y + int(h), z, name)


def balustrade(s, m, x0, z0, y, post, rail, step=4):
    """Ограда по краю крыши: столбики и звенья."""
    d = depth(m)
    for i, k in np.argwhere(d == 1):
        x, z = x0 + int(i), z0 + int(k)
        s.put(x, y, z, post if (x + z) % step == 0 else rail)


def stairwell(s, x, z, up, side, levels, w=2, name="stone_brick", floor="polished_andesite", rail="iron_bars", top=True):
    """Лестница в два марша на каждый этаж. (x, z) первая ступень первого марша, up сторона подъёма, side где второй марш.

    levels это ноги этажей снизу вверх. Перед первой ступенью на каждом этаже должен быть проход.
    """
    dx, dz = STEP[up]
    tx, tz = STEP[side]
    runs = [(b - a + 1) // 2 for a, b in zip(levels, levels[1:])]
    far = max(runs)

    def cell(i, j):
        return x + dx * i + tx * j, z + dz * i + tz * j

    a, b = cell(0, 0), cell(far + 1, 2 * w - 1)
    s.air(a[0], levels[0], a[1], b[0], levels[-1] + 2, b[1])
    s.box(a[0], levels[0] - 1, a[1], b[0], levels[0] - 1, b[1], floor)
    gap = 0  # сколько блоков по высоте до марша этажом ниже
    for f, (y, y1, n) in enumerate(zip(levels, levels[1:], runs)):
        gap = y - levels[f - 1] + n - runs[f - 1] if f else 0
        shift, rest = far - n, y1 - y - n  # короткий марш сдвинут к площадке, чтобы не задевать головой
        for j in range(w):
            for i in range(shift):
                c, e = cell(i, j)
                s.put(c, y - 1, e, floor)
            for i in range(n):
                c, e = cell(shift + i, j)
                s.stair(c, y + i, e, up, name)
                if gap >= 5 or f == 0 and i:
                    s.stair(c, y + i - 1, e, OPP[up], name, flip=True)
        for j in range(2 * w):
            for i in range(far, far + 2):
                c, e = cell(i, j)
                s.put(c, y + n - 1, e, floor)
        for j in range(w, 2 * w):
            for i in range(rest):
                c, e = cell(far - 1 - i, j)
                s.stair(c, y + n + i, e, OPP[up], name)
                if gap >= 5 or f == 0:
                    s.stair(c, y + n + i - 1, e, up, name, flip=True)
            for i in range(far - rest):  # площадка вровень с верхним этажом
                c, e = cell(i, j)
                s.put(c, y1 - 1, e, floor)
    for j in range(w):  # перила над последним маршем
        c, e = cell(0, j)
        s.put(c, levels[-1], e, rail)


class Room:
    """Комната: внутренние клетки x0..x1, z0..z1, ноги на y, высота h. Расставляет мебель, не загораживая двери."""

    def __init__(self, s, box, y, h, floor=None, wall=None, wood="dark_oak", title=None):
        self.s, self.y, self.h, self.wood = s, y, h, wood
        x0, z0, x1, z1 = box
        self.x0, self.x1, self.z0, self.z1 = min(x0, x1), max(x0, x1), min(z0, z1), max(z0, z1)
        self.keep, self.title, self.used, self.exits = set(), title, set(), []
        self.out = set()  # клетки прямоугольника, которые оказались на улице (скруглённый угол)
        s.air(self.x0, y, self.z0, self.x1, y + h - 1, self.z1)
        if floor:
            if isinstance(floor, str):
                s.box(self.x0, y - 1, self.z0, self.x1, y - 1, self.z1, floor)
            else:  # шахматный пол
                for x in range(self.x0, self.x1 + 1):
                    for z in range(self.z0, self.z1 + 1):
                        s.put(x, y - 1, z, floor[(x + z) % len(floor)])
        if wall:
            for a, b, c, d in ((self.x0 - 1, self.z0 - 1, self.x1 + 1, self.z0 - 1), (self.x0 - 1, self.z1 + 1, self.x1 + 1, self.z1 + 1),
                               (self.x0 - 1, self.z0, self.x0 - 1, self.z1), (self.x1 + 1, self.z0, self.x1 + 1, self.z1)):
                for x in range(a, c + 1):
                    for z in range(b, d + 1):
                        for t in range(h):
                            if wall_like(s.name(x, y + t, z)):
                                s.put(x, y + t, z, wall)

    @property
    def size(self):
        return self.x1 - self.x0 + 1, self.z1 - self.z0 + 1

    def door(self, x, z, kind=None, hinge="left", opened=False, tall=0):
        """Дверь в стене комнаты в клетке (x, z) рядом с её краем; пробивает стену до соседней пустоты."""
        s = self.s
        side = "w" if x < self.x0 else "e" if x > self.x1 else "n" if z < self.z0 else "s"
        dx, dz = STEP[side]
        a, c = x, z
        for _ in range(4):
            s.air(a, self.y, c, a, self.y + 1 + tall, c)
            if s.name(a, self.y - 1, c) == "air":
                s.put(a, self.y - 1, c, s.name(x - dx, self.y - 1, z - dz))
            a, c = a + dx, c + dz
            if s.name(a, self.y, c) == "air" and s.name(a, self.y + 1, c) == "air":
                break
        self.exits.append((a, c, dx, dz))
        if kind != "":
            s.door(x, self.y, z, side, kind or f"{self.wood}_door", hinge, opened)
        for t in range(0, 3):
            for q in (-1, 0, 1):
                self.keep.add((x - dx * t + dz * q, z - dz * t + dx * q))

    def label(self, x, z, text):
        """Табличка снаружи у двери (x, z): на первом же глухом месте стены рядом."""
        s = self.s
        side = "w" if x < self.x0 else "e" if x > self.x1 else "n" if z < self.z0 else "s"
        dx, dz = STEP[side]
        rx, rz = STEP[OPP[LEFT[OPP[side]]]]
        while s.name(x + dx, self.y + 1, z + dz) != "air" or s.name(x + dx, self.y, z + dz) != "air":
            x, z = x + dx, z + dz
            if abs(x - self.x0) > 60 or abs(z - self.z0) > 60:
                return
        for i in (1, 2, 3, -1, -2, -3):
            p, q = x + rx * i, z + rz * i
            if wall_like(s.name(p, self.y + 1, q)) and s.name(p + dx, self.y + 1, q + dz) == "air":
                s.sign(p + dx, self.y + 1, q + dz, side, text, "spruce_wall_sign")
                return p + dx, q + dz

    def free(self, x, z, y=0):
        inside = self.x0 <= x <= self.x1 and self.z0 <= z <= self.z1
        return inside and (x, z) not in self.keep and (x, z) not in self.out and self.s.name(x, self.y + y, z) == "air"

    def put(self, x, z, name, h=0, **st):
        if self.free(x, z, h):
            self.s.put(x, self.y + h, z, name, **st)
            self.used.add((x, z))
            return True
        return False

    def wall(self, side):
        """Клетки вдоль стены, слева направо, если смотреть на стену изнутри."""
        if side in "ns":
            z = self.z0 if side == "n" else self.z1
            c = [(x, z) for x in range(self.x0, self.x1 + 1)]
            return c if side == "n" else c[::-1]
        x = self.x0 if side == "w" else self.x1
        c = [(x, z) for z in range(self.z0, self.z1 + 1)]
        return c if side == "e" else c[::-1]

    def solid(self, x, z, side, h):
        """Есть ли за клеткой глухая стена, на которую можно что-то повесить."""
        dx, dz = STEP[side]
        return wall_like(self.s.name(x + dx, self.y + h, z + dz))

    def line(self, side, name, a=0, b=None, h=0, every=1, **st):
        for i, (x, z) in enumerate(self.wall(side)[a:b]):
            if i % every == 0:
                self.put(x, z, name, h, **st)

    def shelves(self, side, a=0, b=None, high=3, name="bookshelf", every=1):
        for i, (x, z) in enumerate(self.wall(side)[a:b]):
            if i % every == 0 and self.solid(x, z, side, 1) and self.free(x, z):
                for h in range(min(high, self.h - 1)):
                    self.s.put(x, self.y + h, z, name)
                self.used.add((x, z))

    def pictures(self, side, a=1, b=None, every=3, coats=("black", "red", "blue", "green", "brown"), h=2, kind="portrait"):
        k = 0
        for i, (x, z) in enumerate(self.wall(side)[a:b]):
            if i % every == 0 and self.solid(x, z, side, h) and self.solid(x, z, side, h - 1) and self.s.name(x, self.y + h, z) == "air":
                self.s.portrait(x, self.y + h, z, OPP[side], coats[k % len(coats)])
                k += 1

    def canvas(self, side, i, w, h0, h, colors):
        """Большая картина: прямоугольник цветных блоков в самой стене, рама из тёмного дерева."""
        cells = self.wall(side)
        dx, dz = STEP[side]
        rnd = 0
        for a in range(-1, w + 1):
            if not 0 <= i + a < len(cells):
                return
            x, z = cells[i + a]
            for t in range(h0 - 1, h0 + h + 1):
                if not wall_like(self.s.name(x + dx, self.y + t, z + dz)):
                    return
        for a in range(-1, w + 1):
            x, z = cells[i + a]
            for t in range(h0 - 1, h0 + h + 1):
                rim = a in (-1, w) or t in (h0 - 1, h0 + h)
                rnd = (a * 7 + t * 11 + i * 3) % len(colors)
                self.s.put(x + dx, self.y + t, z + dz, "dark_oak_planks" if rim else colors[rnd])

    def stair(self, x, z, up, name=None):
        if self.free(x, z):
            self.s.stair(x, self.y, z, up, name or self.wood)
            self.used.add((x, z))
            return True
        return False

    def table(self, x, z, top=None, wood=None):
        if not self.free(x, z):
            return False
        self.s.slab(x, self.y, z, wood or self.wood, top=True)
        self.used.add((x, z))
        if top == "candle":
            self.s.put(x, self.y + 1, z, "candle", candles=3, lit=True)
        elif top:
            self.s.pot(x, self.y + 1, z, top)
        return True

    def desk(self, x, z, up, chair=True):
        """Письменный стол в две клетки, стул со стороны up."""
        dx, dz = STEP[up]
        sx, sz = STEP[LEFT[up]]
        if all(self.free(x + sx * i, z + sz * i) for i in (0, 1)) and self.free(x + dx, z + dz):
            self.table(x, z, "candle")
            self.table(x + sx, z + sz)
            if chair:
                self.stair(x + dx, z + dz, up)
            return True
        return False

    def rug(self, edge, fill, mark=None, pad=1):
        if min(self.size) - 2 * pad >= 3:
            self.s.rug(self.x0 + pad, self.z0 + pad, self.x1 - pad, self.z1 - pad, self.y, edge, fill, mark)

    def lamps(self, step=6, chain=0, name="lantern"):
        """Фонари сеткой под потолком."""
        def axis(a, b):
            n = max(1, round((b - a + 1) / step))
            return [a + round((b - a) * (i + 0.5) / n) for i in range(n)]
        for x in axis(self.x0, self.x1):
            for z in axis(self.z0, self.z1):
                y = self.y + self.h - 1
                if (x, z) not in self.out and self.s.name(x, y, z) == "air" and self.s.name(x, y + 1, z) not in ("air", "water"):
                    c = min(chain, self.h - 4)
                    self.s.lamp(x, y, z, max(c, 0), name)

    def done(self, title=None):
        """Объявляет комнату для проверки: место в середине, куда можно встать."""
        cx, cz = (self.x0 + self.x1) / 2, (self.z0 + self.z1) / 2
        spots = [(abs(x - cx) + abs(z - cz), x, z) for x in range(self.x0, self.x1 + 1) for z in range(self.z0, self.z1 + 1)
                 if (self.s.name(x, self.y, z) == "air" or self.s.name(x, self.y, z).endswith("_carpet")) and self.s.name(x, self.y + 1, z) == "air"]
        if not spots:
            raise ValueError(f"в комнате {title or self.title} негде стоять")
        _, x, z = min(spots)
        self.s.room(title or self.title, x, self.y, z)
        return self


THROUGH = ("air", "door", "glass", "sign", "banner", "stairs", "slab", "fence", "bars", "bookshelf", "lantern", "carpet", "torch", "pane", "chain", "water")


def wall_like(name):
    return not any(t in name for t in THROUGH)


# --- обстановка по назначению; у всех один вид вызова: f(room, k), где k меняет цвета и расстановку

RUGS = (("red", "brown", "yellow"), ("blue", "light_blue", "white"), ("green", "lime", "white"), ("brown", "orange", "black"), ("purple", "magenta", "white"))


def far_side(r):
    """Стена напротив двери."""
    if not r.keep:
        return "n"
    ks = list(r.keep)
    cx, cz = sum(k[0] for k in ks) / len(ks), sum(k[1] for k in ks) / len(ks)
    gaps = {"w": cx - r.x0, "e": r.x1 - cx, "n": cz - r.z0, "s": r.z1 - cz}
    return max(gaps, key=gaps.get)


def office(r, k=0):
    f = far_side(r)
    r.shelves(LEFT[f], 0, None if min(r.size) < 7 else 5)
    cells = r.wall(f)
    dx, dz = STEP[OPP[f]]
    for i in range(2, len(cells) - 1, 5):
        x, z = cells[i]
        r.desk(x + dx, z + dz, f)
    x, z = cells[-1]
    if r.free(x, z):
        r.put(x, z, "barrel", facing_direction=1, open_bit=False)
    r.pictures(OPP[f], 1, None, 5)
    r.rug(*RUGS[k % len(RUGS)], pad=2)
    r.lamps(5)


def meeting(r, k=0):
    w, d = r.size
    along = w >= d
    cx, cz = (r.x0 + r.x1) // 2, (r.z0 + r.z1) // 2
    n = (max(w, d) - 5) // 2
    for i in range(-n, n + 1):
        for j in (0, 1) if min(w, d) >= 7 else (0,):
            x, z = (cx + i, cz + j) if along else (cx + j, cz + i)
            r.table(x, z, "candle" if i % 3 == 0 and j == 0 else None)
        for j, up in ((-1, "n" if along else "w"), (2 if min(w, d) >= 7 else 1, "s" if along else "e")):
            x, z = (cx + i, cz + j) if along else (cx + j, cz + i)
            if i % 2 == 0:
                r.stair(x, z, up)
    for side in "nsew":
        r.pictures(side, 2, None, 5)
    r.lamps(5)


def classroom(r, k=0):
    """Аудитория: доска и кафедра у дальней от двери стены, ряды парт."""
    f = far_side(r)
    cells = r.wall(f)
    dx, dz = STEP[f]
    mid = len(cells) // 2
    for i in range(max(mid - 3, 1), min(mid + 3, len(cells) - 1)):
        x, z = cells[i]
        for t in (1, 2):
            if wall_like(r.s.name(x + dx, r.y + t, z + dz)):
                r.s.put(x + dx, r.y + t, z + dz, "black_concrete")
    x, z = cells[mid]
    bx, bz = STEP[OPP[f]]
    if r.free(x + bx, z + bz):
        r.s.lectern(x + bx, r.y, z + bz, OPP[f])
        r.used.add((x + bx, z + bz))
    long = (r.x1 - r.x0 if f in "ew" else r.z1 - r.z0) + 1
    aisle = {mid - 1, mid} if len(cells) >= 9 else {0}
    for row in range(4, long - 1, 3):
        for i in range(1 if len(cells) >= 7 else 0, len(cells) - 1):
            if i in aisle:
                continue
            x, z = cells[i]
            r.table(x + bx * row, z + bz * row)
            if row + 1 < long:
                r.stair(x + bx * (row + 1), z + bz * (row + 1), OPP[f])
    r.lamps(5)


def library(r, k=0):
    """Читальный зал: шкафы по стенам, столы с лампами в середине."""
    for side in "nsew":
        r.shelves(side, 0, None, min(r.h - 1, 4))
    w, d = r.size
    for x in range(r.x0 + 3, r.x1 - 2, 5):
        for z in range(r.z0 + 3, r.z1 - 1, 4):
            r.table(x, z, "candle")
            r.table(x + 1, z)
            r.stair(x, z + 1, "s")
            r.stair(x + 1, z + 1, "s")
    r.lamps(5)


PAINT = (("light_blue_terracotta", "blue_terracotta", "green_terracotta"), ("brown_terracotta", "orange_terracotta", "yellow_terracotta"),
         ("white_terracotta", "red_terracotta", "brown_terracotta"), ("cyan_terracotta", "light_gray_terracotta", "white_terracotta"),
         ("green_terracotta", "lime_terracotta", "yellow_terracotta"), ("purple_terracotta", "pink_terracotta", "red_terracotta"))


def gallery(r, k=0):
    """Картинная галерея: большие полотна и портреты по стенам, скамьи посередине."""
    for n, side in enumerate("nesw"):
        cells = r.wall(side)
        i, q = 2, n + k
        while i < len(cells) - 2:
            if q % 2 == 0 and r.h >= 4:
                r.canvas(side, i, 3 if q % 4 else 2, 1, 2, PAINT[q % len(PAINT)])
                i += 6
            else:
                x, z = cells[i]
                if r.solid(x, z, side, 2) and r.solid(x, z, side, 1):
                    r.s.portrait(x, r.y + 2, z, OPP[side], ("black", "red", "blue", "green")[q % 4])
                i += 3
            q += 1
    cx, cz = (r.x0 + r.x1) // 2, (r.z0 + r.z1) // 2
    w, d = r.size
    for i in range(-(max(w, d) // 2) + 4, max(w, d) // 2 - 3, 5):
        for j in (0, 1):
            x, z = (cx + i + j, cz) if w >= d else (cx, cz + i + j)
            if min(w, d) >= 6 and r.free(x, z):
                r.s.slab(x, r.y, z, r.wood)
                r.used.add((x, z))
    r.lamps(5)


THINGS = ("decorated_pot", "gold_block", "chiseled_quartz_block", "waxed_copper_grate", "amethyst_block", "bone_block", "chiseled_sandstone", "waxed_oxidized_copper")


def showcase(r, x, z, k, base="polished_andesite", glass=True):
    """Витрина: тумба, предмет и стекло."""
    if not r.free(x, z):
        return False
    r.s.put(x, r.y, z, base)
    if glass and k % 3:
        r.s.put(x, r.y + 1, z, "glass")
    else:
        name = THINGS[k % len(THINGS)]
        r.s.put(x, r.y + 1, z, name, **({"direction": 0} if name == "decorated_pot" else {}))
        if name == "decorated_pot":
            r.s._entity(x, r.y + 1, z, "DecoratedPot", sherds=["minecraft:brick"] * 4)
    r.used.add((x, z))
    return True


def antiquities(r, k=0, base="brown_terracotta"):
    """Археология: ряды тумб с сосудами и витрины."""
    q = k
    for x in range(r.x0 + 2, r.x1 - 1, 4):
        for z in range(r.z0 + 2, r.z1 - 1, 4):
            showcase(r, x, z, q, base)
            q += 1
    for side in "nesw":
        for i, (x, z) in enumerate(r.wall(side)):
            if i % 5 == 3 and r.solid(x, z, side, 1):
                showcase(r, x, z, q, "polished_blackstone", glass=False)
                q += 1
    r.lamps(5)


def shop(r, k=0):
    """Магазин: полки по стенам, прилавок у дальней стены."""
    f = far_side(r)
    goods = (("barrel", {"facing_direction": 1, "open_bit": False}), ("bookshelf", {}), ("hay_block", {}), ("white_wool", {}), ("composter", {}))[k % 5]
    for side in (LEFT[f], OPP[LEFT[f]]):
        for i, (x, z) in enumerate(r.wall(side)):
            if i % 4 != 3 and r.solid(x, z, side, 0):
                r.put(x, z, goods[0], **goods[1])
                if r.h > 3 and r.s.name(x, r.y, z) == goods[0]:
                    r.s.pot(x, r.y + 1, z, ("azalea", "cactus", "poppy", "blue_orchid", "fern")[(i + k) % 5]) if i % 2 else r.s.put(x, r.y + 1, z, ("gold_block", "melon_block", "red_wool", "light_blue_wool", "pumpkin")[(i // 2 + k) % 5])
    cells = r.wall(f)
    dx, dz = STEP[OPP[f]]
    for i in range(1, len(cells) - 1):
        x, z = cells[i][0] + dx * 2, cells[i][1] + dz * 2
        r.table(x, z, "candle" if i == len(cells) // 2 else None)
    r.lamps(5)


def cafe(r, k=0):
    """Столики с двумя стульями и барная стойка."""
    f = far_side(r)
    cells = r.wall(f)
    dx, dz = STEP[OPP[f]]
    for i in range(1, len(cells)):
        x, z = cells[i][0] + dx * 2, cells[i][1] + dz * 2
        r.table(x, z, "candle" if i % 4 == 0 else None)
    for i, (x, z) in enumerate(cells):
        if i % 2 and r.free(x, z):
            r.put(x, z, ("barrel", "smoker", "bookshelf")[i // 2 % 3], **({"facing_direction": 1, "open_bit": False} if i // 2 % 3 == 0 else {"minecraft__cardinal_direction": {"n": "south", "s": "north", "e": "west", "w": "east"}[f]} if i // 2 % 3 == 1 else {}))
    for x in range(r.x0 + 1, r.x1, 4):
        for z in range(r.z0 + 1, r.z1 + 1, 3):
            d = {"n": z - r.z0, "s": r.z1 - z, "w": x - r.x0, "e": r.x1 - x}[f]
            if d >= 4 and r.free(x + 1, z) and r.free(x, z):
                r.table(x + 1, z, ("poppy", "candle", "white_tulip")[(x + z + k) % 3])
                r.stair(x, z, "w")
                r.stair(x + 2, z, "e")
    r.lamps(5)


def hall(r, k=0):
    """Холл: ковёр, картины, растения, скамьи."""
    r.rug(*RUGS[k % len(RUGS)], pad=1)
    for side in "nsew":
        r.pictures(side, 2, None, 6)
    for x, z in ((r.x0, r.z0), (r.x1, r.z0), (r.x0, r.z1), (r.x1, r.z1)):
        if r.free(x, z):
            r.s.pot(x, r.y, z, "azalea")
            r.used.add((x, z))
    r.lamps(5)


def store(r, k=0):
    """Кладовая."""
    for n, side in enumerate("nesw"):
        for i, (x, z) in enumerate(r.wall(side)):
            if (i * 7 + n * 3 + k) % 5 < 2 and r.put(x, z, "barrel", facing_direction=1, open_bit=False) and (i + k) % 3 == 0:
                r.s.put(x, r.y + 1, z, "barrel", facing_direction=1, open_bit=False)
    r.lamps(6)


def toilets(r, k=0):
    """Туалет: кабинки и умывальники."""
    f = far_side(r)
    cells = r.wall(f)
    for i, (x, z) in enumerate(cells):
        if i % 2 == 0:
            r.stair(x, z, f, "quartz")
        elif r.free(x, z):
            r.s.box(x, r.y, z, x, r.y + 1, z, "smooth_quartz")
            r.used.add((x, z))
    for i, (x, z) in enumerate(r.wall(LEFT[f])):
        if i > 1 and i % 2 == 0:
            r.put(x, z, "cauldron")
    r.lamps(5)


def cozy(r, k=0):
    """То, без чего жильё выглядит пустым: шкаф, кресло со столиком у стены, цветы по углам."""
    f = far_side(r)
    for side in (LEFT[f], OPP[LEFT[f]], f):
        cells = [c for c in r.wall(side) if r.free(*c) and r.solid(*c, side, 1)]
        if len(cells) > 3:
            for c in cells[:2]:  # шкаф
                r.put(*c, ("stripped_spruce_wood", "stripped_birch_wood", "stripped_dark_oak_wood")[k % 3])
                r.s.put(c[0], r.y + 1, c[1], ("stripped_spruce_wood", "stripped_birch_wood", "stripped_dark_oak_wood")[k % 3])
            break
    for side in (OPP[f], LEFT[f], OPP[LEFT[f]]):
        cells = [c for c in r.wall(side) if r.free(*c)]
        if len(cells) > 4:
            a, b, c = cells[-4:-1]
            wool = ("mangrove", "warped", "birch", "acacia", "cherry")[(k + 2) % 5]
            r.stair(*a, side, wool)
            r.table(*b, "blue_orchid")
            r.stair(*c, side, wool)
            break
    for i, c in enumerate(((r.x0, r.z0), (r.x1, r.z0), (r.x0, r.z1), (r.x1, r.z1))):
        if (i + k) % 2 == 0 and r.free(*c):
            r.s.pot(c[0], r.y, c[1], ("azalea", "fern", "cactus")[(i + k) % 3])
            r.used.add(c)


def bedroom(r, k=0):
    f = far_side(r)
    cells = r.wall(f)
    dx, dz = STEP[OPP[f]]
    color = ("red", "blue", "green", "white", "purple", "cyan")[k % 6]
    for i in (1, 2):
        if i < len(cells):
            x, z = cells[i][0] + dx, cells[i][1] + dz
            if r.free(x, z) and r.free(x - dx, z - dz):
                r.s.bed(x, r.y, z, f, color)
                r.used |= {(x, z), (x - dx, z - dz)}
    r.table(*cells[0], "candle")
    if len(cells) > 4 and r.free(*cells[-1]):
        r.s.chest(*(cells[-1][0], r.y, cells[-1][1]), OPP[f])
        r.used.add(cells[-1])
    r.shelves(OPP[LEFT[f]], 1, 3, 2)
    r.pictures(LEFT[f], 2, None, 4)
    cozy(r, k)
    r.rug(*RUGS[(k + 1) % len(RUGS)], pad=2)
    r.lamps(5)


def living(r, k=0):
    f = far_side(r)
    cells = r.wall(f)
    dx, dz = STEP[OPP[f]]
    for i in range(1, min(4, len(cells))):
        r.stair(*cells[i], f, ("mangrove", "warped", "birch", "acacia")[k % 4])
    if len(cells) > 4:
        x, z = cells[2]
        r.table(x + dx * 2, z + dz * 2, "candle")
    r.shelves(OPP[LEFT[f]], 1, 4, 2)
    r.pictures(LEFT[f], 1, None, 3)
    cozy(r, k)
    r.rug(*RUGS[k % len(RUGS)], pad=2)
    r.lamps(5)


def kitchen(r, k=0):
    f = far_side(r)
    for i, (x, z) in enumerate(r.wall(f)):
        name = ("smoker", "cauldron", "smooth_quartz", "barrel")[i % 4]
        r.put(x, z, name, **({"minecraft__cardinal_direction": {"n": "south", "s": "north", "e": "west", "w": "east"}[f]} if name == "smoker" else {}))
    w, d = r.size
    if min(w, d) >= 4:
        for i in range(max(1, w // 5)):
            x, z = r.x0 + (2 * i + 1) * w // (2 * max(1, w // 5)), (r.z0 + r.z1) // 2
            r.table(x, z, "poppy")
            r.stair(x + 1, z, "e")
            r.stair(x - 1, z, "w")
        cozy(r, k)
    r.lamps(5)


def bath(r, k=0):
    f = far_side(r)
    cells = r.wall(f)
    r.stair(*cells[0], f, "quartz")
    if len(cells) > 1:
        r.put(*cells[-1], "cauldron")
    if len(cells) > 2:
        r.put(*cells[1], "cauldron")
    r.lamps(5)


def studio(r, k=0):
    """Гарсоньерка: кровать, стол, кухонный угол в одной комнате."""
    f = far_side(r)
    cells = r.wall(f)
    dx, dz = STEP[OPP[f]]
    x, z = cells[0][0] + dx, cells[0][1] + dz
    if r.free(x, z) and r.free(*cells[0]):
        r.s.bed(x, r.y, z, f, ("red", "blue", "green", "white", "orange", "cyan")[k % 6])
        r.used |= {(x, z), cells[0]}
    if len(cells) > 3:
        r.table(*cells[2], "candle")
        r.stair(*cells[3], f)
    side = r.wall(OPP[LEFT[f]])
    for i, name in zip(range(len(side) - 1, len(side) - 4, -1), ("smoker", "cauldron", "smooth_quartz")):
        if i >= 0:
            r.put(*side[i], name, **({"minecraft__cardinal_direction": {"n": "south", "s": "north", "e": "west", "w": "east"}[OPP[LEFT[f]]]} if name == "smoker" else {}))
    r.pictures(LEFT[f], 1, None, 4)
    cozy(r, k)
    r.rug(*RUGS[k % len(RUGS)])
    r.lamps(5)


def boiler(r, k=0):
    f = far_side(r)
    for i, (x, z) in enumerate(r.wall(f)):
        if i % 3 != 2 and r.free(x, z):
            r.s.facing(x, r.y, z, "blast_furnace", OPP[f])
            r.s.put(x, r.y + 1, z, "iron_block")
            r.used.add((x, z))
            for t in range(2, r.h):
                r.s.put(x, r.y + t, z, "lightning_rod", facing_direction=1, powered_bit=False)
    for i, (x, z) in enumerate(r.wall(LEFT[f])):
        if i % 2 == 0:
            r.put(x, z, "coal_block")
    r.lamps(5)


def workshop(r, k=0):
    f = far_side(r)
    kinds = [("crafting_table", {}), ("cartography_table", {}), ("fletching_table", {}), ("smithing_table", {})]
    for i, (x, z) in enumerate(r.wall(f)):
        name, st = kinds[(i + k) % 4]
        if i % 2 == 0:
            r.put(x, z, name, **st)
    cx, cz = (r.x0 + r.x1) // 2, (r.z0 + r.z1) // 2
    for i in (-1, 0, 1):
        r.table(cx + i, cz, "candle" if i == 0 else None)
    for i, (x, z) in enumerate(r.wall(LEFT[f])):
        if i % 3 == 1:
            r.put(x, z, "loom" if k % 2 else "barrel", **({"direction": 0} if k % 2 else {"facing_direction": 1, "open_bit": False}))
    r.lamps(5)


def dressing(r, k=0):
    """Гримёрная: зеркала с лампами, пуфы, вешалка."""
    f = far_side(r)
    cells = r.wall(f)
    dx, dz = STEP[f]
    bx, bz = STEP[OPP[f]]
    for i in range(1, len(cells) - 1, 2):
        x, z = cells[i]
        if r.free(x, z) and wall_like(r.s.name(x + dx, r.y + 1, z + dz)):
            r.table(x, z)
            r.s.put(x + dx, r.y + 1, z + dz, "light_blue_stained_glass")
            r.stair(x + bx, z + bz, OPP[f], "mangrove")
    for i, (x, z) in enumerate(r.wall(LEFT[f])):
        if i > 1 and i % 2 == 0 and r.free(x, z):
            r.put(x, z, ("red_wool", "blue_wool", "yellow_wool", "purple_wool")[(i // 2 + k) % 4])
            r.s.put(x, r.y + 1, z, "white_wool" if i % 4 else "black_wool")
    r.lamps(5)


KINDS = dict(office=office, meeting=meeting, classroom=classroom, library=library, gallery=gallery, antiquities=antiquities, shop=shop, cafe=cafe,
             hall=hall, store=store, toilets=toilets, bedroom=bedroom, living=living, kitchen=kitchen, bath=bath, studio=studio, boiler=boiler,
             workshop=workshop, dressing=dressing)


class Plan:
    """Комнаты одного дома. Сначала вырезаются все, потом двери, потом (после окон) мебель."""

    def __init__(self, s, wood="dark_oak"):
        self.s, self.wood, self.items = s, wood, []

    def room(self, kind, title, box, y, h, doors=(), floor=None, wall=None, wood=None, sign=None, k=None, door=None):
        """doors: клетки в стене вокруг комнаты. door="" это проём без полотна."""
        r = Room(self.s, box, y, h, floor, wall, wood or self.wood, title)
        self.items.append((r, kind, doors, door, sign, len(self.items) if k is None else k))
        return r

    def open(self):
        for r, _, doors, door, _, _ in self.items:
            for x, z in doors:
                r.door(x, z, door, tall=1 if door == "" else 0)
        for r, *_ in self.items:  # перед чужой дверью мебель тоже не ставим
            for a, c, dx, dz in r.exits:
                for q, *_ in self.items:
                    if q is not r and q.y == r.y and q.x0 <= a <= q.x1 and q.z0 <= c <= q.z1:
                        q.keep |= {(a + dx * i + dz * j, c + dz * i + dx * j) for i in range(3) for j in (-1, 0, 1)}

    def furnish(self):
        for r, _, doors, _, sign, _ in self.items:
            if sign and (spot := r.label(*doors[0], sign)):
                for q, *_ in self.items:  # табличку в соседней комнате не закрываем шкафом
                    if q.y == r.y:
                        q.keep.add(spot)
        for r, kind, _, _, _, k in self.items:
            if kind:
                KINDS[kind](r, k)
            r.done()


def spread(n, step, w):
    """Начала окон шириной w на стене длиной n, поровну от середины."""
    c = (n - w) // 2
    k = (c - 1) // step
    return [c + step * i for i in range(-k, k + 1)]


def footprint(s, *ids):
    """Маска домов из OSM во всём мире."""
    m = np.zeros(s.own.shape, bool)
    for el in [*s.osm.ways.values(), *s.osm.rels]:
        if el["id"] in ids and (a := s.osm.area(el)):
            m |= raster(a, m.shape)
    return m


def clear(s, x0, z0, x1, z1, old, name="stone_bricks"):
    """Сносит всё в прямоугольнике и мостит место, где стоял старый дом."""
    s.raze(x0, z0, x1, z1)
    old = dilate(old)
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            if old[x - s.w.ox, z - s.w.oz]:
                feet = s.feet(x, z)
                y = math.ceil(feet) - 1
                s.put(x, y, z, name) if feet == y + 1 else s.slab(x, y, z, "stone_brick")


def shell(s, m, x0, z0, y0, y1, inner, outer=None):
    """Заливает дом сплошняком: внутри inner, наружный слой outer. Комнаты потом вырезаются."""
    s.paint(m, x0, z0, y0, y1, inner)
    if outer:
        s.paint(m & ~erode(m), x0, z0, y0, y1, outer)


def dome(s, cx, cz, r, y, h, name, square=2.0, top=None):
    """Купол: cx, cz могут быть с половинкой. square 2 круглый, 4 почти квадратный."""
    n = math.ceil(r) + 1
    for x in range(math.floor(cx) - n, math.ceil(cx) + n + 1):
        for z in range(math.floor(cz) - n, math.ceil(cz) + n + 1):
            d = ((abs(x - cx) / r) ** square + (abs(z - cz) / r) ** square) ** (1 / square)
            if d <= 1:
                s.box(x, y, z, x, y + max(round(h * math.sqrt(1 - d**2)) - 1, 0), z, name)
    if top:
        for x in {math.floor(cx), math.ceil(cx)}:
            for z in {math.floor(cz), math.ceil(cz)}:
                s.box(x, y + h, z, x, y + h + 1, z, top)


def arcade(s, x0, z0, x1, z1, y, h, post, arch, rail=None, step=4, cap=None):
    """Ряд колонн с арками между ними, симметричный. rail это ограда в пролётах."""
    along = "x" if z0 == z1 else "z"
    a, b = (x0, x1) if along == "x" else (z0, z1)
    n = b - a
    marks = {a + i for i in range(0, n // 2 + 1, step)} | {b - i for i in range(0, n // 2 + 1, step)}
    lo, hi = ("w", "e") if along == "x" else ("n", "s")
    for t in range(a, b + 1):
        x, z = (t, z0) if along == "x" else (x0, t)
        s.air(x, y, z, x, y + h - 1, z)
        if t in marks:
            s.box(x, y, z, x, y + h - 1, z, post)
            if cap:
                s.put(x, y + h - 1, z, cap)
                s.put(x, y, z, cap)
        else:
            if t - 1 in marks and t + 1 not in marks:
                s.stair(x, y + h - 1, z, lo, arch, flip=True)
            elif t + 1 in marks and t - 1 not in marks:
                s.stair(x, y + h - 1, z, hi, arch, flip=True)
            else:
                s.slab(x, y + h - 1, z, arch, top=True)
            if rail:
                s.put(x, y, z, rail)


def statue(s, x, y, z, base="polished_andesite", body="diorite_wall", head="chiseled_quartz_block"):
    s.put(x, y, z, base)
    s.box(x, y + 1, z, x, y + 2, z, body)
    s.put(x, y + 3, z, head)


def lantern_post(s, x, y, z, post="polished_blackstone_wall"):
    s.box(x, y, z, x, y + 1, z, post)
    s.put(x, y + 2, z, "lantern")


def corridor(r, k=0):
    """Коридор: дорожка по середине, портреты, скамьи и фонари."""
    w, d = r.size
    color = RUGS[k % len(RUGS)][0]
    mid = (r.z0 + r.z1) // 2 if w >= d else (r.x0 + r.x1) // 2
    for t in range(max(w, d)):
        x, z = (r.x0 + t, mid) if w >= d else (mid, r.z0 + t)
        if r.s.name(x, r.y, z) == "air" and wall_like(r.s.name(x, r.y - 1, z)):
            r.s.put(x, r.y, z, f"{color}_carpet")
    for side in "ns" if w >= d else "ew":
        r.pictures(side, 3, None, 6)
    r.lamps(6)


KINDS["corridor"] = corridor


def rect_mask(shape, x0, z0, *boxes):
    m = np.zeros(shape, bool)
    for a, b, c, d in boxes:
        m[a - x0 : c - x0 + 1, b - z0 : d - z0 + 1] = True
    return m
