"""Народно позориште, Француска 3.

С запада на восток: фасад с двумя башнями (x 942-955), зал с тремя балконами (956-983), сцена с колосниками
(984-1009), новое рабочее здание со сценой «Раша Плаовић» (1010-1053). Ось z = 1371,5.
Полы (ноги): подвал -6, партер 0…-2, балконы и фойе 6, 11 и 16.
"""
import math

from kit import Face, Plan, band, balustrade, clear, footprint, hip, rect_mask, shell, spread, stairwell

TITLE = "Народно позориште"
OSM = [39701812]

LEVELS = [-6, 0, 6, 11, 16]
STONE, TRIM, RUST, RED, GOLD = "smooth_sandstone", "smooth_quartz", "cut_sandstone", "red_wool", "gold_block"
COPPER = "waxed_weathered_cut_copper"
MX, MZ = 938, 1352  # угол масок
SHAPE = (120, 44)
FRONT, HALL, STAGE, WORK = (942, 1356, 955, 1387), (956, 1360, 983, 1383), (984, 1360, 1009, 1383), (1010, 1360, 1053, 1389)


def mask(*boxes):
    return rect_mask(SHAPE, MX, MZ, *boxes)


def front_rooms(s, p):
    marble = ("polished_diorite", "brown_terracotta")
    p.room("hall", "вестибюль", (944, 1363, 953, 1380), 0, 5, [(954, 1371), (954, 1372)], marble, "white_terracotta", door="spruce_door", k=0)
    p.room("corridor", "гардероб", (944, 1363, 953, 1380), -6, 5, (), "polished_andesite", k=0)
    r = p.room("hall", "фойе первого балкона", (944, 1363, 953, 1380), 6, 4, [(954, 1371), (954, 1372)], marble, "white_terracotta", door="spruce_door", k=0)
    p.room("hall", "верхнее фойе", (945, 1363, 953, 1380), 11, 8, [(954, 1371), (954, 1372)], marble, "white_terracotta", door="spruce_door")
    # галерея третьего яруса над верхним фойе
    s.box(951, 15, 1363, 953, 15, 1380, TRIM)
    s.box(951, 16, 1363, 951, 16, 1380, "iron_bars")
    s.air(954, 16, 1371, 955, 17, 1372)
    for z in (1371, 1372):
        s.door(954, 16, z, "w", "spruce_door", "left" if z == 1371 else "right")
    for z in range(1365, 1380, 4):
        s.lamp(948, 18, z, 3)
        s.lamp(952, 14, z)
        s.lamp(952, 18, z)
    for z0, side in ((1358, "s"), (1385, "n")):  # лестницы в башнях
        s.air(944, -6, min(z0, z0 + (3 if side == "s" else -3)), 953, -2, max(z0, z0 + (3 if side == "s" else -3)))
        a, b = (1358, 1361) if side == "s" else (1382, 1385)
        for y in LEVELS:
            s.air(949, y, a, 953, y + 3, b)
            s.box(949, y - 1, a, 953, y - 1, b, "polished_diorite")
        stairwell(s, 948, z0, "w", side, LEVELS, 2, "smooth_quartz", "polished_diorite")
        door = 1362 if side == "s" else 1381
        for y in LEVELS:
            s.air(951, y, door, 952, y + 2, door)
            s.hang(951, y, a + 1)
    return r


def seat(s, x, y, z, back):
    s.stair(x, y, z, back, "mangrove")


