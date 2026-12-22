"""Чтение и запись мира Minecraft Bedrock (.mcworld): LevelDB, NBT, подчанки."""
import struct
import tempfile
import zipfile
import zlib
from pathlib import Path

import leveldb
import numpy as np

MIN_Y = -64
HEIGHT = 384
SPARE = 2  # сколько пустых подчанков оставить над самым высоким домом
KNOWN = set((Path(__file__).parent / "blocks.txt").read_text().split("\n")[1:])


def read_nbt(buf, pos=0):
    """Читает один именованный тег little-endian NBT. Возвращает (значение, позиция)."""
    tag = buf[pos]
    n = struct.unpack_from("<H", buf, pos + 1)[0]
    return _payload(buf, pos + 3 + n, tag)


_FIXED = {1: "<b", 2: "<h", 3: "<i", 4: "<q", 5: "<f", 6: "<d"}


def _payload(buf, pos, tag):
    if tag in _FIXED:
        f = _FIXED[tag]
        return struct.unpack_from(f, buf, pos)[0], pos + struct.calcsize(f)
    if tag == 8:
        n = struct.unpack_from("<H", buf, pos)[0]
        return bytes(buf[pos + 2 : pos + 2 + n]).decode("utf-8", "replace"), pos + 2 + n
    if tag in (7, 11, 12):
        n = struct.unpack_from("<i", buf, pos)[0]
        size = {7: 1, 11: 4, 12: 8}[tag]
        return bytes(buf[pos + 4 : pos + 4 + n * size]), pos + 4 + n * size
    if tag == 9:
        inner, n = struct.unpack_from("<Bi", buf, pos)
        pos += 5
        out = []
        for _ in range(n):
            v, pos = _payload(buf, pos, inner)
            out.append(v)
        return out, pos
    if tag == 10:
        out = {}
        while buf[pos] != 0:
            inner = buf[pos]
            n = struct.unpack_from("<H", buf, pos + 1)[0]
            name = bytes(buf[pos + 3 : pos + 3 + n]).decode("utf-8", "replace")
            out[name], pos = _payload(buf, pos + 3 + n, inner)
        return out, pos + 1
    raise ValueError(f"неизвестный тег NBT {tag}")


def write_nbt(value, name=""):
    """Тег NBT: bool и np.int8 -> byte, int -> int, float -> float, str, dict, list."""
    tag, body = _encode(value)
    raw = name.encode()
    return bytes([tag]) + struct.pack("<H", len(raw)) + raw + body


def _encode(v):
    if isinstance(v, (bool, np.bool_)):
        return 1, struct.pack("<b", v)
    if isinstance(v, np.int8):
        return 1, struct.pack("<b", v)
    if isinstance(v, (int, np.integer)):
        return 3, struct.pack("<i", v)
    if isinstance(v, float):
        return 5, struct.pack("<f", v)
    if isinstance(v, str):
        raw = v.encode()
        return 8, struct.pack("<H", len(raw)) + raw
    if isinstance(v, dict):
        return 10, b"".join(write_nbt(x, k) for k, x in v.items()) + b"\0"
    if isinstance(v, list):
        items = [_encode(x) for x in v]
        return 9, struct.pack("<Bi", items[0][0] if items else 0, len(items)) + b"".join(b for _, b in items)
    raise TypeError(type(v))


