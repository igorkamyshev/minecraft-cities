"""Обстановка комнат любой формы для типовых домов.

Мебель сама ищет место у стены. Предмет ставится, только если после него от каждой двери
можно пройти к остальным. Блоки собираются в список и потом повторяются на всех одинаковых этажах.
"""
from bedrock import KNOWN
from craft import CARDINAL, COLORS, LEGACY, OPP, STEP, WEIRDO, defaults


class Palette:
    """Номера блоков внутри одного процесса: 0 не трогать, 1 воздух. Имена в мир переводит houses.py."""

    def __init__(self):
        self.keys, self.index = [None], {}
        self("air")

    def __call__(self, name, **states):
        key = name, tuple(sorted((defaults(name) | states).items()))
        if key not in self.index:
            if name not in KNOWN:
                raise ValueError(f"в Bedrock нет блока {name}")
            self.index[key] = len(self.keys)
            self.keys.append(key)
        return self.index[key]


P = Palette()
AIR = 1


def stair(name, up, flip=False):
    name = {"smooth_stone": "normal_stone"}.get(name, name)  # у гладкого камня ступеней нет
    return P(f"{name}_stairs", upside_down_bit=flip, weirdo_direction=WEIRDO[up])


def slab(name, top=False):
    return P(f"{name}_slab", minecraft__vertical_half="top" if top else "bottom")


def facing(name, side, **states):
    return P(name, minecraft__cardinal_direction=CARDINAL[side], **states)


def door(name, out, right=False, upper=False):
    turned = {"w": "south", "n": "west", "e": "north", "s": "east"}[out]
    return P(name, door_hinge_bit=right, minecraft__cardinal_direction=turned, open_bit=False, upper_block_bit=upper)


# Элемент стопки это номер блока или функция от стороны стены, у которой стоит предмет
def chair(name):
    return lambda side: stair(name, side)


def stove(side):
    return facing("smoker", OPP[side])


BARREL = P("barrel")
SINK = P("cauldron")
COUNTER = P("smooth_quartz")
SCREEN = P("black_stained_glass_pane")


