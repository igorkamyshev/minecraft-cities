"""План этажа на сетке блоков: лестница, коридор, комнаты и двери внутри дома любой формы.

Маски это массивы [x, z] размером с дом с полями. На плане этажа 0 это стена, COMMON общий
коридор, STAIRS лестничная клетка, от FIRST и дальше комнаты.
"""
import heapq
from collections import deque

import numpy as np

from craft import STEP

COMMON, STAIRS, FIRST = 1, -1, 2
SIDE = {"e": "s", "w": "s", "s": "e", "n": "e"}  # где второй марш, если первый идёт в эту сторону


def shift(m, dx, dz, fill=False):
    """Маска, сдвинутая так, что out[x, z] = m[x + dx, z + dz]."""
    out = np.full_like(m, fill)
    X, Z = m.shape
    out[max(-dx, 0) : X - max(dx, 0), max(-dz, 0) : Z - max(dz, 0)] = m[max(dx, 0) : X - max(-dx, 0), max(dz, 0) : Z - max(-dz, 0)]
    return out


def inner(m):
    """Маска без наружной стены в один блок."""
    return m & shift(m, 1, 0) & shift(m, -1, 0) & shift(m, 0, 1) & shift(m, 0, -1)


def grow(m):
    """Маска и все её соседи, включая диагональных."""
    a = m | shift(m, 1, 0) | shift(m, -1, 0)
    return a | shift(a, 0, 1) | shift(a, 0, -1)


def parts(m):
    """Связные куски маски, большие впереди."""
    left = {(int(x), int(z)) for x, z in np.argwhere(m)}
    out = []
    while left:
        stack = [left.pop()]
        got = set(stack)
        while stack:
            x, z = stack.pop()
            for c in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
                if c in left:
                    left.discard(c)
                    got.add(c)
                    stack.append(c)
        out.append(got)
    return sorted(out, key=lambda s: (-len(s), min(s)))


def mask(cells, shape):
    m = np.zeros(shape, bool)
    if cells:
        a = np.array(list(cells))
        m[a[:, 0], a[:, 1]] = True
    return m


