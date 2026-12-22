"""Црква Ружица под Калемегданом. Источники и что додумано: INTERIORS.md.

Восток игры это алтарь, ось церкви z=168, вход с севера, башня-звонница на юго-западном углу. Пол церкви в блоке
Y=-16 (ноги -15), пол звонницы Y=-7. Церковь вкопана в склон: с юга земля выше пола на два-три блока.
"""
import math

import numpy as np

from craft import depth, dilate, erode

TITLE = "Црква Ружица"
OSM = [89572129, 1293458386]
C, F = 168, -15  # ось и уровень ног
X0, Z0 = 1130, 156  # начало масок
TX, TZ = 1137, 171  # центр башни
STONE = ["stone_bricks"] * 3 + ["cobblestone"] * 4 + ["andesite"] * 3 + ["stone"] * 2 + ["granite", "mossy_cobblestone"]
TRIM = "smooth_sandstone"
FRESCO = ["brown_terracotta"] * 3 + ["blue_terracotta"] * 3 + ["orange_terracotta"] * 2 + ["light_blue_terracotta", "yellow_terracotta", "green_terracotta"]


def outline(west=1140):
    """Прямоугольник 11 блоков шириной и гранёная апсида на востоке."""
    m = np.zeros((36, 24), bool)
    for x in range(west, 1162):
        half = {1158: 4, 1159: 4, 1160: 3, 1161: 2}.get(x, 5)
        m[x - X0, C - half - Z0 : C + half + 1 - Z0] = True
    return m


def vault(dz):
    """Последний свободный блок под сводом."""
    return F + round(1.4 + 4.6 * math.sqrt(1 - (dz / 4.4) ** 2)) if dz <= 4 else F + 1


def inside():
    """Внутренность: вдоль длинных стен второй слой кладки, белёный."""
    m = erode(outline())
    m[: 1158 - X0, : C - 3 - Z0] = False
    m[: 1158 - X0, C + 4 - Z0 :] = False
    return m


def body(s):
    o, room = outline(), inside()
    s.paint(o, X0, Z0, -21, -17, "stone_bricks")
    for i, k in np.argwhere(o):
        x, z = X0 + int(i), Z0 + int(k)
        s.mix(x, F - 1, z, x, -9, z, STONE)
    for i, k in np.argwhere(room):
        x, z = X0 + int(i), Z0 + int(k)
        top = min(vault(abs(z - C)), F + 6)
        s.air(x, F, z, x, top, z)
        s.put(x, F - 1, z, "polished_blackstone" if (x + z) % 2 else "smooth_quartz")  # шахматный пол
        s.mix(x, top + 1, z, x, top + 1, z, FRESCO)
    for z in (C - 4, C + 4):
        s.box(1141, F, z, 1157, F + 3, z, "calcite")
        s.box(1141, F, z, 1157, F, z, "smooth_sandstone")
    # крыша: пологие скаты из черепицы, у апсиды вальма
    wide = depth(dilate(outline(1128)))
    for i, k in np.argwhere(dilate(outline(1141))):
        x, z = X0 + int(i), Z0 + int(k)
        if x < 1141:
            continue
        h = -9.5 + wide[i, k] * 0.5  # верхняя поверхность черепицы
        y = math.ceil(h) - 1
        if o[i, k]:
            s.box(x, -9, z, x, y, z, "brick_block")
            if room[i, k]:
                top = min(vault(abs(z - C)), F + 6, y - 2)
                s.box(x, top + 1, z, x, y, z, "brick_block")
                s.mix(x, top + 1, z, x, top + 1, z, FRESCO)
        if h != y + 1:
            s.slab(x, y, z, "brick")
        else:
            s.put(x, y, z, "brick_block") if o[i, k] else s.slab(x, y, z, "brick", top=True)
    s.box(1157, -6, C, 1157, -5, C, "smooth_quartz")  # каменный крест над апсидой
    s.box(1157, -4, C, 1157, -2, C, "diorite_wall")
    for z in (C - 1, C + 1):
        s.put(1157, -3, z, "diorite_wall")


