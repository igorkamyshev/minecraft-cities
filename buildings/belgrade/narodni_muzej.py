"""Народни музеј, Трг републике.

Каре 48×56 вокруг крытого атриума. Полы (ноги): подвал -4, приземље 2, первый этаж 8, второй 14, крыша 20.
Вход с Васине (восток), выход по парадной лестнице на площадь к памятнику князю Михаилу (юг).
"""
import numpy as np

from kit import Face, Plan, arcade, balustrade, band, clear, dome, footprint, hip, rect_mask, shell, spread, stairwell, statue

TITLE = "Народни музеј"
OSM = [23067279]

X0, Z0, X1, Z1 = 878, 1284, 925, 1339
LEVELS = [-4, 2, 8, 14]
WHITE, RED, BASE = "smooth_quartz", "hardened_clay", "quartz_bricks"
GREEN = "waxed_oxidized_cut_copper"


def rooms(s):
    p = Plan(s)
    oak, stone = "spruce_planks", ("polished_diorite", "polished_andesite")
    # атриум на всю высоту и галереи вокруг него
    s.box(888, 1, 1295, 915, 1, 1324, "smooth_quartz")
    s.air(892, 2, 1299, 911, 18, 1320)
    for n, y in enumerate(LEVELS[1:]):
        for box in ((888, 1295, 915, 1297), (888, 1322, 915, 1324), (888, 1298, 890, 1321), (913, 1298, 915, 1321)):
            s.air(box[0], y, box[1], box[2], y + 4, box[3])
            for x in range(box[0], box[2] + 1):
                for z in range(box[1], box[3] + 1):
                    s.put(x, y - 1, z, stone[(x + z) % 2] if n == 0 else "polished_diorite")
        rail = "iron_bars" if n else None
        for line in ((891, 1298, 912, 1298), (891, 1321, 912, 1321)):
            arcade(s, *line, y, 5, "quartz_pillar", WHITE, rail, 5, "chiseled_quartz_block")
        for x in (891, 912):
            arcade(s, x, 1298, x, 1321, y, 5, "quartz_pillar", WHITE, rail, 5, "chiseled_quartz_block")
        if n:
            s.box(891, y - 1, 1298, 912, y - 1, 1298, WHITE)
            s.box(891, y - 1, 1321, 912, y - 1, 1321, WHITE)
            s.box(891, y - 1, 1298, 891, y - 1, 1321, WHITE)
            s.box(912, y - 1, 1298, 912, y - 1, 1321, WHITE)
    # приземље
    y = 2
    p.room("hall", "вестибюль с Васине", (917, 1307, 923, 1316), y, 5, [(916, 1311), (916, 1312)], stone, "white_terracotta", door="", k=0)
    p.room("antiquities", "праистория: Винча", (917, 1286, 923, 1305), y, 5, [(916, 1296), (916, 1297)], oak, "light_gray_terracotta", door="", sign="Праисторија", k=1)
    p.room("shop", "музейная лавка", (917, 1318, 923, 1324), y, 5, [(916, 1322)], oak, "white_terracotta", door="", sign="Сувенирница", k=1)
    p.room("antiquities", "греческие и римские древности", (880, 1286, 886, 1305), y, 5, [(887, 1296), (887, 1297)], oak, "light_gray_terracotta", door="", sign="Грчка и Рим", k=4)
    p.room("gallery", "средневековье", (880, 1307, 886, 1324), y, 5, [(887, 1315), (887, 1316)], oak, "red_terracotta", door="", sign="Средњи век", k=1)
    p.room("antiquities", "лапидариум", (888, 1286, 898, 1293), y, 5, [(893, 1294)], "polished_andesite", "white_terracotta", door="", sign="Лапидаријум", k=2)
    p.room("toilets", "туалеты", (905, 1286, 909, 1293), y, 5, [(907, 1294)], "polished_diorite", "calcite", sign="Тоалет")
    p.room("office", "касса и охрана", (911, 1286, 915, 1293), y, 5, [(913, 1294)], oak, None, sign="Обезбеђење")
    p.room("cafe", "кафе музея", (880, 1326, 891, 1337), y, 5, [(889, 1325)], ("polished_diorite", "polished_blackstone"), "white_terracotta", door="", sign="Кафе", k=0)
    p.room("store", "гардероб", (912, 1326, 923, 1337), y, 5, [(914, 1325)], oak, None, sign="Гардероба", k=2)
    # первый этаж
    y = 8
    p.room("gallery", "сербская живопись XVIII века", (917, 1286, 923, 1305), y, 5, [(916, 1296), (916, 1297)], oak, "red_terracotta", door="", sign="Српско сликарство XVIII век", k=0)
    p.room("gallery", "сербская живопись XIX века", (917, 1307, 923, 1324), y, 5, [(916, 1315), (916, 1316)], oak, "green_terracotta", door="", sign="Српско сликарство XIX век", k=3)
    p.room("gallery", "югославское искусство 1918-1950", (880, 1286, 886, 1305), y, 5, [(887, 1296), (887, 1297)], oak, "light_gray_terracotta", door="", sign="Југословенско сликарство", k=4)
    p.room("gallery", "Надежда Петрович и её время", (880, 1307, 886, 1324), y, 5, [(887, 1315), (887, 1316)], oak, "cyan_terracotta", door="", sign="Надежда Петровић", k=1)
    p.room("gallery", "графика", (888, 1286, 898, 1293), y, 5, [(893, 1294)], oak, "white_terracotta", door="", sign="Цртежи и графика", k=2)
    p.room("antiquities", "скульптура", (905, 1286, 915, 1293), y, 5, [(910, 1294)], "polished_andesite", "white_terracotta", door="", sign="Скулптура", k=6)
    p.room("gallery", "зал Паи Йовановича", (880, 1326, 891, 1337), y, 5, [(889, 1325)], oak, "red_terracotta", door="", sign="Паја Јовановић", k=5)
    p.room("gallery", "зал Уроша Предича", (912, 1326, 923, 1337), y, 5, [(914, 1325)], oak, "brown_terracotta", door="", sign="Урош Предић", k=2)
    # второй этаж
    y = 14
    p.room("gallery", "итальянская коллекция", (917, 1286, 923, 1305), y, 5, [(916, 1296), (916, 1297)], oak, "blue_terracotta", door="", sign="Италијанска збирка", k=2)
    p.room("gallery", "французская коллекция", (917, 1307, 923, 1324), y, 5, [(916, 1315), (916, 1316)], oak, "light_gray_terracotta", door="", sign="Француска збирка", k=0)
    p.room("gallery", "голландцы и фламандцы", (880, 1286, 886, 1305), y, 5, [(887, 1296), (887, 1297)], oak, "green_terracotta", door="", sign="Холандска и фламанска збирка", k=1)
    p.room("gallery", "русская и японская коллекции", (880, 1307, 886, 1324), y, 5, [(887, 1315), (887, 1316)], oak, "red_terracotta", door="", sign="Руска и јапанска збирка", k=4)
    p.room("library", "библиотека", (888, 1286, 898, 1293), y, 5, [(893, 1294)], oak, None, sign="Библиотека")
    p.room("office", "кураторы", (905, 1286, 915, 1293), y, 5, [(910, 1294)], oak, None, sign="Кустоси", k=1)
    p.room("meeting", "зал заседаний", (880, 1326, 891, 1337), y, 5, [(889, 1325)], oak, "green_terracotta", sign="Сала")
    p.room("office", "кабинет директора", (912, 1326, 923, 1337), y, 5, [(914, 1325)], oak, "brown_terracotta", sign="Управник", k=0)
    # подвал: бывшее хранилище Управе фондова
    y = -4
    p.room("corridor", "подвал", (880, 1295, 923, 1297), y, 4, (), "polished_andesite")
    p.room("corridor", "подвальный коридор", (900, 1298, 903, 1330), y, 4, (), "polished_andesite")
    p.room("antiquities", "нумизматика в банковском сейфе", (880, 1299, 898, 1309), y, 4, [(899, 1304)], "polished_blackstone", "iron_block", door="iron_door", sign="Нумизматичка збирка", k=1)
    p.room("store", "запасник картин", (880, 1311, 898, 1320), y, 4, [(899, 1315)], "stone_bricks", sign="Депо слика", k=0)
    p.room("workshop", "мастерская реставраторов", (880, 1322, 898, 1330), y, 4, [(899, 1326)], "stone_bricks", sign="Рестаурација", k=1)
    p.room("antiquities", "запасник скульптуры", (905, 1299, 923, 1309), y, 4, [(904, 1304)], "stone_bricks", sign="Депо скулптура", k=5)
    p.room("boiler", "котельная", (905, 1311, 923, 1320), y, 4, [(904, 1315)], "stone_bricks", sign="Котларница")
    p.room("library", "архив", (905, 1322, 923, 1330), y, 4, [(904, 1326)], "stone_bricks", sign="Архива")
    for n, yy in enumerate(LEVELS):
        s.air(900, yy, 1294, 903, yy + 2, 1294)
    stairwell(s, 900, 1293, "n", "e", LEVELS, 2, "stone_brick", "polished_andesite")
    for yy in LEVELS:
        s.lamp(901, yy + (3 if yy < 0 else 4), 1295)
    return p


