"""Унутрашња Стамбол-капија. Источники и что додумано: INTERIORS.md.

Ось прохода x=910, внешний портал на юге (z=374), выход к Сахат-капији на севере. Ноги в проходе и караульных -4,
у северного выхода -5,5. Крыша в блоке Y=4, на ней земля и две сторожевые башенки.
"""
TITLE = "Стамбол-капија"
OSM = [967400259]
C = 910
STONE = ["smooth_sandstone"] * 4 + ["sandstone"] * 3 + ["cut_sandstone", "end_bricks"]
BRICK = ["brick_block"] * 6 + ["hardened_clay"]


def mass(s):
    s.box(899, -9, 349, 921, 3, 373, "stone_bricks")
    s.box(899, 4, 349, 921, 4, 373, "grass_block")
    s.box(908, 4, 351, 912, 4, 371, "stone_bricks")
    s.box(900, 4, 369, 920, 4, 371, "stone_bricks")
    s.box(899, 4, 349, 921, 4, 350, "stone_bricks")
    s.mix(899, -5, 349, 921, 4, 349, BRICK)
    s.mix(899, -5, 373, 921, 4, 373, BRICK)
    s.mix(899, -5, 373, 921, -4, 373, STONE)
    s.mix(903, -5, 373, 917, 4, 373, STONE)
    s.mix(905, -5, 349, 915, 4, 349, STONE)
    s.mix(899, -5, 350, 899, 4, 372, BRICK)
    s.mix(921, -5, 350, 921, 4, 372, BRICK)
    s.mix(905, -5, 374, 915, 4, 374, STONE)