def windows(s):
    for x in (1144, 1154):  # северная стена: узкие арочные окна в светлой раме
        s.box(x - 1, F, 163, x + 1, F + 4, 163, TRIM)
        s.box(x, F + 1, 163, x, F + 3, 163, "orange_stained_glass_pane")
        s.put(x, F + 4, 163, "cut_sandstone")
        s.air(x, F + 1, 164, x, F + 3, 164)
    for x in (1144, 1149, 1154):  # южная: окна над самой землёй склона
        s.box(x - 1, F + 3, 173, x + 1, F + 5, 173, TRIM)
        s.box(x, F + 3, 173, x, F + 4, 173, "glass_pane")
        s.air(x, F + 3, 174, x, F + 4, 174)
        s.air(x, F + 2, 172, x, F + 4, 172)
    for z in (C - 2, C + 2):
        s.put(1160 if abs(z - C) > 2 else 1161, F + 2, z, "orange_stained_glass_pane")
        s.put(1161, F + 3, z, "orange_stained_glass_pane")
    # бронзовая икона Богородицы в нише апсиды
    s.box(1161, F + 1, C - 1, 1161, F + 4, C + 1, TRIM)
    s.portrait(1162, F + 3, C, "e", "blue")


def entrance(s):
    """Вход с севера: белокаменный портал, по бокам два бронзовых воина."""
    s.box(1147, F, 163, 1151, F + 5, 163, "smooth_quartz")
    s.ground(1144, 158, 1154, 162, F, "polished_andesite")
    s.air(1144, F, 158, 1154, F + 5, 162)
    s.air(1148, F, 163, 1150, F + 2, 163)
    s.stair(1148, F + 2, 163, "w", "smooth_quartz", flip=True)
    s.stair(1150, F + 2, 163, "e", "smooth_quartz", flip=True)
    s.doors(1149, 163, 1150, 163, F, "n", "spruce_door")
    s.put(1148, F, 163, "smooth_quartz")
    s.put(1148, F + 1, 163, "smooth_quartz")
    s.put(1149, F + 2, 163, "orange_stained_glass_pane")
    s.air(1148, F, 164, 1150, F + 2, 164)
    s.box(1148, F - 1, 163, 1150, F - 1, 164, "smooth_quartz")
    s.steps(1147, 157, 1151, 157, "n", F - 1, "stone_brick", "stone_bricks")
    s.portrait(1149, F + 5, 162, "n", "blue")
    for x, spear in ((1146, 1145), (1153, 1154)):  # копейщик царя Душана и пехотинец Балканских войн
        s.put(x, F, 162, "polished_andesite")
        s.box(x, F + 1, 162, x, F + 2, 162, "waxed_weathered_copper")
        s.slab(x, F + 3, 162, "waxed_weathered_cut_copper")
        s.box(spear, F, 162, spear, F + 3, 162, "dark_oak_fence")
        s.put(spear, F + 4, 162, "lightning_rod", facing_direction=1, powered_bit=False)
    s.box(1145, F + 5, 163, 1146, F + 5, 163, "white_concrete")  # белая памятная плита над рыцарем
    s.sign(1146, F + 4, 162, "n", "Витезови\nРужице", "birch_wall_sign", color=0xFF202020)
    s.sign(1152, F + 1, 162, "n", "Црква\nРужица\n1869 · 1925", color=0xFFFFD75E)
    for x in (1144, 1154):
        s.put(x, F, 160, "stone_brick_wall")
        s.put(x, F + 1, 160, "lantern")