def auditorium(s):
    """Зал: партер уступами, оркестровая яма, три балкона подковой, плафон и люстра."""
    s.air(956, 0, 1362, 982, 20, 1381)
    for x0, x1, f in ((956, 964, 0), (965, 971, -1), (972, 978, -2)):
        s.air(x0, f, 1362, x1, 0, 1381)
        for x in range(x0, x1 + 1):
            for z in range(1362, 1382):
                s.put(x, f - 1, z, "red_wool" if z in (1371, 1372) else "dark_oak_planks")
        for x in range(x0 + (2 if x0 == 956 else 1), x1 + 1, 2):
            for z in range(1364, 1380):
                if z not in (1371, 1372) and x < 978:
                    seat(s, x, f, z, "w")
    for x, y in ((965, -1), (972, -2)):
        for z in (1362, 1363, 1371, 1372, 1380, 1381):
            s.stair(x, y, z, "w", "dark_oak")
    # стены: белое с золотом и красные панели
    for z in (1361, 1382):
        for x in range(956, 984):
            for y in range(-2, 21):
                s.put(x, y, z, TRIM if x % 5 == 1 or y in (4, 5, 9, 10, 14, 15, 20) else RED)
            s.put(x, 20, z, GOLD)
    for z in range(1362, 1382):
        for y in range(5, 21):
            if s.name(955, y, z) != "air":
                s.put(955, y, z, TRIM if z % 4 == 0 or y in (5, 10, 15, 20) else RED)
    # балконы
    for y in LEVELS[2:]:
        for x in range(956, 983):
            for z in range(1362, 1382):
                back, side = x <= 960, z <= 1364 or z >= 1379
                if not (back or side):
                    continue
                s.put(x, y - 1, z, "dark_oak_planks")
                edge = (x == 960 and 1364 <= z <= 1379) or (z in (1364, 1379) and x >= 960)
                if edge:
                    s.put(x, y - 1, z, GOLD if (x + z) % 4 == 0 else TRIM)
                    s.put(x, y, z, RED)
                elif back and x in (957, 959) and 1365 <= z <= 1378 and z not in (1371, 1372):
                    seat(s, x, y, z, "w")
                elif x > 961 and z in (1363, 1380) and x < 982 and x % 5:
                    seat(s, x, y, z, "n" if z == 1363 else "s")
        for x in (963, 969, 975, 980):
            for z in (1363, 1380):
                s.lamp(x, y - 2, z)
        for z in (1365, 1371, 1378):
            s.lamp(958, y - 2, z)
    for x in (958, 963, 969, 975, 980):
        for z in (1362, 1381):
            s.lamp(x, 20, z)
    # плафон Колесникова и люстра
    for x in range(956, 983):
        for z in range(1362, 1382):
            d = math.hypot((x - 969) / 1.3, z - 1371.5)
            s.put(x, 21, z, GOLD if 8 <= d < 9 else ("light_blue_terracotta", "green_terracotta", "cyan_terracotta", "lime_terracotta")[(int(d * 1.7) + int(math.atan2(z - 1371.5, x - 969) * 4)) % 4] if d < 8 else TRIM)
    for x, z in ((969, 1371), (969, 1372), (968, 1371), (968, 1372)):
        s.box(x, 19, z, x, 20, z, "iron_chain")
        s.put(x, 18, z, GOLD)
        s.put(x, 17, z, "lantern", hanging=True)
    for x in range(966, 972):
        for z in range(1369, 1375):
            if s.name(x, 18, z) == "air":
                s.put(x, 18, z, "glass" if (x + z) % 2 else GOLD)
                if (x + z) % 2 == 0:
                    s.put(x, 17, z, "lantern", hanging=True)
    # оркестровая яма
    s.air(979, -6, 1362, 982, -1, 1381)
    s.box(978, -6, 1362, 978, -3, 1381, "dark_oak_planks")
    s.box(979, -7, 1362, 982, -7, 1381, "spruce_planks")
    s.box(978, -2, 1362, 978, -2, 1381, "dark_oak_fence")
    for z in range(1364, 1380, 2):
        seat(s, 981 if z % 4 else 980, -6, z, "e")
        if z % 4 == 0:
            s.lectern(979, -6, z, "e")
    for z in (1365, 1371, 1378):
        s.put(982, -6, z + 1, "lantern")
    for y in LEVELS[2:]:  # край бокового яруса у портала
        for z in (1362, 1363, 1380, 1381):
            s.put(982, y, z, RED)
    s.box(979, -1, 1362, 982, -1, 1363, "dark_oak_planks")
    s.box(979, -1, 1380, 982, -1, 1381, "dark_oak_planks")