def grand_stairs(s):
    """Парадная лестница в три марша: средний вверх к площадке, два боковых обратно. Под площадкой выход на площадь."""
    s.air(893, 2, 1326, 910, 18, 1337)
    for x in range(893, 911):
        for z in range(1325, 1338):
            s.put(x, 1, z, ("polished_diorite", "polished_blackstone")[(x // 2 + z // 2) % 2])
    for y in LEVELS[1:]:  # проём из галереи
        s.air(893, y, 1325, 910, y + 4, 1325)
        s.box(893, y + 4, 1325, 910, y + 4, 1325, WHITE)
        for x in (898, 905):
            s.box(x, y, 1325, x, y + 4, 1325, "quartz_pillar")
    for y in LEVELS[1:3]:
        for i in range(3):
            for x in [*range(899, 905)]:
                s.stair(x, y + i, 1326 + i, "s", WHITE)
                if i or y > 2:
                    s.stair(x, y + i - 1, 1326 + i, "n", WHITE, flip=True)

            for x in (893, 894, 895, 908, 909, 910):
                s.stair(x, y + 5 - i, 1326 + i, "n", WHITE)
                s.stair(x, y + 4 - i, 1326 + i, "s", WHITE, flip=True)
        s.box(893, y + 2, 1329, 910, y + 2, 1331, WHITE)
        s.box(896, y + 3, 1331, 907, y + 3, 1331, "iron_bars")
        for x in (896, 907):  # перила вдоль боковых маршей
            s.put(x, y + 3, 1329, "iron_bars")
    for y in LEVELS[2:]:  # край галереи над пустотой
        for x in (896, 897, 906, 907):
            s.put(x, y, 1325, "iron_bars")
    s.box(899, 14, 1325, 904, 14, 1325, "iron_bars")
    for x in (896, 907):
        s.box(x, 2, 1331, x, 3, 1331, "quartz_pillar")
        statue(s, x, 2, 1334)
    for x in (898, 905):
        s.lamp(x, 18, 1334, 6)
        s.lamp(x, 18, 1328, 2)
    for x in (894, 909):
        s.lamp(x, 3, 1330)
        s.lamp(x, 9, 1330)
    for x in (901, 902):
        s.lamp(x, 3, 1330)
        s.lamp(x, 9, 1330)


def atrium(s):
    """Атриум: ряды кресел перед кафедрой, кариатиды, стеклянная крыша."""
    for x in range(892, 912):
        for z in range(1299, 1321):
            s.put(x, 1, z, "smooth_quartz" if (x + z) % 2 else "polished_diorite")
            beam = (x - 892) % 5 == 2 or (z - 1299) % 5 == 3
            s.put(x, 19, z, WHITE if beam else "glass")
    for z in range(1305, 1318, 2):  # кресла лицом к северу
        for x in [*range(894, 900), *range(904, 910)]:
            s.stair(x, 2, z, "s", "mangrove")
    s.slabs(896, 1300, 907, 1301, 2, WHITE)
    s.lectern(902, 2, 1302, "s")
    for x, z in ((892, 1299), (911, 1299), (892, 1320), (911, 1320)):
        statue(s, x, 2, z, "chiseled_quartz_block", "quartz_pillar")
    for x, z in ((899, 1306), (904, 1306), (899, 1312), (904, 1312)):
        s.lamp(x, 18, 1307 if z == 1306 else 1312, 8)
    for y in LEVELS[1:]:
        for x in (889, 914):
            for z in (1296, 1302, 1308, 1314, 1323):
                s.lamp(x, y + 4, z)
        for x in (894, 909):
            for z in (1296, 1323):
                s.lamp(x, y + 4, z)


def wall(s, f, n, bays, bumps, lows, gate=()):
    """Одна стена: рустованный низ, терракотовые этажи с белыми наличниками, карниз. bumps это выступы (u0, u1), gate окна, вместо которых внизу двери."""
    f.box(0, 2, n - 1, 6, BASE)
    f.box(0, 7, n - 1, 7, WHITE)
    f.box(0, 8, n - 1, 18, RED)
    f.box(0, 13, n - 1, 13, WHITE)
    f.box(0, 19, n - 1, 19, WHITE)
    for a, b in bumps:
        f.box(a, lows, b, 1, "polished_andesite", v=1)
        f.box(a, 2, b, 6, BASE, v=1)
        f.box(a, 8, b, 18, RED, v=1)
        for y in (7, 13, 19):
            f.box(a, y, b, y, WHITE, v=1)
        for u in (a, b):
            f.box(u, 8, u, 18, WHITE, v=1)
    inside = [(u, any(a <= u <= b for a, b in bumps)) for u in bays]
    for u, out in inside:
        v = int(out)
        if u not in gate:
            f.window(u, 3, 2, 3, WHITE, arch=True, v=v)
        f.window(u, 9, 2, 3, WHITE, head="gable", v=v, wide=0)
        f.window(u, 15, 2, 3, WHITE, arch=True, v=v)
        if v and n == 48 and 16 <= u <= 30:  # полуколонны на главном ризалите
            for c in (u - 1, u + 2):
                f.column(c, 8, 12, "quartz_pillar", "chiseled_quartz_block", v=1)
                f.column(c, 14, 18, "quartz_pillar", "chiseled_quartz_block", v=1)


def facades(s):
    south, east = Face(s, "s", Z1, X0), Face(s, "e", X1, Z1)
    north, west = Face(s, "n", Z0, X1), Face(s, "w", X0, Z0)
    sides, long = [(0, 11), (36, 47)], [(0, 11), (21, 34), (44, 55)]
    wall(s, south, 48, [3, 7, 13, 18, 23, 28, 33, 39, 43], [*sides, (16, 31)], -3, (23,))
    wall(s, north, 48, spread(48, 5, 2), sides, -1)
    wall(s, east, 56, [3, 7, 13, 17, 23, 27, 31, 37, 41, 47, 51], long, -2, (27,))
    wall(s, west, 56, [3, 7, 13, 17, 23, 27, 31, 37, 41, 47, 51], long, -5)
    # вход с Васине
    for u in (26, 29):
        east.column(u, 2, 6, "quartz_pillar", "chiseled_quartz_block", v=2)
    east.box(25, 7, 30, 7, WHITE, v=2)
    east.box(27, 2, 28, 5, "air", v=1, v1=-1)
    east.box(27, 5, 28, 5, "glass_pane", v=0)
    x, z = X1, Z1 - 27
    s.box(x - 1, 1, z - 1, x + 2, 1, z, "polished_andesite")
    s.box(x + 2, 1, z - 2, x + 2, 1, z + 1, "polished_andesite")
    s.steps(x + 3, z - 2, x + 3, z + 1, "e", 1, "stone_brick", "stone_bricks")
    s.doors(x, z, x, z - 1, 2, "e", "spruce_door")
    s.box(x, 4, z - 1, x, 4, z, WHITE)
    east.sign(26, 4, "Народни музеј\nВасина / Трг републике 1а", v=3)
    # выход на площадь: портик в три пролёта и балкон над ним
    for u in (17, 21, 26, 30):
        south.column(u, 2, 6, "quartz_pillar", "chiseled_quartz_block", v=3)
        south.column(u + (1 if u < 24 else -1), 2, 6, "quartz_pillar", "chiseled_quartz_block", v=3)
    south.box(16, 1, 31, 1, "polished_andesite", v=2, v1=3)
    for d in (2, 3):
        south.box(16, 7, 31, 7, WHITE, v=d)
    for v0 in (2, 3):
        south.box(16, 8, 16, 8, "iron_bars", v=v0)
        south.box(31, 8, 31, 8, "iron_bars", v=v0)
    south.box(16, 8, 31, 8, "iron_bars", v=3)
    south.box(23, 2, 24, 5, "air", v=1, v1=-1)
    south.box(22, 1, 25, 1, "polished_andesite", v=1, v1=-1)
    a, b = south.at(23)
    s.doors(a, b, a + 1, b, 2, "s", "spruce_door")
    s.box(a, 4, b, a + 1, 4, b, WHITE)
    s.box(a, 5, b, a + 1, 5, b, "glass_pane")
    s.steps(896, Z1 + 4, 907, Z1 + 4, "s", 1, "stone_brick", "stone_bricks")
    south.sign(22, 4, "Народни музеј\nизлаз", v=2)
    s.lamp(901, 6, Z1 + 2)
    s.lamp(902, 6, Z1 + 2)
    # большое витражное окно парадной лестницы
    south.box(20, 9, 27, 18, "air", v=2, v1=-1)
    south.box(19, 18, 28, 18, WHITE, v=1, v1=-1)
    for u in range(20, 28):
        for y in range(9, 18):
            south.put(u, y, WHITE if u in (22, 25) else ("light_blue_stained_glass", "yellow_stained_glass", "glass", "red_stained_glass")[(u * 3 + y * 5) % 4], v=0)
    south.box(20, 8, 27, 8, WHITE, v=1)


def roof(s):
    m = rect_mask((X1 - X0 + 5, Z1 - Z0 + 5), X0 - 2, Z0 - 2, (X0, Z0, X1, Z1))
    for box in ((X0, Z1 + 1, X0 + 11, Z1 + 1), (X1 - 11, Z1 + 1, X1, Z1 + 1), (894, Z1 + 1, 909, Z1 + 1)):
        m |= rect_mask(m.shape, X0 - 2, Z0 - 2, box)
    band(s, m, X0 - 2, Z0 - 2, 19, WHITE)
    balustrade(s, m, X0 - 2, Z0 - 2, 20, WHITE, "diorite_wall", 4)
    ring = rect_mask(m.shape, X0 - 2, Z0 - 2, (X0 + 2, Z0 + 2, X1 - 2, Z1 - 2)) & ~rect_mask(m.shape, X0 - 2, Z0 - 2, (890, 1297, 913, 1322))
    hip(s, ring, X0 - 2, Z0 - 2, 20, "deepslate_tile", 0.5, 2, "deepslate_tiles")
    for x in range(891, 913):  # фонарь над атриумом
        for z in range(1298, 1322):
            h = min(x - 891, 912 - x, z - 1298, 1321 - z)
            if h < 4:
                s.put(x, 20 + h, z, WHITE if h == 0 else "glass")
            elif h == 4:
                s.box(x, 23, z, x, 23, z, WHITE)
            else:
                s.put(x, 23, z, "glass")
    # купола: большой над лестницей и два по углам главного фасада
    for cx, cz, r, y, dh in ((901.5, 1332.5, 7.5, 20, 9), (883.5, 1334.5, 5.5, 20, 6), (919.5, 1334.5, 5.5, 20, 6)):
        a, b, c, d = int(cx - r + 0.5), int(cz - r + 0.5), int(cx + r - 0.5) + 1, int(cz + r - 0.5) + 1
        a, b, c, d = round(cx - r), round(cz - r), round(cx + r), round(cz + r)
        tall = 4 if r > 7 else 2
        s.box(a, y, b, c, y + tall, d, WHITE)
        s.box(a + 1, y + tall + 1, b + 1, c - 1, y + tall + 1, d - 1, WHITE)
        for t in range(a + 2, c - 1, 3):  # круглые оконца в барабане
            for z in (b, d):
                s.put(t, y + tall - 1, z, "light_blue_stained_glass")
        for t in range(b + 2, d - 1, 3):
            for x in (a, c):
                s.put(x, y + tall - 1, t, "light_blue_stained_glass")
        q = np.ones((c - a + 3, d - b + 3), bool)
        q[[0, -1]] = q[:, [0, -1]] = False
        band(s, q, a - 1, b - 1, y + tall, WHITE)
        dome(s, cx, cz, r - 0.3, y + tall + 1, dh, GREEN, 3.0)
        for x in (int(cx), int(cx) + 1):
            for z in (int(cz), int(cz) + 1):
                s.put(x, y + tall + 1 + dh, z, WHITE)
                s.put(x, y + tall + 2 + dh, z, "gold_block" if r > 7 else GREEN)
        s.box(int(cx), y + tall + 3 + dh, int(cz), int(cx), y + tall + 5 + dh, int(cz), "lightning_rod", facing_direction=1, powered_bit=False)
    for x in (900, 903):  # часы на аттике главного фасада
        s.put(x, 22, Z1 + 1, WHITE)
    s.box(899, 20, Z1 + 1, 904, 23, Z1 + 1, WHITE)
    s.box(901, 21, Z1 + 1, 902, 22, Z1 + 1, "white_concrete")
    s.box(900, 24, Z1 + 1, 903, 24, Z1 + 1, WHITE)


def build(s):
    clear(s, 875, 1281, 930, 1347, footprint(s, *OSM))
    m = rect_mask((X1 - X0 + 1, Z1 - Z0 + 1), X0, Z0, (X0, Z0, X1, Z1))
    shell(s, m, X0, Z0, -7, 19, "white_concrete", None)
    s.box(X0, -7, Z0, X1, 1, Z0, "polished_andesite")
    s.box(X0, -7, Z1, X1, 1, Z1, "polished_andesite")
    s.box(X0, -7, Z0, X0, 1, Z1, "polished_andesite")
    s.box(X1, -7, Z0, X1, 1, Z1, "polished_andesite")
    p = rooms(s)
    grand_stairs(s)
    atrium(s)
    p.open()
    facades(s)
    roof(s)
    p.furnish()
    s.room("атриум", 901, 2, 1310)
    s.room("парадная лестница, площадка", 901, 5, 1330)
    s.room("галерея первого этажа", 889, 8, 1310)
    s.room("галерея второго этажа", 914, 14, 1310)
    s.room("портик на площадь", 899, 2, 1341)