def tower(s):
    x0, x1, z0, z1 = TX - 3, TX + 3, TZ - 3, TZ + 3
    s.box(x0, -21, z0, x1, F - 1, z1, "stone_bricks")
    s.mix(x0, F, z0, x1, -2, z1, STONE)
    s.air(x0 + 1, F, z0 + 1, x1 - 1, -8, z1 - 1)
    s.box(x0 + 2, F - 1, z0 + 2, x1 - 2, -8, z1 - 2, "stone_bricks")  # столб, вокруг него лестница
    # вход из церкви, подъём вдоль стен: три марша по три ступени
    s.air(1140, F, TZ - 2, 1141, F + 1, TZ - 2)
    s.door(1140, F, TZ - 2, "e", "spruce_door")
    a, b, c, d = x0 + 1, x1 - 1, z0 + 1, z1 - 1
    for i in range(3):
        s.box(b, F, c + 1 + i, b, F + i, c + 1 + i, "stone_bricks")
        s.stair(b, F + i, c + 1 + i, "s", "stone_brick")
        s.box(b - 1 - i, F, d, b - 1 - i, F + 3 + i, d, "stone_bricks")
        s.stair(b - 1 - i, F + 3 + i, d, "w", "stone_brick")
        s.box(a, F, d - 1 - i, a, F + 6 + i, d - 1 - i, "stone_bricks")
        s.stair(a, F + 6 + i, d - 1 - i, "n", "stone_brick")
    s.box(b, F, d, b, F + 2, d, "stone_bricks")
    s.box(a, F, d, a, F + 5, d, "stone_bricks")
    s.lamp(a + 2, -8, c)
    # звонница: пол Y=-7, парные арки, три колокола
    s.box(a, -7, c, b, -7, d, "spruce_planks")
    s.air(a, -9, c + 1, a, -7, d)
    for i in range(3):
        if F + 6 + i <= -7:
            s.stair(a, F + 6 + i, d - 1 - i, "n", "stone_brick")
    s.air(a + 1, -7, d, a + 1, -7, d)
    s.box(a + 1, -7, d, a + 1, -7, d, "spruce_planks")
    s.air(a, -6, c, b, -3, d)
    s.box(a + 1, -6, c + 1, a + 1, -6, d - 1, "spruce_fence")
    for t in (-1, 1):
        for x, z, dx, dz in ((TX + t, z0, 1, 0), (TX + t, z1, 1, 0), (x0, TZ + t, 0, 1), (x1, TZ + t, 0, 1)):
            s.air(x, -5, z, x, -4, z)
            s.put(x, -5, z, "iron_bars")
            s.stair(x, -3, z, {(1, 0): "w" if t < 0 else "e", (0, 1): "n" if t < 0 else "s"}[dx, dz], TRIM, flip=True)
    s.box(a, -2, TZ, b, -2, TZ, "spruce_planks")
    for x in (TX, TX + 1, TX - 0 + 2):
        s.bell(x, -3, TZ, along="n")
    s.lamp(TX, -3, c)
    s.sign(TX, -4, d, "n", "Три звона", "spruce_wall_sign")
    s.box(a, -2, c, b, -2, d, "spruce_planks")
    # зелёный шатёр
    for i, r in enumerate((4, 3, 3, 2, 2, 1, 1)):
        y = -1 + i
        for u in range(-r, r + 1):
            for v in range(-r, r + 1):
                if max(abs(u), abs(v)) == r and i in (0, 2, 4, 6):
                    up = ("w" if u > 0 else "e") if abs(u) >= abs(v) else ("n" if v > 0 else "s")
                    s.stair(TX + u, y, TZ + v, up, "waxed_weathered_cut_copper")
                elif max(abs(u), abs(v)) <= r:
                    s.put(TX + u, y, TZ + v, "waxed_weathered_cut_copper")
    s.put(TX, 6, TZ, "waxed_weathered_cut_copper")
    s.box(TX, 7, TZ, TX, 9, TZ, "iron_bars")
    s.box(TX - 1, 8, TZ, TX + 1, 8, TZ, "iron_bars")
    s.room("низ башни", b, F, c)
    s.room("звонница", b, -6, c)


def chandelier(s, x):
    """Полиелей из гильз и патронов: латунный обод со свечами."""
    s.box(x, F + 5, C, x, F + 6, C, "iron_chain")
    for a, b in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
        s.slab(x + a, F + 4, C + b, "waxed_cut_copper")
        if a or b:
            s.put(x + a, F + 5, C + b, "candle", candles=4, lit=True)


