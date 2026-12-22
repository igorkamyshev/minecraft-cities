"""Капетан-Мишино здање, Студентски трг 1: Ректорат Универзитета у Београду.

Главный корпус (x 925-944) стоит на Студентском тргу, за ним двор с тремя крыльями на этаж выше площади.
Полы (ноги): вход с площади -3, двор и первый этаж 3, второй этаж со свечаной салой 9, крыша 15, фонарь 20…28.
"""
from kit import Face, Plan, band, clear, footprint, hip, rect_mask, shell, spread, stairwell

TITLE = "Капетан-Мишино здање"
OSM = [8889430]

LEVELS = [-3, 3, 9]
WALL, CLAY, TILE = "calcite", "smooth_red_sandstone", "brick"
MAIN, NORTH, WEST, SOUTH = (925, 1035, 944, 1090), (894, 1035, 924, 1044), (883, 1040, 893, 1088), (894, 1079, 924, 1088)
MX, MZ, SHAPE = 880, 1032, (68, 62)


def mask(*b):
    return rect_mask(SHAPE, MX, MZ, *b)


def rooms(s):
    p = Plan(s)
    oak, stone = "spruce_planks", ("polished_diorite", "polished_andesite")
    for y in LEVELS:
        p.room("corridor", f"коридор главного корпуса, {LEVELS.index(y)}", (927, 1037, 929, 1088), y, 5, (), "polished_andesite", "white_terracotta", k=LEVELS.index(y))
    # вестибюль в два света
    p.room("hall", "вестибюль", (931, 1055, 942, 1070), -3, 11, (), stone, "white_terracotta", k=0)
    for z0 in (1048, 1072):
        s.air(930, -3, z0, 930, -1, z0 + 5)
        s.air(930, 3, z0, 930, 5, z0 + 5)
        s.air(930, 9, z0, 930, 11, z0 + 5)
    stairwell(s, 931, 1048, "e", "s", [*LEVELS, 15], 3, "smooth_quartz", "polished_diorite")
    stairwell(s, 931, 1072, "e", "s", LEVELS, 3, "smooth_quartz", "polished_diorite")
    p.room("office", "портирница", (937, 1048, 942, 1053), -3, 5, [(940, 1054)], oak, sign="Портир")
    p.room("store", "гардероб", (937, 1072, 942, 1077), -3, 5, [(940, 1071)], oak, sign="Гардероба")
    front = [("library", "архив университета", -3, 1037, 1046, "Архив Универзитета", None), ("shop", "университетская книжная лавка", -3, 1079, 1088, "Књижара", None),
             ("office", "кабинет ректора", 3, 1037, 1046, "Ректор", "green_terracotta"), ("meeting", "зал Сената", 3, 1079, 1088, "Сенат Универзитета", "red_terracotta"),
             ("classroom", "аудитория на северном углу", 9, 1037, 1046, "Слушаоница 1", None), ("classroom", "аудитория на южном углу", 9, 1079, 1088, "Слушаоница 2", None)]
    for k, (kind, title, y, a, b, sign, wall) in enumerate(front):
        p.room(kind, title, (931, a, 942, b), y, 5, [(930, a + 5)], oak, wall, sign=sign, k=k)
    p.room("office", "приёмная", (937, 1048, 942, 1053), 3, 5, [(940, 1047)], oak, k=1)
    p.room("office", "канцелярия", (937, 1072, 942, 1077), 3, 5, [(940, 1078)], oak, k=2)
    p.room("office", "преподавательская", (937, 1048, 942, 1053), 9, 5, [(940, 1047)], oak, k=3)
    p.room("office", "кафедра", (937, 1072, 942, 1077), 9, 5, [(940, 1078)], oak, k=0)
    # крылья: анфилады вокруг двора
    for y, names in ((3, ("Студентски парламент", "Семинар 1", "Семинар 2", "Деканат", "Правна служба", "Рачуноводство", "Међународна сарадња")),
                     (9, ("Слушаоница 3", "Слушаоница 4", "Слушаоница 5", "Читаоница", "Кабинет 1", "Библиотека", "Кабинет 2"))):
        up = y == 9
        p.room("office" if not up else "classroom", names[0].lower(), (916, 1037, 924, 1042), y, 5, [(925, 1041)], oak, sign=names[0], k=0)
        p.room("classroom", names[1].lower(), (905, 1037, 914, 1042), y, 5, [(915, 1041)], oak, k=1)
        p.room("classroom", names[2].lower(), (894, 1037, 903, 1042), y, 5, [(904, 1041)], oak, k=2)
        p.room("library" if up else "office", names[3].lower(), (885, 1042, 891, 1052), y, 5, [(892, 1042)], oak, k=3)
        p.room("office", names[4].lower(), (885, 1054, 891, 1064), y, 5, [(888, 1053), (886, 1065)], oak, k=4)
        p.room("library" if up else "office", names[5].lower(), (894, 1081, 908, 1086), y, 5, [(893, 1084), (909, 1084)], oak, k=5)
        p.room("office", names[6].lower(), (910, 1081, 924, 1086), y, 5, [(925, 1084)], oak, sign=names[6], k=6)
    p.room("cafe", "Клуб Ректората", (885, 1042, 891, 1064), -3, 5, [(886, 1065)], "dark_oak_planks", "brick_block", k=1, sign="Клуб Ректората")
    for y in LEVELS:  # лестница западного крыла
        s.air(885, y, 1066, 891, y + 4, 1086)
        s.box(885, y - 1, 1066, 891, y - 1, 1086, "polished_andesite")
        s.box(887, y, 1068, 887, y + 4, 1073, "white_concrete")
        for z in (1067, 1076, 1082):
            s.lamp(886, y + 4, z)
    stairwell(s, 888, 1068, "s", "e", LEVELS, 2, "stone_brick", "polished_andesite")
    # свечана сала: два света и хоры
    s.air(927, 9, 1055, 929, 13, 1070)
    p.room(None, "свечана сала", (931, 1055, 942, 1070), 9, 9, [(930, 1058), (930, 1067)], ("birch_planks", "spruce_planks"), "smooth_quartz", door="spruce_door", sign="Свечана сала")
    return p


