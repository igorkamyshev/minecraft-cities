"""Координаты: широта и долгота <-> блоки повёрнутого мира, ровно как считает Arnis.

python3 tools/geo.py <область> polygon   углы области для --polygon
python3 tools/geo.py <область> spawn     точка появления в блоках
"""
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
R = 6_371_000.0


def read_env(area):
    text = (ROOT / f"areas/{area}.env").read_text()
    return {k: v.strip('"') for k, v in re.findall(r'^(\w+)=("[^"]*"|.+)$', text, re.M)}


def _rot(x, z, cx, cz, deg):
    """rotate_point из Arnis: по часовой стрелке на карте."""
    a = math.radians(-deg)
    dx, dz = x - cx, z - cz
    return dx * math.cos(a) + dz * math.sin(a) + cx, -dx * math.sin(a) + dz * math.cos(a) + cz


def round_half_away(v):
    """f64::round из Rust: половина округляется от нуля."""
    return int(math.floor(abs(v) + 0.5)) * (1 if v >= 0 else -1)


def cut_south(polygon, lat):
    """Отрезает от многоугольника всё южнее широты lat."""
    out = []
    for p, q in zip(polygon, polygon[1:] + polygon[:1]):
        if p[0] >= lat:
            out.append(p)
        if (p[0] >= lat) != (q[0] >= lat):
            out.append((lat, round(p[1] + (q[1] - p[1]) * (lat - p[0]) / (q[0] - p[0]), 7)))
    return out


class Frame:
    """Переводит координаты области. x0, z0, x1, z1 это границы мира в блоках."""

    def __init__(self, area):
        self.env = env = read_env(area)
        self.angle = float(env.get("ROTATION", 0))
        if "CENTER" in env:
            lat0, lon0 = map(float, env["CENTER"].split(","))
            w, n, e, s = map(float, env["FRAME"].split())
            ky = math.radians(1) * R
            kx = ky * math.cos(math.radians(lat0))
            self.polygon = []
            for x, z in ((w, n), (e, n), (e, s), (w, s)):
                dx, dz = _rot(x, z, 0, 0, -self.angle)
                self.polygon.append((round(lat0 - dz / ky, 7), round(lon0 + dx / kx, 7)))
            if "SOUTH" in env:
                self.polygon = cut_south(self.polygon, float(env["SOUTH"]))
            self.s, self.n = min(p[0] for p in self.polygon), max(p[0] for p in self.polygon)
            self.w, self.e = min(p[1] for p in self.polygon), max(p[1] for p in self.polygon)
        else:
            self.s, self.w, self.n, self.e = map(float, env["BBOX"].split(","))
            self.polygon = [(self.n, self.w), (self.n, self.e), (self.s, self.e), (self.s, self.w)]
        mid = math.radians((self.s + self.n) / 2)
        dlon = math.radians(self.e - self.w)
        a = (math.cos(mid) * math.sin(dlon / 2)) ** 2
        self.sx = math.floor(R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a)))
        self.sz = math.floor(R * math.radians(self.n - self.s))
        self.cx, self.cz = self.sx / 2, self.sz / 2
        pts = [self.to_world(*p) for p in self.polygon]
        self.x0, self.x1 = math.floor(min(p[0] for p in pts)), math.ceil(max(p[0] for p in pts))
        self.z0, self.z1 = math.floor(min(p[1] for p in pts)), math.ceil(max(p[1] for p in pts))

    def _flat(self, lat, lon):
        return ((lon - self.w) / (self.e - self.w) * self.sx, (1 - (lat - self.s) / (self.n - self.s)) * self.sz)

    def to_world(self, lat, lon):
        """Точное место в мире: блок X занимает [X - 0.5, X + 0.5)."""
        x, z = self._flat(lat, lon)
        return _rot(x - 0.5, z - 0.5, self.cx, self.cz, self.angle)

    def to_block(self, lat, lon):
        """Блок, в который точку поставит сам Arnis: с двумя округлениями."""
        x, z = self._flat(lat, lon)
        x, z = _rot(int(x), int(z), self.cx, self.cz, self.angle)
        return round_half_away(x), round_half_away(z)

    def from_block(self, X, Z):
        """Широта и долгота, которые Arnis переведёт ровно в блок (X, Z), или None, если таких нет."""
        x, z = _rot(X, Z, self.cx, self.cz, -self.angle)
        for a in (math.floor(x), math.ceil(x)):
            for b in (math.floor(z), math.ceil(z)):
                u, v = _rot(a, b, self.cx, self.cz, self.angle)
                if (round_half_away(u), round_half_away(v)) == (X, Z):
                    return (self.n - (b + 0.5) / self.sz * (self.n - self.s), self.w + (a + 0.5) / self.sx * (self.e - self.w))
        return None


if __name__ == "__main__":
    f = Frame(sys.argv[1])
    if sys.argv[2] == "polygon":
        print(" ".join(f"{lat},{lon}" for lat, lon in f.polygon))
    else:
        print(*f.to_block(float(f.env["SPAWN_LAT"]), float(f.env["SPAWN_LNG"])))
