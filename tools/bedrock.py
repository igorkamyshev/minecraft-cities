"""Чтение мира Minecraft Bedrock (.mcworld): LevelDB, NBT, подчанки."""
import struct
import tempfile
import zipfile
from pathlib import Path

import leveldb
import numpy as np

MIN_Y = -64
HEIGHT = 384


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


def _layer(buf, pos):
    """Один слой подчанка: индексы палитры (4096, порядок XZY) и палитра."""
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
        tag, pos = read_nbt(buf, pos)
        palette.append((tag["name"].removeprefix("minecraft:"), tag.get("states", {})))
    return idx, palette, pos


class World:
    """Мир целиком в памяти: blocks[x, y - MIN_Y, z] это индекс в names/states."""

    def __init__(self, mcworld, size_x, size_z):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        with zipfile.ZipFile(mcworld) as z:
            z.extractall(root)
        self.level_name = (root / "levelname.txt").read_text("utf-8")
        self.level = read_nbt((root / "level.dat").read_bytes(), 8)[0]
        sx, sz = -(-size_x // 16) * 16, -(-size_z // 16) * 16
        self.blocks = np.zeros((sx, HEIGHT, sz), np.uint16)
        self.names, self.states = ["air"], [{}]
        lookup = {("air", "{}"): 0}
        self.block_entities, self.outside, self.records = [], 0, 0
        db = leveldb.LevelDB(str(root / "db"))
        for key, val in db.iterate():
            self.records += 1
            if len(key) not in (9, 10):
                continue
            cx, cz = struct.unpack_from("<ii", key)
            if key[8] == 49:
                pos = 0
                while pos < len(val):
                    be, pos = read_nbt(val, pos)
                    self.block_entities.append(be)
            if key[8] != 47:
                continue
            if not (0 <= cx < sx // 16 and 0 <= cz < sz // 16):
                self.outside += 1
                continue
            cy = struct.unpack_from("<b", key, 9)[0]
            idx, palette, _ = _layer(val, 3 if val[0] == 9 else 2)
            remap = np.empty(len(palette), np.uint16)
            for i, (name, st) in enumerate(palette):
                k = (name, repr(st))
                if k not in lookup:
                    lookup[k] = len(self.names)
                    self.names.append(name)
                    self.states.append(st)
                remap[i] = lookup[k]
            cube = remap[idx].reshape(16, 16, 16)  # x, z, y
            y0 = cy * 16 - MIN_Y
            self.blocks[cx * 16 : cx * 16 + 16, y0 : y0 + 16, cz * 16 : cz * 16 + 16] = cube.transpose(0, 2, 1)
        db.close()
        self.names_arr = np.array(self.names)

    def ids(self, pred):
        """Булева таблица по id блока для условия на имя."""
        return np.array([pred(n) for n in self.names])

    def top(self, table):
        """Y верхнего блока, для которого table истинна (или -999)."""
        m = table[self.blocks]
        t = HEIGHT - 1 - np.argmax(m[:, ::-1, :], axis=1)
        return np.where(m.any(axis=1), t + MIN_Y, -999)
