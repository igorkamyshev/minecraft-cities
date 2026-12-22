"""Кафана «?», Краља Петра 6. Источники и что додумано: INTERIORS.md.

Север игры это улица. Первый этаж: пол в блоке Y=-12, второй: Y=-8, подвал: Y=-17.
Боковые стены x=582 и x=595 общие с соседями.
"""
TITLE = "Кафана «?»"
OSM = [394705975]
WOOD, WHITE, ROOF = "dark_oak", "calcite", "brick"


def panel(s, x0, z0, x1, z1, y):
    """Стена зала: внизу тёмные панели, сверху белая."""
    s.box(x0, y, z0, x1, y + 1, z1, "dark_oak_planks")
    s.box(x0, y + 2, z0, x1, y + 2, z1, WHITE)


def sofra(s, x, y, z, stools, top=None):
    """Низкий резной столик с табуретами."""
    s.slab(x, y, z, "mangrove", top=True)
    for side in stools:
        dx, dz = {"e": (1, 0), "w": (-1, 0), "s": (0, 1), "n": (0, -1)}[side]
        s.slab(x + dx, y, z + dz, WOOD)
    if top == "candle":
        s.put(x, y + 1, z, "candle", candles=2, lit=True)
    elif top == "flower":
        s.pot(x, y + 1, z, "red_tulip")


def shell(s):
    s.raze(583, 832, 594, 857)
    # подвал: коробка в пустоте под землёй
    s.box(582, -17, 834, 595, -13, 841, "stone_bricks")
    s.box(583, -17, 835, 594, -17, 840, "brick_block")
    s.air(583, -16, 835, 594, -13, 840)
    # первый этаж
    s.box(583, -13, 834, 594, -13, 834, "stone_bricks")
    s.box(583, -12, 834, 594, -12, 848, "spruce_planks")
    for x in (582, 595):
        s.box(x, -12, 834, x, -12, 848, "stone_bricks")
        panel(s, x, 835, x, 847, -11)
        s.box(x, -8, 834, x, -5, 844, WHITE)
        s.box(x, -11, 834, x, -9, 834, WHITE)
        s.box(x, -4, 834, x, -3, 846, WHITE)
    s.box(583, -12, 834, 594, -12, 834, "stone_bricks")
    s.box(583, -11, 834, 594, -9, 834, WHITE)
    panel(s, 583, 844, 594, 844, -11)
    panel(s, 587, 835, 587, 843, -11)
    panel(s, 588, 841, 594, 841, -11)
    panel(s, 592, 842, 592, 843, -11)
    # перекрытие с балками
    s.box(583, -8, 833, 594, -8, 844, "dark_oak_planks")
    for x in (585, 590, 593):
        s.log(x, -8, 835, x, -8, 843, "stripped_dark_oak_log", "z")
    # второй этаж: два эркера и углубление между ними
    s.box(583, -7, 844, 594, -5, 844, WHITE)
    for x0, x1 in ((583, 587), (591, 594)):
        s.box(x0, -7, 833, x1, -5, 833, WHITE)
    s.air(588, -8, 833, 590, -8, 833)
    s.box(588, -7, 834, 590, -5, 834, WHITE)
    for x in (587, 591):
        s.box(x, -7, 833, x, -5, 843, WHITE)
    s.box(583, -7, 839, 586, -5, 839, WHITE)
    s.box(592, -7, 839, 594, -5, 839, WHITE)
    s.box(583, -4, 833, 594, -4, 844, "dark_oak_planks")


