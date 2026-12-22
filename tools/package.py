"""Имя мира в level.dat."""
import struct

KEY = b"\x08\x09\x00LevelName"


def rename(dat, name):
    """level.dat: 8 байт заголовка (версия, длина) и little-endian NBT."""
    assert struct.unpack_from("<I", dat, 4)[0] == len(dat) - 8, "неожиданный заголовок level.dat"
    at = dat.index(KEY) + len(KEY)
    old = struct.unpack_from("<H", dat, at)[0]
    raw = name.encode("utf-8")
    body = dat[8:at] + struct.pack("<H", len(raw)) + raw + dat[at + 2 + old :]
    return dat[:4] + struct.pack("<I", len(body)) + body
