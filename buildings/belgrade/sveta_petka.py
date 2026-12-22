"""Капела Свете Петке. Источники и что додумано: INTERIORS.md.

Восток игры это алтарь, ось z=136, вход с запада. Пол в блоке Y=-25 (ноги -24), купол над восточной частью x=1160.
"""
import math

import numpy as np

from craft import dilate, erode

TITLE = "Капела Свете Петке"
OSM = [436887055]
C, F, D = 136, -24, 1160  # ось, ноги, центр купола
X0, Z0 = 1140, 124
STONE = ["smooth_sandstone"] * 6 + ["sandstone"] * 2 + ["cut_sandstone", "calcite"]
MOSAIC = ["blue_terracotta"] * 4 + ["lapis_block"] * 2 + ["light_blue_terracotta"] * 3 + ["gold_block", "yellow_terracotta", "cyan_terracotta"]


def outline():
    m = np.zeros((34, 24), bool)
    for x in range(1148, 1167):
        half = {1165: 3, 1166: 2}.get(x, 4)
        m[x - X0, C - half - Z0 : C + half + 1 - Z0] = True
    return m


def ring8(r):
    cut = {5: 7, 4: 6, 3: 4, 2: 3, 1: 1, 0: 0}[r]
    return [(a, b) for a in range(-r, r + 1) for b in range(-r, r + 1) if abs(a) + abs(b) <= cut]


def body(s):
    o, room = outline(), erode(outline())
    s.paint(o, X0, Z0, -30, F - 1, "stone_bricks")
    for i, k in np.argwhere(o):
        x, z = X0 + int(i), Z0 + int(k)
        s.mix(x, F - 2, z, x, F + 4, z, STONE)
    for i, k in np.argwhere(room):
        x, z = X0 + int(i), Z0 + int(k)
        top = F + {0: 4, 1: 4, 2: 4, 3: 3}[abs(z - C)]
        s.put(x, F - 1, z, "smooth_quartz" if (x + z) % 2 else "polished_granite")
        s.air(x, F, z, x, top, z)
        s.mix(x, top + 1, z, x, F + 5, z, MOSAIC)
    ring = dilate(room) & ~room
    for i, k in np.argwhere(ring & o):  # мозаика по стенам над цоколем
        x, z = X0 + int(i), Z0 + int(k)
        if 1149 <= x <= 1164:
            s.mix(x, F + 2, z, x, F + 3, z, MOSAIC)
            s.put(x, F, z, "polished_granite")
            s.put(x, F + 1, z, "gold_block" if (x + z) % 3 == 0 else "smooth_quartz")
    # наружная облицовка поверх мозаики: вторая кожа из светлого камня
    skin = dilate(o) & ~o
    for i, k in np.argwhere(skin):
        x, z = X0 + int(i), Z0 + int(k)
        if x >= 1148:
            s.mix(x, F - 2, z, x, F + 4, z, STONE)
            s.box(x, -30, z, x, F - 3, z, "stone_bricks")
    # крыша из черепицы
    wide = dilate(dilate(o))
    for i, k in np.argwhere(wide):
        x, z = X0 + int(i), Z0 + int(k)
        if x < 1147:
            continue
        dz = min(abs(z - C), 6)
        edge = max(0, x - 1164) if x > 1164 else 0
        h = F + 8 - max(dz, edge * 2) * 0.5
        y = math.ceil(h) - 1
        if skin[i, k] or o[i, k]:
            s.box(x, F + 5, z, x, max(y, F + 5), z, "brick_block")
            if room[i, k]:
                s.mix(x, F + 5, z, x, F + 5, z, MOSAIC)
        if h != y + 1:
            s.slab(x, y, z, "brick")
        elif not (skin[i, k] or o[i, k]):
            s.slab(x, y, z, "brick", top=True)


