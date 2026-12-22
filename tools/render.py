# /// script
# requires-python = ">=3.10,<3.13"
# dependencies = ["amulet-leveldb", "numpy", "pillow"]
# ///
"""Изометрический вид куска мира в PNG, чтобы смотреть на здания без игры.

uv run tools/render.py out/belgrade-pilot/belgrade-pilot.mcworld x0 z0 x1 z1 out/belgrade-pilot/view.png
Смотрим с юго-востока. Цвета приблизительные: это не текстуры игры.
"""
import json
import re
import sys
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
from bedrock import MIN_Y, World  # noqa: E402

COLORS = [  # первое совпадение по имени
    ("light_gray_stained_glass|gray_stained_glass|glass", (140, 170, 190)), ("light_gray", (142, 142, 135)),
    ("gray_concrete_powder|gray_concrete|gray_wool", (70, 74, 78)), ("cyan_terracotta", (87, 91, 91)),
    ("white_terracotta", (210, 178, 161)), ("yellow_terracotta", (186, 133, 35)), ("red_terracotta", (143, 61, 47)),
    ("white|quartz|calcite|iron_block", (228, 228, 224)), ("light_blue", (60, 160, 200)), ("yellow", (240, 190, 40)),
    ("cyan", (21, 119, 136)), ("orange", (224, 97, 1)), ("red_nether|nether_brick", (70, 12, 16)), ("lime", (94, 169, 24)),
    ("dark_prismarine|warped", (52, 92, 76)), ("green", (73, 91, 36)), ("black|coal", (30, 28, 34)), ("blue", (45, 47, 143)),
    ("red", (150, 33, 33)), ("leaves|azalea|fern|short_grass|tall_grass|bush|vine", (62, 100, 40)), ("grass_block|moss", (95, 140, 60)),
    ("water|kelp|seagrass", (50, 80, 170)), ("deepslate|basalt|tuff", (78, 78, 82)), ("stone_brick|cobble|andesite|gravel", (128, 128, 126)),
    ("diorite|smooth_stone|stone", (165, 165, 165)), ("mud_brick|granite", (150, 105, 80)), ("brick", (150, 90, 75)),
    ("sand|birch|end_", (218, 205, 155)), ("dark_oak|spruce", (85, 58, 34)), ("oak|barrel|chest|book", (160, 130, 78)),
    ("mangrove|acacia", (125, 55, 45)), ("cherry", (225, 175, 168)), ("terracotta|hardened_clay", (152, 94, 67)),
    ("dirt|podzol|mud|path", (115, 85, 58)), ("lantern|candle|torch", (250, 200, 90)), ("copper|gold", (200, 140, 60)),
]


def color(name):
    for pat, c in COLORS:
        if re.search(pat, name):
            return c
    return (180, 120, 180)


def main(path, x0, z0, x1, z1, out, s=6):
    meta = json.loads(zipfile.ZipFile(path).read("metadata.json"))
    w = World(path, meta["maxMcX"] + 1, meta["maxMcZ"] + 1)
    box = w.blocks[x0:x1, :, z0:z1]
    vis = w.ids(lambda n: n != "air" and "light_block" not in n)
    pal = np.array([color(n) for n in w.names], float)
    mask = vis[box]
    ys = np.nonzero(mask.any(axis=(0, 2)))[0]
    lo = max(ys[ys > 1].min(), 0)
    lo = max(lo, ys.max() - 70)
    box, mask = box[:, lo : ys.max() + 1], mask[:, lo : ys.max() + 1]
    X, Y, Z = box.shape
    h = s // 2
    img = np.full(((X + Z) * h // 1 // 1 + Y * s + s, (X + Z) * s + s, 3), 235, np.uint8)
    # видны только блоки, у которых открыт верх, юг или восток
    pad = np.zeros((X + 1, Y + 1, Z + 1), bool)
    pad[:X, :Y, :Z] = mask
    face_t, face_s, face_e = mask & ~pad[:X, 1:, :Z], mask & ~pad[:X, :Y, 1:], mask & ~pad[1:, :Y, :Z]
    pts = np.argwhere(face_t | face_s | face_e)
    pts = pts[np.argsort(pts[:, 0] + pts[:, 2] + pts[:, 1], kind="stable")]
    for x, y, z in pts:
        c = pal[box[x, y, z]]
        # восток вправо-вниз, юг влево-вниз
        px, py = (x - z + Z) * s, (x + z) * h + (Y - y) * s
        if face_t[x, y, z]:
            for i in range(h + 1):
                img[py + i, px - i * 2 - 1 : px + i * 2 + 1] = c
                img[py + s - i, px - i * 2 - 1 : px + i * 2 + 1] = c
        if face_s[x, y, z]:
            img[py + h : py + h + s, px - s : px] = c * 0.8
        if face_e[x, y, z]:
            img[py + h : py + h + s, px : px + s] = c * 0.62
    Image.fromarray(img).save(out)
    print(out, img.shape[1], "×", img.shape[0])


if __name__ == "__main__":
    a = sys.argv
    main(a[1], *map(int, a[2:6]), a[6])