def _layer(buf, pos):
    """Один слой подчанка: индексы палитры (4096, порядок XZY) и палитра сырыми тегами."""
    bits = buf[pos] >> 1
    pos += 1
    if bits:
        per = 32 // bits
        words = -(-4096 // per)
        w = np.frombuffer(buf, "<u4", words, pos)
        pos += words * 4
        shifts = np.arange(per, dtype=np.uint32) * bits
        idx = ((w[:, None] >> shifts) & ((1 << bits) - 1)).reshape(-1)[:4096]
        n = struct.unpack_from("<i", buf, pos)[0]
        pos += 4
    else:
        idx, n = np.zeros(4096, np.uint32), 1
    palette = []
    for _ in range(n):
        end = read_nbt(buf, pos)[1]
        palette.append(bytes(buf[pos:end]))
        pos = end
    return idx, palette, pos


def _pack(idx, palette):
    bits = next(b for b in (1, 2, 3, 4, 5, 6, 8, 16) if len(palette) <= 1 << b)
    per = 32 // bits
    padded = np.zeros(-(-4096 // per) * per, np.uint32)
    padded[:4096] = idx
    words = (padded.reshape(-1, per) << (np.arange(per, dtype=np.uint32) * bits)).sum(axis=1, dtype=np.uint32)
    return bytes([bits << 1]) + words.astype("<u4").tobytes() + struct.pack("<i", len(palette)) + b"".join(palette)


class World:
    """Мир целиком в памяти: blocks[x - ox, y - MIN_Y, z - oz] это индекс в names/states."""

    def __init__(self, mcworld):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = root = Path(self.tmp.name)
        with zipfile.ZipFile(mcworld) as z:
            self.files = [i.filename for i in z.infolist() if not i.filename.startswith("db/")]
            z.extractall(root)
        self.level_name = (root / "levelname.txt").read_text("utf-8")
        self.level = read_nbt((root / "level.dat").read_bytes(), 8)[0]
        self.names, self.states, self.raw, self.lookup = [], [], [], {}
        db = leveldb.LevelDB(str(root / "db"))
        records = {bytes(k): bytes(v) for k, v in db.iterate()}
        db.close()
        self.records = len(records)
        chunks = [struct.unpack_from("<ii", k) for k in records if len(k) == 9 and k[8] == 43]
        self.cx0, self.cz0 = min(c[0] for c in chunks), min(c[1] for c in chunks)
        nx, nz = max(c[0] for c in chunks) - self.cx0 + 1, max(c[1] for c in chunks) - self.cz0 + 1
        # по высоте держим только занятые подчанки и запас сверху: полный столб большого города не влезает в память
        self.height = min(16 * (max(struct.unpack_from("<b", k, 9)[0] for k in records if len(k) == 10 and k[8] == 47) + 1 + SPARE) - MIN_Y, HEIGHT)
        self.ox, self.oz = self.cx0 * 16, self.cz0 * 16
        some = next(v for k, v in records.items() if len(k) == 10 and k[8] == 47)
        palette = _layer(some, 3)[1]
        self.version = read_nbt(palette[0])[0]["version"]
        for p in palette:
            self._id(p)
        self.air = self.block("air")
        self.blocks = np.full((nx * 16, self.height, nz * 16), self.air, np.uint16)
        self.entities = {}  # (x, y, z) в координатах мира -> (id блока при чтении, сырой NBT)
        self._crc, self._water, self.data3d = {}, {}, {}
        for key, val in records.items():
            if len(key) not in (9, 10):
                continue
            cx, cz = struct.unpack_from("<ii", key)
            if key[8] == 43:
                self.data3d[cx, cz] = val
            if key[8] != 47:
                continue
            cy = struct.unpack_from("<b", key, 9)[0]
            idx, palette, pos = _layer(val, 3)
            cube = np.array([self._id(p) for p in palette], np.uint16)[idx]
            self._view(cx, cy, cz)[:] = cube.reshape(16, 16, 16).transpose(0, 2, 1)
            self._crc[cx, cy, cz] = zlib.crc32(cube.tobytes())
            if val[1] == 2:
                self._water[cx, cy, cz] = (cube, *_layer(val, pos)[:2])
        for key, val in records.items():
            if len(key) == 9 and key[8] == 49:
                pos = 0
                while pos < len(val):
                    be, end = read_nbt(val, pos)
                    at = (be["x"], be["y"], be["z"])
                    self.entities[at] = (int(self.blocks[self.at(*at)]), val[pos:end])
                    pos = end

    def _view(self, cx, cy, cz):
        x, y, z = (cx - self.cx0) * 16, cy * 16 - MIN_Y, (cz - self.cz0) * 16
        return self.blocks[x : x + 16, y : y + 16, z : z + 16]

    def _id(self, raw):
        if raw not in self.lookup:
            tag = read_nbt(raw)[0]
            name, states = tag["name"].removeprefix("minecraft:"), tag.get("states", {})
            key = (name, tuple(sorted((k, v) for k, v in states.items())))
            if key not in self.lookup:  # один блок может быть записан с разным порядком полей
                self.lookup[key] = len(self.names)
                self.names.append(name)
                self.states.append(states)
                self.raw.append(raw)
            self.lookup[raw] = self.lookup[key]
        return self.lookup[raw]

    def block(self, name, **states):
        """id блока, если надо, добавляет его в общую палитру."""
        if name not in KNOWN:
            raise ValueError(f"в Bedrock нет блока {name}")
        states = {k.replace("__", ":"): v for k, v in states.items()}
        same = [i for i, n in enumerate(self.names) if n == name and self.states[i] == states]
        if same:
            return same[0]
        return self._id(write_nbt({"name": f"minecraft:{name}", "states": states, "version": self.version}))

    def at(self, x, y, z):
        return x - self.ox, y - MIN_Y, z - self.oz

    def drop(self, x0, z0, x1, z1):
        """Забывает блоки с данными в прямоугольнике."""
        for p in [p for p in self.entities if x0 <= p[0] <= x1 and z0 <= p[2] <= z1]:
            del self.entities[p]

    def ids(self, pred):
        """Булева таблица по id блока для условия на имя."""
        return np.array([pred(n) for n in self.names])

    def top(self, table):
        """Y верхнего блока, для которого table истинна (или -999)."""
        m = table[self.blocks]
        t = self.height - 1 - np.argmax(m[:, ::-1, :], axis=1)
        return np.where(m.any(axis=1), t + MIN_Y, -999)

    def save(self, path):
        """Пишет изменённые подчанки, карты высот и блоки с данными. Остальные записи не трогает."""
        put, touched = {}, set()
        nx, _, nz = self.blocks.shape
        for cx in range(self.cx0, self.cx0 + nx // 16):
            for cz in range(self.cz0, self.cz0 + nz // 16):
                if (cx, cz) not in self.data3d:
                    continue
                for cy in range(MIN_Y // 16, (MIN_Y + self.height) // 16):
                    cube = self._view(cx, cy, cz).transpose(0, 2, 1).reshape(-1)
                    crc = self._crc.get((cx, cy, cz))
                    if crc is None and (cube == self.air).all() or crc == zlib.crc32(cube.tobytes()):
                        continue
                    ids, idx = np.unique(cube, return_inverse=True)
                    out = _pack(idx, [self.raw[i] for i in ids])
                    layers = 1
                    if (cx, cy, cz) in self._water:
                        old, water, palette = self._water[cx, cy, cz]
                        dry = palette.index(self.raw[self.air])
                        out += _pack(np.where(old == cube, water, dry), palette)
                        layers = 2
                    put[struct.pack("<iiBb", cx, cz, 47, cy)] = bytes([9, layers, cy & 255]) + out
                    touched.add((cx, cz))
        per_chunk = {}
        for (x, y, z), (was, raw) in self.entities.items():
            if was is None or self.names[was] == self.names[self.blocks[self.at(x, y, z)]]:
                per_chunk.setdefault((x >> 4, z >> 4), []).append(raw)
        for cx, cz in touched:
            key = struct.pack("<iiB", cx, cz, 49)
            put[key] = b"".join(per_chunk.get((cx, cz), []))
            x, z = (cx - self.cx0) * 16, (cz - self.cz0) * 16
            solid = self.blocks[x : x + 16, :, z : z + 16] != self.air
            h = np.where(solid.any(axis=1), self.height + MIN_Y - np.argmax(solid[:, ::-1, :], axis=1), 0)
            put[struct.pack("<iiB", cx, cz, 43)] = h.T.astype("<i2").tobytes() + self.data3d[cx, cz][512:]
        db = leveldb.LevelDB(str(self.root / "db"))
        empty = [k for k, v in put.items() if not v]
        db.putBatch({k: v for k, v in put.items() if v})
        for k in empty:
            if k in db:
                db.delete(k)
        db.close(compact=True)
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            for f in self.files:
                z.write(self.root / f, f)
            for f in sorted((self.root / "db").iterdir()):
                if f.is_file() and f.name not in ("LOCK", "LOG", "LOG.old"):
                    z.write(f, f"db/{f.name}")
        return len(put)


class Shifted:
    """Тот же мир в других координатах: здание, написанное для одной области, встаёт на своё место в другой."""

    def __init__(self, w, dx, dy, dz):
        self.real, self.by = w, (dx, dy, dz)
        self.ox, self.oz = w.ox - dx, w.oz - dz

    def __getattr__(self, name):
        return getattr(self.real, name)

    def world(self, x, y, z):
        return x + self.by[0], y + self.by[1], z + self.by[2]

    def at(self, x, y, z):
        return self.real.at(*self.world(x, y, z))

    def drop(self, x0, z0, x1, z1):
        self.real.drop(x0 + self.by[0], z0 + self.by[2], x1 + self.by[0], z1 + self.by[2])
