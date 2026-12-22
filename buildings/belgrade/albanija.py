"""Палата «Албанија», Кнез Михаилова 2-4: первый белградский небоскрёб.

Башня в 13 этажей на углу (x 783-797) на постаменте из двух этажей, крылья ниже: восточное к Коларчевой и северное вдоль Кнез Михаилове.
Полы (ноги): склады -18, котельная и кладовые -13, магазины -8, мезонин -3, дальше через каждые 4 блока 2, 6 … 42, крыша 46.
"""
import math

import numpy as np

from craft import OPP, STEP, dilate
from kit import Plan, band, clear, footprint, rect_mask, stairwell

TITLE = "Палата «Албанија»"
OSM = [169469883]

UP = list(range(2, 46, 4))
LEVELS = [-18, -13, -8, -3, *UP, 46]
STONE, TRIM, DARK = "polished_diorite", "smooth_stone", "polished_blackstone"
MX, MZ, SHAPE = 780, 1434, (30, 48)
TOWER, EAST, CORE, NORTH = (783, 1462, 797, 1476), (798, 1462, 803, 1476), (786, 1454, 795, 1461), (786, 1438, 795, 1453)
EAST_TOP, NORTH_TOP = 26, 18  # ноги последних этажей крыльев


def mask(*b):
    return rect_mask(SHAPE, MX, MZ, *b)


def rounded(m, r=5):
    """Скруглённый юго-западный угол башни."""
    m = m.copy()
    cx, cz = 783 + r, 1476 - r
    for i, k in np.argwhere(m):
        x, z = MX + int(i), MZ + int(k)
        if x < cx and z > cz and math.hypot(x - cx, z - cz) > r + 0.4:
            m[i, k] = False
    return m


def volumes():
    """Маска дома на каждой высоте: (низ, верх, маска)."""
    tower, whole = rounded(mask(TOWER)), mask(TOWER, EAST, CORE, NORTH)
    base = whole.copy()  # у постамента угол вогнутый: четверть круга вырезана
    for i, k in np.argwhere(mask((783, 1471, 788, 1476))):
        if math.hypot(MX + i - 783, MZ + k - 1476) < 5:
            base[i, k] = False
    body = rounded(whole)
    return [(-20, -9, whole), (-8, 1, base), (2, NORTH_TOP + 3, body), (NORTH_TOP + 4, EAST_TOP + 3, body & ~mask(NORTH)),
            (EAST_TOP + 4, 45, tower | mask(CORE))]