def ceremony(s):
    """Вестибюль с колоннами и маршем во двор; свечана сала над ним."""
    for z in (1059, 1066):
        for x in (934, 939):
            s.box(x, -3, z, x, 7, z, "quartz_pillar")
            for y in (-3, 7):
                s.put(x, y, z, "chiseled_quartz_block")
    s.air(930, 3, 1061, 930, 6, 1064)
    s.air(931, -3, 1061, 936, -3, 1064)
    s.flight(936, -3, 1061, "w", 6, "smooth_quartz", 4, "s", "smooth_quartz")
    for x in range(931, 936):
        for z in (1060, 1065):
            s.box(x, -3, z, x, 932 - x + 1 if x > 932 else 2, z, "smooth_quartz")
    s.air(925, 3, 1061, 926, 6, 1064)
    s.box(925, 2, 1061, 926, 2, 1064, "polished_andesite")
    s.box(925, 6, 1061, 925, 6, 1064, "glass_pane")
    s.doors(925, 1062, 925, 1063, 3, "w", "spruce_door")
    for z in (1061, 1064):
        s.box(925, 3, z, 925, 5, z, "glass_pane")
    s.box(925, 5, 1061, 925, 5, 1064, CLAY)
    for x, z in ((936, 1057), (936, 1068), (941, 1062), (941, 1063)):
        s.lamp(x, 7, z, 3)
    # свечана сала
    for z in (1055, 1058, 1061, 1064, 1067, 1070):
        for x in (931, 942):
            if s.name(x, 9, z) == "air" and (x == 942 or z not in (1058, 1067)):
                s.box(x, 9, z, x, 16, z, "quartz_pillar")
                s.put(x, 9, z, "gold_block")
                s.put(x, 16, z, "gold_block")
    for x in range(931, 943):
        for z in range(1055, 1071):
            d = max(abs(x - 936.5), abs(z - 1062.5) * 0.75)
            s.put(x, 18, z, "gold_block" if 4 < d <= 5 else "light_blue_terracotta" if d <= 4 else "smooth_quartz")
    s.box(933, 9, 1068, 940, 9, 1069, "dark_oak_planks")  # помост с кафедрой
    s.stair(936, 9, 1067, "s", "dark_oak")
    s.stair(937, 9, 1067, "s", "dark_oak")
    s.lectern(938, 10, 1068, "n")
    for x in (934, 935, 936):
        s.stair(x, 10, 1069, "s", "mangrove")
    for z in range(1057, 1066, 2):
        for x in (*range(933, 936), *range(938, 941)):
            s.stair(x, 9, z, "n", "mangrove")
    for z in (1058, 1062, 1066):
        for x in (934, 939):
            s.lamp(x, 17, z, 3)
        s.lamp(928, 13, z)
    for i, z in enumerate((1056, 1060, 1065, 1069)):
        if s.name(930, 11, z) != "air":
            s.portrait(931, 11, z, "e", ("black", "blue", "red", "green")[i])