def passage(s):
    for z in range(349, 375):
        feet = -4 if z >= 354 else -4 - ((354 - z + 1) // 2) / 2
        s.ground(908, z, 912, z, feet, "cobblestone", "stone_bricks")
        s.air(908, -3, z, 912, 0, z)
        s.air(909, 1, z, 911, 1, z)
        for x, up in ((908, "w"), (912, "e")):
            s.stair(x, 0, z, up, "smooth_sandstone", flip=True)
        s.mix(907, -4, z, 907, 0, z, STONE)
        s.mix(913, -4, z, 913, 0, z, STONE)
        s.mix(908, 2, z, 912, 2, z, STONE)
        s.mix(908, 1, z, 908, 1, z, STONE)
        s.mix(912, 1, z, 912, 1, z, STONE)
    s.ground(908, 344, 915, 348, -5.5, "polished_andesite", "stone")
    s.ground(904, 375, 913, 377, -4, "polished_andesite", "stone")
    for z in (352, 359, 366, 371):
        s.lamp(C, 1, z)
    for z in (369, 370, 371):  # распахнутые створки, дуб в железе
        for y in range(-4, 0):
            s.trapdoor(908, y, z, "w", "iron_trapdoor" if y == -2 else "dark_oak_trapdoor")
            s.trapdoor(912, y, z, "e", "iron_trapdoor" if y == -2 else "dark_oak_trapdoor")
    s.room("проход, внешний портал", C, -4, 372)
    s.room("проход, выход к Сахат-капији", C, -5, 351)


def portal(s):
    """Внешний портал: выступ, арка, ниши, герб, аттик с кирпичными плечами."""
    for x in (906, 914):
        s.air(x, -4, 374, x, -2, 374)
        s.stair(x, -2, 374, "w" if x < C else "e", "smooth_sandstone", flip=True)
    s.box(907, 2, 374, 913, 2, 374, "cut_sandstone")
    s.box(907, -4, 374, 907, 1, 374, "cut_sandstone")
    s.box(913, -4, 374, 913, 1, 374, "cut_sandstone")
    s.put(C, 2, 374, "chiseled_sandstone")
    s.box(909, 3, 374, 911, 4, 374, "chiseled_sandstone")
    s.put(C, 4, 374, "chiseled_deepslate")
    for x in range(904, 917):
        s.slab(x, 5, 374, "smooth_sandstone")
    s.mix(903, 5, 373, 917, 6, 373, STONE)
    for x in range(903, 918):
        s.slab(x, 7, 373, "smooth_sandstone")
    for x in [902, 918]:
        s.mix(x, 5, 373, x, 5, 373, BRICK)
        s.slab(x, 6, 373, "brick")
    s.sign(905, 0, 375, "s", "Унутрашња\nСтамбол\nкапија\nXVIII век", color=0xFFFFD75E)
    # северная сторона проще: каменная арка в кирпичной стене
    s.box(907, 2, 349, 913, 2, 349, "cut_sandstone")
    s.put(C, 2, 349, "chiseled_sandstone")
    s.mix(899, 5, 349, 921, 5, 349, BRICK)
    for x in range(899, 922, 2):
        s.slab(x, 6, 349, "brick")


def turret(s, x):
    """Гверита: кирпичная будка часового над углом стены."""
    s.mix(x - 1, 3, 371, x + 1, 8, 373, BRICK)
    s.box(x - 1, 4, 371, x + 1, 4, 373, "cut_sandstone")
    s.air(x, 5, 371, x, 7, 372)
    s.put(x, 7, 371, "brick_block")
    s.put(x, 6, 373, "iron_bars")
    out = -1 if x < C else 1
    s.put(x + out, 6, 372, "iron_bars")
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            if a or b:
                up = ("w" if a > 0 else "e") if a and not b else ("n" if b > 0 else "s")
                s.stair(x + a, 9, 372 + b, up, "brick")
    s.put(x, 9, 372, "brick_block")
    s.slab(x, 10, 372, "brick")
    s.lamp(x, 8, 372) if s.name(x, 8, 372) == "air" else s.put(x, 7, 372, "lantern", hanging=True)
    s.room("башенка " + ("западная" if x < C else "восточная"), x, 5, 372)


def rooms(s):
    for x0, x1, z0, z1 in ((901, 905, 353, 359), (901, 905, 362, 368), (915, 919, 353, 359), (915, 919, 362, 370)):
        s.air(x0, -4, z0, x1, -1, z1)
        s.box(x0, -5, z0, x1, -5, z1, "polished_andesite")
        for z in range(z0, z1 + 1):  # сводчатый потолок
            s.stair(x0, -1, z, "w", "brick", flip=True)
            s.stair(x1, -1, z, "e", "brick", flip=True)
        s.box(x0, 0, z0, x1, 0, z1, "brick_block")
        s.lamp((x0 + x1) // 2, -1, z0 + 1)
        s.lamp((x0 + x1) // 2, -1, z1 - 1)
    for z in (356, 365):
        for x0, x1, side, door in ((906, 907, "e", 907), (913, 914, "w", 913)):
            s.air(x0, -4, z, x1, -3, z)
            s.door(door, -4, z, side, "spruce_door")
    for z in (356, 365):  # бойницы
        s.air(900, -2, z, 900, -2, z)
        s.put(899, -2, z, "iron_bars")
        s.air(920, -2, z, 920, -2, z)
        s.put(921, -2, z, "iron_bars")
    # западная караульная: нары, стол, печь
    for z in (353, 358):
        s.bed(902, -4, z, "w", "brown")
    s.slab(903, -4, 353, "spruce", top=True)
    s.put(903, -3, 353, "candle", candles=2, lit=True)
    s.stair(904, -4, 353, "e", "spruce")
    s.facing(901, -4, 356, "smoker", "e")
    s.chest(904, -4, 359, "n")
    s.sign(907, -2, 357, "e", "Стражара", "spruce_wall_sign")
    s.room("караульная", 904, -4, 356)
    # каземат: ядра, бочки, стойка с оружием
    for x, z in ((901, 362), (902, 362), (901, 363)):
        s.put(x, -4, z, "coal_block")
    s.put(901, -3, 362, "coal_block")
    for z in (367, 368):
        for x in (901, 902):
            s.put(x, -4, z, "barrel", facing_direction=1, open_bit=False)
    s.put(901, -3, 368, "barrel", facing_direction=1, open_bit=False)
    s.box(905, -4, 368, 905, -3, 368, "iron_bars")
    s.box(904, -4, 368, 904, -3, 368, "iron_bars")
    s.facing(903, -4, 362, "anvil", "e")
    s.sign(907, -2, 366, "e", "Каземат", "spruce_wall_sign")
    s.room("каземат с припасами", 904, -4, 365)
    # комната офицера
    s.slab(917, -4, 354, "dark_oak", top=True)
    s.slab(918, -4, 354, "dark_oak", top=True)
    s.put(918, -3, 354, "candle", candles=3, lit=True)
    s.stair(918, -4, 353, "n", "dark_oak")
    s.put(919, -4, 357, "cartography_table")
    s.bed(918, -4, 359, "e", "red")
    s.banner(919, -2, 355, "w", "red", ("cre", "white"), ("bo", "yellow"))
    s.rug(916, 355, 918, 357, -4, "red", "brown", "yellow")
    s.sign(913, -2, 357, "w", "Официр\nстраже", "spruce_wall_sign")
    s.room("комната офицера", 916, -4, 356)
    # лестница на крышу
    s.flight(918, -4, 369, "n", 9, "stone_brick", width=2, side="e", under="stone_bricks", clear=4)
    s.put(915, -4, 362, "barrel", facing_direction=1, open_bit=False)
    s.put(915, -4, 370, "barrel", facing_direction=1, open_bit=False)
    s.box(917, 5, 361, 917, 5, 367, "stone_brick_wall")
    s.box(918, 5, 367, 920, 5, 367, "stone_brick_wall")
    s.box(920, 5, 361, 920, 5, 366, "stone_brick_wall")
    s.put(917, 6, 367, "lantern")
    s.box(913, 4, 359, 920, 4, 360, "stone_bricks")
    s.sign(913, -2, 366, "w", "Бедем", "spruce_wall_sign")
    s.room("лестница на крышу", 916, -4, 366)
    s.room("крыша ворот", 915, 5, 360)


def flags(s):
    for x in (906, C, 914):
        s.put(x, 5, 370, "chiseled_sandstone")
        s.box(x, 6, 370, x, 12, 370, "iron_chain")
        for y, wool in ((12, "red_wool"), (11, "blue_wool"), (10, "white_wool")):
            s.box(x + 1, y, 370, x + 3 - (x == C) * 0, y, 370, wool)


def build(s):
    s.raze(899, 349, 921, 374)
    s.raze(908, 344, 915, 348)
    mass(s)
    passage(s)
    portal(s)
    rooms(s)
    turret(s, 900)
    turret(s, 920)
    flags(s)
    s.seal(897, 334, 923, 380, -10)