def stage(s):
    """Сцена: портал с занавесом, поворотный круг, кулисы, задник; под ней трюм."""
    s.air(985, 0, 1362, 1007, 26, 1381)
    s.box(983, -1, 1362, 984, 21, 1381, TRIM)
    s.air(983, 0, 1365, 984, 10, 1378)
    s.box(982, -1, 1364, 1007, -1, 1379, "spruce_planks")
    s.box(985, -1, 1362, 1007, -1, 1381, "spruce_planks")
    for x in range(985, 1008):
        for z in range(1362, 1382):
            d = math.hypot(x - 996, z - 1371.5)
            if d < 7.6:
                s.put(x, -1, z, "dark_oak_planks" if d < 6.6 else "stripped_oak_log")
    for y in range(0, 12):  # золочёный портал
        for z in (1364, 1379):
            s.put(983, y, z, GOLD if y % 2 else TRIM)
    s.box(983, 11, 1364, 983, 11, 1379, GOLD)
    s.box(983, 13, 1370, 983, 15, 1373, GOLD)
    s.box(983, 14, 1371, 983, 14, 1372, "red_concrete")
    for z in (1365, 1366, 1377, 1378):  # раздвинутый занавес
        s.box(984, 0, z, 984, 10, z, RED)
    s.box(984, 9, 1365, 984, 10, 1378, RED)
    for x in (988, 993, 998, 1003):  # кулисы и падуги
        for a, b in ((1362, 1364), (1379, 1381)):
            if x != 998:
                s.box(x, 1 if x == 1003 else 0, a, x, 12, b, "black_wool")
        s.box(x, 13, 1362, x, 14, 1381, "black_wool")
    for x in (986, 991, 996, 1001):  # софиты
        for z in range(1366, 1378, 4):
            s.lamp(x, 26, z, 18)
    for z in range(1363, 1381):  # задник: горы, река и закат
        hill = 3 + round(2 * math.sin(z / 2.3) + 1.2 * math.sin(z / 1.1))
        for y in range(0, 12):
            s.put(1006, y, z, "blue_wool" if y == 0 else "green_wool" if y <= hill else "orange_wool" if y <= hill + 2 else "yellow_wool" if y <= hill + 3 else "light_blue_wool")
    s.air(1006, 0, 1362, 1007, 3, 1362)
    # декорация: терраса с балюстрадой и столом
    for z in (1368, 1369, 1374, 1375):
        s.put(999, 0, z, "diorite_wall")
    s.slab(996, 0, 1371, "dark_oak", top=True)
    s.put(996, 1, 1371, "candle", candles=3, lit=True)
    s.stair(995, 0, 1371, "w", "dark_oak")
    s.stair(997, 0, 1371, "e", "dark_oak")
    # трюм
    s.air(984, -6, 1362, 1007, -2, 1381)
    s.box(984, -7, 1362, 1007, -7, 1381, "stone_bricks")
    for k in range(8):
        a = k * math.pi / 4
        x, z = round(996 + 6 * math.cos(a)), round(1371.5 + 6 * math.sin(a))
        s.box(x, -6, z, x, -2, z, "iron_block")
    s.box(995, -6, 1371, 996, -2, 1372, "polished_blackstone")
    for x in (987, 992, 1000, 1005):
        for z in (1364, 1371, 1379):
            s.lamp(x, -2, z)
    s.air(983, -6, 1368, 983, -4, 1369)  # из ямы в трюм
    for side in (1362, 1381):  # служебные двери на сцену и в рабочее здание
        pass
    for y in (0, -6):
        s.air(1008, y, 1374, 1011, y + 2, 1375)
        s.box(1008, y - 1, 1374, 1011, y - 1, 1375, "polished_andesite")
        s.doors(1008, 1374, 1008, 1375, y, "w", "spruce_door")
    s.air(1006, 0, 1379, 1007, 3, 1381)
    s.air(1007, 0, 1362, 1007, 11, 1381)


def corridor_under(s):
    """Подвальный коридор под залом: из гардероба мимо ямы в трюм."""
    s.air(954, -6, 1379, 978, -4, 1381)
    s.box(954, -7, 1379, 978, -7, 1381, "polished_andesite")
    for x in range(957, 978, 5):
        s.lamp(x, -4, 1380)
    s.air(978, -6, 1379, 979, -4, 1381)


