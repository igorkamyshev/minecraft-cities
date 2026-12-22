"""Саборна црква Светог архангела Михаила. Источники и что додумано: INTERIORS.md.

Восток игры это алтарь, ось храма z=787, вход с запада. Пол в блоке Y=-11, склеп: Y=-17,
хоры: Y=-3, звонница: Y=12.
"""
import math

import numpy as np

from craft import FACING, STEP, depth, dilate, erode

TITLE = "Саборна црква"
OSM = [37052159]
C = 787  # ось
WALL, TRIM, ROOF = "mushroom_stem", "smooth_quartz", "waxed_oxidized_cut_copper"
X0, Z0 = 560, 770  # начало масок
ARCHES = (591, 599, 607, 615)  # подпружные арки, каждая шириной 2
BAYS = (593, 601, 609)  # между ними пролёты по 6 блоков


def outline(west=580):
    """Контур храма: прямоугольник 19 блоков шириной и полукруглая апсида на востоке."""
    m = np.zeros((72, 34), bool)
    for x in range(west, 625):
        half = 9 if x < 618 else round(9 * math.sqrt(1 - ((x - 615) / 10.2) ** 2))
        m[x - X0, C - half - Z0 : C + half + 1 - Z0] = True
    return m


def vault(dz):
    return round(-2 + 6 * math.sqrt(1 - (dz / 8) ** 2))