def bifora(f, u, y, h, v=0, walls=2):
    """Сдвоенное арочное окно с колонкой посередине."""
    f.window(u, y, 3, h, CLAY, v=v, walls=walls, wide=0)
    f.box(u + 1, y, u + 1, y + h - 1, "quartz_pillar", v=v)
    f.stair(u, y + h, "r", CLAY, v=v + 1)
    f.put(u + 1, y + h, CLAY, v=v + 1)
    f.stair(u + 2, y + h, "l", CLAY, v=v + 1)


def merlons(f, u0, u1, y, v=0):
    for u in range(u0, u1 + 1):
        f.put(u, y, WALL, v=v)
        if (u - u0) % 2 == 0:
            f.put(u, y + 1, CLAY, v=v)


def main_front(s):
    f = Face(s, "e", 944, 1090)
    f.box(0, -6, 55, -4, "polished_andesite")
    f.box(0, -3, 55, 2, "red_sandstone")
    for y in (-2, 0):
        f.box(0, y, 55, y, "cut_red_sandstone")
    f.box(0, 3, 55, 15, WALL)
    f.box(20, -6, 35, -4, "polished_andesite", v=1)
    f.box(20, -3, 35, 2, "cut_red_sandstone", v=1)
    f.box(20, 3, 35, 20, WALL, v=1)
    f.box(20, 15, 35, 20, WALL)
    for y, a, b, v in ((2, 0, 55, 0), (8, 0, 55, 0), (2, 20, 35, 1), (8, 20, 35, 1), (18, 20, 35, 1)):
        f.box(a, y, b, y, CLAY, v=v)
    for u in (0, 19, 36, 55):
        for y in range(3, 15):
            f.put(u, y, CLAY if y % 2 else WALL)
    for u in (20, 35):
        for y in range(3, 19):
            f.put(u, y, CLAY if y % 2 else WALL, v=1)
    for u in (2, 7, 12, 41, 46, 51):
        f.window(u, -2, 3, 3, CLAY, arch=True)
        bifora(f, u, 4, 3)
        bifora(f, u, 10, 3)
    # фриз слепых аркад и зубцы
    for u in range(56):
        if not 20 <= u <= 35:
            f.stair(u, 14, "r" if u % 2 else "l", CLAY, v=1, flip=True)
            f.put(u, 15, CLAY)
    merlons(f, 0, 19, 16)
    merlons(f, 36, 55, 16)
    # портал: три арки
    for u in (22, 27, 32):
        f.box(u, -3, u + 1, 1, "air", v=1, v1=-1)
        for a, way in ((u, "l"), (u + 1, "r")):
            f.stair(a, 1, way, CLAY, v=1, flip=True)
        f.box(u, 0, u + 1, 1, "glass_pane", v=0)
        (a, b), (c, d) = f.at(u), f.at(u + 1)
        s.doors(a, b, c, d, -3, "e", "dark_oak_door")
        s.box(a - 1, -4, b, a + 1, -4, d, "polished_diorite")
        s.lamp(a - 1, 1, b)
    # балкон второго яруса, над ним большое окно свечане сале
    for u in (22, 27, 32):
        f.window(u, 4, 2, 3, CLAY, v=1, arch=True, sill=False)
    for v in (2, 3):
        f.box(21, 3, 34, 3, CLAY, v=v) if v == 2 else [f.slab(u, 3, "smooth_quartz", v=3, top=True) for u in range(21, 35)]
    f.box(21, 4, 34, 4, "iron_bars", v=3)
    f.box(23, 10, 32, 15, "air", v=1, v1=-1)
    for u in range(23, 33):
        for y in range(10, 16):
            corner = (u in (23, 32) and y >= 14) or (u in (24, 31) and y == 15)
            f.put(u, y, WALL if corner else CLAY if u in (25, 30) or y == 13 else "light_blue_stained_glass", v=0 if not corner else 1)
            if corner:
                f.put(u, y, WALL, v=0)
    for u in (22, 33):
        f.box(u, 9, u, 15, "quartz_pillar", v=1)
    for i, u in enumerate(range(22, 34)):
        f.slab(u, 16, CLAY, v=2)
    f.box(27, 16, 28, 17, "gold_block", v=1)  # герб в медальоне
    f.put(27, 17, "red_concrete", v=1)
    for u, text in ((31, "МИША\nАНАСТАСИЈЕВИЋЪ"), (24, "СВОМЪ\nОТЕЧЕСТВУ")):
        f.sign(u, 17, text, v=2, wood="birch_wall_sign", color=0xFF5A2A10)
    merlons(f, 20, 35, 21, v=1)
    for u in (20, 35):  # башенки по углам ризалита
        f.box(u, 19, u, 24, CLAY, v=1)
        f.put(u, 25, "gold_block", v=1)
    # Аполлон справа и Минерва слева в нишах
    for u, head in ((38, "gold_block"), (17, "iron_block")):
        f.box(u, 4, u, 7, "air", v=0)
        x, z = f.at(u, 0)
        s.put(x, 4, z, "chiseled_quartz_block")
        s.put(x, 5, z, "diorite_wall")
        s.put(x, 6, z, head)
        f.stair(u, 7, "in", CLAY, v=0, flip=True)
    f.sign(29, -1, "Универзитет у Београду\nРекторат", v=2)