def work_rooms(s, p):
    """Рабочее здание: коридор по оси, комнаты по сторонам, лестница у сцены."""
    n, d = (1362, 1371), (1377, 1387)
    for y, h in zip(LEVELS, (5, 5, 4, 4, 4)):
        p.room("corridor", f"рабочее здание, коридор {LEVELS.index(y) - 1}", (1012, 1373, 1051, 1375), y, h, (), "polished_andesite", "white_terracotta", k=1)
        s.air(1012, y, 1376, 1015, y + 2, 1376)
    def north(kind, title, x0, x1, y, h, sign, **kw):
        p.room(kind, title, (x0, n[0], x1, n[1]), y, h, [(x0 + 2, 1372)], kw.pop("floor", "spruce_planks"), kw.pop("wall", None), sign=sign, **kw)
    def south(kind, title, x0, x1, y, h, sign, **kw):
        p.room(kind, title, (x0, d[0], x1, d[1]), y, h, [(x0 + 2, 1376)], kw.pop("floor", "spruce_planks"), kw.pop("wall", None), sign=sign, **kw)
    north("workshop", "мастерская декораций", 1012, 1022, -6, 5, "Сликарница", floor="stone_bricks", k=0)
    north("dressing", "костюмерная", 1024, 1034, -6, 5, "Гардероб костима", k=0)
    p.room("cafe", "фойе сцены «Раша Плаовић»", (1036, 1362, 1051, 1371), -6, 5, [(1043, 1372), (1044, 1372)], ("polished_diorite", "polished_blackstone"), "red_terracotta", door="", sign="Сцена „Раша Плаовић“", k=1)
    for i, x in enumerate((1012, 1022, 1032, 1042)):
        north("dressing", f"гримёрная {i + 1}", x, x + 8 + (x == 1042), 0, 5, f"Гардероба {i + 1}", k=i)
    north(None, "балетный зал", 1012, 1030, 6, 4, "Балетска сала", floor="birch_planks", wall="white_terracotta")
    north("meeting", "репетиционный зал оркестра", 1032, 1051, 6, 4, "Оркестарска сала")
    south("meeting", "репетиционный зал драмы", 1018, 1033, 6, 4, "Проба драме")
    south("office", "дирекция", 1035, 1051, 6, 4, "Управа", k=1)
    north("library", "нотная библиотека", 1012, 1030, 11, 4, "Нотна библиотека")
    north("cafe", "буфет артистов", 1032, 1051, 11, 4, "Бифе", k=2)
    south("dressing", "мастерская париков", 1018, 1033, 11, 4, "Власуљарница", k=2)
    south("workshop", "швейная мастерская", 1035, 1051, 11, 4, "Кројачница", k=1)
    north("gallery", "музей театра", 1012, 1030, 16, 4, "Музеј Народног позоришта", wall="red_terracotta", k=1)
    north("library", "архив афиш", 1032, 1051, 16, 4, "Архива")
    south("office", "художники-постановщики", 1018, 1033, 16, 4, "Сценографи", k=2)
    south("office", "осветители и звук", 1035, 1051, 16, 4, "Светло и тон", k=3)
    stairwell(s, 1012, 1377, "s", "e", LEVELS, 2, "stone_brick", "polished_andesite")