def rooms(s):
    p = Plan(s)
    oak, stone = "spruce_planks", ("polished_diorite", "polished_andesite")
    # лестничная клетка и площадка на всех уровнях
    for y in LEVELS[:-1]:
        h = 4 if y < 2 else 3
        s.air(787, y, 1455, 794, y + h - 1, 1461)
        for x in range(787, 795):
            for z in range(1455, 1462):
                s.put(x, y - 1, z, stone[(x + z) % 2])
        s.box(791, y, 1455, 791, y + h - 1, 1459, "white_concrete")
        s.lamp(789, y + h - 1, 1461)
        s.lamp(793, y + h - 1, 1457)
        s.box(794, y, 1460, 794, y + 1, 1461, "iron_block")  # лифт
        s.put(794, y + 1, 1460, "polished_blackstone")
        s.box(789, y, 1462, 791, y + 2, 1462, "air")
        s.put(789, y - 1, 1462, stone[0])
        s.box(789, y - 1, 1462, 791, y - 1, 1462, stone[1])
    stairwell(s, 787, 1459, "n", "e", LEVELS, 2, "stone_brick", "polished_andesite")
    s.box(791, 46, 1455, 791, 48, 1459, "white_concrete")

    def floor(y, h, west, east, sw, se, wall=(None, None, None, None), east_to=796):
        """Этаж башни: коридор и четыре помещения по сторонам."""
        n = f"{(y - 2) // 4 + 3} этаж" if y > 0 else "мезонин" if y > -8 else "приземље"
        p.room("corridor", f"коридор, {n}", (789, 1463, 791, 1468), y, h, (), stone, "white_terracotta", k=y)
        for (kind, title, sign), box, d, w in zip((west, east, sw, se), ((784, 1463, 787, 1468), (793, 1463, east_to, 1468), (784, 1470, 789, 1475), (791, 1470, east_to, 1475)),
                                                  ((788, 1465), (792, 1465), (789, 1469), (791, 1469)), wall):
            p.room(kind, f"{title}, {n}", box, y, h, [d], oak, w, sign=sign, k=y // 4 + box[0] + box[1])

    firm = [("Адвокат", "адвокат"), ("Осигурање", "страховая контора"), ("Архитекта", "архитектурное бюро"), ("Редакција", "редакция"), ("Београдска банка", "банк"),
            ("Штедионица", "сберкасса"), ("Путничка агенција", "турагентство"), ("Нотар", "нотариус"), ("Геодетски биро", "геодезическое бюро"), ("Кројач", "портной"),
            ("Извоз-увоз", "торговая контора"), ("Филмски биро", "кинобюро")]
    for i, y in enumerate(UP):
        reach = 802 if y <= EAST_TOP else 796
        if y <= 10:
            pick = [firm[(i * 4 + j) % 12] for j in range(4)]
            floor(y, 3, *[("office" if j != 3 else "meeting", t, sg) for j, (sg, t) in enumerate(pick)], east_to=reach)
        elif y <= 26:  # пятый-восьмой этажи: конторы и трёхкомнатные квартиры
            sg, t = firm[(i * 3) % 12]
            floor(y, 3, ("office", t, sg), ("living", "квартира, гостиная", f"Стан {i * 2 + 1}"), ("bedroom", "спальня", None), ("kitchen", "кухня-столовая", None), east_to=reach)
        else:  # гарсоњере
            floor(y, 3, *[("studio", f"гарсоньерка {j + 1}", f"Гарсоњера {i * 4 + j + 1}") for j in range(4)])
        if y <= NORTH_TOP:
            p.room("corridor", f"северное крыло, {y}", (792, 1439, 794, 1454), y, 3, (), stone, k=y + 1)
            s.air(792, y, 1454, 794, y + 2, 1454)
            for z0, z1, d in ((1439, 1445, 1442), (1447, 1453, 1450)):
                sg, t = firm[(i * 5 + z0) % 12]
                p.room("office" if y <= 10 else "bedroom", t + f", северное крыло, {y}" if y <= 10 else f"квартира в северном крыле, {y}, {z0}", (787, z0, 790, z1), y, 3, [(791, d)], oak, sign=sg if y <= 10 else f"Стан {y + z0 % 10}", k=y + z0)
    # магазины и мезонин-ресторан
    p.room("corridor", "вестибюль магазинов", (789, 1463, 791, 1475), -8, 4, (), stone, "white_terracotta", k=1)
    p.room("shop", "магазин одежды", (784, 1463, 787, 1470), -8, 4, [(788, 1466)], stone, sign="Max Mara", k=3)
    p.room("shop", "салон красоты", (793, 1463, 802, 1468), -8, 4, [(792, 1465)], stone, sign="Planet hair", k=1)
    p.room("shop", "универмаг", (793, 1470, 802, 1475), -8, 4, [(792, 1472)], stone, sign="Робна кућа", k=4)
    p.room("corridor", "северный пассаж", (792, 1439, 794, 1454), -8, 4, (), stone, k=3)
    s.air(792, -8, 1454, 794, -5, 1454)
    p.room("shop", "книжная лавка", (787, 1439, 790, 1445), -8, 4, [(791, 1442)], oak, sign="Књижара", k=1)
    p.room("shop", "табачная лавка", (787, 1447, 790, 1453), -8, 4, [(791, 1450)], oak, sign="Дуван", k=0)
    p.room("cafe", "ресторан на мезонине", (784, 1463, 802, 1470), -3, 4, [], ("polished_diorite", "polished_blackstone"), "red_terracotta", wood="mangrove", k=0)
    p.room("cafe", "зимний сад ресторана", (789, 1472, 802, 1475), -3, 4, [(795, 1471), (796, 1471)], ("polished_diorite", "polished_blackstone"), "green_terracotta", door="", k=1)
    p.room("corridor", "мезонин, северное крыло", (792, 1439, 794, 1454), -3, 4, (), stone, k=3)
    s.air(792, -3, 1454, 794, 0, 1454)
    p.room("kitchen", "кухня ресторана", (787, 1447, 790, 1453), -3, 4, [(791, 1450)], stone, sign="Кухиња", k=0)
    p.room("office", "контора ресторана", (787, 1439, 790, 1445), -3, 4, [(791, 1442)], oak, sign="Управа", k=0)
    # подвалы
    p.room("corridor", "первый подвал", (789, 1463, 791, 1475), -13, 4, (), "stone_bricks", k=2)
    p.room("boiler", "котельная", (793, 1463, 802, 1475), -13, 4, [(792, 1467)], "stone_bricks", sign="Котларница")
    p.room("store", "кладовые жильцов", (784, 1463, 787, 1475), -13, 4, [(788, 1467)], "stone_bricks", sign="Оставе станара", k=1)
    p.room("corridor", "второй подвал", (789, 1463, 791, 1475), -18, 4, (), "stone_bricks", k=2)
    p.room("store", "склад магазинов", (784, 1463, 787, 1475), -18, 4, [(788, 1467)], "stone_bricks", sign="Магацин", k=2)
    p.room(None, "скелет мамонта", (793, 1463, 802, 1475), -18, 4, [(792, 1467), (792, 1468)], "coarse_dirt", "brown_terracotta", door="", sign="Мамут, нађен\nу темељима 1938")
    return p


def mammoth(s):
    """Кости мамонта, который нашли в котловане."""
    y = -18
    s.mix(793, y - 1, 1463, 802, y - 1, 1475, ["coarse_dirt", "gravel", "packed_mud", "brown_terracotta"])
    s.box(797, y + 2, 1466, 797, y + 2, 1472, "bone_block", pillar_axis="z")
    for z in (1467, 1469, 1471):
        for x in (796, 798):
            s.put(x, y + 1, z, "bone_block")
    for x, z in ((796, 1466), (798, 1466), (796, 1472), (798, 1472)):
        s.box(x, y, z, x, y + 1, z, "bone_block")
    s.box(797, y + 1, 1474, 797, y + 2, 1474, "bone_block")
    s.put(797, y + 2, 1473, "bone_block")
    for x in (796, 798):
        s.put(x, y + 1, 1474, "quartz_pillar", pillar_axis="z")
        s.put(x, y + 1, 1475, "quartz_pillar", pillar_axis="z")
    for x, z in ((794, 1464), (801, 1464), (794, 1474), (801, 1474), (800, 1469)):
        s.lamp(x, y + 3, z)


def skin(s):
    """Наружный слой: светлый камень, сетка окон, тёмный козырёк над мезонином."""
    for a, b, m in volumes():
        ring = m & ~erode4(m)
        if b < -8:
            continue
        for i, k in np.argwhere(ring):
            x, z = MX + int(i), MZ + int(k)
            out = [d for d, (dx, dz) in STEP.items() if not at(m, i + dx, k + dz)]
            corner = len(out) != 1
            for y in range(a, b + 1):
                if y <= 1:  # постамент: витрины и окна ресторана
                    t = y + 8
                    show = not corner and t in (1, 2, 6, 7, 8) and (x + z) % 5 and hollow(s, x, y, z, out)
                    s.put(x, y, z, "glass_pane" if show else DARK if t < 4 else TRIM if t in (4, 9) else STONE)
                else:
                    t = (y - 2) % 4
                    pane = not corner and t in (1, 2) and window(x, z, out) and hollow(s, x, y, z, out)
                    s.put(x, y, z, "glass_pane" if pane else TRIM if t == 3 and (x + z) % 3 else STONE)


def erode4(m):
    p = np.pad(m, 1)
    return m & p[2:, 1:-1] & p[:-2, 1:-1] & p[1:-1, 2:] & p[1:-1, :-2]


def at(m, i, k):
    return 0 <= i < m.shape[0] and 0 <= k < m.shape[1] and m[i, k]


def window(x, z, out):
    """Окна по два блока через простенок."""
    return (z if out[0] in "ew" else x) % 3 != 0


def hollow(s, x, y, z, out):
    dx, dz = STEP[OPP[out[0]]]
    return s.name(x + dx, y, z + dz) == "air"


def outside(s):
    # козырёк над мезонином вокруг башни и восточного крыла, тёмный, на полтора блока
    m = volumes()[2][2]
    for i, k in np.argwhere(dilate(dilate(m)) & ~m):
        x, z = MX + int(i), MZ + int(k)
        if z >= 1461 and x <= 804:
            s.slab(x, 1, z, DARK, top=True)
    for i, k in np.argwhere(volumes()[2][2] & ~volumes()[1][2]):  # низ нависающего угла
        s.put(MX + int(i), 1, MZ + int(k), DARK)
    for x, z in ((785, 1474), (786, 1475)):
        s.lamp(x, 0, z)
    s.box(784, -8, 1475, 784, 0, 1475, "quartz_pillar")
    # вход в дом с Кнез Михаилове и входы в магазины
    s.air(786, -8, 1460, 786, -6, 1461)
    s.box(786, -9, 1460, 786, -9, 1461, "polished_andesite")
    s.doors(786, 1460, 786, 1461, -8, "w", "dark_oak_door")
    s.box(786, -6, 1460, 786, -6, 1461, "glass_pane")
    s.sign(785, -7, 1459, "w", "Палата „Албанија“\n1939")
    for z in range(1475, 1477):
        s.air(789, -8, z, 791, -6, z)
        s.box(789, -9, z, 791, -9, z, "polished_andesite")
    s.doors(790, 1476, 791, 1476, -8, "s", "dark_oak_door")
    s.box(789, -8, 1476, 789, -6, 1476, "glass_pane")
    s.box(790, -6, 1476, 791, -6, 1476, "glass_pane")
    s.sign(792, -7, 1477, "s", "Пасаж\nКнез Михаилова")
    s.air(796, -8, 1476, 797, -6, 1476)
    s.box(796, -9, 1476, 797, -9, 1476, "polished_andesite")
    s.doors(796, 1476, 797, 1476, -8, "s", "spruce_door")
    s.box(796, -6, 1476, 797, -6, 1476, "glass_pane")
    s.sign(798, -7, 1477, "s", "Робна кућа")
    s.air(795, -8, 1439, 795, -6, 1440)  # северный выход пассажа во двор
    s.box(795, -9, 1439, 795, -9, 1440, "polished_andesite")
    s.doors(795, 1439, 795, 1440, -8, "e", "spruce_door")
    for box, out in (((785, 1460, 785, 1461), "w"), ((790, 1477, 791, 1477), "s"), ((796, 1477, 797, 1477), "s"), ((796, 1439, 796, 1440), "e")):
        s.steps(*box, out, -9, "stone_brick", "stone_bricks")
        a, b, c, d = box
        for x in range(a, c + 1):
            for z in range(b, d + 1):
                if s.feet(x, z) > -8:
                    s.ground(x, z, x, z, -8, "stone_bricks")
    # ресторан: вход с лестницы
    s.air(789, -3, 1462, 791, -1, 1462)


def roofs(s):
    """Плоские крыши с парапетом, на башне выход, антенны и флагшток."""
    for y, m in ((NORTH_TOP + 3, mask(NORTH)), (EAST_TOP + 3, mask(EAST)), (45, rounded(mask(TOWER)) | mask(CORE))):
        s.paint(m & ~mask((787, 1455, 790, 1461)), MX, MZ, y, y, "light_gray_concrete")  # лестница остаётся открытой
        s.paint(m & ~erode4(m), MX, MZ, y + 1, y + 1, STONE)
        band(s, m, MX, MZ, y, TRIM, "slab")
    for a, b, c, d in ((786, 1454, 795, 1454), (786, 1462, 795, 1462), (786, 1454, 786, 1462), (795, 1454, 795, 1462)):
        s.box(a, 46, b, c, 48, d, STONE)  # надстройка над лестницей
    s.box(786, 49, 1454, 795, 49, 1462, STONE)
    s.box(791, 46, 1455, 791, 48, 1459, "white_concrete")
    s.box(792, 46, 1455, 794, 48, 1461, "iron_block")
    for x in (788, 789):
        s.door(x, 46, 1462, "s", "spruce_door", "left" if x == 788 else "right")
    s.lamp(789, 48, 1460)
    s.box(793, 50, 1457, 793, 58, 1457, "iron_bars")
    s.box(793, 59, 1457, 793, 62, 1457, "lightning_rod", facing_direction=1, powered_bit=False)
    s.box(788, 50, 1458, 788, 53, 1458, "iron_bars")
    x, z = 786, 1470  # флаг 20 октября 1944
    s.box(x, 46, z, x, 54, z, "iron_bars")
    for i, c in enumerate(("red_wool", "white_wool", "blue_wool")):
        s.box(x + 1, 52 + i, z, x + 5, 52 + i, z, c)
    s.put(x + 3, 53, z, "red_wool")
    s.sign(787, 47, 1463, "s", "20. октобар 1944", "spruce_wall_sign")
    for x, z in ((785, 1465), (795, 1465), (795, 1474), (790, 1474)):
        s.box(x, 46, z, x, 46, z, "polished_blackstone_wall")
        s.put(x, 47, z, "lantern")


def build(s):
    clear(s, 781, 1434, 803, 1480, footprint(s, *OSM))
    for a, b, m in volumes():
        s.paint(m, MX, MZ, a, b, "white_concrete")
    p = rooms(s)
    for a, b, m in volumes()[1:]:
        edge = m & ~erode4(m)
        s.paint(edge, MX, MZ, a, b, STONE)
    for a, b, m in volumes()[1:]:
        out = mask((783, 1462, 797, 1476)) & ~m
        s.paint(out, MX, MZ, a, b, "air")
    curve = rounded(mask(TOWER))  # южные комнаты не ставят мебель в срезанный скруглением угол
    for r, *_ in p.items:
        if r.y > 0:
            r.out = {(x, z) for x in range(r.x0, r.x1 + 1) for z in range(r.z0, r.z1 + 1) if z >= 1470 and x < 789 and not curve[x - MX, z - MZ]}
    p.open()
    skin(s)
    outside(s)
    roofs(s)
    mammoth(s)
    p.furnish()
    s.room("крыша", 789, 46, 1466)