def facade(s):
    # консоли под эркерами
    for x in (583, 585, 587, 591, 593, 594):
        s.stair(x, -9, 833, "s", WOOD, flip=True)
    for x in range(583, 595):  # тёмный брус по перекрытию
        if not 588 <= x <= 590:
            s.log(x, -8, 833, x, -8, 833, "dark_oak_log", "x")
    s.log(588, -8, 834, 590, -8, 834, "dark_oak_log", "x")
    # окна первого этажа со ставнями
    for a, b in ((584, 585), (592, 593)):
        s.box(a, -10, 834, b, -9, 834, "glass_pane")
        for x in (a - 1, b + 1):
            for y in (-10, -9):
                if s.name(x, y, 833) == "air":
                    s.trapdoor(x, y, 833, "s")
    # окна второго этажа
    for x in (584, 586, 592, 593):
        s.box(x, -6, 833, x, -5, 833, "glass_pane")
    s.box(589, -6, 834, 589, -5, 834, "glass_pane")
    for x in (588, 590):
        for y in (-6, -5):
            s.trapdoor(x, y, 833, "s")
    # вход под знаком «?»
    s.door(589, -11, 834, "n", hinge="left")
    s.log(588, -11, 834, 588, -9, 834, "stripped_dark_oak_log")
    s.log(590, -11, 834, 590, -9, 834, "stripped_dark_oak_log")
    s.put(589, -9, 834, "dark_oak_planks")
    s.steps(588, 833, 590, 833, "n", -12, "stone_brick", "stone_bricks")
    s.sign(589, -9, 833, "n", "?\n1823", color=0xFFFFE9B0)
    s.sign(588, -9, 833, "n", "Кафана\n„?“", color=0xFFFFFFFF)
    s.lamp(590, -9, 833)
    s.put(590, -8, 833, "dark_oak_fence")
    # заднее окно и окна во двор
    for x in (585, 593):
        s.box(x, -6, 844, x, -5, 844, "glass_pane")


