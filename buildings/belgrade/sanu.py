"""Палата САНУ, Кнез Михаилова 35: Српска академија наука и уметности.

Каре 66×46 на ровном месте, посередине атриум со стеклянной крышей, к западу от него свечана сала в два света.
Полы (ноги): подвал 0, приземље 6, этажи 12, 17 и 23, крыша 28. Главный фасад на восток, к Кнез Михаиловој.
"""
import numpy as np

from kit import Face, Plan, arcade, balustrade, band, clear, dome, footprint, hip, rect_mask, shell, spread, stairwell, statue

TITLE = "Палата САНУ"
OSM = [18490632]

LEVELS = [0, 6, 12, 17, 23]
X0, Z0, X1, Z1 = 762, 1033, 827, 1078
STONE, TRIM, BASE, ROOF = "white_terracotta", "smooth_quartz", "polished_diorite", "deepslate_tile"
MX, MZ, SHAPE = X0 - 6, Z0 - 6, (X1 - X0 + 13, Z1 - Z0 + 13)


def mask(*b):
    return rect_mask(SHAPE, MX, MZ, *b)


def rooms(s):
    p = Plan(s)
    oak, stone = "spruce_planks", ("polished_diorite", "polished_andesite")
    # атриум и галереи
    s.air(778, 6, 1047, 811, 26, 1064)
    for y, h in zip(LEVELS[1:], (5, 4, 5, 4)):
        for box in ((775, 1044, 814, 1046), (775, 1065, 814, 1067), (775, 1047, 777, 1064), (812, 1047, 814, 1064)):
            p.room(None, f"галерея {y}, {box[0]}", box, y, h, (), stone)
        rail = "iron_bars" if y > 6 else None
        if y > 6:
            for line in ((790, 1046, 812, 1046), (790, 1065, 812, 1065), (812, 1046, 812, 1065)):
                s.box(line[0], y - 1, line[1], line[2], y - 1, line[3], TRIM)
        for z in (1046, 1065):
            arcade(s, 790, z, 812, z, y, h, "quartz_pillar", TRIM, rail, 5, "chiseled_quartz_block")
        arcade(s, 812, 1046, 812, 1065, y, h, "quartz_pillar", TRIM, rail, 5, "chiseled_quartz_block")
        for x in (777, 784, 793, 801, 809):
            for z in (1044, 1067):
                s.lamp(x, y + h - 1, z)
        for z in (1050, 1056, 1061):
            s.lamp(776, y + h - 1, z)
            s.lamp(814, y + h - 1, z)
    s.box(778, 5, 1047, 811, 5, 1064, "polished_diorite")
    # западная треть атриума: свечана сала, над ней читальный зал
    s.box(778, 6, 1047, 789, 27, 1064, "white_concrete")
    p.room(None, "свечана сала", (779, 1048, 788, 1063), 6, 10, [(789, 1050), (789, 1061), (778, 1055)], ("birch_planks", "spruce_planks"), "smooth_quartz", door="spruce_door", sign="Свечана сала")
    p.room("library", "читальный зал", (779, 1048, 788, 1063), 17, 5, [(778, 1055), (778, 1056)], oak, "green_terracotta", door="spruce_door", sign="Читаоница")
    p.room("antiquities", "собрание Академии", (779, 1048, 788, 1063), 23, 4, [(778, 1055), (778, 1056)], oak, "light_gray_terracotta", door="", sign="Збирка САНУ", k=4)
    # приземље: пассаж с Кнез Михаилове, галерея, книжные лавки
    y = 6
    p.room("corridor", "входной холл", (815, 1053, 825, 1058), y, 5, (), stone, "red_terracotta", k=0)
    p.room("gallery", "Галерија САНУ", (794, 1035, 825, 1042), y, 5, [(814, 1043), (813, 1043)], oak, "smooth_quartz", door="", sign="Галерија САНУ", k=1)
    p.room("office", "почтовая сберкасса", (816, 1044, 825, 1051), y, 5, [(815, 1048)], stone, None, sign="Поштанска штедионица", k=1)
    p.room("shop", "лавка «Српски кутак»", (816, 1060, 825, 1067), y, 5, [(815, 1064)], oak, None, sign="Књижара\n„Српски кутак“", k=1)
    p.room("library", "книжная лавка «Академија»", (812, 1069, 825, 1076), y, 5, [(813, 1068)], oak, None, sign="Књижара\n„Академија“")
    p.room("antiquities", "Галерея науки и техники", (794, 1069, 810, 1076), y, 5, [(804, 1068), (805, 1068)], stone, "light_gray_terracotta", door="", sign="Галерија науке\nи технике", k=5)
    p.room("meeting", "пресс-центр", (775, 1069, 787, 1076), y, 5, [(780, 1068)], oak, "blue_terracotta", sign="Прес-центар", k=1)
    p.room("cafe", "клуб академиков", (764, 1056, 773, 1076), y, 5, [(774, 1060)], "dark_oak_planks", "green_terracotta", sign="Клуб САНУ", k=2)
    p.room("office", "экспедиция", (764, 1035, 773, 1044), y, 5, [(774, 1044)], oak, None, sign="Експедит", k=2)
    p.room("store", "склад изданий", (764, 1046, 773, 1054), y, 5, [(774, 1050)], oak, None, sign="Издања", k=3)
    p.room("office", "приёмная", (775, 1035, 787, 1042), y, 5, [(780, 1043)], oak, None, sign="Пријавница", k=3)
    # этажи
    floors = {12: (4, ("Председник", "Извршни одбор", "Генерални секретар", "Одељење за математику", "Одељење техничких наука", "Одељење медицинских наука", "Одељење друштвених наука", "Канцеларија", "Правна служба")),
              17: (5, ("Сала 2", "Одељење историјских наука", "Одељење језика и књижевности", "Библиотека", "Картотека", "Архив САНУ", "Рукописи", "Каталог", "Ректификација")),
              23: (4, ("Атеље", "Одељење ликовне и музичке уметности", "Музиколошки институт", "Математички институт", "Балканолошки институт", "Етнографски институт", "Спомен-соба Милутина Миланковића", "Фототека", "Лексикографски одсек"))}
    kinds = {12: ("office", "meeting", "office", "office", "office", "meeting", "office", "office", "office"),
             17: ("meeting", "office", "library", "library", "library", "library", "library", "library", "workshop"),
             23: ("workshop", "gallery", "classroom", "classroom", "office", "antiquities", "office", "library", "library")}
    plan = [((816, 1053, 825, 1058), (815, 1055)), ((816, 1035, 825, 1051), (815, 1048)), ((816, 1060, 825, 1076), (815, 1064)),
            ((799, 1035, 814, 1042), (806, 1043)), ((775, 1035, 787, 1042), (780, 1043)), ((764, 1035, 773, 1048), (774, 1045)),
            ((764, 1050, 773, 1060), (774, 1055)), ((764, 1062, 773, 1076), (774, 1066)), ((775, 1069, 787, 1076), (780, 1068))]
    walls = (None, "green_terracotta", None, "brown_terracotta", None, "light_gray_terracotta", None, "cyan_terracotta", None)
    for y, (h, names) in floors.items():
        for i, ((box, d), title, kind) in enumerate(zip(plan, names, kinds[y])):
            p.room(kind, title[0].lower() + title[1:], box, y, h, [d], oak, walls[(i + y) % 9], sign=title.replace("Одељење ", "Одељење\n"), k=i + y)
        p.room("office" if y != 17 else "meeting", f"семинар {y}", (799, 1069, 814, 1076), y, h, [(806, 1068)], oak, None, sign="Семинар", k=y)
    # подвал: фонды
    p.room("corridor", "подвал", (775, 1044, 814, 1046), 0, 5, (), "stone_bricks", k=2)
    p.room("corridor", "южный подвал", (775, 1065, 814, 1067), 0, 5, (), "stone_bricks", k=2)
    p.room("corridor", "проход между подвалами", (795, 1047, 797, 1064), 0, 5, (), "stone_bricks", k=2)
    p.room("library", "книгохранилище", (776, 1048, 793, 1063), 0, 5, [(794, 1055)], "stone_bricks", sign="Депо књига")
    p.room("store", "фонды галереи", (799, 1048, 814, 1055), 0, 5, [(798, 1052)], "stone_bricks", sign="Депо слика", k=1)
    p.room("boiler", "котельная", (799, 1057, 814, 1063), 0, 5, [(798, 1060)], "stone_bricks", sign="Котларница")
    for a, b in ((1043, "n"), (1068, "s")):
        for y in LEVELS:
            s.air(789, y, a, 792, y + 2, a)
        stairwell(s, 789, a + (-1 if b == "n" else 1), b, "e", LEVELS, 2, "stone_brick", "polished_andesite")
    return p