class Space:
    """Комната, в которую ставят мебель. wall: {(клетка, сторона): "w" глухая стена или "g" окно}."""

    def __init__(self, cells, wall, keep, h, rnd, real=False):
        """real: можно поставить настоящую кровать, в ней спят. Остальные кровати из плит, чтобы телефон не считал их отдельно."""
        self.cells, self.wall, self.h, self.rnd, self.real = set(cells), wall, h, rnd, real
        self.need = [c for c in keep if c in self.cells]
        self.free = self.cells - set(keep)
        self.open = set(self.cells)  # где можно ходить
        self.items, self.ents = [], []
        n = len(cells)
        self.tall = max(1, n // 9)  # сколько клеток можно отдать под шкафы в рост
        self.mid = sum(c[0] for c in cells) / n, sum(c[1] for c in cells) / n

    def passable(self, took):
        rest = self.open - took
        if not self.need:
            return len(rest) > 1
        stack = [self.need[0]]
        got = set(stack)
        while stack:
            x, z = stack.pop()
            for c in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
                if c in rest and c not in got:
                    got.add(c)
                    stack.append(c)
        return all(c in got for c in self.need) and len(got) >= 0.8 * len(rest) and len(got) >= min(4, len(self.cells) // 3)

    def put(self, c, stack, side="n", dy=0):
        for t, b in enumerate(stack):
            if b is not None:
                self.items.append((c[0], dy + t, c[1], b(side) if callable(b) else b))

    def take(self, cells, walk=()):
        self.free -= set(cells)
        self.open -= set(cells) - set(walk)

    def along(self, n, depth=1, tall=False, side=None):
        """Место у стены для n клеток подряд: (клетки у стены, сторона стены) или None."""
        opts = []
        ok = ("w",) if tall else ("w", "g")
        for (c, s), kind in self.wall.items():
            if kind not in ok or c not in self.free or side and s != side:
                continue
            tx, tz = STEP["s"] if s in "ew" else STEP["e"]
            ox, oz = STEP[OPP[s]]
            line = [(c[0] + tx * i, c[1] + tz * i) for i in range(n)]
            if any(q not in self.free or self.wall.get((q, s)) not in ok for q in line[1:]):
                continue
            if depth > 1 and any((q[0] + ox * j, q[1] + oz * j) not in self.free for q in line for j in range(1, depth)):
                continue
            a, b = (c[0] - tx, c[1] - tz), (line[-1][0] + tx, line[-1][1] + tz)
            opts.append((-(a not in self.cells) - (b not in self.cells) + self.rnd.random() * 1.2, line, s))
        for _, line, s in sorted(opts)[:5]:
            ox, oz = STEP[OPP[s]]
            took = {(q[0] + ox * j, q[1] + oz * j) for q in line for j in range(depth)}
            if self.passable(took):
                return line, s
        return None

    def row(self, n, stacks, tall=False, front=None, side=None, least=1):
        """Ряд предметов у стены. front: что поставить перед ними, например стул у стола."""
        if tall and len(self.cells) < 40:  # в тесной комнате высокие шкафы закрывают весь вид
            n, least = min(n, self.tall), min(least, self.tall)
            if n < 1:
                return None
        for k in range(n, least - 1, -1):
            if spot := self.along(k, 2 if front else 1, tall, side):
                line, s = spot
                ox, oz = STEP[OPP[s]]
                self.tall -= tall * k
                self.take(line)
                for i, c in enumerate(line):
                    self.put(c, stacks[i % len(stacks)], s)
                if front:
                    for i, c in enumerate(line):
                        if f := front[i % len(front)]:
                            q = c[0] + ox, c[1] + oz
                            self.put(q, f, OPP[s])
                            self.take([q])
                return line, s
        return None

    def bed(self, color, double=True):
        spot = self.along(2 if double else 1, 2)
        if not spot:
            return double and self.bed(color, False)
        line, s = spot
        ox, oz = STEP[OPP[s]]
        for c in line:
            foot = c[0] + ox, c[1] + oz
            for q, head in ((c, True), (foot, False)):
                if self.real:
                    self.put(q, [P("bed", direction=LEGACY[s], head_piece_bit=head, occupied_bit=False)])
                    self.ents.append((q[0], 0, q[1], "Bed", 15 - COLORS[color]))
                else:
                    self.put(q, [slab("smooth_quartz" if head else BLANKET.get(color, "cherry"))])
            self.take([c, foot])
        self.real = False
        return line, s

    def table(self, wood, seat, n=1, top=None, spread=1):
        """Стол посередине: n клеток в ряд и стулья с двух сторон."""
        opts = []
        for c in self.free:
            for tx, tz, a, b in ((1, 0, "n", "s"), (0, 1, "w", "e")):
                line = [(c[0] + tx * i, c[1] + tz * i) for i in range(n)]
                seats = [((q[0] + STEP[s][0], q[1] + STEP[s][1]), s) for q in line[::spread] for s in (a, b)]
                if all(q in self.free for q in line) and all(q in self.free for q, _ in seats):
                    m = line[n // 2]
                    opts.append((abs(m[0] - self.mid[0]) + abs(m[1] - self.mid[1]) + self.rnd.random(), line, seats))
        for _, line, seats in sorted(opts)[:4]:
            took = set(line) | {q for q, _ in seats}
            if self.passable(took):
                self.take(took)
                for i, q in enumerate(line):
                    self.put(q, [slab(wood, True)] + ([top] if top and i % 2 == 0 else []))
                for q, s in seats:
                    self.put(q, [stair(seat, s)])
                return True
        return False

    def island(self, stacks, w=1, n=3):
        """Стеллаж или прилавок посреди зала, вокруг остаётся проход."""
        opts = []
        for c in self.free:
            for a, b in {(w, n), (n, w)}:
                block = [(c[0] + i, c[1] + j) for i in range(a) for j in range(b)]
                ring = [(c[0] + i, c[1] + j) for i in range(-1, a + 1) for j in range(-1, b + 1)]
                if all(q in self.free for q in block) and all(q in self.open for q in ring):
                    opts.append((self.rnd.random(), block))
        if not opts:
            return False
        _, block = min(opts)
        self.take(block)
        for i, q in enumerate(sorted(block)):
            self.put(q, stacks[i % len(stacks)])
        return True

    def rug(self, color, edge=None):
        """Ковёр на свободных клетках в глубине комнаты."""
        core = [c for c in self.cells if all((c[0] + a, c[1] + b) in self.cells for a, b in STEP.values())]
        if len(core) >= 3:
            for c in core:
                if c in self.open:
                    rim = edge and any((c[0] + a, c[1] + b) not in core for a, b in STEP.values())
                    self.put(c, [P(f"{edge if rim else color}_carpet")])

    def pot(self, plant):
        for c in sorted(self.free, key=lambda c: (-sum((c, s) in self.wall for s in "nsew"), self.rnd.random()))[:3]:
            if self.passable({c}):
                self.put(c, [P("flower_pot", update_bit=False)])
                self.ents.append((c[0], 0, c[1], "FlowerPot", plant))
                self.take([c])
                return True
        return False

    def lamps(self, step=6, chain=0):
        """Фонари под потолком: первый в середине, следующие там, куда свет не достаёт."""
        lit = []
        left = set(self.cells)
        if len(left) > 150:  # большой зал: фонари по сетке
            for c in left:
                if c[0] % 7 == 3 and c[1] % 7 == 3:
                    self.items.append((c[0], self.h - 1, c[1], P("lantern", hanging=True)))
                    lit.append(c)
            left = set() if lit else left
        while left:
            if not lit:
                c = min(left, key=lambda c: abs(c[0] - self.mid[0]) + abs(c[1] - self.mid[1]))
            else:
                c = max(left, key=lambda c: min(abs(c[0] - a) + abs(c[1] - b) for a, b in lit) * 100 - abs(c[0] - self.mid[0]) - abs(c[1] - self.mid[1]))
            lit.append(c)
            left = {q for q in left if abs(q[0] - c[0]) + abs(q[1] - c[1]) > step}
            drop = min(chain, self.h - 3)
            for i in range(max(drop, 0)):
                self.items.append((c[0], self.h - 1 - i, c[1], P("iron_chain")))
            self.items.append((c[0], self.h - 1 - max(drop, 0), c[1], P("lantern", hanging=True)))

    def stand(self):
        """Клетка для проверки: до неё можно дойти от двери, и она ближе всего к середине."""
        cells, stack = set(self.need[:1]), self.need[:1]
        while stack:
            x, z = stack.pop()
            for c in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
                if c in self.open and c not in cells:
                    cells.add(c)
                    stack.append(c)
        cells = cells or self.open or self.cells
        return min(cells, key=lambda c: (abs(c[0] - self.mid[0]) + abs(c[1] - self.mid[1]), c))


WOODS = ("spruce", "dark_oak", "birch", "oak", "jungle", "acacia", "mangrove")
SOFAS = ("mangrove", "warped", "birch", "acacia", "crimson", "dark_oak", "cherry")
PLANTS = ("azalea", "fern", "cactus", "blue_orchid", "poppy", "white_tulip", "flowering_azalea")
RUGS = (("red", "brown"), ("blue", "light_blue"), ("green", "lime"), ("brown", "orange"), ("gray", "light_gray"), ("purple", "pink"), ("cyan", "white"), ("orange", "yellow"))
BLANKET = {"red": "crimson", "blue": "warped", "cyan": "warped", "white": "birch", "orange": "acacia", "yellow": "bamboo", "gray": "polished_andesite", "purple": "purpur", "green": "prismarine_brick"}
BEDS = ("red", "blue", "green", "white", "orange", "cyan", "light_blue", "yellow", "gray", "purple")


def wood_block(wood):
    return P(f"stripped_{wood}_wood") if wood != "bamboo" else P("bamboo_planks")


def wardrobe(r, wood, n=2):
    b = wood_block(wood)
    return r.row(n, [[b, b]], tall=True)


def books(r, n=2, high=2):
    return r.row(n, [[P("bookshelf")] * min(high, r.h - 1)], tall=True)


def bedroom(r, v, wood):
    r.bed(r.rnd.choice(BEDS))
    wardrobe(r, r.rnd.choice(WOODS[:4]), 2)
    if len(r.cells) >= 12:
        r.row(1, [[slab(wood, True), P("candle", candles=1)]], front=[[chair(wood)]])
    if len(r.cells) >= 16:
        books(r, 2)
    if r.rnd.random() < 0.4:
        r.pot(r.rnd.choice(PLANTS))
    r.rug(*r.rnd.choice(RUGS))


def kids(r, v, wood):
    r.bed(r.rnd.choice(BEDS), False)
    if len(r.cells) >= 11:
        r.bed(r.rnd.choice(BEDS), False)
    r.row(2, [[slab(wood, True)], [slab(wood, True), P("candle", candles=2)]], front=[[chair(wood)], None])
    r.row(2, [[P(f"{r.rnd.choice(BEDS)}_wool"), P("bookshelf")]], tall=True)
    r.rug(r.rnd.choice(BEDS))


def living(r, v, wood):
    seat = r.rnd.choice(SOFAS)
    r.row(3, [[chair(seat)]], front=[None, [slab(wood)], None] if len(r.cells) >= 18 else None, least=2)
    r.row(2, [[slab(wood, True), SCREEN], [slab(wood, True)]], tall=True)
    books(r, 3 if len(r.cells) > 18 else 2, 2)
    if len(r.cells) >= 20:
        r.row(1, [[chair(seat)]])
        r.row(1, [[P("noteblock") if v % 3 == 0 else BARREL, P("candle", candles=3)]])
    r.pot(r.rnd.choice(PLANTS))
    r.rug(*r.rnd.choice(RUGS))


def dining(r, v, wood):
    """Проходная столовая: через неё в старых квартирах идут во все комнаты."""
    n = 3 if len(r.cells) >= 24 else 2 if len(r.cells) >= 15 else 1
    r.table(wood, r.rnd.choice(WOODS[:4]), n, P("candle", candles=3)) or r.table(wood, wood, 1)
    r.row(2, [[wood_block(wood), P("bookshelf")]], tall=True)
    if len(r.cells) > 14:
        r.pot(r.rnd.choice(PLANTS))
    if n == 1:
        r.rug(*r.rnd.choice(RUGS))


def entry(r, v, wood):
    r.row(1, [[wood_block(wood), wood_block(wood)]], tall=True)
    if len(r.cells) > 6:
        r.row(1, [[slab(wood, True)]])
    r.rug(r.rnd.choice(RUGS)[0])


def kitchen(r, v, wood):
    top = P(r.rnd.choice(("smooth_quartz", "polished_andesite", "polished_diorite", "stripped_birch_wood")))
    fridge = P(r.rnd.choice(("white_concrete", "iron_block", "light_gray_concrete")))
    r.row(1, [[fridge, fridge]], tall=True)
    r.row(4, [[stove], [top], [SINK], [top]], least=2)
    if len(r.cells) >= 9:
        r.table(wood, wood, 1) or r.row(1, [[slab(wood, True)]], front=[[chair(wood)]])


def bath(r, v, wood):
    r.row(2, [[SINK], [chair("quartz")]], least=2) or r.row(1, [[chair("quartz")]])
    r.row(1, [[slab("smooth_quartz", True)]])
    if len(r.cells) > 6:
        r.row(2, [[SINK]])


def pantry(r, v, wood):
    r.row(3, [[BARREL, BARREL], [BARREL], [P("composter")]], least=1)
    r.row(2, [[BARREL]], least=1)


def studio(r, v, wood):
    r.bed(r.rnd.choice(BEDS), len(r.cells) > 20)
    kitchen(r, v, wood)
    r.row(2, [[chair(r.rnd.choice(SOFAS))]])
    wardrobe(r, "spruce", 1)
    r.rug(*r.rnd.choice(RUGS))


def study(r, v, wood):
    r.row(2, [[slab(wood, True), P("candle", candles=1)], [slab(wood, True)]], front=[[chair(wood)], None])
    books(r, 3, 2)
    r.row(2, [[chair(r.rnd.choice(SOFAS))]])
    r.rug(*r.rnd.choice(RUGS))


# --- школы, конторы, гостиницы

def classroom(r, v, wood):
    r.row(1, [[P("lectern", minecraft__cardinal_direction="north", powered_bit=False)]])
    r.row(3, [[P("bookshelf"), P("bookshelf")]], tall=True)
    while r.table(wood, wood, 2):
        pass
    r.pot(r.rnd.choice(PLANTS))


def playroom(r, v, wood):
    """Комната в детском саду: кубики, низкие столики, кроватки."""
    for _ in range(3):
        r.bed(r.rnd.choice(BEDS), False)
    r.row(3, [[P(f"{c}_wool")] for c in ("red", "yellow", "light_blue")])
    r.table(wood, wood, 1)
    r.row(2, [[P("bookshelf")]], tall=True)
    r.rug(r.rnd.choice(("lime", "yellow", "light_blue", "orange")), r.rnd.choice(("red", "blue", "green")))


def office(r, v, wood):
    desk = [[slab(wood, True), SCREEN], [slab(wood, True)]]
    for _ in range(1 + len(r.cells) // 16):
        r.row(2, desk, front=[[chair(wood)], None])
    r.row(2, [[P("light_gray_concrete"), P("light_gray_concrete")]], tall=True)
    if len(r.cells) >= 20:
        r.table(wood, wood, 2)
    r.pot(r.rnd.choice(PLANTS))
    r.rug("gray" if v % 2 else "light_gray")


def hotel_room(r, v, wood):
    r.bed(("red", "blue", "white", "green")[v % 4])
    r.row(2, [[slab(wood, True), SCREEN], [slab(wood, True)]], tall=True)
    wardrobe(r, "dark_oak", 1)
    r.row(1, [[chair("mangrove")]])
    r.rug("red" if v % 2 else "brown")


def ward(r, v, wood):
    """Палата: ряд кроватей и тумбочки."""
    for _ in range(max(1, len(r.cells) // 9)):
        r.bed("white", False)
    r.row(2, [[P("white_concrete")], [SINK]])
    r.row(1, [[P("white_concrete"), P("brewing_stand")]])


def toilets(r, v, wood):
    r.row(3, [[chair("quartz")]], least=1)
    r.row(3, [[SINK]], least=1)


def library(r, v, wood):
    for _ in range(4):
        books(r, 5, 2)
    while r.table(wood, wood, 2, P("candle", candles=2)):
        pass
    r.rug("green")


def gym(r, v, wood):
    r.row(4, [[slab("spruce")]], least=2)
    r.row(2, [[P("red_wool"), P("red_wool")], [P("blue_wool")]], tall=True)
    r.row(2, [[P("hay_block")]])


def storage(r, v, wood):
    """Склад и цех: ряды бочек, ящики, верстаки."""
    goods = [BARREL, P("hay_block"), P("composter"), P("spruce_planks"), P("iron_block")]
    shelves(r, goods, 4 + len(r.cells) // 40)
    if len(r.cells) > 30:
        aisles(r, goods)


def reception(r, v, wood):
    r.row(3, [[P(f"stripped_{wood}_wood")]], front=None, least=2)
    r.row(3, [[chair("mangrove")]], least=2)
    r.pot("azalea")
    r.pot("flowering_azalea")
    r.rug("red", "brown")


# --- магазины и кафе: вид по типу заведения в OSM

FRUIT = [P("melon_block"), P("pumpkin"), P("hay_block"), P("dried_kelp_block"), P("honeycomb_block")]


def counter(r, wood, n=3, top=None):
    """Прилавок с проходом за ним."""
    a = [P(f"stripped_{wood}_wood")] + ([top] if top else [])
    return r.island([a, a[:1]], 1, n) or r.island([a], 1, 2) or r.row(2, [a])


def shelves(r, goods, times, n=4, high=2):
    for i in range(times):
        r.row(n, [[goods[(i + t) % len(goods)]] * (1 + (t + i) % high) for t in range(4)], tall=True, least=2)


def aisles(r, goods):
    k = 0
    while k < 6 and r.island([[goods[(k + i) % len(goods)], goods[(k + i + 1) % len(goods)]] for i in range(4)], 1, 4):
        k += 1


def shop_food(r, v, wood):
    counter(r, wood, 2)
    goods = [BARREL, *FRUIT[v % 2 :], P("composter")]
    shelves(r, goods, 3 + len(r.cells) // 30)
    if len(r.cells) > 45:
        aisles(r, goods)


def shop_bakery(r, v, wood):
    counter(r, wood, 3, P("cake", bite_counter=0))
    r.row(3, [[stove, None], [P("hay_block")], [BARREL]], least=1)
    shelves(r, [P("hay_block"), P("honeycomb_block"), BARREL], 2)


def shop_cafe(r, v, wood):
    r.row(4, [[BARREL, P("candle", candles=3)], [stove], [P("bookshelf"), P("bookshelf")], [SINK]], least=2)
    counter(r, wood, 3)
    seat = r.rnd.choice(WOODS)
    k = 0
    while k < 8 and r.table(wood, seat, 1, P("candle", candles=1) if k % 2 else None):
        k += 1
    r.row(3, [[chair(r.rnd.choice(SOFAS))]])
    r.pot(r.rnd.choice(PLANTS))


def shop_clothes(r, v, wood):
    counter(r, wood, 2)
    c = r.rnd.sample(BEDS, 5)
    shelves(r, [P(f"{x}_wool") for x in c], 3 + len(r.cells) // 30)
    if len(r.cells) > 45:
        aisles(r, [P(f"{x}_wool") for x in c])
    r.row(1, [[P("light_blue_stained_glass"), P("light_blue_stained_glass")]], tall=True)
    r.rug(r.rnd.choice(("gray", "white", "red", "black")))


def shop_books(r, v, wood):
    counter(r, wood, 2, P("candle", candles=1))
    for _ in range(4 + len(r.cells) // 25):
        books(r, 4, 2)
    if len(r.cells) > 45:
        aisles(r, [P("bookshelf")])
    r.row(1, [[chair("mangrove")]])
    r.rug("green")


def shop_pharmacy(r, v, wood):
    counter(r, "birch", 3, P("brewing_stand"))
    shelves(r, [P("white_concrete"), P("lime_concrete"), P("smooth_quartz")], 4)
    r.row(1, [[chair("quartz")]])


def shop_salon(r, v, wood):
    for _ in range(3):
        r.row(2, [[P("smooth_quartz"), P("light_blue_stained_glass")]], tall=True, front=[[chair("crimson")]], least=1)
    r.row(2, [[SINK]])
    r.row(2, [[chair("birch")]])
    r.pot(r.rnd.choice(PLANTS))


def shop_bank(r, v, wood):
    counter(r, "dark_oak", 4, P("light_blue_stained_glass_pane"))
    office(r, v, wood)
    r.row(2, [[P("iron_block"), P("iron_block")]], tall=True)
    r.row(3, [[chair("birch")]])


def shop_tech(r, v, wood):
    counter(r, wood, 2)
    shelves(r, [P("light_gray_concrete"), P("black_concrete"), P("iron_block"), P("redstone_lamp")], 3 + len(r.cells) // 30)
    r.row(2, [[slab(wood, True), SCREEN]], tall=True)


def shop_florist(r, v, wood):
    counter(r, wood, 2)
    for i in range(6):
        r.pot(PLANTS[(i + v) % len(PLANTS)])
    shelves(r, [P("moss_block"), P("flowering_azalea"), P("azalea")], 2, 3, 1)


def shop_clinic(r, v, wood):
    r.row(3, [[chair("birch")]], least=2)
    r.bed("white", False)
    office(r, v, "birch")
    r.row(2, [[P("white_concrete"), P("brewing_stand")], [SINK]])


def shop_gym(r, v, wood):
    gym(r, v, wood)
    counter(r, wood, 2)
    r.row(2, [[P("iron_block")]])


def shop_empty(r, v, wood):
    r.row(2, [[BARREL], [slab("spruce")]])


HALL = "supermarket mall department_store wholesale"
SHOPS = {
    "food": "convenience greengrocer butcher health_food deli alcohol wine beverages tobacco kiosk seafood dairy farm frozen_food spices tea coffee cheese e-cigarette general variety_store newsagent " + HALL,
    "bakery": "bakery pastry confectionery ice_cream chocolate",
    "cafe": "cafe restaurant bar pub fast_food biergarten food_court nightclub casino gambling hookah_lounge",
    "clothes": "clothes shoes boutique fashion fashion_accessories bag jewelry fabric sports second_hand leather watches tailor curtain bed interior_decoration carpet furniture baby_goods wedding lingerie outdoor",
    "books": "books stationery gift toys art antiques music video_games library frame craft musical_instrument photo souvenir collector",
    "pharmacy": "pharmacy chemist cosmetics perfumery optician medical_supply hearing_aids nutrition_supplements herbalist",
    "salon": "hairdresser beauty massage tattoo laundry dry_cleaning shoe_repair",
    "bank": "bank bureau_de_change post_office travel_agency bookmaker estate_agent insurance copyshop ticket money_lender lottery",
    "tech": "electronics mobile_phone computer hardware doityourself car_parts bicycle hifi electrical paint tyres car trade bathroom_furnishing kitchen lighting appliance locksmith flooring",
    "florist": "florist garden_centre pet",
    "clinic": "doctors dentist clinic veterinary hospital laboratory",
    "sport": "fitness_centre dance sports_centre",
    "empty": "vacant",
}
SHOP_OF = {k: kit for kit, kinds in SHOPS.items() for k in kinds.split()}

KITS = {
    "bedroom": bedroom, "kids": kids, "living": living, "dining": dining, "entry": entry, "kitchen": kitchen, "bath": bath, "pantry": pantry, "studio": studio,
    "study": study, "classroom": classroom, "playroom": playroom, "office": office, "hotel": hotel_room, "ward": ward, "toilets": toilets, "library": library,
    "gym": gym, "storage": storage, "reception": reception, "food": shop_food, "bakery": shop_bakery, "cafe": shop_cafe, "clothes": shop_clothes, "books": shop_books,
    "pharmacy": shop_pharmacy, "salon": shop_salon, "bank": shop_bank, "tech": shop_tech, "florist": shop_florist, "clinic": shop_clinic, "sport": shop_gym, "empty": shop_empty,
}