def roof(s):
    for z in range(832, 847):
        n = min(z - 831, 847 - z)
        for x in range(583, 595):
            if n // 2:
                s.box(x, -3, z, x, -3 + n // 2 - 1, z, "brick_block")
            if n % 2:
                s.slab(x, -3 + n // 2, z, ROOF)
    for z in (832, 845):  # дощатый свес
        s.slabs(583, z, 594, z, -4, WOOD, top=True)
    s.slabs(588, 833, 590, 833, -4, WOOD, top=True)
    for x, z in ((586, 841), (592, 837)):  # трубы
        s.box(x, -1, z, x, 2, z, "brick_block")
        s.slab(x, 3, z, "smooth_stone")
    # пристройка: навес во двор
    s.box(583, -11, 848, 594, -9, 848, WHITE)
    s.slabs(583, 845, 594, 845, -7, ROOF)
    s.box(583, -8, 845, 594, -8, 846, "brick_block")
    s.slabs(583, 847, 594, 847, -8, ROOF)
    s.box(583, -9, 848, 594, -9, 848, "brick_block")
    s.slabs(583, 849, 594, 849, -9, ROOF)


def ground_floor(s):
    # большой зал слева, 4×9
    s.air(587, -11, 838, 587, -10, 839)
    for z, side in ((838, "n"), (839, "s")):  # арка
        s.stair(587, -9, z, side, WOOD, flip=True)
    s.box(583, -11, 836, 583, -11, 836, "dark_oak_planks")
    sofra(s, 585, -11, 836, "wen", "candle")
    sofra(s, 584, -11, 840, "nes", "flower")
    for z in range(842, 844):
        s.stair(583, -11, z, "w", "mangrove")
    for x, z in ((585, 837), (585, 841)):
        s.lamp(x, -9, z)
    s.banner(583, -9, 838, "e", "red", ("cbo", "yellow"), ("mr", "black"), ("bo", "yellow"))
    s.sign(583, -9, 841, "e", "Код Саборне\nцркве\n1892", "spruce_wall_sign")
    s.sign(586, -9, 836, "w", "Ечим Тома\n1826", "spruce_wall_sign")
    s.room("большой зал", 585, -11, 838)
    # главный зал, 7×6
    s.box(594, -11, 836, 594, -10, 838, "barrel", facing_direction=4, open_bit=False)
    s.box(592, -11, 838, 592, -11, 840, "dark_oak_planks")
    s.put(592, -10, 839, "brewing_stand")
    s.put(592, -10, 838, "cake")
    s.slab(592, -11, 836, "mangrove", top=True)
    s.slab(591, -11, 836, WOOD)
    s.put(592, -10, 836, "candle", candles=3, lit=True)
    s.box(594, -11, 840, 594, -9, 840, "bookshelf")
    s.put(594, -10, 840, "glass")
    sofra(s, 589, -11, 838, "nes", "candle")
    s.lamp(590, -9, 837)
    s.lamp(593, -9, 839)
    s.sign(588, -9, 836, "e", "Спорт\nполитика\nшах", "spruce_wall_sign")
    s.sign(594, -9, 837, "w", "Чорба\nЋевапи\nКафа\nРакија", "spruce_wall_sign")
    s.room("главный зал и шанк", 590, -11, 836)
    # сени с лестницей, 4×2
    s.air(589, -11, 841, 590, -10, 841)
    s.stair(589, -9, 841, "w", WOOD, flip=True)
    s.stair(590, -9, 841, "e", WOOD, flip=True)
    s.flight(591, -11, 843, "w", 4, WOOD, under="dark_oak_planks")
    s.lamp(588, -9, 842)
    s.room("сени с лестницей", 590, -11, 842)
    # кладовая и спуск в подвал
    s.door(593, -11, 841, "n")
    s.flight(594, -16, 839, "s", 5, "stone_brick")
    s.box(594, -11, 840, 594, -9, 840, "bookshelf")
    s.put(594, -10, 840, "glass")
    s.box(594, -10, 841, 594, -9, 841, "dark_oak_planks")
    s.lamp(593, -9, 843)
    s.room("кладовая", 593, -11, 842)


def cellar(s):
    for z, side in ((835, "n"), (840, "s")):  # своды: две пяты по длинным стенам
        s.box(583, -13, z, 593, -13, z, "brick_block")
        for x in range(583, 594):
            s.stair(x, -14, z, side, ROOF, flip=True)
    for z, side in ((836, "n"), (839, "s")):
        for x in range(583, 594):
            s.stair(x, -13, z, side, ROOF, flip=True)
    for z in (835, 840):  # подпружная арка делит подвал на два свода
        s.box(588, -16, z, 588, -13, z, "stone_bricks")
    s.stair(588, -14, 836, "n", "stone_brick", flip=True)
    s.stair(588, -14, 839, "s", "stone_brick", flip=True)
    s.box(588, -13, 836, 588, -13, 839, "stone_bricks")
    for x in (583, 584, 586):
        s.put(x, -16, 835, "barrel", facing_direction=3, open_bit=False)
        s.put(x, -16, 840, "barrel", facing_direction=2, open_bit=False)
    s.box(583, -16, 837, 583, -15, 838, "barrel", facing_direction=5, open_bit=False)
    s.put(590, -16, 835, "hay_block")
    s.put(591, -16, 835, "composter", composter_fill_level=5)
    s.put(590, -16, 840, "crafting_table")
    s.put(591, -16, 840, "cauldron")
    s.lamp(585, -13, 837)
    s.lamp(591, -13, 838)
    s.room("подвал, западный свод", 585, -16, 838)
    s.room("подвал, восточный свод", 591, -16, 837)


def upper_floor(s):
    y = -7
    # холл
    s.box(589, y, 842, 590, y, 842, "dark_oak_fence")
    s.rug(588, 836, 590, 840, y, "red", "black", "white")
    s.lamp(589, -5, 838)
    s.slab(588, y, 835, "mangrove")
    s.slab(590, y, 835, "mangrove")
    s.room("верхний холл", 589, y, 840)
    # комната с западным эркером
    s.door(587, y, 837, "e")
    for x in range(583, 587):
        s.stair(x, y, 834, "n", "mangrove")
    s.stair(583, y, 835, "w", "mangrove")
    sofra(s, 585, y, 836, "", "candle")
    s.rug(583, 836, 586, 838, y, "red", "brown", "yellow")
    s.lamp(585, -5, 837)
    s.portrait(583, -5, 837, "e", "red")
    s.room("комната с западным эркером", 586, y, 837)
    # спальня
    s.door(587, y, 841, "e")
    s.bed(584, y, 843, "w", "red")
    s.chest(585, y, 843, "n")
    s.put(583, y, 840, "bookshelf")
    s.rug(584, 841, 586, 842, y, "white", "red")
    s.lamp(585, -5, 841)
    s.room("спальня", 585, y, 841)
    # комната с восточным эркером
    s.door(591, y, 837, "w")
    for x in range(592, 595):
        s.stair(x, y, 834, "n", "mangrove")
    s.stair(594, y, 835, "e", "mangrove")
    s.slab(594, y, 837, "mangrove", top=True)
    s.pot(594, y + 1, 837, "poppy")
    s.rug(592, 835, 593, 838, y, "red", "white")
    s.lamp(593, -5, 836)
    s.room("комната с восточным эркером", 593, y, 837)
    # верхняя кухня
    s.door(591, y, 841, "w")
    s.facing(594, y, 840, "furnace", "w")
    s.put(594, y, 841, "cauldron")
    s.put(594, y, 842, "crafting_table")
    s.put(594, y, 843, "barrel", facing_direction=4, open_bit=False)
    s.lamp(593, -5, 842)
    s.room("верхняя кухня", 593, y, 842)


def back(s):
    # проход во двор
    s.door(585, -11, 844, "s")
    panel(s, 587, 845, 587, 847, -11)
    s.door(585, -11, 848, "s")
    s.lamp(584, -9, 846)
    s.put(583, -11, 845, "barrel", facing_direction=5, open_bit=False)
    s.steps(584, 849, 586, 849, "s", -12, "stone_brick", "stone_bricks")
    # кухня
    s.door(587, -11, 846, "w")
    s.facing(590, -11, 847, "furnace", "n")
    s.facing(591, -11, 847, "smoker", "n")
    s.facing(592, -11, 847, "furnace", "n")
    s.put(593, -11, 847, "cauldron")
    s.put(594, -11, 847, "barrel", facing_direction=2, open_bit=False)
    s.put(590, -11, 845, "crafting_table")
    s.slab(591, -11, 845, "smooth_stone", top=True)
    s.slab(592, -11, 845, "smooth_stone", top=True)
    s.put(592, -10, 845, "cake")
    s.put(594, -11, 845, "barrel", facing_direction=4, open_bit=False)
    s.box(589, -10, 848, 589, -10, 848, "glass_pane")
    s.box(593, -10, 848, 593, -10, 848, "glass_pane")
    s.lamp(591, -9, 846)
    s.room("кухня", 589, -11, 846)


def garden(s):
    s.ground(583, 850, 594, 856, -12, "cobblestone")
    s.box(583, -13, 849, 594, -13, 849, "cobblestone")
    for x in range(582, 596):
        s.put(x, -12, 857, "spruce_fence")
    for z in range(849, 857):
        s.put(582, -12, z, "spruce_fence")
    for x, z in ((585, 853), (589, 854), (593, 852)):
        s.put(x, -12, z, "spruce_fence")
        s.put(x, -11, z, "red_carpet")
        s.stair(x - 1, -12, z, "w", "spruce")
        s.stair(x + 1, -12, z, "e", "spruce")
    s.put(591, -13, 855, "grass_block")
    s.tree(591, 855, 8, 3, "azalea_leaves", "oak_log")
    for x in (583, 587, 594):  # фонари и связки перца под навесом
        s.lamp(x, -10, 849)
    s.box(588, -12, 849, 590, -12, 849, "azalea_leaves")
    s.room("двор", 587, -12, 852)


def terrace(s):
    for x0, x1, y, cx in ((583, 586, -12, 585), (591, 594, -11, 593)):
        s.ground(x0, 829, x1, 831, y, "polished_andesite")
        s.box(cx, y, 830, cx, y + 2, 830, "dark_oak_fence")
        s.box(cx - 1, y + 3, 829, cx + 1, y + 3, 831, "red_wool")
        s.stair(cx - 1, y, 830, "w", WOOD)
        s.stair(cx + 1, y, 830, "e", WOOD)


def build(s):
    shell(s)
    roof(s)
    facade(s)
    cellar(s)
    ground_floor(s)
    upper_floor(s)
    back(s)
    garden(s)
    terrace(s)