def halls(s):
    """Свечана сала с галереей и полотнами в арочных нишах, атриум, витраж в конце входного холла."""
    s.box(786, 11, 1048, 788, 11, 1063, "spruce_planks")  # хоры у восточной стены, вход с галереи этажа 12
    s.box(786, 12, 1048, 786, 12, 1063, "iron_bars")
    for z in (1055, 1056):
        s.air(789, 12, z, 789, 14, z)
        s.door(789, 12, z, "e", "spruce_door", "left" if z == 1056 else "right")
    s.box(790, 11, 1047, 790, 11, 1064, TRIM)
    s.box(791, 11, 1054, 791, 11, 1057, TRIM)
    s.box(791, 12, 1047, 791, 12, 1064, "air")
    # мостик от хоров к северной галерее вдоль стены зала
    for z in range(1047, 1058):
        s.put(790, 11, z, TRIM)
        s.put(791, 11, z, TRIM)
        s.put(791, 12, z, "iron_bars")
    s.air(790, 12, 1046, 790, 13, 1047)
    s.box(790, 12, 1058, 791, 12, 1058, "iron_bars")
    for n, (z0, cols, name) in enumerate(((1049, ("blue_terracotta", "light_blue_terracotta", "cyan_terracotta", "white_terracotta", "black_terracotta"), "„Наука“\nПетар Лубарда"),
                                          (1057, ("orange_terracotta", "red_terracotta", "yellow_terracotta", "white_terracotta", "brown_terracotta"), "„Уметност“\nМило Милуновић"))):
        for z in range(z0, z0 + 6):
            for y in range(8, 14):
                corner = y == 13 and z in (z0, z0 + 5)
                s.put(778, y, z, TRIM if corner else cols[(z * 3 + y * 7 + (z * y) % 3) % 5])
        s.sign(779, 7, z0 + 2, "e", name, "birch_wall_sign", 0xFF3A2A10)
    s.box(780, 6, 1052, 781, 6, 1059, "dark_oak_planks")
    for z in (1054, 1055, 1056, 1057):
        s.slab(781, 7, z, "dark_oak", top=True)
        s.stair(780, 7, z, "w", "mangrove")
    s.lectern(781, 7, 1052, "e")
    s.stair(782, 6, 1059, "w", "dark_oak")
    for x in (784, 786):
        for z in (*range(1049, 1055), *range(1058, 1063)):
            s.stair(x, 6, z, "e", "mangrove")
    for z in (1050, 1055, 1061):
        s.lamp(783, 15, z, 4)
        s.lamp(787, 10, z)
        s.lamp(787, 15, z)
    # атриум
    for x in range(792, 811):
        for z in range(1048, 1064):
            s.put(x, 5, z, ("polished_diorite", "polished_andesite", "polished_diorite", "polished_granite")[(x // 2 + z // 2) % 4])
            beam = x % 4 == 0 or z % 4 == 0
            s.put(x, 27, z, TRIM if beam else "glass")
    for z in (1047, 1064):
        s.box(790, 27, z, 811, 27, z, TRIM)
    for x, z in ((796, 1052), (806, 1052), (796, 1059), (806, 1059)):
        s.pot(x, 6, z, "azalea")
        s.lamp(x, 26, z, 10)
        s.stair(x + 1, 6, z, "w", "spruce")
        s.stair(x - 1, 6, z, "e", "spruce")
    statue(s, 801, 6, 1050)
    statue(s, 801, 6, 1061)
    s.sign(801, 6, 1051, "s", "Јосиф Панчић\nпрви председник")
    # витраж Бранка Миљуша в конце входного холла, на стене зала
    for z in range(1053, 1059):
        for y in range(7, 11):
            s.put(789, y, z, ("blue_stained_glass", "red_stained_glass", "yellow_stained_glass", "light_blue_stained_glass", "orange_stained_glass")[(z * 2 + y * 3) % 5])
    s.box(812, 6, 1053, 812, 9, 1058, "air")
    s.box(815, 6, 1053, 815, 10, 1058, "air")


def side(s, f, n, shops, skip=()):
    """Академическая стена: каменный низ с витринами, пилястры на два этажа, верхний этаж под карнизом."""
    f.box(0, 1, n - 1, 5, "polished_andesite")
    f.box(0, 6, n - 1, 10, BASE)
    f.box(0, 12, n - 1, 27, STONE)
    for y in (11, 16, 22, 27):
        f.box(0, y, n - 1, y, TRIM)
    us = spread(n, 5, 2)
    for u in us:
        if u not in skip:
            f.window(u, 7, 2, 3, TRIM, arch=True, sill=not shops)
            f.window(u, 13, 2, 2, TRIM, head="flat", wide=0)
            f.window(u, 18, 2, 3, TRIM, head="gable", wide=0)
            f.window(u, 24, 2, 2, TRIM, sill=False)
        if u + 3 not in skip:
            f.box(u + 3, 12, u + 3, 21, TRIM, v=0)
    return us


def facades(s):
    east, west = Face(s, "e", X1, Z1), Face(s, "w", X0, Z0)
    north, south = Face(s, "n", Z0, X1), Face(s, "s", Z1, X0)
    side(s, north, 66, True)
    side(s, south, 66, True, (37,))
    side(s, west, 46, False)
    side(s, east, 46, True, (17, 20, 22, 25, 27))
    # центр главного фасада: вход и три больших арочных окна
    east.box(13, 1, 32, 5, "polished_andesite", v=1)
    east.box(13, 6, 32, 10, BASE, v=1)
    east.box(13, 12, 32, 27, STONE, v=1)
    for y in (11, 27):
        east.box(12, y, 33, y, TRIM, v=1)
    east.box(20, 6, 25, 9, "air", v=1, v1=-1)
    for u in (20, 25):
        east.stair(u, 9, "l" if u == 20 else "r", TRIM, v=1, flip=True)
    x = X1
    s.box(x - 1, 5, 1053, x + 1, 5, 1058, "polished_diorite")
    s.box(x, 8, 1053, x, 9, 1058, "glass_pane")
    for z in (1053, 1058):
        s.box(x, 6, z, x, 7, z, "glass_pane")
    s.doors(x, 1055, x, 1054, 6, "e", "dark_oak_door")
    s.doors(x, 1057, x, 1056, 6, "e", "dark_oak_door")
    for u in (18, 27):
        east.column(u, 6, 10, "quartz_pillar", "chiseled_quartz_block", v=2)
        east.put(u, 5, "polished_andesite", v=2)
    east.box(18, 11, 27, 11, TRIM, v=2)
    for u in (14, 29):
        east.window(u, 7, 3, 3, TRIM, arch=True, v=1, sill=False)
    east.sign(19, 8, "Српска академија\nнаука и уметности\n1886", v=2)
    for a in (14, 21, 28):  # арки на два с половиной этажа
        w = 4
        east.box(a, 17, a + w - 1, 25, "air", v=1, v1=-1)
        for u in range(a, a + w):
            for y in range(17, 26):
                top = y == 25 and u in (a, a + w - 1)
                sash = y == 20
                east.put(u, y, TRIM if top or sash or y == 22 else "blue_stained_glass" if y > 22 else "light_blue_stained_glass", v=0)
        east.stair(a, 25, "l", TRIM, v=1, flip=True)
        east.stair(a + w - 1, 25, "r", TRIM, v=1, flip=True)
        for u in range(a, a + w):
            for y in (16, 22):
                x0, z0 = east.at(u, -1)
                s.put(x0, y, z0, TRIM)
        east.window(a + 1, 13, 2, 2, TRIM, v=1, sill=False)
        for u in range(a, a + w):
            east.slab(u, 16, TRIM, v=2, top=True)
        east.box(a, 17, a + w - 1, 17, "iron_bars", v=2)
    for u in (13, 19, 20, 25, 26, 32):
        east.column(u, 12, 26, "quartz_pillar", "chiseled_quartz_block", v=1)
    # вход в галерею науки с Ђуре Јакшића
    south.box(37, 6, 38, 8, "air", v=0, v1=-1)
    s.box(799, 5, Z1 - 1, 800, 5, Z1, "polished_andesite")
    s.doors(799, Z1, 800, Z1, 6, "s", "spruce_door")
    south.box(37, 8, 38, 9, "glass_pane")
    s.steps(799, Z1 + 1, 800, Z1 + 1, "s", 5, "stone_brick", "stone_bricks")
    south.sign(39, 7, "Галерија науке\nи технике САНУ")
    # вход в галерею с угла Вука Караџића и в «Академију» с Кнез Михаилове
    for z, text in ((1040, "Галерија САНУ"), (1071, "Књижара\n„Академија“")):
        s.air(X1 - 1, 6, z, X1, 8, z + 1)
        s.doors(X1, z + 1, X1, z, 6, "e", "spruce_door")
        s.box(X1, 8, z, X1, 8, z + 1, "glass_pane")
        s.sign(X1 + 1, 7, z - 1, "e", text)
        s.box(X1 - 1, 5, z, X1, 5, z + 1, "polished_diorite")


def corners(s):
    """Скруглённые углы главного фасада: эркеры с колонками и куполами."""
    for cz in (Z0 + 1.5, Z1 - 1.5):
        cx = X1 - 1.5
        for x in range(int(cx) - 1, int(cx) + 7):
            for z in range(int(cz) - 6, int(cz) + 7):
                d = np.hypot(x - cx, z - cz)
                if d > 4.4 or (x <= X1 and Z0 <= z <= Z1):
                    continue
                rim = d > 3.4
                k = (x * 2 + z) % 3
                for y in range(11, 28):
                    belt = y in (11, 16, 22, 27)
                    glass = rim and not belt and k and y not in (12, 17, 21, 23)
                    s.put(x, y, z, TRIM if belt else "light_blue_stained_glass" if glass else "quartz_pillar" if rim else "white_wool")
                if d < 3.6:
                    s.put(x, 10, z, TRIM)
        dome(s, cx, cz, 4.3, 28, 5, "waxed_weathered_cut_copper", 2.0)
        for x in (int(cx), int(cx) + 1):
            for z in (int(cz), int(cz) + 1):
                s.box(x, 33, z, x, 34, z, TRIM)
        s.box(int(cx), 35, int(cz), int(cx), 37, int(cz), "lightning_rod", facing_direction=1, powered_bit=False)


def roof(s):
    whole = mask((X0, Z0, X1, Z1))
    s.box(X0, 27, Z0, X1, 27, 1046, TRIM)
    s.box(X0, 27, 1065, X1, 27, Z1, TRIM)
    s.box(X0, 27, Z0, 789, 27, Z1, TRIM)
    s.box(812, 27, Z0, X1, 27, Z1, TRIM)
    band(s, whole, MX, MZ, 27, TRIM)
    balustrade(s, whole, MX, MZ, 28, TRIM, "diorite_wall", 4)
    ring = mask((X0 + 2, Z0 + 2, X1 - 2, Z1 - 2)) & ~mask((790, 1045, 813, 1066))
    hip(s, ring, MX, MZ, 28, ROOF, 0.5, 3, ROOF + "s")
    for x in range(790, 814):
        for z in range(1045, 1067):
            h = min(x - 790, 813 - x, z - 1045, 1066 - z)
            if h < 3:
                s.put(x, 28 + h, z, TRIM if h == 0 else "glass")
            elif h >= 3:
                s.put(x, 30, z, TRIM if h == 3 or x % 6 == 0 else "glass")
    # аттик и скульптуры: Ника венчает Торговлю и Промышленность, по бокам группы детей
    s.box(X1 - 1, 28, 1049, X1 + 1, 29, 1062, TRIM)
    s.box(X1, 30, 1053, X1, 31, 1058, TRIM)
    for z, y in ((1055, 32), (1056, 32), (1053, 32), (1058, 32), (1050, 30), (1061, 30)):
        s.box(X1, y, z, X1, y + (2 if z in (1055, 1056) else 1), z, "diorite_wall")
        s.put(X1, y + (3 if z in (1055, 1056) else 2), z, "chiseled_quartz_block")
    dome(s, X1 - 7.5, 1055.5, 5.5, 28, 6, "waxed_weathered_cut_copper", 3.0, TRIM)


def build(s):
    clear(s, 762, 1028, 832, 1082, footprint(s, *OSM))
    shell(s, mask((X0, Z0, X1, Z1)), MX, MZ, -2, 27, "white_concrete")
    p = rooms(s)
    p.open()
    halls(s)
    facades(s)
    corners(s)
    roof(s)
    p.furnish()
    s.room("атриум", 801, 6, 1056)
    s.room("хоры свечане сале", 788, 12, 1052)
    s.room("верхняя галерея атриума", 813, 23, 1050)
