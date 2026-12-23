# /// script
# requires-python = ">=3.10,<3.13"
# dependencies = ["amulet-leveldb", "numpy", "pillow"]
# ///
"""Виды мира в PNG, чтобы смотреть на город без игры. Координаты как в игре.

uv run tools/render.py <мир> iso x0 z0 x1 z1 вид.png        изометрия с юго-востока
uv run tools/render.py <мир> eye x z поворот [x z поворот ...] вид.png  глазами игрока: 0 юг, 90 запад, 180 север, 270 восток
uv run tools/render.py <мир> map вид.png                     вид сверху в осях мира
<мир> это .mcworld или папка распакованного мира. Из папки читается только нужное место, так можно смотреть и целый город.
Цвета и формы приблизительные: это не текстуры игры.
"""
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
from bedrock import MIN_Y, World  # noqa: E402

COLORS = [  # первое совпадение по имени
    ("red_sandstone|cut_red", (186, 99, 29)), ("sandstone", (218, 206, 160)), ("end_brick", (218, 224, 162)), ("lapis", (30, 67, 140)), ("bone_block", (229, 225, 207)),
    ("weathered.*copper", (108, 153, 110)), ("exposed.*copper", (161, 125, 103)), ("mossy", (115, 122, 98)),
    ("redstone_lamp|glowstone", (255, 214, 140)), ("oxidized", (82, 162, 132)), ("light_blue_terracotta", (113, 108, 137)),
    ("light_gray_terracotta", (135, 107, 98)), ("blue_terracotta", (74, 60, 91)), ("green_terracotta", (76, 83, 42)), ("orange_terracotta", (162, 84, 38)),
    ("lectern", (170, 135, 80)), ("banner", (120, 60, 40)),
    ("light_gray_stained_glass|gray_stained_glass|glass", (140, 170, 190)), ("light_gray", (142, 142, 135)),
    ("gray_concrete_powder|gray_concrete|gray_wool|gray_carpet", (70, 74, 78)), ("brown", (112, 72, 42)), ("cyan_terracotta", (87, 91, 91)),
    ("white_terracotta", (210, 178, 161)), ("yellow_terracotta", (186, 133, 35)), ("red_terracotta", (143, 61, 47)),
    ("white|quartz|calcite|iron_block", (228, 228, 224)), ("light_blue", (60, 160, 200)), ("yellow", (240, 190, 40)),
    ("cyan", (21, 119, 136)), ("orange", (224, 97, 1)), ("red_nether|nether_brick", (70, 12, 16)), ("lime", (94, 169, 24)),
    ("dark_prismarine|warped", (52, 92, 76)), ("green", (73, 91, 36)), ("black|coal", (30, 28, 34)), ("blue", (45, 47, 143)),
    ("beetroot$|carrots$|potatoes$", (104, 142, 54)), ("wheat$", (196, 178, 84)),
    ("red", (150, 33, 33)), ("leaves|azalea|fern|short_grass|tall_grass|bush|vine", (62, 100, 40)), ("grass_block|moss", (95, 140, 60)),
    ("water|kelp|seagrass", (50, 80, 170)), ("deepslate|basalt|tuff", (78, 78, 82)), ("stone_brick|cobble|andesite|gravel", (128, 128, 126)),
    ("diorite|smooth_stone|stone", (165, 165, 165)), ("mud_brick|granite", (150, 105, 80)), ("brick", (150, 90, 75)),
    ("sand|birch|end_", (218, 205, 155)), ("prismarine", (99, 156, 151)), ("crimson|smithing", (101, 48, 70)), ("magenta|lilac|amethyst", (170, 80, 170)), ("dark_oak|spruce", (85, 58, 34)), ("oak|barrel|chest|book|wooden_|^trapdoor|^fence_gate|bell|frame|note|scaffolding|daylight", (160, 130, 78)),
    ("mangrove|acacia", (125, 55, 45)), ("cherry", (225, 175, 168)), ("terracotta|hardened_clay", (152, 94, 67)),
    ("dirt|podzol|mud|path", (115, 85, 58)), ("lantern|candle|torch", (250, 200, 90)), ("copper|gold|hay", (200, 150, 60)),
    ("mushroom_stem", (203, 196, 185)), ("jungle|composter|bookshelf|loom|ladder|campfire|crafting", (160, 115, 80)), ("pumpkin", (200, 118, 30)),
    ("clay|iron|chain|rail|cauldron|anvil|hopper|lightning_rod|smoker|furnace|lever|tripwire|structure|bed$", (150, 155, 160)),
    ("pot$|potted|poppy|tulip|rose|peony|petals|allium|flower", (190, 80, 70)), ("bamboo", (190, 175, 80)), ("dandelion|sunflower", (240, 200, 60)),
]


def color(name):
    for pat, c in COLORS:
        if re.search(pat, name):
            return c
    return (180, 120, 180)


