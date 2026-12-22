"""Объекты OSM и их растры в сетке мира."""
import json
import math

import numpy as np
import shapely
from shapely.geometry import LineString, Polygon
from shapely.ops import polygonize, unary_union


class Osm:
    """Объекты OSM в координатах массива мира: блок i занимает [i, i + 1)."""

    def __init__(self, path, frame, w):
        self.frame, self.ox, self.oz = frame, w.ox, w.oz
        els = json.loads(path.read_text())["elements"]
        self.nodes = {x["id"]: self.xz(x["lat"], x["lon"]) for x in els if x["type"] == "node"}
        self.point_tags = [(x["id"], x["tags"]) for x in els if x["type"] == "node" and x.get("tags")]
        self.ways = {x["id"]: x for x in els if x["type"] == "way"}
        self.rels = [x for x in els if x["type"] == "relation"]

    def xz(self, lat, lon):
        x, z = self.frame.to_world(lat, lon)
        return x + 0.5 - self.ox, z + 0.5 - self.oz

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


def cover(geoms, shape):
    """Маска блоков, накрытых хотя бы одной из фигур. По одной фигуре быстрее, чем их общее объединение."""
    out = np.zeros(shape, bool)
    for g in geoms:
        x0, z0, x1, z1 = (int(math.floor(v)) for v in g.bounds)
        x0, z0, x1, z1 = max(x0, 0), max(z0, 0), min(x1 + 1, shape[0] - 1), min(z1 + 1, shape[1] - 1)
        if x0 <= x1 and z0 <= z1:
            shapely.prepare(g)
            gx, gz = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(z0, z1 + 1) + 0.5, indexing="ij")
            out[x0 : x1 + 1, z0 : z1 + 1] |= shapely.contains_xy(g, gx, gz)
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
