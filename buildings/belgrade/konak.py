"""Конак кнегиње Љубице с хамамом. Источники и что додумано: INTERIORS.md.

Восток игры это улица и парадный вход, запад это сад и Сава. Пол подвала в блоке Y=-16,
первого этажа Y=-11, второго Y=-6, потолок Y=-1.
"""
import numpy as np

from craft import depth, dilate

TITLE = "Конак кнегиње Љубице"
OSM = [38575518, 1330662187, 1330662186]
WALL, TRIM, ROOF = "calcite", "smooth_quartz", "brick"
LOW, UP = -10, -5  # высота ног на этажах
WEST = [(516, 862), (515, 863), (514, 864), (513, 865), (513, 866), (513, 867), (514, 868), (515, 869), (516, 870)]
EAST = [(534, 861), (535, 862), (536, 863), (537, 864), (537, 865), (537, 866), (537, 867), (537, 868), (536, 869), (535, 870), (534, 871)]
WEST_IN = [(516, z) for z in range(863, 870)] + [(515, z) for z in range(864, 869)] + [(514, z) for z in range(865, 868)]
EAST_IN = [(534, z) for z in range(862, 871)] + [(535, z) for z in range(863, 870)] + [(536, z) for z in range(864, 869)]
ROOMS_X = (517, 523, 529)


def shell(s):
    s.box(516, -17, 852, 534, -17, 880, "stone_bricks")
    s.box(516, -16, 852, 534, -12, 880, "stone_bricks")
    s.air(517, -15, 853, 533, -12, 879)
    s.box(516, -11, 852, 534, -1, 880, WALL)
    for y, wood in ((LOW, "spruce_planks"), (UP, "dark_oak_planks")):
        s.box(517, y - 1, 853, 533, y - 1, 879, wood)
        s.air(517, y, 853, 533, y + 3, 879)
        for z in (860, 872):
            s.box(517, y, z, 533, y + 3, z, WALL)
        for x in (522, 528):
            s.box(x, y, 853, x, y + 3, 859, WALL)
            s.box(x, y, 873, x, y + 3, 879, WALL)
    s.box(517, -1, 853, 533, -1, 879, "spruce_planks")
    # западный эркер на оба этажа, под ним цоколь; восточный только на втором, над входом
    for x, z in WEST:
        s.box(x, -17, z, x, -12, z, "stone_bricks")
        s.box(x, -11, z, x, -1, z, WALL)
    for x, z in WEST_IN:
        s.box(x, -17, z, x, -12, z, "stone_bricks")
        for y in (LOW, UP):
            s.put(x, y - 1, z, "spruce_planks")
            s.air(x, y, z, x, y + 3, z)
        s.put(x, -1, z, "spruce_planks")
    for x, z in EAST:
        s.box(x, UP - 1, z, x, -1, z, WALL)
    for x, z in EAST_IN:
        s.put(x, UP - 1, z, "dark_oak_planks")
        s.air(x, UP, z, x, UP + 3, z)
        s.put(x, -1, z, "spruce_planks")


def window(s, x, z, out, y):
    """Высокое окно с тёмной рамой и белым карнизом снаружи."""
    dx, dz = {"n": (0, -1), "s": (0, 1), "w": (-1, 0), "e": (1, 0)}[out]
    s.box(x, y + 1, z, x, y + 2, z, "glass_pane")
    if s.name(x + dx, y + 3, z + dz) == "air":
        s.slab(x + dx, y + 3, z + dz, TRIM)


def openings(s):
    for y in (LOW, UP):
        for x0 in ROOMS_X:
            for x in (x0 + 1, x0 + 3):
                window(s, x, 852, "n", y)
                if y == UP or x0 == 529:
                    window(s, x, 880, "s", y)
        for z in (855, 857, 875, 877):
            window(s, 516, z, "w", y)
            window(s, 534, z, "e", y)
        for x, z in ((515, 863), (513, 865), (513, 867), (515, 869)):
            s.box(x, y + 1, z, x, y + 2, z, "glass_pane")
    for x, z in ((535, 862), (537, 864), (537, 866), (537, 868), (535, 870)):
        s.box(x, UP + 1, z, x, UP + 2, z, "glass_pane")
    for z in (862, 870):
        window(s, 534, z, "e", LOW)
    window(s, 516, 861, "w", LOW)
    window(s, 516, 861, "w", UP)
    window(s, 516, 871, "w", UP)
    # тёмный пояс между этажами и под карнизом
    ring = np.zeros((40, 50), bool)
    ring[516 - 505 : 535 - 505, 852 - 840 : 881 - 840] = True
    for x, z in WEST + WEST_IN + EAST + EAST_IN:
        ring[x - 505, z - 840] = True
    edge = dilate(ring) & ~ring
    for i, k in np.argwhere(edge):
        x, z = 505 + i, 840 + k
        s.slab(x, -1, z, "dark_oak", top=True)
        if s.name(x, UP - 1, z) == "air" and x < 535:
            s.slab(x, UP - 1, z, TRIM, top=True)
    return ring


