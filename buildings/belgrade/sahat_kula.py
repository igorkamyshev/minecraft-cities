"""Сахат-кула, Сахат-капија под ней и галерея в Барочных воротах. Источники и что додумано: INTERIORS.md.

Юг игры это внешняя сторона крепости, север Горњи град. Ось ворот и башни x=927. Проход: ноги -2 у южного
портала и -4,5 у северного, крыша ворот в блоке Y=8, пол часовой комнаты Y=14, шлем с Y=21. Галерея: пол Y=-6.
"""
TITLE = "Сахат-кула"
OSM = [518868353, 967197274]
C, T = 927, 319  # ось и центр башни
STONE = ["smooth_sandstone"] * 4 + ["sandstone"] * 2 + ["cut_sandstone", "end_bricks"]
BRICK = ["brick_block"] * 5 + ["hardened_clay"]
WHITE, TRIM, DARK = "calcite", "smooth_quartz", "deepslate_tiles"


def octagon(r):
    """Восьмигранник шириной 2r+1."""
    cut = {4: 5, 3: 4, 2: 3, 1: 1}[r]
    return [(a, b) for a in range(-r, r + 1) for b in range(-r, r + 1) if abs(a) + abs(b) <= cut]


def gate(s):
    s.box(921, -8, 300, 933, 8, 327, "stone_bricks")
    s.mix(921, -5, 300, 933, 8, 300, STONE)
    s.mix(921, -3, 327, 933, 8, 327, STONE)
    for x in (921, 922, 932, 933):  # кирпич по краям внешней стены
        s.mix(x, 0, 327, x, 6, 327, BRICK)
    for z in (300, 327):
        s.box(921, 7, z, 933, 7, z, "cut_sandstone")
    # проход со сводом, пол плавно спускается к Горњем граду
    for z in range(300, 328):
        feet = -2 if z >= 314 else -2 - ((314 - z + 2) // 3) / 2
        s.ground(925, z, 929, z, max(feet, -4.5), "cobblestone", "stone_bricks")
        s.air(925, -1, z, 929, 2, z)
        s.air(926, 3, z, 928, 3, z)
        for x, up in ((925, "w"), (929, "e")):
            s.stair(x, 2, z, up, "brick", flip=True)
            s.mix(x + (-1 if up == "w" else 1), 1, z, x + (-1 if up == "w" else 1), 2, z, BRICK)
        s.mix(925, 4, z, 929, 4, z, BRICK)
    for z in (300, 327):  # каменные арки порталов
        for x, up in ((925, "w"), (929, "e")):
            s.stair(x, 2, z, up, "smooth_sandstone", flip=True)
        s.mix(923, 1, z, 924, 5, z, ["cut_sandstone"])
        s.mix(930, 1, z, 931, 5, z, ["cut_sandstone"])
        s.box(924, 4, z, 930, 4, z, "cut_sandstone")
        s.put(C, 4, z, "chiseled_sandstone")
    for z in range(303, 326, 6):
        s.lamp(C, 3, z)
    for z in (305, 311):  # глухие ниши
        for x in (924, 930):
            s.air(x, -2, z, x, 0, z + 1)
            s.put(x, -3, z, "stone_bricks")
            s.put(x, -3, z + 1, "stone_bricks")
    for z in (322, 323, 324):  # распахнутые створки ворот, окованные железом
        for y in range(-2, 2):
            s.trapdoor(925, y, z, "w", "iron_trapdoor" if y == 0 else "dark_oak_trapdoor")
            s.trapdoor(929, y, z, "e", "iron_trapdoor" if y == 0 else "dark_oak_trapdoor")
    # внешний портал: пилястры, карниз, парапет
    for x in (923, 931):
        s.mix(x, -2, 328, x, 6, 328, ["cut_sandstone"])
        s.put(x, 7, 328, "chiseled_sandstone")
    for x in range(921, 934):
        s.slab(x, 8, 328, "smooth_sandstone")
        s.mix(x, 9, 327, x, 9, 327, BRICK)
        if (x - C) % 2 == 0:
            s.slab(x, 10, 327, "brick")
    s.box(926, 6, 327, 928, 6, 327, "chiseled_sandstone")
    s.sign(923, 0, 329, "s", "Сахат капија\n1690-их\nСахат кула\nXVIII век", color=0xFFFFD75E)
    # деревянный мост у внешнего портала
    s.ground(924, 328, 930, 333, -2, "spruce_planks")
    s.ground(924, 334, 930, 334, -2, "polished_andesite")
    for x in (924, 930):
        s.box(x, -2, 329, x, -2, 333, "spruce_fence")
        s.put(x, -1, 329, "lantern")
        s.put(x, -1, 333, "lantern")
    s.ground(925, 298, 930, 299, -4.5, "polished_andesite")
    s.room("проход, внешний портал", C, -2, 326)
    s.room("проход, сторона Горњег града", C, -4, 302)


def guard(s):
    """Караульная и лестница на крышу в восточном бастионе."""
    s.box(931, -7, 317, 939, 3, 326, "stone_bricks")
    s.air(932, -2, 318, 937, 1, 324)
    s.box(932, -3, 318, 937, -3, 324, "polished_andesite")
    s.air(930, -2, 320, 931, 0, 320)
    s.door(931, -2, 320, "w", "spruce_door")
    s.box(931, -7, 305, 934, 8, 316, "stone_bricks")
    s.flight(932, -2, 317, "n", 11, "stone_brick", width=2, side="e", under="stone_bricks", clear=4)
    s.bed(937, -2, 319, "n", "brown")
    s.bed(936, -2, 319, "n", "brown")
    for z in (323, 324):
        s.put(937, -2, z, "barrel", facing_direction=1, open_bit=False)
    s.put(937, -1, 324, "barrel", facing_direction=4, open_bit=False)
    s.slab(934, -2, 323, "spruce", top=True)
    s.slab(935, -2, 323, "spruce", top=True)
    s.put(934, -1, 323, "candle", candles=3, lit=True)
    s.stair(934, -2, 324, "s", "spruce")
    s.stair(935, -2, 324, "s", "spruce")
    s.chest(932, -2, 324, "n")
    for x in (933, 936):
        s.lamp(x, 1, 321)
    s.put(931, 1, 314, "lantern")
    s.banner(937, 0, 322, "w", "red", ("mr", "white"), ("bo", "yellow"))
    s.sign(930, 0, 319, "w", "Стражара", "spruce_wall_sign")
    s.room("караульная", 934, -2, 321)
    # крыша ворот: дорожка, трава, выходы на бастионы
    s.box(922, 8, 302, 933, 8, 326, "grass_block")
    s.box(924, 8, 301, 930, 8, 326, "stone_bricks")
    s.air(932, 6, 307, 933, 8, 310)
    for i in range(7, 11):
        for x in (932, 933):
            s.stair(x, -2 + i, 317 - i, "n", "stone_brick")
    s.box(931, 9, 306, 931, 9, 311, "stone_brick_wall")
    s.box(932, 9, 311, 934, 9, 311, "stone_brick_wall")
    s.box(921, 9, 300, 933, 9, 300, "stone_brick_wall")
    s.box(931, 8, 304, 933, 8, 306, "stone_bricks")
    s.box(924, 8, 304, 931, 8, 305, "stone_bricks")
    for z in range(312, 316):  # спуск на траву западного бастиона и восточного
        for x in (919, 920, 921, 934, 935, 936):
            top = max(y for y in range(-3, 12) if s.name(x, y, z) != "air")
            if top >= 9:
                s.air(x, 9, z, x, 11, z)
                s.slab(x, 9, z, "stone_brick")
    s.room("крыша ворот", 926, 9, 304)


def tower(s):
    for a, b in octagon(3):
        s.box(C + a, 9, T + b, C + a, 20, T + b, WHITE)
    for a, b in octagon(4):
        if (a, b) in octagon(3):
            continue
        x, z = C + a, T + b
        s.slab(x, 9, z, "smooth_sandstone")
        s.slab(x, 14, z, TRIM, top=True)
        s.slab(x, 20, z, TRIM, top=True)
        s.slab(x, 21, z, "polished_deepslate")
    s.air(C - 1, 9, T - 1, C + 1, 13, T + 1)
    s.box(C, 9, T, C, 14, T, "smooth_sandstone")
    # винтовая лестница: ступень на стороне, площадка на углу, четыре блока за оборот
    s.stair(C + 1, 9, T, "s", "smooth_sandstone")
    s.put(C + 1, 9, T + 1, "smooth_sandstone")
    s.box(C, 9, T + 1, C, 9, T + 1, "smooth_sandstone")
    s.stair(C, 10, T + 1, "w", "smooth_sandstone")
    s.box(C - 1, 9, T + 1, C - 1, 10, T + 1, "smooth_sandstone")
    s.box(C - 1, 9, T, C - 1, 10, T, "smooth_sandstone")
    s.stair(C - 1, 11, T, "n", "smooth_sandstone")
    s.put(C - 1, 11, T - 1, "smooth_sandstone")
    s.stair(C, 12, T - 1, "e", "smooth_sandstone")
    s.put(C + 1, 12, T - 1, "smooth_sandstone")
    s.stair(C + 1, 13, T, "s", "smooth_sandstone")
    s.put(C + 1, 13, T + 1, "smooth_sandstone")
    s.air(C - 1, 14, T - 1, C + 1, 14, T - 1)
    s.air(C + 1, 14, T, C + 1, 14, T + 1)
    s.stair(C, 14, T + 1, "w", "smooth_sandstone")
    s.air(C, 9, T - 3, C, 10, T - 2)
    s.door(C, 9, T - 3, "n", "spruce_door")
    s.lamp(C + 1, 12, T, name="lantern")
    s.put(C, 9, T - 4, "air")
    for a, b in ((0, 3), (3, 0), (-3, 0)):  # щели-окна на лестнице
        s.put(C + a, 12, T + b, "glass_pane")
        s.air(C + a - (a > 0) + (a < 0), 12, T + b - (b > 0), C + a - (a > 0) + (a < 0), 12, T + b - (b > 0))
    # часовая комната
    for a, b in octagon(2):
        s.air(C + a, 15, T + b, C + a, 20, T + b)
        if abs(a) == 2 or abs(b) == 2:
            s.put(C + a, 14, T + b, "spruce_planks")
    s.box(C - 1, 14, T, C - 1, 14, T + 1, "spruce_planks")
    s.box(C - 1, 21, T - 1, C + 1, 21, T + 1, DARK)
    for d, (a, b) in dict(n=(0, -3), s=(0, 3), w=(-3, 0), e=(3, 0)).items():
        for t in (-1, 0, 1):
            x, z = (C + t, T + b) if b else (C + a, T + t)
            s.box(x, 15, z, x, 16, z, "glass_pane")
            for y in (17, 18, 19):  # циферблат 3×3
                s.put(x, y, z, "polished_blackstone" if t and y != 18 else "white_concrete")
        x, z = C + a + (a > 0) - (a < 0), T + b + (b > 0) - (b < 0)
        face = dict(n=2, s=3, w=4, e=5)[d]
        s.put(x, 18, z, "end_rod", facing_direction=face)
        s.put(x, 19, z, "polished_blackstone_button", facing_direction=face, button_pressed_bit=False)
    # механизм: шестерни, гири на цепях, два гонга
    s.put(C, 15, T, "waxed_cut_copper")
    s.put(C, 16, T, "waxed_copper_grate")
    s.box(C, 17, T, C, 20, T, "iron_chain")
    s.put(C - 1, 15, T, "grindstone", attachment="standing", direction=1)
    s.bell(C - 1, 20, T - 1)
    s.bell(C + 1, 20, T - 1)
    s.box(C - 1, 15, T - 1, C + 1, 15, T - 1, "air")
    for x, z in ((C + 1, T + 2), (C + 2, T - 1)):
        s.lamp(x, 20, z, chain=1)
    s.sign(C - 2, 17, T - 1, "e", "Часовник:\nтегови и\nдва гонга", "spruce_wall_sign")
    s.room("башня, низ", C, 9, T - 1)
    s.room("часовая комната", C - 2, 15, T)
    # шлем
    for r, y in ((3, 21), (3, 22), (2, 23), (2, 24), (1, 25)):
        for a, b in octagon(r):
            rim = (a, b) not in octagon(r - 1) if r > 1 else (a, b) != (0, 0)
            if y in (22, 24) and rim and (a == 0 or b == 0 or abs(a) != abs(b)):
                s.stair(C + a, y, T + b, ("w" if a > 0 else "e") if abs(a) > abs(b) else ("n" if b > 0 else "s"), "deepslate_tile")
            else:
                s.put(C + a, y, T + b, DARK)
    s.box(C, 26, T, C, 27, T, "polished_deepslate_wall")
    s.put(C, 28, T, "lightning_rod", facing_direction=1, powered_bit=False)


def gallery(s):
    """Барочные ворота рядом с Сахат-капијом: замурованный проход, теперь галерея крепости."""
    s.box(913, -9, 303, 920, 0, 323, "stone_bricks")
    s.mix(913, -6, 303, 920, 5, 303, STONE)
    s.air(914, -5, 305, 919, -3, 322)
    s.air(915, -2, 305, 918, -2, 322)
    for z in range(305, 323):
        s.stair(914, -2, z, "w", "brick", flip=True)
        s.stair(919, -2, z, "e", "brick", flip=True)
        s.mix(915, -1, z, 918, -1, z, BRICK)
        s.box(914, -6, z, 919, -6, z, "brick_block")  # кирпичный тротуар вдоль стен
        s.box(916, -6, z, 917, -6, z, "cobblestone")  # калдрма
    s.air(916, -5, 303, 917, -3, 304)
    s.doors(916, 304, 917, 304, -5, "n", "spruce_door")
    s.box(916, -3, 304, 917, -3, 304, "glass_pane")
    for x in (915, 918):
        s.box(x, -5, 302, x, -3, 302, "cut_sandstone")
    s.ground(914, 301, 919, 302, -5, "polished_andesite")
    for x, up in ((914, "e"), (919, "w")):
        s.box(x, -5, 302, x, -2, 302, "cut_sandstone")
    s.box(914, -1, 302, 919, -1, 302, "chiseled_sandstone")
    s.sign(915, -2, 302, "n", "Галерија\nБеоградске\nтврђаве", color=0xFFFFD75E)
    s.box(915, -2, 303, 918, -2, 303, "cut_sandstone")
    s.sign(915, -2, 302, "n", "Галерија\nБеоградске\nтврђаве", color=0xFFFFD75E)
    for z in (307, 313, 319):
        s.lamp(916, -2, z)
        s.lamp(917, -2, z)
    # макет крепости: бастионы, ров, башня
    s.box(916, -5, 311, 917, -5, 316, "spruce_planks")
    for z in range(311, 317):
        for x in (916, 917):
            s.put(x, -4, z, "green_carpet")
    for x, z in ((916, 311), (917, 311), (916, 316), (917, 316)):
        s.put(x, -4, z, "stone_brick_wall")
    s.slab(916, -4, 313, "brick")
    s.slab(917, -4, 314, "stone_brick")
    s.put(917, -4, 312, "white_candle", candles=1, lit=False)
    # римские статуи и надгробия вдоль стен
    for z, body in ((308, "quartz_pillar"), (312, "chiseled_quartz_block"), (316, "quartz_pillar"), (320, "chiseled_sandstone")):
        for x in (914, 919):
            s.put(x, -5, z, "polished_andesite")
            s.put(x, -4, z, body if x == 914 else "chiseled_stone_bricks")
            s.slab(x, -3, z, "smooth_quartz" if x == 914 else "stone_brick")
    for z in (310, 314, 318):
        s.portrait(914, -4, z, "e", "blue")
        s.sign(919, -4, z, "w", {310: "Римски кастел\nСингидунум", 314: "Деспот\nСтефан\nЛазаревић", 318: "Барокна\nкапија\n1717–1739"}[z], "spruce_wall_sign")
    s.put(915, -5, 322, "cartography_table")
    s.lectern(918, -5, 322, "n")
    s.box(916, -5, 322, 917, -4, 322, "brick_block")
    s.room("галерея крепости", 915, -5, 309)
    s.room("галерея, дальний конец", 918, -5, 320)


def build(s):
    s.raze(921, 299, 933, 328)
    gallery(s)
    gate(s)
    guard(s)
    tower(s)
    s.seal(911, 286, 936, 336, -9)