def body(s):
    o = outline()
    skin, inner = o & ~erode(o), erode(o) & ~erode(erode(o))
    room = erode(erode(o))
    inner[: 582 - X0] = False
    room[581 - X0 : 590 - X0, 780 - Z0 : 795 - Z0] = True
    s.paint(o, X0, Z0, -14, -12, "stone_bricks")
    s.paint(o, X0, Z0, -11, -11, TRIM)
    s.paint(room, X0, Z0, -10, 5, "air")
    s.paint(skin, X0, Z0, -14, -9, "polished_diorite")
    s.paint(skin, X0, Z0, -8, 5, WALL)
    s.paint(inner, X0, Z0, -10, 5, WALL)
    nave = inner.copy()
    nave[: 590 - X0] = False
    s.paint(nave, X0, Z0, -10, -8, "polished_granite")
    s.paint(nave, X0, Z0, -7, -7, "polished_blackstone")
    s.paint(nave, X0, Z0, -6, 1, "light_blue_terracotta")
    # лопатки, цоколь и карниз снаружи
    edge = dilate(o) & ~o
    for i, k in np.argwhere(edge):
        x, z = X0 + i, Z0 + k
        if x < 580:
            continue
        s.put(x, 5, z, TRIM)
        s.stair(x, 4, z, "s" if z < C else "n", TRIM, flip=True)
        s.slab(x, -4, z, TRIM)
        if x < 618 and (x in (580, 581, 588, 589) or any(x in (a, a + 1) for a in ARCHES)):
            s.box(x, -14, z, x, 4, z, TRIM)
            s.box(x, -14, z, x, -9, z, "polished_diorite")
    # крыша: уклон 1:2, над апсидой вальмой
    wide = dilate(dilate(outline(561)))
    d = depth(wide)
    for i, k in np.argwhere(wide):
        x, z, n = X0 + i, Z0 + k, int(d[i, k])
        if x < 581:
            continue
        if n // 2:
            s.box(x, 6, z, x, 5 + n // 2, z, ROOF)
        if n % 2:
            s.slab(x, 6 + n // 2, z, ROOF)


def windows(s):
    """Высокие окна нефа и алтаря."""
    for a in BAYS:
        x = a + 2
        for z, face in ((778, "n"), (796, "s")):
            dz = STEP[face][1]
            s.box(x, -5, z, x + 1, 0, z, "glass_pane")
            s.air(x, -5, z - dz, x + 1, 0, z - dz)
            for c in (z, z - dz):  # арочный верх
                s.stair(x, 0, c, "w", TRIM, flip=True)
                s.stair(x + 1, 0, c, "e", TRIM, flip=True)
            s.slabs(x - 1, z + dz, x + 2, z + dz, -6, TRIM, top=True)
            for c in (x - 1, x + 2):
                s.box(c, -5, z, c, 1, z, TRIM)
            s.box(x, 1, z, x + 1, 1, z, TRIM)
    for x in (584, 585):
        for z, dz in ((778, 1), (796, -1)):
            s.box(x, -8, z, x, -6, z, "glass_pane")
            s.air(x, -8, z + dz, x, -6, z + dz)
            s.box(x, 0, z, x, 3, z, "glass_pane")
            s.air(x, 0, z + dz, x, 3, z + dz)
    s.box(623, -4, C, 624, 0, C, "air")
    s.box(624, -4, C, 624, 0, C, "glass_pane")


def mosaic(s, x, y, z, rows, key):
    """Рисунок из блоков на стене x: строки сверху вниз, слева направо это рост z наоборот (вид с запада)."""
    for r, row in enumerate(rows):
        for c, ch in enumerate(row):
            if ch != " ":
                s.put(x, y - r, z + c, key[ch])


GOLD = {"g": "gold_block", "f": "white_terracotta", "w": "white_concrete", "r": "red_terracotta", "b": "light_blue_concrete", "o": "orange_terracotta", "y": "yellow_terracotta", "n": "brown_terracotta"}


def facade(s):
    # лопатки главного фасада
    for z in (778, 779, 783, 784, 790, 791, 795, 796):
        s.box(579, -14, z, 579, -9, z, "polished_diorite")
        s.box(579, -8, z, 579, 3, z, TRIM)
        s.put(579, 4, z, "chiseled_quartz_block")
    for z in range(777, 798):
        s.put(579, 5, z, TRIM)
        s.slab(579, -4, z, TRIM)
    # портал: распахнутые дубовые створки и золотая мозаика в люнете
    s.box(580, -10, 785, 580, -5, 789, TRIM)
    s.air(580, -10, 786, 580, -9, 788)
    s.box(580, -8, 786, 580, -8, 788, "dark_oak_planks")
    mosaic(s, 580, -7, 786, ["gfg"], GOLD)
    s.stair(580, -6, 786, "n", TRIM, flip=True)
    s.put(580, -6, 787, "gold_block")
    s.stair(580, -6, 788, "s", TRIM, flip=True)
    s.doors(580, 786, 580, 788, -10, "w", "dark_oak_door", opened=True)
    for z in (785, 789):
        s.box(579, -10, z, 579, -6, z, "quartz_pillar")
    s.box(579, -5, 785, 579, -5, 789, TRIM)
    s.stair(579, -4, 785, "s", TRIM)
    s.stair(579, -4, 789, "n", TRIM)
    s.box(579, -4, 786, 579, -4, 788, TRIM)
    # ниши с раковиной и плитой по бокам
    for z in (781, 793):
        s.box(580, -9, z - 1, 580, -8, z + 1, "polished_andesite")
        s.box(580, -7, z - 1, 580, -6, z + 1, TRIM)
        s.stair(580, -5, z - 1, "n", TRIM, flip=True)
        s.put(580, -5, z, "chiseled_quartz_block")
        s.stair(580, -5, z + 1, "s", TRIM, flip=True)
    # второй ярус: окно с решёткой и мозаики архангелов
    s.box(580, -2, 786, 580, 1, 788, "iron_bars")
    s.box(580, 2, 785, 580, 2, 789, TRIM)
    for z in (785, 789):
        s.box(580, -3, z, 580, 1, z, TRIM)
    archangel = ["gfg", "wrw", "wrw", "gbg", "gng"]
    for z in (780, 792):
        mosaic(s, 580, 2, z, archangel, GOLD)
    # фронтон: тимпан с мозаикой под скатами
    for z in range(776, 799):
        n = 12 - abs(z - C)
        y = 6 + n // 2
        for x in (579, 580):
            if n % 2:
                s.slab(x, y, z, TRIM)
            else:
                s.put(x, y - 1, z, TRIM)
        if n >= 4:
            s.box(580, 6, z, 580, y - (1 if n % 2 else 2), z, "gold_block")
    for z, col in ((785, "blue_terracotta"), (787, "red_terracotta"), (789, "light_blue_concrete"), (782, "white_concrete"), (792, "white_concrete")):
        top = 6 + (12 - abs(z - C)) // 2 - 2
        s.box(580, 6, z, 580, min(top - 1, 8), z, col)
        s.put(580, min(top, 9), z, "white_terracotta")


def attic(s):
    """Ступенчатый аттик между фронтоном и башней."""
    s.box(581, 6, 780, 589, 9, 794, WALL)
    s.box(581, 10, 780, 589, 10, 794, TRIM)
    s.box(581, 11, 782, 588, 12, 792, WALL)
    for z, up in ((781, "s"), (793, "n")):  # волюты
        s.box(582, 11, z, 587, 11, z, TRIM)
        for x in range(582, 588):
            s.stair(x, 12, z, up, TRIM)
    for z in (780, 794):
        for x in (581, 589):  # урны
            s.put(x, 11, z, "chiseled_quartz_block")
            s.put(x, 12, z, "diorite_wall")
    s.box(581, 11, 786, 581, 11, 788, "black_stained_glass")
    s.put(581, 12, 787, "black_stained_glass")
    s.stair(581, 12, 786, "n", TRIM, flip=True)
    s.stair(581, 12, 788, "s", TRIM, flip=True)


def ring(s, x0, z0, x1, z1, y, name, **states):
    s.box(x0, y, z0, x1, y, z0, name, **states)
    s.box(x0, y, z1, x1, y, z1, name, **states)
    s.box(x0, y, z0, x0, y, z1, name, **states)
    s.box(x1, y, z0, x1, y, z1, name, **states)


def tower(s):
    # шахта с лестницей внутри: от хоров до звонницы
    for y in range(-2, 23):
        ring(s, 581, 784, 587, 790, y, WALL)
    s.air(582, -2, 785, 586, 21, 789)
    s.box(583, -2, 786, 585, 11, 788, WALL)
    for x in (581, 587):
        for z in (784, 790):
            s.box(x, 13, z, x, 22, z, TRIM)
    for y, x0, z0, x1, z1 in ((13, 580, 783, 588, 791), (22, 580, 783, 588, 791)):
        ring(s, x0, z0, x1, z1, y, f"{TRIM}_slab", minecraft__vertical_half="top")
    # лестница по кольцу 16 клеток: пять маршей по три ступени, углы это площадки
    corner = [(582, 785), (586, 785), (586, 789), (582, 789)]
    feet = -2
    for side in range(5):
        x, z = corner[side % 4]
        way = "eswn"[side % 4]
        dx, dz = STEP[way]
        if side:
            s.put(x, feet - 1, z, TRIM)
        for i in (1, 2, 3):
            s.stair(x + dx * i, feet, z + dz * i, way, "stone_brick")
            feet += 1
        if side in (0, 1, 2, 3):  # светильник в столбе напротив середины марша
            s.put(584 + (0 if dx else (1 if side == 1 else -1)), feet, 787 + (0 if dz else (-1 if side == 0 else 1)), "glowstone")
    # звонница
    s.box(582, 12, 785, 586, 12, 789, "spruce_planks")
    for x, z in ((582, 786), (582, 785), (583, 785), (584, 785)):
        s.air(x, 12, z, x, 12, z)
    s.stair(585, 12, 785, "e", "stone_brick")
    for x, z in ((583, 786), (584, 786), (582, 787)):
        s.put(x, 13, z, "dark_oak_fence")
    for face in "nsew":  # окна с балюстрадой, часы, щипец
        dx, dz = STEP[face]
        sx, sz = abs(dz), abs(dx)
        for t in (-1, 0, 1):
            x, z = 584 + dx * 3 + sx * t, C + dz * 3 + sz * t
            s.put(x, 13, z, "diorite_wall")
            s.air(x, 14, z, x, 16, z)
            for y in (18, 19, 20):
                s.put(x, y, z, "white_concrete" if t == 0 or y == 19 else TRIM)
            ox, oz = x + dx, z + dz
            s.slab(ox, 17, oz, TRIM)
            if t:
                s.stair(ox, 21, oz, "ew"[t > 0] if sx else "sn"[t > 0], TRIM)
            else:
                s.put(ox, 21, oz, TRIM)
        x, z = 584 + dx * 3, C + dz * 3
        s.put(x, 19, z, "white_concrete")
        s.put(x + dx, 19, z + dz, "polished_blackstone_button", button_pressed_bit=False, facing_direction=FACING[face])
        for t in (-1, 1):
            s.stair(x + sx * t, 16, z + sz * t, ("we" if sx else "ns")[t > 0], TRIM, flip=True)
    s.log(584, 18, 785, 584, 18, 789, "dark_oak_log", "z")
    for z in (786, 787, 788):
        s.bell(584, 17, z, "e")
    s.lamp(583, 21, 787)
    s.lamp(585, 21, 787)
    s.box(582, 22, 785, 586, 22, 789, "spruce_planks")
    # вход с хоров и окно фасада
    s.door(582, -2, 784, "n")
    s.air(581, -2, 786, 581, 1, 788)
    s.room("лестница на колокольню", 582, -2, 786)
    s.room("звонница", 586, 13, 788)
    # барочный шлем: зелёная медь с золотыми рёбрами, шар и крест
    radius = [4.6, 4.2, 3.7, 3.9, 3.7, 3.0, 2.1, 1.6, 1.6, 2.2, 2.0, 1.3, 0.8, 0.8]
    for h, r in enumerate(radius):
        for dx in range(-5, 6):
            for dz in range(-5, 6):
                if max(abs(dx), abs(dz), (abs(dx) + abs(dz)) * 0.72) <= r:
                    rib = (dx == 0 or dz == 0) and max(abs(dx), abs(dz)) + 1 > r
                    s.put(584 + dx, 23 + h, C + dz, "gold_block" if rib and h > 1 or h == 7 else "dark_prismarine")
    s.box(584, 37, C, 584, 37, C, "gold_block")
    for x, z in ((583, C), (585, C), (584, C - 1), (584, C + 1)):
        s.slab(x, 37, z, "smooth_sandstone")
    s.box(584, 38, C, 584, 41, C, "gold_block")
    for z in (C - 1, C + 1):
        s.put(584, 40, z, "gold_block")


def narthex(s):
    # перекрытие хоров, стены боковых комнат
    s.box(581, -3, 780, 590, -3, 794, TRIM)
    for z in (783, 791):
        s.box(581, -10, z, 589, -4, z, "light_gray_terracotta")
        s.box(581, -10, z, 589, -9, z, "polished_granite")
    for x in range(582, 590, 3):
        s.box(x, -4, 784, x, -4, 790, "dark_oak_slab", minecraft__vertical_half="top")
    s.rug(581, 786, 589, 788, -10, "red", "red")
    for x in (583, 587):
        s.lamp(x, -4, C, chain=1)
    # свечи за здравие и за упокой, свечная лавка
    for z in (784, 790):
        for x in (585, 586):
            s.put(x, -10, z, "polished_andesite")
            s.put(x, -9, z, "candle", candles=4, lit=True)
    s.put(589, -10, 784, "barrel", facing_direction=4, open_bit=False)
    s.pot(589, -9, 784, "white_tulip")
    s.lectern(589, -10, 790, "w")
    s.sign(581, -8, 785, "e", "За здравље", "spruce_wall_sign")
    s.sign(581, -8, 789, "e", "За упокој", "spruce_wall_sign")
    s.room("притвор", 584, -10, C)
    # север: лестница на хоры
    s.door(582, -10, 783, "s")
    s.flight(583, -10, 780, "e", 4, "stone_brick", under="stone_bricks")
    s.box(587, -7, 780, 589, -7, 782, TRIM)
    s.flight(586, -6, 782, "w", 4, "stone_brick")
    s.box(583, -4, 782, 583, -4, 782, "stone_bricks")
    for x in (584, 585, 586):
        s.put(x, -2, 781, "dark_oak_fence")
    s.put(587, -2, 781, "dark_oak_fence")
    s.put(587, -2, 782, "dark_oak_fence")
    s.lamp(588, -4, 781)
    s.lamp(582, -4, 780)
    s.room("лестница на хоры", 582, -10, 781)
    # юг: крестильня и спуск в склеп
    s.door(588, -10, 791, "n")
    s.put(583, -10, 793, "cauldron")
    for x, z in ((582, 793), (583, 792), (584, 793)):
        s.slab(x, -10, z, TRIM)
    s.put(581, -10, 794, TRIM)
    s.put(581, -9, 794, "candle", candles=4, lit=True)
    s.put(581, -10, 792, TRIM)
    s.put(581, -9, 792, "candle", candles=4, lit=True)
    s.portrait(581, -7, 793, "e", "blue")
    s.lamp(586, -4, 793, chain=1)
    s.lamp(582, -4, 793, chain=1)
    s.room("крестильня", 586, -10, 792)


def crypt(s):
    s.box(580, -18, 779, 590, -12, 795, "stone_bricks")
    s.air(581, -16, 780, 589, -13, 794)
    s.box(581, -17, 780, 589, -17, 794, "polished_andesite")
    s.box(581, -11, 780, 589, -11, 794, TRIM)
    for z in (783, 787, 791):  # низкие своды на столбах
        for x in (581, 589):
            s.box(x, -16, z, x, -13, z, "stone_bricks")
        for x in range(582, 589):
            s.slab(x, -13, z, "stone_brick", top=True)
        s.stair(582, -14, z, "w", "stone_brick", flip=True)
        s.stair(588, -14, z, "e", "stone_brick", flip=True)
    for z in (781, 785, 789):  # гробницы вдоль восточной стены
        s.box(588, -16, z, 589, -16, z + 1, "polished_diorite")
        s.slabs(588, z, 589, z + 1, -15, "smooth_stone")
    s.put(581, -16, 785, "polished_diorite")
    s.put(581, -15, 785, "candle", candles=4, lit=True)
    for z in (781, 785, 789):
        s.lamp(585, -13, z)
    s.lamp(585, -13, 793)
    s.flight(582, -16, 794, "e", 6, "stone_brick", under="stone_bricks")
    for x in (585, 586):
        s.put(x, -10, 793, "dark_oak_fence")
    s.room("склеп", 584, -16, 786)


def gallery(s):
    # потолок хоров и арка в неф
    s.box(581, 5, 780, 589, 5, 794, WALL)
    s.box(590, -10, 779, 590, 5, 795, WALL)
    s.box(590, -10, 780, 590, -8, 794, "polished_granite")
    s.box(590, -7, 780, 590, -7, 794, "polished_blackstone")
    s.air(590, -10, 785, 590, -5, 789)
    s.stair(590, -5, 785, "n", TRIM, flip=True)
    s.stair(590, -5, 789, "s", TRIM, flip=True)
    for z in (784, 790):
        s.box(590, -10, z, 590, -4, z, TRIM)
    s.box(590, -4, 784, 590, -4, 790, TRIM)
    s.air(590, -2, 782, 590, 1, 792)
    s.air(590, 2, 784, 590, 2, 790)
    s.box(590, -3, 780, 590, -3, 794, "gold_block")
    s.box(590, -2, 782, 590, -2, 792, "diorite_wall")
    for z, up in ((783, "n"), (791, "s")):
        s.stair(590, 2, z, up, TRIM, flip=True)
    s.lamp(588, 4, 781, chain=1)
    s.lamp(588, 4, C, chain=2)
    s.lamp(588, 4, 793, chain=1)
    s.lamp(583, 4, 782, chain=1)
    s.lamp(583, 4, 793, chain=1)
    for z in (784, 786, 788, 790):  # места хора
        s.stair(588, -2, z, "w", "dark_oak")
    s.lectern(589, -2, C, "w")
    s.room("хоры", 589, -2, 785)
    # ризница в южном крыле хоров
    for x in (582, 584, 586):
        s.put(x, -2, 794, "polished_blackstone")
        s.put(x, -1, 794, "glass")
        s.slab(x, 0, 794, TRIM)
    s.put(583, -2, 794, "gold_block")
    s.put(585, -2, 794, "bookshelf")
    s.put(583, -1, 794, "candle", candles=3, lit=True)
    s.sign(583, 1, 794, "n", "Ризница", "spruce_wall_sign")
    s.room("ризница", 584, -2, 792)


def medallion(x, z, a):
    """Роспись свода: небо, круг с фигурой по центру пролёта и святые по бокам."""
    r = math.hypot(x - (a + 2.5), z - C)
    if r < 1.2:
        return "white_terracotta" if x < a + 3 else "red_terracotta"
    if r < 2.3:
        return "yellow_terracotta"
    if r < 3.1:
        return "gold_block"
    if abs(z - C) == 5 and (x - a) % 5 in (1, 3):
        return "brown_terracotta" if x % 2 else "orange_terracotta"
    if x in (a, a + 5):
        return "white_terracotta"
    return "light_blue_terracotta" if (x * 7 + z * 3) % 5 else "light_gray_concrete"


def nave(s):
    for a in BAYS:
        for x in range(a, a + 6):
            for z in range(780, 795):
                y = vault(abs(z - C))
                s.box(x, y, z, x, 5, z, medallion(x, z, a))
    for a in ARCHES:
        for x in (a, a + 1):
            for z in range(780, 795):
                y = vault(abs(z - C)) - 1
                s.box(x, y, z, x, 5, z, TRIM)
                if (z - C) % 3 == 0:
                    s.put(x, y, z, "polished_blackstone" if abs(z - C) % 2 else "gold_block")
            for z in (780, 794):
                s.box(x, -10, z, x, 0, z, TRIM)
                s.box(x, -10, z, x, -8, z, "polished_granite")
                s.put(x, -7, z, "polished_blackstone")
                s.put(x, -2, z, "gold_block")
    for a in ARCHES:  # лампады на цепях
        for z in (C - 4, C + 4):
            s.lamp(a, vault(4) - 2, z, chain=5)
    # пол: светлые плиты с тёмными рамками, красная дорожка
    for x in range(591, 617):
        for z in range(780, 795):
            i, k = (x - 591) % 8, abs(z - C)
            s.put(x, -11, z, "polished_deepslate" if k == 6 or i in (0, 1) and k > 1 else "polished_andesite" if k == 4 else "polished_diorite")
    s.rug(590, 786, 612, 788, -10, "red", "red")
    # солея с красным возвышением
    s.box(614, -10, 780, 617, -10, 794, "polished_diorite")
    for x in (615, 616):
        for z in (780, 794):
            s.box(x, -10, z, x, -8, z, "polished_granite")
    for z in range(780, 795):
        s.stair(613, -10, z, "e", "polished_diorite")
    s.rug(614, 784, 616, 790, -9, "red", "red")
    # люстры-хоросы
    for a in BAYS:
        x = a + 3
        s.log(x, 0, C, x, 3, C, "iron_chain")
        for dx in range(-2, 3):
            for dz in range(-2, 3):
                if abs(dx) + abs(dz) <= 2:
                    s.put(x + dx, -1, C + dz, "gold_block")
                if abs(dx) + abs(dz) == 2:
                    s.put(x + dx, 0, C + dz, "candle", candles=4, lit=True)
        for dx, dz in ((1, 1), (-1, -1), (1, -1), (-1, 1), (0, 0)):
            s.put(x + dx, -2, C + dz, "lantern", hanging=True)
    # стасидии, светильники и иконы на лопатках
    for a in BAYS:
        for x in range(a, a + 6):
            for z, side in ((780, "n"), (794, "s")):
                if a != 593:
                    s.stair(x, -10, z, side, "dark_oak")
    for a in ARCHES[1:3]:
        for z, face in ((781, "s"), (793, "n")):
            s.portrait(a, -4, z, face, "red")
            s.portrait(a + 1, -4, z, face, "blue")
            s.put(a, -10, z, "gold_block")
            s.put(a, -9, z, "candle", candles=4, lit=True)
    for a in BAYS:  # большие настенные композиции по сторонам окон
        for z in (779, 795):
            for c0, robe in ((a, "red_terracotta"), (a + 4, "blue_terracotta")):
                for x in (c0, c0 + 1):
                    s.put(x, 0, z, "gold_block")
                    s.put(x, -5, z, "gold_block")
                    s.put(x, -1, z, "light_blue_concrete" if x == c0 else "white_terracotta")
                    s.put(x, -2, z, "white_terracotta" if x == c0 else robe)
                    s.put(x, -3, z, robe if x == c0 else "yellow_terracotta")
                    s.put(x, -4, z, "brown_terracotta")
    tombs(s)
    # архиерейский трон у южной стены
    s.box(611, -10, 793, 612, -10, 793, "red_wool")
    s.stair(611, -9, 794, "s", "mangrove")
    s.stair(612, -9, 794, "s", "mangrove")
    s.box(611, -10, 794, 612, -10, 794, "red_wool")
    for x in (610, 613):
        s.box(x, -10 if x == 610 else -9, 794, x, -7, 794, "gold_block")
    s.box(610, -6, 794, 613, -6, 794, "gold_block")
    s.put(611, -5, 794, "gold_block")
    # аналой с иконой посередине
    s.lectern(609, -10, 784, "w")
    s.room("неф у входа", 594, -10, C)
    s.room("неф под средней люстрой", 604, -10, 784)
    s.room("солея", 615, -9, 785)


def tombs(s):
    """Гробницы князей у стен первого пролёта: гранитное основание, чёрный саркофаг, фигура с крестом."""
    for z, face, name in ((794, "n", "Кнез\nМихаило\nОбреновић"), (780, "s", "Кнез\nМилош\nОбреновић")):
        dz = STEP[face][1]
        s.box(594, -10, z, 597, -10, z, "polished_granite")
        s.box(594, -9, z, 597, -9, z, "polished_blackstone")
        s.stair(594, -8, z, "e", "polished_blackstone")
        s.box(595, -8, z, 596, -8, z, "polished_blackstone")
        s.stair(597, -8, z, "w", "polished_blackstone")
        s.box(595, -7, z, 595, -6, z, "polished_blackstone_wall")
        s.put(595, -5, z, "chiseled_polished_blackstone")
        s.box(596, -7, z, 596, -4, z, "polished_blackstone_wall")
        s.sign(596, -10, z + dz, face, name)
        s.put(594, -10, z + dz, "polished_blackstone")
        s.put(594, -9, z + dz, "candle", candles=4, lit=True)


def iconostasis(s):
    x = 617
    for z in range(780, 795):
        k = abs(z - C)
        top = vault(k)
        col = k in (1, 4, 7)
        for y in range(-9, top + 1):
            if y in (-4, 1):
                b = "gold_block"
            elif col:
                b = "dark_prismarine" if (y + 4) % 5 else "gold_block"
            else:
                b = "dark_prismarine"
            s.put(x, y, z, b)
    s.box(x, -10, 780, x, -10, 794, "polished_diorite")

    def icon(z0, z1, y0, y1, robe, back="gold_block"):
        s.box(x, y0, z0, x, y1, z1, back)
        zc = z0 if robe[1] else z1
        s.put(x, y1 - 1, zc, "white_terracotta")
        s.box(x, y0, zc, x, y1 - 2, zc, robe[0])

    for side in (-1, 1):
        a, b = sorted((C + side * 2, C + side * 3))
        icon(a, b, -9, -5, ("blue_terracotta" if side < 0 else "red_terracotta", side < 0))
        a2, b2 = sorted((C + side * 5, C + side * 6))
        s.box(x, -6, a2, x, -5, b2, "gold_block")
        icon(a, b, -3, 0, ("red_terracotta" if side < 0 else "green_terracotta", side > 0))
        icon(a2, b2, -3, 0, ("orange_terracotta" if side < 0 else "cyan_terracotta", side < 0))
        s.put(x, 2, C + side * 2, "white_terracotta")
        s.put(x, 2, C + side * 4, "white_terracotta")
        # диаконские двери
        z = C + side * 5
        s.door(x, -9, z, "e", "bamboo_door")
        s.put(x, -7, z, "gold_block")
    # царские врата, Тайная вечеря над ними, крест
    s.door(x, -9, C, "e", "bamboo_door")
    s.put(x, -7, C, "gold_block")
    s.put(x, -6, C, "white_terracotta")
    s.put(x, -5, C, "red_terracotta")
    for y, b in ((-3, "red_terracotta"), (-2, "blue_terracotta"), (-1, "white_terracotta"), (0, "gold_block"), (2, "gold_block"), (3, "gold_block"), (4, "gold_block")):
        s.put(x, y, C, b)
    for z in (C - 1, C + 1):
        s.put(x, 3, z, "gold_block")
    for z in (785, 789):  # лампады
        s.put(616, -5, z, "gold_block")
        s.put(616, -6, z, "lantern", hanging=True)


def altar(s):
    inside = erode(erode(outline()))
    inside[: 618 - X0] = False
    s.paint(inside, X0, Z0, -10, -10, "polished_diorite")
    d = depth(erode(erode(outline(561))))
    for i, k in np.argwhere(inside):  # конха: купол ниже к стенам
        y = min(4, 0 + int(d[i, k]))
        s.box(X0 + i, y, Z0 + k, X0 + i, 5, Z0 + k, "gold_block" if d[i, k] == 3 else "light_blue_terracotta")
    s.rug(618, 785, 621, 789, -9, "red", "red")
    s.put(620, -9, C, "red_wool")  # престол
    s.put(620, -8, C, "gold_block")
    s.put(620, -7, C, "candle", candles=3, lit=True)
    for z in (C - 1, C + 1):
        s.put(620, -9, z, "red_wool")
        s.put(620, -8, z, "candle", candles=4, lit=True)
    s.put(622, -9, C, "gold_block")  # семисвечник
    s.put(622, -8, C, "candle", candles=4, lit=True)
    s.stair(622, -9, 785, "e", "quartz")  # горнее место
    s.stair(622, -9, 789, "e", "quartz")
    s.put(619, -9, 781, "white_wool")  # жертвенник
    s.put(619, -8, 781, "candle", candles=3, lit=True)
    s.put(619, -9, 793, "barrel", facing_direction=2, open_bit=False)
    s.lamp(619, 1, 784, chain=1)
    s.lamp(619, 1, 790, chain=1)
    s.room("алтарь", 619, -9, 785)


def yard(s):
    s.ground(573, 777, 578, 797, -13, "stone_bricks")
    s.steps(579, 785, 579, 789, "w", -11, "stone_brick", "stone_bricks")
    for z, name in ((781, "Вук\nСтефановић\nКараџић\n1787–1864"), (793, "Доситеј\nОбрадовић\n1739–1811")):
        s.slabs(574, z - 1, 576, z, -13, "polished_andesite")
        for x in (573, 577):
            for c in (z - 2, z + 1):
                s.put(x, -13, c, "polished_blackstone_wall")
        s.box(578, -13, z - 1, 578, -12, z, "polished_diorite")
        s.sign(577, -12, z, "w", name, "spruce_wall_sign")
        s.pot(578, -11, z - 1, "poppy")
    # ворота в ограде
    for z in (784, 790):
        s.box(572, -14, z, 572, -10, z, "smooth_stone")
        s.slab(572, -9, z, "smooth_stone")
    s.box(572, -9, 785, 572, -9, 789, "iron_bars")
    s.put(572, -8, C, "lantern", hanging=False)
    s.sign(578, -8, 784, "w", "Саборна\nцрква\nСв. арх.\nМихаила", color=0xFFFFD75E)
    s.sign(578, -8, 790, "w", "1837–1840", color=0xFFFFD75E)
    s.room("двор с могилами", 575, -13, 786)


def build(s):
    s.raze(573, 776, 627, 798)
    body(s)
    crypt(s)
    windows(s)
    gallery(s)
    narthex(s)
    nave(s)
    iconostasis(s)
    altar(s)
    attic(s)
    facade(s)
    tower(s)
    yard(s)
