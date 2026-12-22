"""Выпрямляет стены домов вдоль сетки блоков.

Работает в осях уже повёрнутого мира. Каждая стена, которая отклонена от оси не больше чем
на MAX_DEV градусов, получает одну целую координату X или Z. Стены соседних домов, которые
продолжают друг друга, объединяются, пока ни один их конец не уехал дальше MAX_SHIFT блоков.
Длинная косая стена режется на прямые участки с уступом. Дома под другим углом не меняются.
"""
import math
from collections import defaultdict

from shapely.geometry import Polygon

from geo import round_half_away as rnd

MAX_DEV = 12.5  # градусы
MAX_SHIFT = 1.5  # блоки
SHORT = 2.5  # у таких коротких отрезков направление грубое, допуск вдвое шире


class Lines:
    """Прямые: каждая стена это переменная (X для вертикальных, Z для горизонтальных)."""

    def __init__(self):
        self.parent, self.lo, self.hi, self.sum, self.len, self.axis = [], [], [], [], [], []

    def add(self, axis, a, b, length):
        self.parent.append(len(self.parent))
        self.lo.append(min(a, b)), self.hi.append(max(a, b))
        self.sum.append((a + b) / 2 * length), self.len.append(length), self.axis.append(axis)
        return len(self.parent) - 1

    def find(self, i):
        while self.parent[i] != i:
            self.parent[i] = i = self.parent[self.parent[i]]
        return i

    def merge(self, i, j):
        i, j = self.find(i), self.find(j)
        if i == j:
            return
        lo, hi = min(self.lo[i], self.lo[j]), max(self.hi[i], self.hi[j])
        if hi - lo > 2 * MAX_SHIFT:
            return
        self.parent[j] = i
        self.lo[i], self.hi[i] = lo, hi
        self.sum[i] += self.sum[j]
        self.len[i] += self.len[j]


def deviation(p, q):
    """Ось, вдоль которой идёт отрезок (0: X постоянен, 1: Z постоянен), и отклонение в градусах."""
    dx, dz = abs(q[0] - p[0]), abs(q[1] - p[1])
    return (0, math.degrees(math.atan2(dx, dz))) if dz >= dx else (1, math.degrees(math.atan2(dz, dx)))


def building_rings(elements):
    ways = {e["id"]: e for e in elements if e["type"] == "way"}
    is_b = lambda t: "building" in t or "building:part" in t
    ids = {i for i, w in ways.items() if is_b(w.get("tags", {}))}
    for r in elements:
        if r["type"] == "relation" and is_b(r.get("tags", {})):
            ids |= {m["ref"] for m in r["members"] if m["type"] == "way" and m["ref"] in ways}
    return [ways[i] for i in sorted(ids)]