def dome(s):
    """Восьмигранный барабан с арочными окнами, внутри мозаичный Пантократор."""
    for a, b in ring8(4):
        s.box(D + a, F + 5, C + b, D + a, F + 11, C + b, "smooth_sandstone")
    for a, b in ring8(3):
        s.air(D + a, F + 5, C + b, D + a, F + 9, C + b)
        s.mix(D + a, F + 10, C + b, D + a, F + 10, C + b, MOSAIC)
    for a, b in ring8(2):
        s.air(D + a, F + 10, C + b, D + a, F + 10, C + b)
        s.put(D + a, F + 11, C + b, "gold_block")
    for a, b, name in ((0, 0, "white_terracotta"), (0, -1, "yellow_terracotta"), (0, 1, "red_terracotta"), (1, 0, "blue_terracotta"), (-1, 0, "brown_terracotta")):
        s.put(D + a, F + 11, C + b, name)
    for a, b in ring8(4):  # окна барабана
        if (a, b) in ring8(3) or not (a == 0 or b == 0 or abs(a) == abs(b)):
            continue
        s.box(D + a, F + 7, C + b, D + a, F + 8, C + b, "light_blue_stained_glass")
    for i, r in enumerate((5, 4, 3, 2, 1)):
        for a, b in ring8(r):
            rim = r and (a, b) not in ring8(r - 1)
            if r == 5 and (a, b) in ring8(4):
                continue
            if rim and r < 5 and (a == 0 or b == 0 or abs(a) != abs(b)):
                s.stair(D + a, F + 11 + i, C + b, ("w" if a > 0 else "e") if abs(a) > abs(b) else ("n" if b > 0 else "s"), "brick")
            elif r == 5:
                s.slab(D + a, F + 11, C + b, "brick", top=True)
            else:
                s.put(D + a, F + 11 + i, C + b, "brick_block")
    s.box(D, F + 16, C, D, F + 19, C, "waxed_copper_bars")
    for z in (C - 1, C + 1):
        s.put(D, F + 18, z, "waxed_copper_bars")


def front(s):
    """Западный фасад: арка с коваными створками, окошко, мозаика святой справа, рядом арка с источником."""
    s.raze(1141, 131, 1146, 146)
    s.ground(1142, 131, 1146, 145, F, "polished_andesite", "stone_bricks")
    s.air(1142, F, 131, 1146, F + 8, 145)
    s.mix(1147, F - 2, 131, 1147, F + 5, 141, STONE)
    s.mix(1147, F + 6, 133, 1147, F + 6, 139, STONE)
    s.mix(1147, F + 7, 135, 1147, F + 7, 137, STONE)
    for z, up in ((C - 1, "n"), (C + 1, "s")):
        s.stair(1147, F + 2, z, up, "smooth_sandstone", flip=True)
    s.air(1147, F, C - 1, 1148, F + 1, C + 1)
    s.air(1147, F + 2, C, 1147, F + 2, C)
    s.put(1148, F + 2, C, "light_blue_stained_glass_pane")
    s.box(1148, F + 2, C - 1, 1148, F + 2, C - 1, "cut_sandstone")
    s.box(1148, F + 2, C + 1, 1148, F + 2, C + 1, "cut_sandstone")
    for z in (C - 1, C + 1):  # распахнутые кованые створки
        s.put(1146, F, z + (1 if z > C else -1), "iron_bars")
        s.put(1146, F + 1, z + (1 if z > C else -1), "iron_bars")
    s.put(1148, F, C - 1, "smooth_sandstone")
    s.put(1148, F + 1, C - 1, "smooth_sandstone")
    s.doors(1148, C, 1148, C + 1, F, "w", "spruce_door")
    s.box(1147, F + 4, C, 1147, F + 5, C, "light_blue_stained_glass")
    s.box(1148, F + 4, C, 1148, F + 5, C, "light_blue_stained_glass")
    s.box(1147, F + 1, C + 3, 1147, F + 3, C + 4, "lapis_block")
    s.put(1147, F + 3, C + 3, "gold_block")
    s.portrait(1146, F + 3, C + 4, "w", "blue")
    s.sign(1146, F + 2, C - 4, "w", "Капела\nСвете Петке\n1937", color=0xFFFFD75E)
    # арка с целебным источником
    s.box(1147, F - 2, 142, 1149, F + 4, 146, "stone_bricks")
    s.mix(1147, F, 142, 1147, F + 4, 146, STONE)
    s.air(1147, F, 143, 1147, F + 2, 145)
    s.stair(1147, F + 2, 143, "n", "smooth_sandstone", flip=True)
    s.stair(1147, F + 2, 145, "s", "smooth_sandstone", flip=True)
    s.box(1147, F, 143, 1147, F, 145, "cauldron")
    s.put(1148, F + 1, 144, "chiseled_sandstone")
    s.put(1147, F + 1, 144, "tripwire_hook", direction=1, attached_bit=False, powered_bit=False)
    for x in range(1147, 1150):
        for z in range(142, 147):
            s.slab(x, F + 5, z, "brick")
    s.sign(1146, F + 2, 142, "w", "Извор\nСвете Петке", "birch_wall_sign", color=0xFF202020)
    for z in (133, 141):
        s.put(1142, F, z, "stone_brick_wall")
        s.put(1142, F + 1, z, "lantern")
    s.room("источник", 1145, F, 144)