def nave(s):
    for x in (1144, 1149):
        chandelier(s, x)
    for x in (1142, 1146, 1147, 1152):  # высокие кресла вдоль стен
        s.stair(x, F, 171, "s", "spruce")
    for x in (1142, 1152, 1153):
        s.stair(x, F, 165, "n", "spruce")
    for x, coat in ((1143, "red"), (1146, "blue"), (1152, "green")):
        s.portrait(x, F + 2, 171, "n", coat)
    for x in (1142, 1152):  # подсвечники из гильз и сабель
        s.put(x, F, C - 2, "cauldron", cauldron_liquid="water", fill_level=0)
        s.put(x, F, C + 2, "waxed_cut_copper")
        s.put(x, F + 1, C + 2, "candle", candles=4, lit=True)
    s.put(1146, F, C, "spruce_planks")  # налой с иконой
    s.put(1146, F + 1, C, "red_carpet")
    s.rug(1147, C - 1, 1152, C + 1, F, "red", "red", "yellow")
    # мощи Святой Петки у южной стены
    s.box(1149, F, 171, 1150, F, 171, "polished_blackstone")
    s.put(1149, F + 1, 171, "red_carpet")
    s.put(1150, F + 1, 171, "candle", candles=3, lit=True)
    s.sign(1148, F + 1, 171, "n", "Мошти\nСвете Петке", "spruce_wall_sign")
    s.sign(1141, F + 2, C, "e", "Погинулима\nу ратовима\n1912–1918", "birch_wall_sign", color=0xFF202020)
    s.room("неф у входа", 1149, F, 165)
    s.room("неф, западная часть", 1143, F, C)


def iconostasis(s):
    """Семичастный иконостас: золочёная резьба по светлому дереву."""
    x = 1154
    for z in range(165, 172):
        top = min(vault(abs(z - C)), F + 4)
        s.box(x, F, z, x, top, z, "birch_planks")
        s.put(x, F, z, "chiseled_sandstone")
        if top >= F + 4:
            s.put(x, F + 4, z, "gold_block" if z % 2 == 0 else "chiseled_quartz_block")
        s.put(x, F + 3, z, "gold_block") if top >= F + 3 else None
    for z in (C - 2, C, C + 2):
        s.air(x, F, z, x, F + 1, z)
        if z == C:
            s.put(x, F + 2, z, "gold_block")
    s.door(x, F, C - 2, "w", "birch_door")
    s.door(x, F, C + 2, "w", "birch_door", "right")
    s.put(x, F, C, "fence_gate", minecraft__cardinal_direction="west", open_bit=False, in_wall_bit=False)
    for z, coat in ((C - 3, "green"), (C - 1, "red"), (C + 1, "blue"), (C + 3, "green")):
        s.portrait(x - 1, F + 2, z, "w", coat)
    # алтарь
    s.box(1157, F, C, 1158, F, C, "smooth_quartz")
    s.put(1157, F + 1, C, "red_carpet")
    s.put(1158, F + 1, C, "candle", candles=4, lit=True)
    s.put(1156, F, 165, "smooth_quartz")
    s.put(1156, F + 1, 165, "yellow_carpet")
    for x, z in ((1157, C + 2), (1141, C - 2), (1141, C + 2), (1153, C - 2)):
        s.hang(x, F, z)
    s.room("алтарь", 1155, F, C + 2)


def ivy(s):
    """Плющ на камне: местами листва, как на фото летом."""
    for x in list(range(1141, 1143)) + list(range(1156, 1158)):
        for y in range(F, -9):
            if s.name(x, y, 162) == "air" and s.name(x, y, 163) != "air" and (x * 7 + y * 3) % 4:
                s.put(x, y, 162, "vine", vine_direction_bits=1)
    for z in range(TZ - 3, TZ + 4):
        for y in range(F + 2, -6):
            if s.name(TX - 4, y, z) == "air" and (z * 5 + y * 3) % 5 > 1:
                s.put(TX - 4, y, z, "vine", vine_direction_bits=8)


def build(s):
    s.raze(1133, 160, 1163, 177)
    body(s)
    windows(s)
    entrance(s)
    tower(s)
    nave(s)
    iconostasis(s)
    ivy(s)
    s.seal(1132, 156, 1164, 178, -22)