def black_box(s):
    """Сцена «Раша Плаовић»: чёрный зал без балконов, ряды амфитеатром."""
    s.air(1018, -6, 1377, 1051, 3, 1387)
    s.box(1017, -6, 1377, 1017, 3, 1387, "black_concrete")
    s.box(1018, -7, 1377, 1051, -7, 1387, "dark_oak_planks")
    s.box(1018, 4, 1377, 1051, 4, 1387, "black_concrete")
    for z in (1376, 1388):
        s.box(1018, -6, z, 1051, 3, z, "black_concrete")
    s.box(1052, -6, 1377, 1052, 3, 1387, "black_concrete")
    s.box(1018, -6, 1377, 1025, -6, 1387, "dark_oak_planks")
    for z in (1378, 1386):
        s.stair(1026, -6, z, "w", "dark_oak")
    s.box(1019, -5, 1378, 1019, 1, 1386, "black_wool")
    s.box(1025, -5, 1377, 1025, 1, 1377, RED)
    s.box(1025, -5, 1387, 1025, 1, 1387, RED)
    s.slab(1022, -5, 1382, "dark_oak", top=True)
    s.put(1022, -4, 1382, "candle", candles=3, lit=True)
    s.stair(1021, -5, 1382, "w", "dark_oak")
    for i, x in enumerate(range(1031, 1048, 3)):  # ряды поднимаются на блок каждые три клетки
        y = -6 + i
        s.box(x, -6, 1377, 1051, y, 1387, "dark_oak_planks")
        for z in (1381, 1382, 1383):
            s.stair(x, y, z, "e", "dark_oak")
        for z in (*range(1378, 1381), *range(1384, 1387)):
            seat(s, x + 1, y + 1, z, "e")
    for x in (1022, 1029, 1036, 1043, 1049):
        for z in (1379, 1385):
            s.lamp(x, 3, z, 2 if x < 1036 else 0)
    for x in (1028, 1029):  # вход из коридора
        s.air(x, -6, 1376, x, -5, 1376)
    s.doors(1028, 1376, 1029, 1376, -6, "n", "crimson_door")
    s.sign(1030, -5, 1375, "n", "Сцена\n„Раша Плаовић“\nулаз", "spruce_wall_sign")


def west_front(s):
    """Главный фасад: башни, портик в пять пролётов, окна фойе, лоджия с колоннами, балюстрада."""
    f = Face(s, "w", 942, 1356)
    f.box(0, 0, 31, 5, RUST)
    f.box(0, 6, 31, 20, STONE)
    for a, b in ((0, 7), (24, 31)):
        f.box(a, -6, b, -1, "polished_andesite", v=1)
        f.box(a, 0, b, 5, RUST, v=1)
        f.box(a, 6, b, 22, STONE, v=1)
        for y in (5, 10, 20):
            f.box(a, y, b, y, TRIM, v=1)
        for u in (a, b):
            f.box(u, 6, u, 19, TRIM, v=1)
        f.window(a + 3, 1, 2, 3, TRIM, v=1, arch=True)
        f.window(a + 3, 7, 2, 2, TRIM, v=1, head="gable")
        f.window(a + 3, 12, 2, 6, TRIM, v=1, arch=True, head="flat")
    pillars = (8, 11, 14, 17, 20, 23)
    for u in pillars[:-1]:
        f.window(u + 1, 7, 2, 3, TRIM, head="flat", wide=0)
    # лоджия
    f.box(8, 11, 23, 18, "air", v=0, v1=-1)
    f.box(8, 11, 23, 18, STONE, v=-2)
    f.box(8, 10, 23, 10, TRIM, v=0, v1=-1)
    for u in pillars[:-1]:
        f.box(u + 1, 12, u + 2, 16, "glass_pane", v=-2)
        f.stair(u + 1, 16, "l", TRIM, v=-2, flip=True)
        f.stair(u + 2, 16, "r", TRIM, v=-2, flip=True)
    f.box(8, 11, 23, 11, "diorite_wall", v=0)
    for u in pillars:
        f.column(u, 11, 18, "quartz_pillar", "chiseled_quartz_block", v=0)
    f.box(8, 19, 23, 20, TRIM)
    # портик
    for d in (1, 2, 3):
        f.box(8, -5, 23, -1, "polished_andesite", v=d)
        f.box(8, 5, 23, 5, TRIM, v=d)
        f.box(8, 0, 23, 4, "air", v=d)
    f.box(8, 6, 23, 6, "iron_bars", v=3)
    for u in pillars:
        f.box(u, 0, u, 4, RUST, v=3)
        f.box(u, 4, u, 4, TRIM, v=3)
    f.box(8, -1, 23, -1, "polished_diorite", v=1, v1=3)
    for u in pillars[1:4]:  # три двустворчатые двери
        f.box(u + 1, 0, u + 2, 3, "air", v=0, v1=-1)
        f.box(u + 1, 2, u + 2, 3, "glass_pane", v=0)
        (a, b), (c, d) = f.at(u + 1), f.at(u + 2)
        s.doors(a, b, c, d, 0, "w", "dark_oak_door")
        s.box(a + 1, -1, b, a + 1, -1, d, "polished_diorite")
    for u in (pillars[0], pillars[4]):
        f.window(u + 1, 1, 2, 3, TRIM, arch=True, sill=False)
    for u in (9, 15, 21):
        s.lamp(*[f.at(u, 2)[0], 4, f.at(u, 2)[1]])
    s.steps(938, 1364, 938, 1379, "w", -1, "stone_brick", "stone_bricks")
    f.sign(14, 3, "Народно\nпозориште\n1869", v=1)
    f.sign(11, 3, "Благајна\n10-20", v=1)
    for u, text in ((12, "НАРОДНО"), (18, "ПОЗОРИШТЕ")):
        f.sign(u, 19, text, v=1, wood="birch_wall_sign", color=0xFF5A3A10)