def other_sides(s):
    """Боковые и дворовые стены."""
    for side, line, start, n, low in (("n", 1035, 944, 20, -6), ("s", 1090, 925, 20, -6), ("n", 1035, 924, 31, -4), ("s", 1088, 894, 31, -4),
                                      ("w", 883, 1040, 49, -4), ("n", 1040, 893, 11, -4), ("s", 1088, 883, 11, -4),
                                      ("s", 1044, 894, 31, 0), ("n", 1079, 924, 31, 0), ("e", 893, 1078, 34, 0), ("w", 925, 1045, 34, 0)):
        f = Face(s, side, line, start)
        f.box(0, low, n - 1, 2, "polished_andesite" if low < 0 else "red_sandstone")
        f.box(0, 3, n - 1, 15, WALL)
        for y in (2, 8, 14):
            f.box(0, y, n - 1, y, CLAY)
        for u in (0, n - 1):
            for y in range(3, 14, 2):
                f.put(u, y, CLAY)
        f.box(0, 15, n - 1, 15, CLAY)
        for u in spread(n, 5, 2 if n % 2 == 0 else 3):
            w = 2 if n % 2 == 0 else 3
            if not (side == "w" and line == 925 and u in (14, 15, 16, 17, 18)):
                (f.window(u, 5, w, 2, CLAY, wide=0) if w == 2 else bifora(f, u, 5, 2))
            (f.window(u, 10, w, 3, CLAY, head="flat", wide=0) if w == 2 else bifora(f, u, 10, 3))
            if low == -6:
                f.window(u, -2, w, 3, CLAY, arch=True, sill=False)


def yard(s):
    """Двор: калдрма, старые липы, скамьи и бюст капитана Миши."""
    s.ground(894, 1045, 924, 1078, 3, "stone_bricks")
    s.mix(894, 2, 1045, 924, 2, 1078, ["cobblestone", "stone_bricks", "stone_bricks", "andesite"])
    s.box(907, 2, 1045, 911, 2, 1078, "polished_andesite")
    s.box(894, 2, 1060, 924, 2, 1065, "polished_andesite")
    for x, z in ((900, 1052), (917, 1052), (900, 1072), (917, 1072)):
        s.box(x - 1, 2, z - 1, x + 1, 2, z + 1, "grass_block")
        s.tree(x, z, 9, 3, "oak_leaves", "oak_log")
        s.stair(x, 3, z + 2, "n", "spruce")
        s.stair(x + 1, 3, z + 2, "n", "spruce")
    s.box(909, 3, 1048, 909, 4, 1048, "polished_blackstone")
    s.put(909, 5, 1048, "waxed_weathered_chiseled_copper")
    s.sign(909, 4, 1049, "s", "Миша Анастасијевић\n1803-1885")
    for x, z in ((904, 1059), (914, 1059), (904, 1066), (914, 1066)):
        s.box(x, 3, z, x, 4, z, "polished_blackstone_wall")
        s.put(x, 5, z, "lantern")
    s.air(892, 3, 1067, 894, 5, 1067)  # выход западного крыла
    s.box(892, 2, 1067, 893, 2, 1067, "polished_andesite")
    s.door(893, 3, 1067, "e", "spruce_door")