def straighten(elements, frame):
    nodes = {e["id"]: e for e in elements if e["type"] == "node"}
    pad = 30
    raw = {}

    def pos(n):
        if n not in raw:
            raw[n] = frame.to_world(nodes[n]["lat"], nodes[n]["lon"])
        return raw[n]

    ways = []
    for w in building_rings(elements):
        ns = [n for n in w["nodes"] if n in nodes]
        ns = [n for i, n in enumerate(ns) if i == 0 or n != ns[i - 1]]
        inside = any(frame.x0 - pad <= pos(n)[0] <= frame.x1 + pad and frame.z0 - pad <= pos(n)[1] <= frame.z1 + pad for n in ns)
        if len(ns) >= 4 and inside:
            ways.append((w, ns))

    # Стены: один отрезок между двумя узлами общий для всех домов, которые его используют.
    lines, edges, at = Lines(), {}, defaultdict(set)
    for _, ns in ways:
        for a, b in zip(ns, ns[1:]):
            key = (min(a, b), max(a, b))
            if key in edges:
                continue
            p, q = pos(key[0]), pos(key[1])
            length = math.dist(p, q)
            axis, dev = deviation(p, q)
            if length < 0.05 or dev > MAX_DEV * (2 if length < SHORT else 1):
                edges[key] = None
                continue
            k = max(1, math.ceil(length * math.sin(math.radians(dev)) / (1.6 * MAX_SHIFT)))
            cut = [(p[0] + (q[0] - p[0]) * i / k, p[1] + (q[1] - p[1]) * i / k) for i in range(k + 1)]
            ids = [lines.add(axis, c[axis], d[axis], length / k) for c, d in zip(cut, cut[1:])]
            edges[key] = (axis, ids, [c[1 - axis] for c in cut[1:-1]])
            at[key[0]].add(ids[0]), at[key[1]].add(ids[-1])

    # Объединение: сначала самые длинные соседние стены.
    pairs = set()
    for ids in at.values():
        ids = sorted(ids)
        pairs |= {(i, j) for n, i in enumerate(ids) for j in ids[n + 1 :] if lines.axis[i] == lines.axis[j]}
    end = lambda key, n: edges[key][1][0 if key[0] == n else -1]
    for _, ns in ways:  # мелкие уступы короче 1,2 блока
        ring = ns[:-1] if ns[0] == ns[-1] else ns
        m = len(ring)
        for i in range(m):
            a, b, c, d = (ring[(i + t) % m] for t in range(4))
            ks = [(min(u, v), max(u, v)) for u, v in ((a, b), (b, c), (c, d))]
            if all(edges.get(k) for k in ks) and math.dist(pos(b), pos(c)) < 1.2:
                i1, i3 = end(ks[0], b), end(ks[2], c)
                if lines.axis[i1] == lines.axis[i3] != edges[ks[1]][0]:
                    pairs.add((min(i1, i3), max(i1, i3)))
    for i, j in sorted(pairs, key=lambda p: (-min(lines.len[p[0]], lines.len[p[1]]), p)):
        lines.merge(i, j)

    mean = {i: lines.sum[i] / lines.len[i] for i in range(len(lines.parent)) if lines.find(i) == i}
    value = {i: rnd(m) for i, m in mean.items()}

    # Углы, которые Arnis не может поставить из-за двойного округления, обходим сдвигом прямой на блок.
    corners = defaultdict(set)
    for ids in at.values():
        roots = {lines.find(i) for i in ids}
        for v in roots:
            for h in roots:
                if lines.axis[v] == 0 and lines.axis[h] == 1:
                    corners[v].add(h), corners[h].add(v)
    hole = {}

    def is_hole(x, z):
        if (x, z) not in hole:
            hole[x, z] = frame.from_block(x, z) is None
        return hole[x, z]

    for _ in range(3):
        for i in sorted(corners, key=lambda r: -lines.len[r]):
            def cost(v):
                bad = sum(is_hole(v, value[j]) if lines.axis[i] == 0 else is_hole(value[j], v) for j in corners[i])
                return bad + 0.7 * abs(v - mean[i])
            value[i] = min((value[i], rnd(mean[i]) - 1, rnd(mean[i]), rnd(mean[i]) + 1), key=cost)

    line_value = lambda i: value[lines.find(i)]

    def node_coord(n, axis):
        """Координата узла: по стене, которая через него проходит, иначе просто округление."""
        best = [i for i in at.get(n, ()) if lines.axis[i] == axis]
        return line_value(max(best, key=lambda i: lines.len[lines.find(i)])) if best else rnd(pos(n)[axis])

    made, patch, extra, stats = {}, {}, [], defaultdict(int)
    next_id = max(nodes) + 10**9

    def node_id(cell, origin):
        nonlocal next_id
        if cell in made:
            return made[cell]
        lat, lon = frame.from_block(*cell)
        if origin is not None and nodes[origin].get("tags") and origin not in moved:
            moved.add(origin)
            nodes[origin]["lat"], nodes[origin]["lon"] = lat, lon
            made[cell] = origin
        else:
            next_id += 1
            extra.append({"type": "node", "id": next_id, "lat": lat, "lon": lon})
            made[cell] = next_id
        return made[cell]

    moved = set()
    before = after = total = 0.0
    results = []
    for w, ns in ways:
        closed = ns[0] == ns[-1]
        segs = []  # (ось или None, координата, узел начала, узел конца, точка начала вдоль стены)
        for a, b in zip(ns, ns[1:]):
            key = (min(a, b), max(a, b))
            e = edges[key]
            if e is None:
                segs.append((None, None, a, None))
                continue
            axis, ids, cuts = e
            if a != key[0]:
                ids, cuts = ids[::-1], cuts[::-1]
            for t, i in enumerate(ids):
                segs.append((axis, line_value(i), a if t == 0 else None, None if t == 0 else rnd(cuts[t - 1])))
        out = []  # (x, z, исходный узел, это угол двух прямых)
        m = len(segs)
        for i in range(m):
            axis, v, n, along = segs[i]
            prev = segs[i - 1] if (i > 0 or closed) else (None, None, None, None)
            if n is None:  # уступ внутри длинной стены
                for u in dict.fromkeys((prev[1], v)):
                    out.append(((u, along) if axis == 0 else (along, u), None, False))
                continue
            c = [node_coord(n, 0), node_coord(n, 1)]
            if prev[0] is not None and axis is not None and prev[0] != axis:
                c[prev[0]], c[axis] = prev[1], v
                out.append((tuple(c), n, True))
            else:
                opts = [s[1] for s in (prev, segs[i]) if s[0] is not None]
                ax = prev[0] if prev[0] is not None else axis
                if ax is None:
                    out.append((tuple(c), n, False))
                elif len(set(opts)) == 1 and len(opts) == 2 and not nodes[n].get("tags"):
                    continue  # узел посреди прямой стены не нужен
                else:
                    for u in dict.fromkeys(opts):
                        c[ax] = u
                        out.append((tuple(c), n, False))
        if not closed:
            n = ns[-1]
            out.append(((node_coord(n, 0), node_coord(n, 1)), n, False))
        cells = []
        k = len(out)
        for i, (cell, n, corner) in enumerate(out):
            if not is_hole(*cell):
                cells.append((cell, n))
                continue
            x, z = cell
            near = [(x + dx, z + dz) for dx, dz in ((0, 1), (0, -1), (1, 0), (-1, 0))]
            if corner:
                # Срезаем угол на один блок; список таких углов попадает в corners.json.
                p, q = out[i - 1][0], out[(i + 1) % k][0]
                for r in (p, q):
                    s = (x + (r[0] > x) - (r[0] < x), z) if r[1] == z else (x, z + (r[1] > z) - (r[1] < z))
                    if not is_hole(*s) and s != cell:
                        cells.append((s, None))
                        patch[f"{x},{z}"] = list(s)
            else:
                ok = [c for c in near if not is_hole(*c)]
                cells.append((min(ok, key=lambda c: math.dist(c, pos(n)) if n else 0), n))
        cells = [c for i, c in enumerate(cells) if i == 0 or c[0] != cells[i - 1][0]]
        if closed and len(cells) > 1 and cells[0][0] == cells[-1][0]:
            cells.pop()
        old, new = Polygon([pos(n) for n in ns]), Polygon([c[0] for c in cells]) if len(cells) >= 3 else None
        if closed and (new is None or not new.is_valid or abs(new.area - old.area) > max(12, 0.2 * old.area)):
            stats["оставлены как были"] += 1
            continue
        results.append((w, cells, closed))
        stats["выпрямлены"] += 1
        for a, b in zip(ns, ns[1:]):
            L = math.dist(pos(a), pos(b))
            total += L
            before += L * (deviation(pos(a), pos(b))[1] <= 1)
        pts = [c[0] for c in cells] + ([cells[0][0]] if closed else [])
        after += sum(math.dist(a, b) for a, b in zip(pts, pts[1:]) if a[0] == b[0] or a[1] == b[1])
    for w, cells, closed in results:
        ids = [node_id(c, n) for c, n in cells]
        w["nodes"] = ids + ids[:1] if closed else ids
    elements.extend(extra)
    print(f"дома: {dict(stats)}; прямых стен было {before / total:.0%}, стало {after / total:.0%}; срезанных углов {len(patch)}")
    return patch