def old_sides(s):
    """Боковые стены старого дома. Окна зала заложены, за стеклом красная обивка."""
    for side, line, start, n in (("n", 1360, 1009, 54), ("s", 1383, 956, 54), ("n", 1356, 955, 14), ("s", 1387, 942, 14)):
        f = Face(s, side, line, start)
        f.box(0, 0, n - 1, 5, RUST)
        f.box(0, 6, n - 1, 21, STONE)
        f.box(0, -7, n - 1, -1, "polished_andesite")
        for y in (5, 10, 20):
            f.box(0, y, n - 1, y, TRIM)
        for u in spread(n, 5, 2) if n > 20 else (3, 9):
            f.window(u, 1, 2, 3, TRIM, arch=True, walls=1, blind=RED)
            f.window(u, 7, 2, 2, TRIM, head="gable", wide=0, walls=1, blind=RED)
            f.window(u, 12, 2, 6, TRIM, arch=True, walls=1, blind=RED)
        if n > 20:
            a = 0 if side == "n" else 28  # колосники
            f.box(a, 21, a + 25, 27, STONE)
            for u in spread(26, 5, 2):
                f.window(a + u, 23, 2, 2, TRIM, sill=False, walls=1, blind="gray_wool")


def new_sides(s):
    """Рабочее здание: стекло и металл."""
    for side, line, start, n in (("n", 1360, 1053, 44), ("s", 1389, 1010, 44), ("e", 1053, 1389, 30)):
        f = Face(s, side, line, start)
        f.box(0, -7, n - 1, -1, "polished_andesite")
        for y, h in zip(LEVELS, (5, 5, 4, 4, 4)):
            f.box(0, y - 1, n - 1, y - 1, "iron_block")
            for u in range(n):
                rib = u % 4 == 1 or u in (0, n - 1)
                f.box(u, y, u, y + h - 1, "light_gray_concrete" if rib or y == -6 and side != "e" else "light_blue_stained_glass", v=0)
        f.box(0, 20, n - 1, 20, "iron_block")
    # стекло снаружи, за ним открываем комнаты
    for x in range(1012, 1052):
        for y, h in zip(LEVELS[1:], (5, 4, 4, 4)):
            for z, zin in ((1361, 1362), (1388, 1387)):
                if (x - 1012) % 4 not in (0,) and s.name(x, y + 1, zin) == "air" and not (y == 0 and z == 1388 and x > 1016):
                    s.air(x, y + 1, z, x, y + h - 2, z)
    e = Face(s, "e", 1053, 1389)
    for y, h in zip(LEVELS, (5, 5, 4, 4, 4)):
        for z in range(1362, 1388):
            if s.name(1051, y + 1, z) == "air" and (y > 0 or z < 1376):
                s.air(1052, y + 1, z, 1052, y + h - 2, z)
    # вход на малую сцену с улицы Браће Југовића
    s.air(1052, -6, 1366, 1054, -4, 1367)
    s.box(1052, -7, 1366, 1053, -7, 1367, "polished_andesite")
    s.doors(1053, 1367, 1053, 1366, -6, "e", "spruce_door")
    s.box(1053, -4, 1366, 1053, -4, 1367, "light_blue_stained_glass")
    s.slabs(1054, 1364, 1055, 1369, -3, "smooth_stone", top=True)
    e.sign(24, -5, "Сцена\n„Раша Плаовић“", v=1)