def roofs(s):
    wings = mask(NORTH, WEST, SOUTH)
    band(s, mask(MAIN, NORTH, WEST, SOUTH) & ~mask((944, 1035, 944, 1090)), MX, MZ, 15, "smooth_red_sandstone")
    hip(s, wings, MX, MZ, 16, TILE, 1.0, 4, "brick_block")
    s.box(926, 15, 1036, 943, 15, 1089, "air")
    for f, n in ((Face(s, "w", 925, 1035), 56), (Face(s, "n", 1035, 944), 20), (Face(s, "s", 1090, 925), 20)):
        f.box(0, 15, n - 1, 15, CLAY)
        merlons(f, 0, n - 1, 16)
    # приподнятый объём свечане сале
    s.box(930, 15, 1054, 943, 19, 1071, WALL)
    s.air(931, 9 + 5, 1055, 942, 17, 1070)
    band(s, mask((930, 1054, 943, 1071)), MX, MZ, 19, "smooth_red_sandstone")
    s.box(930, 19, 1054, 944, 19, 1071, "polished_andesite")
    for z in (1054, 1071):
        for x in range(930, 944, 2):
            s.put(x, 20, z, WALL)
    for z in range(1054, 1072, 2):
        s.put(930, 20, z, WALL)
    # павильон над лестницей и марш на верхнюю площадку
    s.box(930, 15, 1047, 936, 18, 1053, WALL)
    s.air(931, 15, 1048, 935, 17, 1053)
    s.air(930, 15, 1051, 930, 16, 1052)
    for z in (1051, 1052):
        s.door(930, 15, z, "w", "spruce_door", "left" if z == 1051 else "right")
    s.lamp(933, 17, 1050)
    s.air(927, 15, 1056, 929, 22, 1061)
    s.flight(928, 15, 1062, "n", 5, "smooth_red_sandstone", 2, "e", WALL)
    s.air(928, 20, 1056, 931, 22, 1057)
    s.box(928, 19, 1056, 929, 19, 1057, "polished_andesite")
    # стеклянный фонарь пожарного наблюдателя
    a, b, c, d = 933, 1059, 940, 1066
    s.box(a, 20, b, c, 28, d, "light_blue_stained_glass")
    s.air(a + 1, 20, b + 1, c - 1, 31, d - 1)
    for x in (a, c):
        for z in (b, d):
            s.box(x, 20, z, x, 28, z, "polished_blackstone")
    for y in (20, 24, 28):
        for x in range(a, c + 1):
            for z in (b, d):
                s.put(x, y, z, "polished_blackstone")
        for z in range(b, d + 1):
            for x in (a, c):
                s.put(x, y, z, "polished_blackstone")
    s.air(a, 20, 1062, a, 21, 1063)
    s.doors(a, 1062, a, 1063, 20, "w", "spruce_door")
    # лестница внутри фонаря: по стенам вокруг пустоты до смотровой площадки
    x, z, y = a + 1, d - 1, 20
    s.stair(a + 2, 20, d - 1, "e", "stone_brick")
    s.stair(a + 3, 21, d - 1, "e", "stone_brick")
    s.stair(a + 4, 22, d - 1, "e", "stone_brick")
    s.stair(a + 5, 23, d - 1, "e", "stone_brick")
    s.box(a + 1, 23, b + 1, c - 1, 23, b + 3, "spruce_planks")
    s.box(c - 1, 23, b + 1, c - 1, 23, d - 1, "spruce_planks")
    s.box(a + 1, 24, b + 3, c - 2, 24, b + 3, "iron_bars")
    s.box(a, 29, b, c, 29, d, "polished_blackstone")
    hip(s, mask((a, b, c, d)), MX, MZ, 30, "polished_blackstone", 1.0)
    s.box(936, 34, 1062, 936, 37, 1062, "lightning_rod", facing_direction=1, powered_bit=False)
    s.lamp(936, 28, 1062, 1)
    s.box(a + 1, 25, b, c - 1, 27, b, "glass_pane")


def build(s):
    old = footprint(s, *OSM)
    clear(s, 883, 1033, 948, 1089, old)
    clear(s, 893, 1090, 948, 1092, old)
    m = mask(MAIN, NORTH, WEST, SOUTH)
    shell(s, m, MX, MZ, -6, 15, "white_concrete")
    s.box(930, 9, 1054, 943, 18, 1071, "smooth_quartz")
    s.box(925, 14, 1035, 944, 14, 1090, "polished_andesite")
    yard(s)
    p = rooms(s)
    p.open()
    ceremony(s)
    other_sides(s)
    main_front(s)
    s.air(925, 3, 1062, 926, 4, 1063)
    s.doors(925, 1062, 925, 1063, 3, "w", "spruce_door")
    roofs(s)
    p.furnish()
    s.room("двор", 909, 3, 1055)
    s.room("западная лестница", 886, 3, 1076)
    s.room("крыша", 928, 15, 1066)
    s.room("площадка у фонаря", 931, 20, 1058)
    s.room("смотровая площадка пожарной вышки", 936, 24, 1060)