def sections(m, limit):
    """Длинный дом делится на подъезды: куски не больше limit клеток."""
    todo, done = [mask(p, m.shape) for p in parts(m) if len(p) >= 24], []
    while todo:
        c = todo.pop()
        area = int(c.sum())
        if area <= limit * 1.3:
            done.append(c)
            continue
        ax = 0 if np.ptp(np.nonzero(c.any(1))[0]) >= np.ptp(np.nonzero(c.any(0))[0]) else 1
        count = c.sum(1 - ax)
        run = np.cumsum(count)
        k = max(2, round(area / limit))
        want = area * (k // 2) / k
        best = None
        for p in np.nonzero(count)[0][8:-8]:  # режем там, где дом уже всего, недалеко от нужной доли
            cost = abs(run[p] - want) / area * 60 + count[p + 1]
            if best is None or cost < best[0]:
                best = cost, int(p)
        if best is None:
            done.append(c)
            continue
        a = c.copy()
        a[(slice(best[1] + 1, None), slice(None)) if ax == 0 else (slice(None), slice(best[1] + 1, None))] = False
        pieces = [mask(p, m.shape) for half in (a, c & ~a) for p in parts(half)]
        if min(p.sum() for p in pieces) < 70:
            done.append(c)
        else:
            todo += pieces
    return done


class Core:
    """Лестничная клетка: два марша шириной w и площадка перед ними глубиной 2."""

    def __init__(self, x, z, up, w, far):
        self.x, self.z, self.up, self.w, self.far = x, z, up, w, far
        self.d, self.t = STEP[up], STEP[SIDE[up]]
        self.stairs = {self.cell(i, j) for i in range(far + 2) for j in range(2 * w)}
        self.hall = {self.cell(i, j) for i in (-2, -1) for j in range(2 * w)}

    def cell(self, i, j):
        return self.x + self.d[0] * i + self.t[0] * j, self.z + self.d[1] * i + self.t[1] * j


def place_core(I, w, far, door, shape):
    """Место для лестницы: ближе к середине дома и к наружной стене, без узких щелей рядом."""
    X, Z = shape
    wall = ~I
    ci, cw = (np.pad(np.cumsum(np.cumsum(a, 0), 1), ((1, 0), (1, 0))) for a in (I, wall))
    xs, zs = np.nonzero(I)
    cx, cz = xs.mean(), zs.mean()
    L, best = far + 4, None

    def boxsum(c, a, b, p, q):
        a, b, p, q = np.clip(a, 0, X), np.clip(b, 0, Z), np.clip(p, 0, X), np.clip(q, 0, Z)
        return c[p, q] - c[a, q] - c[p, b] + c[a, b]

    for up in "ewsn":
        sx, sz = (L, 2 * w) if up in "ew" else (2 * w, L)
        if sx > X or sz > Z:
            continue
        a, b = np.meshgrid(np.arange(X - sx + 1), np.arange(Z - sz + 1), indexing="ij")
        ok = boxsum(ci, a, b, a + sx, b + sz) == sx * sz
        if not ok.any():
            continue
        hx = a + {"e": 1, "w": L - 1}.get(up, w)
        hz = b + {"s": 1, "n": L - 1}.get(up, w)
        touch = boxsum(cw, a - 1, b - 1, a + sx + 1, b + sz + 1)
        near = boxsum(cw, a - 3, b - 3, a + sx + 3, b + sz + 3) - touch
        cost = np.hypot(hx - cx, hz - cz) + 0.3 * (np.abs(hx - door[0]) + np.abs(hz - door[1])) - 0.3 * touch + 0.12 * near
        cost = np.where(ok, cost, 1e9)
        i = np.unravel_index(np.argmin(cost), cost.shape)
        if best is None or cost[i] < best[0]:
            p, q = int(a[i]), int(b[i])
            x = {"e": p + 2, "w": p + L - 3}.get(up, p)
            z = {"s": q + 2, "n": q + L - 3}.get(up, q)
            best = float(cost[i]), Core(x, z, up, w, far)
    return best and best[1]


def route(I, start, goal, avoid):
    """Кратчайший проход от входа до площадки, по возможности без лишних поворотов."""
    seen, q = {(start, None): None}, [(0, 0, start, None)]
    n = 0
    while q:
        d, _, c, way = heapq.heappop(q)
        if c in goal:
            out, key = [], (c, way)
            while key:
                out.append(key[0])
                key = seen[key]
            return out[::-1]
        for w, (dx, dz) in STEP.items():
            e = c[0] + dx, c[1] + dz
            if I[e] and e not in avoid and (e, w) not in seen:
                seen[e, w] = (c, way)
                n += 1
                heapq.heappush(q, (d + 1 + (3 if way and way != w else 0), n, e, w))
    return None


def cut_rooms(R, target, windows, rnd, longest=9):
    """Делит свободное место на комнаты стенами в один блок. windows это клетки у окон: стену туда не ставим."""
    out, todo = [], [p for p in parts(R)]
    while todo:
        c = todo.pop()
        if len(c) < 4:
            continue
        xs, zs = [p[0] for p in c], [p[1] for p in c]
        x0, x1, z0, z1 = min(xs), max(xs), min(zs), max(zs)
        w, d = x1 - x0 + 1, z1 - z0 + 1
        if (len(c) <= target * 1.35 and max(w, d) <= longest) or max(w, d) < 5:
            out.append(c)
            continue
        ax, lo, hi = (0, x0, x1) if w >= d else (1, z0, z1)
        size = [0] * (hi - lo + 1)
        hits = [0] * (hi - lo + 1)
        for p in c:
            size[p[ax] - lo] += 1
            hits[p[ax] - lo] += p in windows
        share, run, best = rnd.uniform(0.38, 0.62) if len(c) < target * 3 else rnd.uniform(0.42, 0.58), 0, None
        for i, s in enumerate(size):
            left, right = run, len(c) - run - s
            run += s
            if i < 2 or i > len(size) - 3 or left < 4 or right < 4:
                continue
            cost = s + 14 * abs(left / (left + right) - share) + 4 * hits[i]
            if best is None or cost < best[0]:
                best = cost, lo + i
        if best is None:
            out.append(c)
            continue
        rest = {p for p in c if p[ax] != best[1]}
        shape = R.shape
        todo += parts(mask(rest, shape))
    return out


def links(plan, I):
    """Где между двумя помещениями можно прорубить дверь: {(a, b): [(качество, клетка, ось)]}."""
    out = {}
    for ax, (dx, dz) in enumerate(((1, 0), (0, 1))):
        a, b = shift(plan, -dx, -dz, 0), shift(plan, dx, dz, 0)
        s = (shift(plan, dz, dx, 0) == 0).astype(int) + (shift(plan, -dz, -dx, 0) == 0)
        for x, z in np.argwhere((plan == 0) & I & (a > 0) & (b > 0) & (a != b) & (s > 0)):
            p, q = int(a[x, z]), int(b[x, z])
            out.setdefault((min(p, q), max(p, q)), []).append((-int(s[x, z]), (int(x), int(z)), ax))
    return out


def flats(rooms, near, starts, count, rnd):
    """Раздаёт комнаты квартирам. rooms: {номер: площадь}, near: {номер: соседи}. Возвращает [{комната: откуда вход}]."""
    starts = sorted(starts, key=lambda r: -rooms[r])
    chosen = starts[:1]
    dist = {}

    def spread(r):
        d, q = {r: 0}, deque([r])
        while q:
            a = q.popleft()
            for b in near.get(a, ()):
                if b in rooms and b not in d:
                    d[b] = d[a] + 1
                    q.append(b)
        return d

    while len(chosen) < min(count, len(starts)):
        dist[chosen[-1]] = spread(chosen[-1])
        chosen.append(max((r for r in starts if r not in chosen), key=lambda r: (min(dist[c].get(r, 99) for c in chosen), rooms[r])))
    out = [{r: COMMON} for r in chosen]
    free = set(rooms) - set(chosen)
    alive = set(range(len(out)))
    while alive and free:
        k = min(alive, key=lambda i: (sum(rooms[r] for r in out[i]), i))
        depth = {}
        for r, frm in out[k].items():
            depth[r] = depth.get(frm, 0) + 1
        opts = [(depth[r] * 3 + rnd.random(), r, b) for r in out[k] for b in near.get(r, ()) if b in free]
        if not opts:
            alive.discard(k)
            continue
        _, r, b = min(opts)
        out[k][b] = r
        free.discard(b)
    return out