def shapes(w):
    """Форма каждого блока как сетка 8×8×8 (x, y, z)."""
    out = np.zeros((len(w.names), 8, 8, 8), bool)
    for i, (n, st) in enumerate(zip(w.names, w.states)):
        o = out[i]
        if n == "air" or "light_block" in n:
            continue
        if re.search("slab$", n) and "double" not in n:
            o[:, slice(4, 8) if st.get("minecraft:vertical_half") == "top" else slice(0, 4)] = True
        elif n.endswith("stairs"):
            up = st.get("upside_down_bit")
            o[:, slice(4, 8) if up else slice(0, 4)] = True
            half = slice(0, 4) if up else slice(4, 8)
            d = st.get("weirdo_direction", 0)  # 0 восток, 1 запад, 2 юг, 3 север: где высокая сторона
            if d < 2:
                o[slice(4, 8) if d == 0 else slice(0, 4), half] = True
            else:
                o[:, half, slice(4, 8) if d == 2 else slice(0, 4)] = True
        elif re.search("carpet|snow_layer|pressure_plate|rail$|lily_pad", n):
            o[:, 0] = True
        elif re.search("trapdoor", n):
            if st.get("open_bit"):
                d = st.get("direction", 0)  # 0 восток, 1 запад, 2 юг, 3 север: куда открыт
                if d < 2:
                    o[0 if d == 0 else 7] = True
                else:
                    o[:, :, 0 if d == 2 else 7] = True
            else:
                o[:, 7 if st.get("upside_down_bit") else 0] = True
        elif re.search("wall_sign|wall_banner|ladder", n):
            d = st.get("facing_direction", 3)
            idx = {2: np.s_[:, 2:6, 7], 3: np.s_[:, 2:6, 0], 4: np.s_[7, 2:6], 5: np.s_[0, 2:6]}.get(d, np.s_[:, 2:6, 0])
            o[idx] = True
        elif re.search("pane$|iron_bars", n):
            o[3:5] = o[:, :, 3:5] = True
        elif re.search("fence|_wall$|chain|end_rod|lightning_rod|candle|torch|sign|banner|scaffolding", n):
            o[3:5, :, 3:5] = True
        elif re.search("lantern|pot$|button|hook|bell|skull|head$", n):
            o[2:6, 0:5, 2:6] = True
        elif re.search("door", n):  # закрытое полотно; открытое повёрнуто к петле
            side = {"south": 0, "west": 1, "north": 2, "east": 3}.get(st.get("minecraft:cardinal_direction"), 1)
            if st.get("open_bit"):
                side = (side + (-1 if st.get("door_hinge_bit") else 1)) % 4
            o[[np.s_[0:2], np.s_[:, :, 0:2], np.s_[6:8], np.s_[:, :, 6:8]][side]] = True
        elif re.search("grass$|fern|flower|tulip|poppy|dandelion|daisy|bluet|allium|bush$|lilac|peony|sapling|mushroom$|cornflower|lily|orchid", n):
            o[3:5, 0:6, 3:5] = o[1:7:3, 0:4, 1:7:3] = True
        else:
            o[:] = True
    return out


def eye(w, x, z, yaw, y=None, size=(720, 405), fov=75, far=150):
    """Вид глазами игрока трассировкой лучей."""
    pal, occ = np.array([color(n) for n in w.names], float), shapes(w)
    if y is None:  # встаём на землю: первый воздух над коркой грунта
        col = w.blocks[x - w.ox, :, z - w.oz] != w.air
        base = int(np.argmax(col[1:])) + 1
        y = base + int(np.argmin(col[base:])) + MIN_Y
    W, H = size
    a = np.radians(yaw)
    fwd, right = np.array([-np.sin(a), 0, np.cos(a)]), np.array([-np.cos(a), 0, -np.sin(a)])
    k = np.tan(np.radians(fov / 2))
    u, v = np.meshgrid((np.arange(W) + 0.5) / W * 2 - 1, 1 - (np.arange(H) + 0.5) / H * 2)
    d = fwd + (u * k)[..., None] * right + (v * k * H / W)[..., None] * np.array([0, 1, 0])
    d = (d / np.linalg.norm(d, axis=-1, keepdims=True)).reshape(-1, 3)
    pos = np.array([x - w.ox + 0.5, y - MIN_Y + 1.62, z - w.oz + 0.5])
    img = np.empty((W * H, 3))
    img[:] = (170, 200, 235)
    t, live = np.full(W * H, 0.05), np.arange(W * H)
    last = np.zeros((W * H, 3), int)
    lim = np.array(w.blocks.shape)
    while len(live):
        p = pos + d[live] * t[live][:, None]
        ok = ((p >= 0) & (p < lim)).all(axis=1) & (t[live] < far)
        live, p = live[ok], p[ok]
        cell = p.astype(int)
        ids = w.blocks[cell[:, 0], cell[:, 1], cell[:, 2]]
        sub = ((p - cell) * 8).astype(int)
        fine = cell * 8 + sub
        hit = occ[ids, sub[:, 0], sub[:, 1], sub[:, 2]]
        if hit.any():
            h = live[hit]
            step = fine[hit] != last[h]
            shade = np.where(step[:, 1], np.where(d[h, 1] < 0, 1.0, 0.5), np.where(step[:, 0], 0.62, 0.8))
            f = p[hit] - cell[hit]
            edge = ((f < 0.04) | (f > 0.96)).sum(axis=1) >= 2
            noise = 0.96 + 0.08 * ((cell[hit] * (73, 151, 283)).sum(axis=1) % 7) / 6
            fog = np.clip(t[h] / far, 0, 1)[:, None] ** 2
            c = pal[ids[hit]] * (shade * noise * np.where(edge, 0.86, 1))[:, None]
            img[h] = c * (1 - fog) + np.array([170, 200, 235]) * fog
        last[live] = fine
        live = live[~hit]
        t[live] += np.maximum(0.05, t[live] * 0.0035)
    return Image.fromarray(img.reshape(H, W, 3).clip(0, 255).astype(np.uint8))


