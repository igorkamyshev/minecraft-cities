"""Даёт миру имя и складывает его в out/<область>/irkutsk-<область>.mcworld.

python3 tools/package.py <мир от Arnis> <итоговый файл> <имя мира>
Меняются только levelname.txt и поле LevelName в level.dat, база db/ копируется как есть.
"""
import struct
import sys
import zipfile

KEY = b"\x08\x09\x00LevelName"


def rename(dat, name):
    """level.dat: 8 байт заголовка (версия, длина) и little-endian NBT."""
    at = dat.index(KEY) + len(KEY)
    old = struct.unpack_from("<H", dat, at)[0]
    raw = name.encode("utf-8")
    body = dat[8:at] + struct.pack("<H", len(raw)) + raw + dat[at + 2 + old :]
    return dat[:4] + struct.pack("<I", len(body)) + body


def main(src, dst, name):
    with zipfile.ZipFile(src) as a, zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as b:
        for item in a.infolist():
            data = a.read(item)
            if item.filename == "level.dat":
                assert struct.unpack_from("<I", data, 4)[0] == len(data) - 8, "неожиданный заголовок level.dat"
                data = rename(data, name)
            elif item.filename == "levelname.txt":
                data = name.encode("utf-8")
            b.writestr(item, data)
    print(f"{dst}: «{name}»")


if __name__ == "__main__":
    main(*sys.argv[1:4])