def inside(s):
    for x in (1151, 1154):
        s.lamp(x, F + 4, C, chain=0, name="lantern")
    s.box(D, F + 7, C, D, F + 10, C, "iron_chain")  # хорос под куполом
    for a, b in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
        s.slab(D + a, F + 6, C + b, "waxed_cut_copper")
        if a or b:
            s.put(D + a, F + 7, C + b, "candle", candles=4, lit=True)
    for x in range(1150, 1158, 2):
        for z, side in ((133, "s"), (139, "n")):
            s.portrait(x, F + 3, z, side, ("red", "blue", "green", "purple")[(x // 2) % 4])
    for x in (1151, 1155):
        s.stair(x, F, 133, "n", "dark_oak")
        s.stair(x, F, 139, "s", "dark_oak")
    s.rug(1150, C - 1, 1158, C + 1, F, "blue", "blue", "yellow")
    for z in (134, 138):
        s.put(1157, F, z, "waxed_cut_copper")
        s.put(1157, F + 1, z, "candle", candles=4, lit=True)
    # икона святой и чаша со святой водой
    s.put(1153, F, 134, "chiseled_sandstone")
    s.put(1153, F + 1, 134, "candle", candles=3, lit=True)
    s.put(1153, F, 138, "cauldron")
    # иконостас из белого камня с позолотой
    x = 1162
    for z in range(133, 140):
        s.box(x, F, z, x, F + 3, z, "smooth_quartz")
        s.put(x, F + 3, z, "gold_block" if z % 2 == 0 else "chiseled_quartz_block")
    for z in (134, C, 138):
        s.air(x, F, z, x, F + 1, z)
    s.door(x, F, 134, "w", "birch_door")
    s.door(x, F, 138, "w", "birch_door", "right")
    s.put(x, F, C, "fence_gate", minecraft__cardinal_direction="west", open_bit=False, in_wall_bit=False)
    for z, coat in ((133, "green"), (135, "blue"), (137, "red"), (139, "green")):
        s.portrait(x - 1, F + 2, z, "w", coat)
    s.put(1164, F, C, "smooth_quartz")
    s.put(1164, F + 1, C, "candle", candles=4, lit=True)
    s.lamp(1163, F + 4, 134)
    s.room("неф", 1152, F, C)
    s.room("под куполом", D, F, C + 2)
    s.room("алтарь", 1163, F, 137)


def build(s):
    s.raze(1147, 129, 1168, 143)
    body(s)
    dome(s)
    front(s)
    inside(s)
    s.seal(1140, 126, 1170, 148, -31)