def overview(w, core):
    """Цвета верхних блоков внутри core (блоки мира), для карты города по кускам."""
    x0, z0, x1, z1 = core[0] - w.ox, core[1] - w.oz, core[2] - w.ox, core[3] - w.oz
    out = np.full((core[2] - core[0], core[3] - core[1], 3), 255, np.uint8)
    top = w.top(w.ids(lambda n: n != "air" and "light_block" not in n))
    i, k = np.indices(top.shape)
    pal = np.array([color(n) for n in w.names], float)
    h = np.where(top < -900, 0, top).astype(float)
    shade = 1 + np.clip(h - np.roll(h, 1, axis=0) + h - np.roll(h, 1, axis=1), -4, 4) * 0.05
    img = np.where((top < -900)[..., None], 255, (pal[w.blocks[i, np.clip(top - MIN_Y, 0, None), k]] * shade[..., None]).clip(0, 255)).astype(np.uint8)
    part = img[max(x0, 0) : max(x1, 0), max(z0, 0) : max(z1, 0)]
    out[max(-x0, 0) : max(-x0, 0) + part.shape[0], max(-z0, 0) : max(-z0, 0) + part.shape[1]] = part
    return out


def topmap(w):
    vis = w.ids(lambda n: n != "air" and "light_block" not in n)
    top = w.top(vis)
    i, k = np.indices(top.shape)
    ids = w.blocks[i, np.clip(top - MIN_Y, 0, None), k]
    pal = np.array([color(n) for n in w.names], float)
    h = np.where(top < -900, 0, top).astype(float)
    shade = 1 + np.clip(h - np.roll(h, 1, axis=0) + h - np.roll(h, 1, axis=1), -4, 4) * 0.05
    img = np.where((top < -900)[..., None], 255, (pal[ids] * shade[..., None]).clip(0, 255))
    seen = np.nonzero(top > -900)
    img = img[seen[0].min() : seen[0].max() + 1, seen[1].min() : seen[1].max() + 1]
    return Image.fromarray(img.transpose(1, 0, 2).astype(np.uint8))


def iso(w, x0, z0, x1, z1, s=6):
    box = w.blocks[x0 - w.ox : x1 - w.ox, :, z0 - w.oz : z1 - w.oz]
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
    return Image.fromarray(img)


if __name__ == "__main__":
    world, mode, *a = sys.argv[1:]
    spots = np.array([int(v) for v in a[:-1]]).reshape(-1, 2 if mode == "iso" else 3)[:, :2] if mode != "map" else None
    if Path(world).is_dir() and mode != "map":
        far = 0 if mode == "iso" else 160
        lo, hi = spots.min(0) - far, spots.max(0) + far
        w = World(world, (int(lo[0]) >> 4, int(lo[1]) >> 4, (int(hi[0]) >> 4) + 1, (int(hi[1]) >> 4) + 1))
    else:
        w = World(world)
    if mode == "iso":
        im, out = iso(w, *map(int, a[:4])), a[4]
    elif mode == "eye":  # можно несколько видов сразу: x z поворот x z поворот ... файл
        out = a[-1]
        views = [eye(w, *map(int, a[i : i + 3])) for i in range(0, len(a) - 1, 3)]
        W, H = views[0].size
        im = Image.new("RGB", (W * min(2, len(views)), H * ((len(views) + 1) // 2)))
        for i, v in enumerate(views):
            im.paste(v, (i % 2 * W, i // 2 * H))
    else:
        im, out = topmap(w), a[0]
    im.save(out)
    print(out, *im.size)