def roof(s, ring):
    wide = dilate(ring)
    d = depth(wide)
    for i, k in np.argwhere(wide):
        x, z, n = 505 + i, 840 + k, int(d[i, k])
        if n // 2:
            s.box(x, 0, z, x, n // 2 - 1, z, "brick_block")
        if n % 2:
            s.slab(x, n // 2, z, ROOF)
    # восьмиугольный фонарь посередине
    for x in range(522, 529):
        for z in range(863, 870):
            a, c = abs(x - 525), abs(z - 866)
            if a + c <= 3 and max(a, c) <= 2:
                rim = a + c == 3 or max(a, c) == 2
                s.box(x, 5, z, x, 9, z, TRIM if rim else "air")
                s.put(x, 5, z, TRIM if rim else "glowstone")
                if rim and (a == 0 or c == 0):
                    s.box(x, 7, z, x, 8, z, "glass_pane")
            if a + c <= 4 and max(a, c) <= 3:
                s.slab(x, 10, z, ROOF)
            if max(a, c) <= 1:
                s.put(x, 10, z, "brick_block")
                s.slab(x, 11, z, ROOF)
    s.box(525, 11, 866, 525, 11, 866, "brick_block")
    s.put(525, 12, 866, "lightning_rod", facing_direction=1, powered_bit=False)
    # восемь белых труб с башенками
    for x, z, h in ((529, 862, 8), (529, 870, 8), (519, 856, 6), (525, 856, 6), (531, 856, 6), (519, 876, 6), (525, 876, 6), (531, 876, 6)):
        s.box(x, 1, z, x, h - 1, z, WALL)
        s.put(x, h, z, "diorite_wall")
        s.slab(x, h + 1, z, ROOF)
    # изогнутый щипец с гербом над входом
    for y, half in ((0, 3), (1, 2), (2, 2), (3, 1)):
        s.box(537, y, 866 - half, 537, y, 866 + half, WALL)
    for y, half in ((1, 3), (3, 2), (4, 1)):
        s.stair(537, y, 866 - half, "s", TRIM)
        s.stair(537, y, 866 + half, "n", TRIM)
    s.put(537, 4, 866, TRIM)
    for z, y, b in ((865, 1, "red_concrete"), (867, 1, "red_concrete"), (866, 1, "white_concrete"), (866, 2, "white_concrete"), (865, 2, "red_concrete"), (867, 2, "red_concrete"), (866, 3, "gold_block")):
        s.put(537, y, z, b)


def basement(s):
    s.box(517, -16, 853, 533, -16, 879, "brick_block")
    for z in (860, 872):
        s.box(517, -15, z, 533, -12, z, "stone_bricks")
        for x in (519, 525, 531):  # арки между галереями
            s.air(x - 1, -15, z, x + 1, -13, z)
            s.stair(x - 1, -13, z, "w", "stone_brick", flip=True)
            s.stair(x + 1, -13, z, "e", "stone_brick", flip=True)
    for z0, z1 in ((853, 859), (861, 871), (873, 879)):  # сводчатый потолок
        for z, up in ((z0, "n"), (z1, "s")):
            for x in range(517, 534):
                s.stair(x, -12, z, up, ROOF, flip=True)
        for x in (522, 528):
            for z, up in ((z0, "n"), (z1, "s")):
                s.box(x, -15, z, x, -12, z, "stone_bricks")
            s.box(x, -12, z0 + 1, x, -12, z1 - 1, "stone_bricks")
            s.stair(x, -13, z0 + 1, "n", "stone_brick", flip=True)
            s.stair(x, -13, z1 - 1, "s", "stone_brick", flip=True)
    for z in (856, 866, 876):
        for x in (519, 525, 531):
            s.lamp(x, -12, z)
    for x in (518, 520):
        s.put(x, -15, 879, "barrel", facing_direction=2, open_bit=False)
        s.put(x, -15, 853, "barrel", facing_direction=3, open_bit=False)
    s.box(530, -15, 879, 532, -14, 879, "barrel", facing_direction=2, open_bit=False)
    for x, thing in ((519, "chiseled_sandstone"), (525, "gold_block"), (531, "chiseled_quartz_block")):
        s.put(x, -15, 868, "polished_blackstone")  # экспонаты на постаментах
        s.put(x, -14, 868, thing)
    for x in (524, 526):
        s.portrait(x, -13, 879, "n", "red")
        s.portrait(x, -13, 853, "s", "blue")
    s.door(516, -15, 856, "w")
    s.room("подвал, вход из сада", 518, -15, 856)
    s.room("подвал, средняя галерея", 526, -15, 866)
    s.room("подвал, южная галерея", 526, -15, 876)


def stairs(s):
    s.flight(531, LOW, 861, "w", 5, "dark_oak", width=2, side="s", under="dark_oak_planks")
    s.air(531, UP - 1, 861, 531, UP - 1, 862)
    s.box(528, UP, 863, 532, UP, 863, "dark_oak_fence")
    s.box(532, UP, 861, 532, UP, 862, "dark_oak_fence")
    s.flight(527, -15, 871, "e", 5, "stone_brick", under="stone_bricks")
    s.box(527, LOW, 870, 530, LOW, 870, "dark_oak_fence")
    s.put(527, LOW, 871, "dark_oak_fence")


def divan(s, cells, y, wood):
    """Диван полукругом вдоль окон эркера."""
    for x, z, up in cells:
        s.stair(x, y, z, up, wood)


def lower_hall(s):
    # парадный вход с улицы
    s.air(534, LOW, 865, 534, LOW + 2, 867)
    s.doors(534, 865, 534, 867, LOW, "e", "dark_oak_door", opened=True)
    s.box(534, LOW + 2, 865, 534, LOW + 2, 867, "glass_pane")
    for z in (864, 868):
        s.box(535, LOW - 1, z, 535, LOW + 3, z, "quartz_pillar")
    # диванхана: помост на две ступени выше холла, столбы и парапеты
    s.box(517, LOW, 863, 521, LOW, 869, "spruce_planks")
    for x, z in WEST_IN:
        s.put(x, LOW, z, "spruce_planks")
    for z in range(864, 869):
        s.slab(522, LOW, z, "spruce")
    y = LOW + 1
    for z in (863, 869):
        for x in (517, 521):
            s.log(x, y, z, x, y + 2, z, "stripped_dark_oak_log")
        s.box(518, y, z, 520, y, z, "dark_oak_fence")
    s.put(521, y, 864, "dark_oak_fence")
    s.put(521, y, 868, "dark_oak_fence")
    for z in (864, 868):
        s.stair(521, y + 2, z, "n" if z == 864 else "s", "dark_oak", flip=True)
    divan(s, [(516, 863, "n"), (515, 864, "n"), (514, 865, "w"), (514, 866, "w"), (514, 867, "w"), (515, 868, "s"), (516, 869, "s")], y, "mangrove")
    s.rug(515, 865, 520, 867, y, "red", "brown", "yellow")
    s.air(518, y, 866, 518, y, 866)
    s.put(518, y, 866, "cauldron", cauldron_liquid="water", fill_level=0)  # мангал
    s.lamp(517, y + 2, 866)
    s.room("нижняя диванхана", 520, y, 866)
    # боковой проход и широкая лестница в сад
    s.air(516, LOW, 870, 516, LOW + 1, 871)
    s.doors(516, 870, 516, 871, LOW, "w")
    s.rug(524, 865, 532, 867, LOW, "red", "white", "red")
    for x in (524, 530):
        s.lamp(x, LOW + 3, 866, chain=1)
    s.lamp(519, LOW + 3, 861)
    s.lamp(519, LOW + 3, 871)
    s.chest(526, LOW, 861, "s")
    for x in (520, 522):
        s.portrait(x, LOW + 2, 871, "n", "red" if x == 520 else "blue")
    s.pot(523, LOW, 861, "azalea")
    s.room("нижний холл", 526, LOW, 866)
    s.room("проход к садовой лестнице", 518, LOW, 871)
    s.room("проход вдоль лестницы", 519, LOW, 861)


def upper_hall(s):
    y = UP
    divan(s, [(535, 863, "n"), (536, 864, "e"), (536, 865, "e"), (536, 866, "e"), (536, 867, "e"), (536, 868, "e"), (535, 869, "s"), (534, 862, "n"), (534, 870, "s")], y, "warped")
    s.rug(530, 864, 535, 868, y, "blue", "light_blue", "white")
    s.air(533, y, 866, 533, y, 866)
    s.slab(533, y, 866, "mangrove", top=True)
    s.put(533, y + 1, 866, "candle", candles=3, lit=True)
    s.lamp(534, y + 3, 866)
    s.lamp(529, y + 3, 867, chain=1)
    s.room("верхняя диванхана", 534, y, 868)
    divan(s, [(516, 863, "n"), (515, 864, "n"), (514, 865, "w"), (514, 866, "w"), (514, 867, "w"), (515, 868, "s"), (516, 869, "s")], y, "dark_prismarine")
    s.rug(516, 865, 520, 867, y, "gray", "light_blue", "white")
    s.lamp(517, y + 3, 866)
    s.room("малая диванхана", 517, y, 866)
    s.rug(522, 865, 528, 867, y, "red", "brown", "yellow")
    s.lamp(524, y + 3, 866, chain=1)
    for x in (518, 520):
        s.portrait(x, y + 2, 861, "s", "red" if x == 518 else "black")
        s.portrait(x, y + 2, 871, "n", "blue" if x == 518 else "green")
    for x in (527, 530):
        s.portrait(x, y + 2, 871, "n", "black" if x == 527 else "red")
    s.chest(528, y, 871, "n")
    s.chest(521, y, 861, "s")
    s.sign(524, y + 2, 871, "n", "Кнегиња\nЉубица\n1785–1843", "spruce_wall_sign")
    s.room("верхний холл", 526, y, 868)


class Room:
    """Комната 5×7 в местных координатах: u вдоль дома, v от наружной стены (0) к двери (6)."""

    def __init__(self, s, x0, north, y):
        self.s, self.x0, self.north, self.y = s, x0, north, y
        self.out, self.back = ("n", "s") if north else ("s", "n")

    def at(self, u, v):
        return self.x0 + u, 853 + v if self.north else 879 - v

    def side(self, d):
        return {"out": self.out, "in": self.back}.get(d, d)

    def put(self, u, v, name, h=0, **st):
        x, z = self.at(u, v)
        self.s.put(x, self.y + h, z, name, **st)

    def seat(self, u, v, back, wood):
        x, z = self.at(u, v)
        self.s.stair(x, self.y, z, self.side(back), wood)

    def table(self, u, v, wood, top="candle"):
        x, z = self.at(u, v)
        self.s.slab(x, self.y, z, wood, top=True)
        if top == "candle":
            self.s.put(x, self.y + 1, z, "candle", candles=3, lit=True)
        elif top:
            self.s.pot(x, self.y + 1, z, top)

    def rug(self, u0, v0, u1, v1, *colors):
        (a, b), (c, d) = self.at(u0, v0), self.at(u1, v1)
        self.s.rug(min(a, c), min(b, d), max(a, c), max(b, d), self.y, *colors)

    def lamp(self, u, v, chain=0):
        x, z = self.at(u, v)
        self.s.lamp(x, self.y + 3, z, chain=chain)

    def picture(self, u, v, face, coat):
        x, z = self.at(u, v)
        self.s.portrait(x, self.y + 2, z, self.side(face), coat)

    def door(self, u):
        x = self.x0 + u
        self.s.door(x, self.y, 860 if self.north else 872, self.back, hinge="left")

    def sign(self, u, text):
        """Табличка у двери со стороны холла."""
        z = 861 if self.north else 871
        self.s.sign(self.x0 + u, self.y + 2, z, self.back, text, "spruce_wall_sign")

    def visit(self, name, u, v):
        x, z = self.at(u, v)
        self.s.room(name, x, self.y, z)


def lower_rooms(s):
    r = Room(s, 517, True, LOW)  # восточный салон
    r.door(2)
    for u in range(5):
        r.seat(u, 0, "out", "mangrove")
    for v in (1, 2, 3):
        r.seat(0, v, "w", "mangrove")
    r.rug(1, 1, 4, 5, "red", "brown", "yellow")
    for u, v, top in ((2, 2, "candle"), (3, 4, "red_tulip")):
        r.table(u, v, "mangrove", top)
    r.lamp(3, 3)
    r.picture(4, 4, "w", "red")
    r.sign(3, "Источњачки\nсалон")
    r.visit("восточный салон", 2, 5)
    r = Room(s, 523, True, LOW)  # турецкий салон
    r.door(1)
    for u in (1, 2, 3):
        r.seat(u, 0, "out", "dark_oak")
    r.rug(1, 1, 3, 4, "black", "red", "yellow")
    r.table(2, 2, "dark_oak")
    r.put(4, 1, "dark_oak_planks")
    r.put(4, 1, "candle", 1, candles=4, lit=True)
    for h in (0, 1):  # зеркало в раме и ширма
        r.put(0, 3, "dark_oak_planks", h)
        x, z = r.at(4, 4)
        s.trapdoor(x, LOW + h, z, "n")
        x, z = r.at(3, 5)
        s.trapdoor(x, LOW + h, z, "e")
    r.put(0, 3, "light_blue_stained_glass", 1)
    r.lamp(2, 3)
    r.sign(2, "Турски\nсалон")
    r.visit("турецкий салон", 2, 5)
    r = Room(s, 529, True, LOW)  # касса
    r.door(4)
    for u in (0, 1, 2):
        r.put(u, 3, "spruce_planks")
    r.put(1, 3, "candle", 1, candles=2, lit=True)
    for u in (0, 1):
        r.put(u, 0, "bookshelf")
        r.put(u, 0, "bookshelf", 1)
    r.seat(1, 1, "out", "dark_oak")
    x, z = r.at(0, 5)
    s.lectern(x, LOW, z, "e")
    r.put(4, 0, "barrel", facing_direction=1, open_bit=False)
    r.lamp(2, 4)
    r.sign(3, "Благајна")
    r.visit("касса", 3, 5)
    r = Room(s, 529, False, LOW)  # гардероб
    r.door(4)
    for v in (0, 1, 2, 3):
        r.put(0, v, "dark_oak_fence")
        r.put(0, v, "dark_oak_slab", 1, minecraft__vertical_half="bottom")
    for u in (2, 3):
        r.seat(u, 0, "out", "spruce")
    x, z = r.at(4, 1)
    s.chest(x, LOW, z, "w")
    r.rug(2, 2, 3, 4, "gray", "light_gray")
    r.lamp(2, 3)
    r.sign(3, "Гардероба")
    r.visit("гардероб", 3, 4)
    r = Room(s, 523, False, LOW)  # проход в хамам
    r.door(1)
    r.rug(1, 0, 3, 5, "white", "light_blue")
    r.table(0, 3, "spruce", "white_tulip")
    r.seat(4, 3, "e", "spruce")
    r.seat(4, 2, "e", "spruce")
    r.lamp(2, 3)
    r.sign(2, "Хамам")
    r.visit("комната перед хамамом", 2, 4)
    r = Room(s, 517, False, LOW)  # комната княгини
    r.door(2)
    x, z = r.at(1, 1)
    s.bed(x + 1, LOW, z, "w", "red")
    s.bed(x + 1, LOW, r.at(1, 0)[1], "w", "red")
    for h in (0, 1):
        r.put(0, 2, "dark_oak_fence", h)
    r.put(0, 3, "dark_oak_planks")
    r.put(0, 3, "candle", 1, candles=3, lit=True)
    x, z = r.at(4, 0)
    s.chest(x, LOW, z, "w")
    r.table(4, 3, "mangrove", "poppy")
    r.seat(4, 4, "in", "mangrove")
    r.rug(1, 2, 3, 5, "red", "white", "red")
    r.picture(0, 4, "e", "purple")
    r.lamp(2, 3)
    r.sign(3, "Соба\nкнегиње\nЉубице")
    r.visit("комната княгини Любицы", 2, 4)


def upper_rooms(s):
    r = Room(s, 517, True, UP)  # бидермейер
    r.door(2)
    for u in (1, 2, 3):
        r.seat(u, 0, "out", "prismarine")
    r.table(2, 3, "spruce", "white_tulip")
    r.seat(1, 3, "w", "prismarine")
    r.seat(3, 3, "e", "prismarine")
    r.rug(1, 1, 3, 5, "green", "white", "green")
    r.put(0, 5, "dark_oak_planks")  # напольные часы
    r.put(0, 5, "glass", 1)
    r.put(0, 5, "gold_block", 2)
    r.put(4, 5, "bookshelf")
    r.picture(4, 2, "w", "black")
    r.lamp(2, 2, 1)
    r.sign(3, "Бидермајер\nпородице\nБарловац")
    r.visit("салон бидермейер", 3, 5)
    r = Room(s, 523, True, UP)  # спальня
    r.door(1)
    x, z = r.at(3, 0)
    s.bed(x, UP, r.at(3, 1)[1], "n", "blue")
    s.bed(x + 1, UP, r.at(4, 1)[1], "n", "blue")
    r.put(2, 0, "dark_oak_planks")
    r.put(2, 0, "candle", 1, candles=3, lit=True)
    x, z = r.at(0, 0)
    s.chest(x, UP, z, "e")
    r.put(4, 5, "barrel", facing_direction=1, open_bit=False)
    r.rug(1, 2, 3, 5, "blue", "white", "blue")
    r.lamp(2, 3)
    r.sign(2, "Спаваћа\nсоба")
    r.visit("спальня", 1, 4)
    r = Room(s, 529, True, UP)  # Наполеон III
    r.door(4)
    for u in (1, 2):
        r.seat(u, 0, "out", "polished_blackstone")
    r.seat(0, 2, "w", "polished_blackstone")
    r.seat(4, 1, "e", "polished_blackstone")
    r.table(2, 2, "polished_blackstone", "candle")
    for h in (0, 1):
        r.put(0, 5, "polished_blackstone", h)
        r.put(1, 5, "polished_blackstone" if h == 0 else "glass", h)
    r.put(0, 5, "gold_block", 2)
    r.rug(1, 1, 3, 4, "yellow", "black", "yellow")
    r.picture(0, 3, "e", "black")
    r.lamp(2, 3, 1)
    r.sign(3, "Салон\nНаполеон III")
    r.visit("салон Наполеона III", 3, 5)
    r = Room(s, 529, False, UP)  # alt deutsch
    r.door(4)
    r.table(2, 3, "dark_oak")
    r.table(1, 3, "dark_oak", "poppy")
    for u in (1, 2):
        r.seat(u, 2, "out", "dark_oak")
        r.seat(u, 4, "in", "dark_oak")
    for u in (0, 1, 2):
        r.put(u, 0, "dark_oak_planks")
    r.put(0, 0, "dark_oak_planks", 1)
    r.put(1, 0, "candle", 1, candles=4, lit=True)
    r.rug(1, 1, 3, 5, "green", "brown", "green")
    r.picture(4, 3, "w", "green")
    r.lamp(3, 2)
    r.sign(3, "Салон\nalt deutsch")
    r.visit("салон alt deutsch", 3, 5)
    r = Room(s, 523, False, UP)  # кабинет и библиотека
    r.door(1)
    for v in (1, 2, 3, 4):
        for h in (0, 1, 2):
            r.put(4, v, "bookshelf", h)
    r.table(1, 1, "dark_oak")
    r.table(2, 1, "dark_oak", None)
    r.seat(1, 0, "out", "dark_oak")
    x, z = r.at(0, 3)
    s.lectern(x, UP, z, "e")
    r.rug(1, 2, 3, 5, "brown", "red", "yellow")
    r.lamp(2, 3)
    r.sign(2, "Кабинет")
    r.visit("кабинет с библиотекой", 2, 4)
    r = Room(s, 517, False, UP)  # необарокко с роялем
    r.door(2)
    for u, name in ((0, "black_concrete"), (1, "black_concrete")):
        r.put(u, 2, name)
        x, z = r.at(u, 3)
        s.stair(x, UP, z, r.out, "quartz", flip=True)
    r.put(0, 1, "black_concrete")
    r.put(1, 1, "polished_blackstone_slab", minecraft__vertical_half="top")
    r.put(0, 2, "candle", 1, candles=3, lit=True)
    r.seat(1, 4, "in", "acacia")
    for u in (3, 4):
        r.seat(u, 0, "out", "acacia")
    r.table(3, 2, "acacia", "red_tulip")
    r.seat(4, 2, "e", "acacia")
    r.rug(1, 1, 3, 5, "orange", "red", "yellow")
    r.picture(4, 4, "w", "red")
    r.lamp(3, 3, 1)
    r.sign(3, "Необарокни\nсалон")
    r.visit("салон необарокко", 3, 5)


def hamam(s):
    s.box(517, -17, 881, 529, -12, 886, "stone_bricks")
    s.box(517, -11, 881, 529, -11, 886, "polished_diorite")
    s.box(517, -10, 881, 529, -7, 886, WALL)
    s.air(518, -10, 881, 522, -7, 885)
    s.air(524, -10, 881, 528, -7, 885)
    s.box(524, -11, 881, 528, -11, 885, "polished_andesite")
    s.box(523, -6, 881, 530, -6, 887, WALL)
    # предбанник
    s.air(525, -10, 880, 525, -9, 880)
    s.door(525, -10, 880, "n")
    for z in (882, 883, 884):
        s.stair(528, -10, z, "e", TRIM)
    s.put(524, -10, 885, "barrel", facing_direction=1, open_bit=False)
    s.pot(524, -9, 885, "fern")
    s.lamp(526, -7, 883)
    s.box(526, -9, 886, 527, -8, 886, "glass_pane")
    s.room("предбанник", 526, -10, 883)
    # купольный зал: каменные лавки, чаши, свет через отверстия купола
    s.air(523, -10, 883, 523, -9, 883)
    s.stair(523, -8, 883, "e", TRIM, flip=True)
    for h, (outer, hollow) in enumerate(((14, 4), (13, 4), (10, 1), (1.5, -1))):  # квадраты радиусов
        for x in range(517, 524):
            for z in range(881, 887):
                q = (x - 520) ** 2 + (z - 883) ** 2
                if q <= outer:
                    s.put(x, -7 + h, z, WALL if q > hollow else "air")
    for x, z in ((518, 881), (522, 881), (518, 885), (522, 885)):
        s.put(x, -7, z, WALL)
    for x, z in ((520, 881), (520, 885), (518, 883), (522, 883)):
        s.put(x, -5, z, "glass")
    s.put(520, -4, 883, "glass")
    s.slabs(520, 883, 520, 883, -10, "smooth_stone")
    for x in range(518, 523):
        s.stair(x, -10, 885, "s", TRIM)
    for z in (882, 883):
        s.put(518, -10, z, "cauldron")
    s.put(518, -10, 884, TRIM)
    s.pot(518, -9, 884, "azalea")
    s.put(518, -10, 881, TRIM)
    s.put(518, -9, 881, "candle", candles=4, lit=True)
    s.put(522, -10, 881, TRIM)
    s.put(522, -9, 881, "candle", candles=4, lit=True)
    s.room("хамам", 521, -10, 883)


def yard(s):
    s.ground(509, 868, 515, 874, -15, "cobblestone")
    s.slabs(508, 868, 508, 874, -16, "cobblestone")
    s.steps(515, 870, 515, 872, "w", LOW - 1, "stone_brick", "stone_bricks")
    s.ground(538, 861, 545, 871, -13, "cobblestone")
    s.steps(535, 865, 535, 867, "e", LOW - 1, "stone_brick", "stone_bricks")
    s.sign(535, -8, 863, "e", "Конак\nкнегиње\nЉубице\n1829–1831", color=0xFFFFD75E)
    for z in (863, 867):  # столбы у калитки на улицу
        s.box(551, -13, z, 551, -10, z, "smooth_stone")
        s.put(551, -9, z, "lantern")
    s.room("садовая лестница", 510, -15, 871)


def build(s):
    s.raze(511, 850, 538, 881)
    s.raze(516, 882, 530, 888)
    s.raze(539, 860, 545, 872)
    shell(s)
    ring = openings(s)
    roof(s, ring)
    basement(s)
    lower_hall(s)
    stairs(s)
    upper_hall(s)
    lower_rooms(s)
    upper_rooms(s)
    hamam(s)
    yard(s)