def roofs(s):
    old = mask(FRONT, HALL, STAGE) | mask((941, 1356, 941, 1363), (941, 1380, 941, 1387))
    s.paint(mask(FRONT, HALL, STAGE), MX, MZ, 21, 21, TRIM)
    for x in range(956, 983):  # плафон не закрашиваем
        for z in range(1362, 1382):
            d = math.hypot((x - 969) / 1.3, z - 1371.5)
            s.put(x, 21, z, GOLD if 8 <= d < 9 else ("light_blue_terracotta", "green_terracotta", "cyan_terracotta", "lime_terracotta")[(int(d * 1.7) + int(math.atan2(z - 1371.5, x - 969) * 4)) % 4] if d < 8 else TRIM)
    s.air(985, 21, 1362, 1007, 26, 1381)
    band(s, mask(FRONT, HALL) | old, MX, MZ, 20, TRIM)
    balustrade(s, mask((944, 1364, 955, 1379)), MX, MZ, 22, TRIM, "diorite_wall", 3)
    hall = mask((954, 1360, 984, 1383))
    s.paint(hall, MX, MZ, 22, 22, TRIM)
    hip(s, hall, MX, MZ, 23, COPPER, 0.5, 5)
    # колосниковая коробка
    s.box(984, 21, 1360, 984, 27, 1383, STONE)
    s.box(1008, 21, 1360, 1009, 27, 1383, STONE)
    s.box(984, 27, 1360, 1009, 28, 1383, TRIM)
    band(s, mask(STAGE), MX, MZ, 28, TRIM)
    hip(s, mask(STAGE), MX, MZ, 29, COPPER, 0.5, 4)
    for x in (986, 991, 996, 1001):
        for z in range(1366, 1378, 4):
            s.lamp(x, 26, z, 18)
    # башни
    for a, b in ((1356, 1363), (1380, 1387)):
        t = mask((941, a, 951, b))
        s.paint(t, MX, MZ, 20, 23, STONE)
        s.paint(t, MX, MZ, 24, 24, TRIM)
        band(s, t, MX, MZ, 24, TRIM)
        hip(s, t, MX, MZ, 25, COPPER, 1.0, 9)
        for z in (a + 2, b - 2):
            s.put(941, 22, z, "gray_wool")
    # новое здание: плоская крыша с вентиляцией
    work = mask(WORK)
    s.paint(work, MX, MZ, 20, 20, "light_gray_concrete")
    s.paint(work & ~mask((1011, 1361, 1052, 1388)), MX, MZ, 21, 21, "iron_block")
    for x in (1020, 1032, 1044):
        s.box(x, 21, 1370, x + 4, 22, 1374, "iron_block")
        s.box(x + 1, 23, 1371, x + 3, 23, 1373, "iron_bars")


def build(s):
    old = footprint(s, *OSM)
    clear(s, 937, 1353, 1056, 1392, old)
    m = mask(FRONT, HALL, STAGE, WORK)
    shell(s, m, MX, MZ, -8, 20, "white_concrete")
    p = Plan(s)
    old_sides(s)
    auditorium(s)
    stage(s)
    corridor_under(s)
    front_rooms(s, p)
    work_rooms(s, p)
    p.open()
    black_box(s)
    west_front(s)
    new_sides(s)
    roofs(s)
    p.furnish()
    # балетный зал: станок и зеркала
    for x in range(1017, 1030):
        s.put(x, 6, 1370, "birch_fence")
        if s.name(x, 7, 1373) == "air":
            s.box(x, 7, 1372, x, 8, 1372, "light_blue_stained_glass")
    for x in (1015, 1021, 1027):
        s.lamp(x, 9, 1366)
    s.room("партер", 960, 0, 1371)
    s.room("первый ряд", 975, -2, 1371)
    s.room("оркестровая яма", 980, -6, 1375)
    for n, y in enumerate(LEVELS[2:]):
        s.room(f"балкон {n + 1}", 958, y, 1371)
        s.room(f"боковой ярус {n + 1}", 975, y, 1362)
    s.room("сцена", 996, 0, 1375)
    s.room("трюм", 990, -6, 1372)
    s.room("сцена «Раша Плаовић»", 1023, -5, 1384)
    s.room("последний ряд «Раше Плаовића»", 1048, 0, 1382)
    s.room("подвальный коридор", 966, -6, 1380)
