"""Инструменты для своих зданий: рисуют в координатах игры прямо в мире.

Здание это модуль в buildings/<город>/ с полями TITLE, OSM (id домов, которые он заменяет) и
функцией build(s), где s это Site. Комнаты объявляются через s.room(...): после сборки walk.py
проходит до каждой пешком от улицы.
"""
import importlib.util
import math
import re

import numpy as np

from bedrock import MIN_Y, Shifted, write_nbt
from geo import ROOT

STEP = {"e": (1, 0), "w": (-1, 0), "s": (0, 1), "n": (0, -1)}
OPP = {"e": "w", "w": "e", "s": "n", "n": "s"}
LEFT = {"e": "n", "n": "w", "w": "s", "s": "e"}  # что слева, если смотреть в эту сторону
WEIRDO = {"e": 0, "w": 1, "s": 2, "n": 3}  # ступени и люки
FACING = {"n": 2, "s": 3, "w": 4, "e": 5}  # таблички, баннеры, изразцы
CARDINAL = {"n": "north", "s": "south", "w": "west", "e": "east"}
LEGACY = {"s": 0, "w": 1, "n": 2, "e": 3}  # кровати
FULL = re.compile(r"(quartz|stem|stone|bricks|concrete|calcite|terracotta|diorite|andesite|granite|planks|_log|blackstone|gold_block|hardened_clay)$")
COLORS = dict(black=0, red=1, green=2, brown=3, blue=4, purple=5, cyan=6, light_gray=7, gray=8, pink=9, lime=10, yellow=11, light_blue=12, magenta=13, orange=14, white=15)


def wrap(text, width=15, lines=4):
    """Переносит надпись так, чтобы строка помещалась на табличку."""
    out = []
    for word in text.replace("\n", " ").split():
        while len(word) > width:
            out.append(word[: width - 1] + "-")
            word = word[width - 1 :]
        if out and len(out[-1]) + 1 + len(word) <= width and not out[-1].endswith("-"):
            out[-1] += " " + word
        else:
            out.append(word)
    return "\n".join(out[:lines])


def defaults(name):
    """Поля состояния, которые Bedrock хранит всегда, даже если они не важны."""
    if name in ("quartz_block", "smooth_quartz", "chiseled_quartz_block", "quartz_pillar", "iron_chain", "purpur_block") or name.endswith(("_log", "_wood")):
        return {"pillar_axis": "y"}
    if name == "bone_block":
        return {"deprecated": 0, "pillar_axis": "y"}
    if name.endswith("_leaves") or name == "azalea_leaves_flowered":
        return {"persistent_bit": True, "update_bit": False}
    if name.endswith("_wall"):
        return {f"wall_connection_type_{d}": "none" for d in CARDINAL.values()} | {"wall_post_bit": True}
    if name.endswith("_glazed_terracotta"):
        return {"facing_direction": 2}
    if name.endswith("_slab"):
        return {"minecraft__vertical_half": "bottom"}
    if name.endswith("candle"):
        return {"candles": 2, "lit": True}
    if name.endswith("_pressure_plate"):
        return {"redstone_signal": 0}
    return {
        "mushroom_stem": {"huge_mushroom_bits": 15}, "lantern": {"hanging": False}, "soul_lantern": {"hanging": False},
        "cauldron": {"cauldron_liquid": "water", "fill_level": 6}, "barrel": {"facing_direction": 1, "open_bit": False},
        "brewing_stand": {f"brewing_stand_slot_{c}_bit": True for c in "abc"}, "composter": {"composter_fill_level": 0},
        "end_rod": {"facing_direction": 1}, "ladder": {"facing_direction": 2}, "hay_block": {"deprecated": 0, "pillar_axis": "y"},
        "water": {"liquid_depth": 0}, "cake": {"bite_counter": 0},
    }.get(name, {})


class Site:
    """Мир, в котором строим. Все координаты как в игре, y это номер блока."""

    def __init__(self, w, osm, N, D, road, shift=(0, 0, 0)):
        self.w, self.osm, self.road, self.shift = Shifted(w, *shift), osm, road, shift
        self.cache = {}
        self.own = np.zeros(N.shape, bool)
        self.rooms = []
        self.title = ""
        base = np.argmax(w.blocks[:, 1:, :] != w.air, axis=1) + 1
        # высота, на которой стоит игрок: у мощёных блоков после сглаживания, у прочих по корке в 3 блока
        self.level = np.where(D, N / 2 - 63, base + 3 + MIN_Y) - shift[1]

    def settle(self):
        """Все здания построены: дальше координаты мировые, без сдвига."""
        dx, dy, dz = self.shift
        self.rooms = [(t, n, x + dx, y + dy, z + dz) for t, n, x, y, z in self.rooms]
        self.level = self.level + dy
        self.w = self.w.real

    # --- блоки

    def id(self, name, **states):
        key = (name, tuple(sorted(states.items())))
        if key not in self.cache:
            self.cache[key] = self.w.block(name, **(defaults(name) | states))
        return self.cache[key]

    def put(self, x, y, z, name, **states):
        i, j, k = self.w.at(x, y, z)
        self.w.blocks[i, j, k] = self.id(name, **states)
        self.own[i, k] = True

    def box(self, x0, y0, z0, x1, y1, z1, name, **states):
        (x0, x1), (y0, y1), (z0, z1) = sorted((x0, x1)), sorted((y0, y1)), sorted((z0, z1))
        i, j, k = self.w.at(x0, y0, z0)
        self.w.blocks[i : i + x1 - x0 + 1, j : j + y1 - y0 + 1, k : k + z1 - z0 + 1] = self.id(name, **states)
        self.own[i : i + x1 - x0 + 1, k : k + z1 - z0 + 1] = True

    def air(self, *box):
        self.box(*box, "air")

    def mix(self, x0, y0, z0, x1, y1, z1, names):
        """Кладка вперемешку: блоки из списка names, повтор в списке увеличивает долю. Узор всегда один и тот же."""
        (x0, x1), (y0, y1), (z0, z1) = sorted((x0, x1)), sorted((y0, y1)), sorted((z0, z1))
        a, b, c = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1), np.arange(z0, z1 + 1), indexing="ij")
        h = (a * 374761393 + b * 668265263 + c * 1440662683) & 0xFFFFFFFF
        h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
        i, j, k = self.w.at(x0, y0, z0)
        ids = np.array([self.id(n) for n in names])
        self.w.blocks[i : i + a.shape[0], j : j + a.shape[1], k : k + a.shape[2]] = ids[(h >> 15) % len(ids)]
        self.own[i : i + a.shape[0], k : k + a.shape[2]] = True

    def name(self, x, y, z):
        return self.w.names[self.w.blocks[self.w.at(x, y, z)]]

    def feet(self, x, z):
        return float(self.level[x - self.w.ox, z - self.w.oz])

    def stair(self, x, y, z, up, name, flip=False):
        """Ступень, у которой высокая сторона смотрит в up. flip переворачивает вверх ногами."""
        self.put(x, y, z, f"{name}_stairs", upside_down_bit=flip, weirdo_direction=WEIRDO[up])

    def slab(self, x, y, z, name, top=False):
        self.put(x, y, z, f"{name}_slab", minecraft__vertical_half="top" if top else "bottom")

    def slabs(self, x0, z0, x1, z1, y, name, top=False):
        self.box(x0, y, z0, x1, y, z1, f"{name}_slab", minecraft__vertical_half="top" if top else "bottom")

    def log(self, x0, y0, z0, x1, y1, z1, name, axis="y"):
        self.box(x0, y0, z0, x1, y1, z1, name, pillar_axis=axis)

    # --- земля

    def raze(self, x0, z0, x1, z1):
        """Сносит всё над землёй в прямоугольнике вместе с деревьями и данными блоков."""
        for x in range(x0, x1 + 1):
            for z in range(z0, z1 + 1):
                self.air(x, math.ceil(self.feet(x, z)), z, x, 200, z)
        self.w.drop(x0, z0, x1, z1)
        i, _, k = self.w.at(x0 - 6, 0, z0 - 6)
        i, k = max(i, 0), max(k, 0)
        sub = self.w.blocks[i : i + x1 - x0 + 13, :, k : k + z1 - z0 + 13]  # кроны без ствола
        log = self.w.ids(lambda n: n.endswith("_log"))[sub]
        near = log.copy()
        for ax in range(3):
            acc = near.copy()
            for d in range(1, 5):
                acc |= np.roll(near, d, ax) | np.roll(near, -d, ax)
            near = acc
        sub[self.w.ids(lambda n: n.endswith("_leaves"))[sub] & ~near] = self.w.air

    def ground(self, x0, z0, x1, z1, feet, name, under="stone"):
        """Ровная площадка: игрок стоит на высоте feet, она бывает и с половинкой."""
        y = math.ceil(feet) - 1  # верхний блок
        for x in range(min(x0, x1), max(x0, x1) + 1):
            for z in range(min(z0, z1), max(z0, z1) + 1):
                self.box(x, min(math.floor(self.feet(x, z)), y) - 3, z, x, y - 1, z, under)
                self.put(x, y, z, name) if feet == y + 1 else self.slab(x, y, z, name)
                self.air(x, y + 1, z, x, y + 4, z)
                self.level[x - self.w.ox, z - self.w.oz] = feet

    def seal(self, x0, z0, x1, z1, y, name="stone"):
        """Закрывает пустоту под коркой земли от высоты y: без этого в стенке выемки видно дно мира."""
        i, j, k = self.w.at(x0, y, z0)
        sub = self.w.blocks[i : i + x1 - x0 + 1, 1:, k : k + z1 - z0 + 1]
        below = np.cumsum(sub != self.w.air, axis=1) == 0
        below[:, : j - 1] = False
        below &= ~below[:, -1:]  # пустые колонки не трогаем
        sub[below] = self.id(name)

    def steps(self, x0, z0, x1, z1, out, y, name, under):
        """Крыльцо: от ряда клеток у двери вниз наружу до земли, верхняя ступень вровень с полом y."""
        dx, dz = STEP[out]
        for x in range(min(x0, x1), max(x0, x1) + 1):
            for z in range(min(z0, z1), max(z0, z1) + 1):
                a, c, k = x, z, y
                while k + 1 > self.feet(a, c):
                    self.box(a, math.floor(self.feet(a, c)) - 2, c, a, k - 1, c, under)
                    self.stair(a, k, c, OPP[out], name)
                    self.air(a, k + 1, c, a, k + 3, c)
                    a, c, k = a + dx, c + dz, k - 1

    def flight(self, x, y, z, up, n, name, width=1, side="s", under=None, clear=3):
        """Лестница из n ступеней: первая на высоте y, дальше в сторону up. Над каждой чистит проход."""
        dx, dz = STEP[up]
        sx, sz = STEP[side]
        for i in range(n):
            for j in range(width):
                a, c = x + dx * i + sx * j, z + dz * i + sz * j
                self.air(a, y + i + 1, c, a, y + i + clear, c)
        for i in range(n):
            for j in range(width):
                a, c = x + dx * i + sx * j, z + dz * i + sz * j
                self.stair(a, y + i, c, up, name)
                if under and i:
                    self.box(a, y, c, a, y + i - 1, c, under)

    def tree(self, x, z, height, radius, leaves, log, cone=False):
        y = math.ceil(self.feet(x, z))
        for h in range(2, height + 1):
            r = radius * (1 - (h - 2) / height) + 0.6 if cone else radius * math.sqrt(max(0, 1 - ((h - height * 0.62) / (height * 0.45)) ** 2))
            for a in range(-radius - 1, radius + 2):
                for c in range(-radius - 1, radius + 2):
                    if math.hypot(a, c) <= r and self.name(x + a, y + h, z + c) == "air":
                        self.put(x + a, y + h, z + c, leaves)
        self.box(x, y, z, x, y + height - 2, z, log)

    # --- двери, свет, мебель

    def door(self, x, y, z, out, kind="dark_oak_door", hinge="left", opened=False):
        """Дверь, полотно которой в закрытом виде на стороне out. hinge если смотреть снаружи."""
        turned = {"w": "south", "n": "west", "e": "north", "s": "east"}[out]
        for up in (False, True):
            self.put(x, y + up, z, kind, door_hinge_bit=hinge == "right", minecraft__cardinal_direction=turned, open_bit=opened, upper_block_bit=up)

    def doors(self, x0, z0, x1, z1, y, out, kind="dark_oak_door", opened=False):
        """Двустворчатая дверь в двух клетках. Если клетки не соседние, это распахнутые створки портала."""
        dx, dz = STEP[LEFT[OPP[out]]]
        first = (x1 - x0) * dx + (z1 - z0) * dz < 0  # первая клетка левая, если смотреть снаружи
        self.door(x0, y, z0, out, kind, "left" if first else "right", opened)
        self.door(x1, y, z1, out, kind, "right" if first else "left", opened)

    def lamp(self, x, y, z, chain=0, name="lantern"):
        """Фонарь под потолком: y это первый свободный блок под потолком."""
        for i in range(chain):
            self.put(x, y - i, z, "iron_chain")
        self.put(x, y - chain, z, name, hanging=True)

    def hang(self, x, y, z, chain=0, name="lantern"):
        """Фонарь под потолком над местом (x, y, z), где бы потолок ни был."""
        while self.name(x, y + 1, z) == "air":
            y += 1
        self.lamp(x, y, z, chain, name)

    def rug(self, x0, z0, x1, z1, y, edge, fill, mark=None):
        """Ковёр с каймой и узором по центру."""
        cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
        for x in range(x0, x1 + 1):
            for z in range(z0, z1 + 1):
                if self.name(x, y, z) != "air":
                    continue
                rim = x in (x0, x1) or z in (z0, z1)
                spot = mark and (abs(x - cx) + abs(z - cz)) % 3 < 1
                self.put(x, y, z, f"{edge if rim else mark if spot else fill}_carpet")

    def _entity(self, x, y, z, kind, **data):
        x, y, z = self.w.world(x, y, z)
        self.w.entities[x, y, z] = (None, write_nbt({"id": kind, "isMovable": True, "x": x, "y": y, "z": z} | data))

    def sign(self, x, y, z, face, text, wood="darkoak_wall_sign", color=0xFFFFE9B0):
        if max(map(len, text.split("\n"))) > 15:
            text = wrap(text, lines=9)
        if text.count("\n") > 3:
            raise ValueError(f"надпись не помещается на табличку: {text!r}")
        self.put(x, y, z, wood, facing_direction=FACING[face])
        c = color - (1 << 32) if color >= 1 << 31 else color
        side = {"FilteredText": "", "HideGlowOutline": False, "IgnoreLighting": True, "PersistFormatting": True, "SignTextColor": c, "Text": text, "TextOwner": ""}
        self._entity(x, y, z, "Sign", BackText=side | {"Text": ""}, FrontText=side, IsWaxed=True, LockedForEditingBy=0)

    def banner(self, x, y, z, face, base, *patterns):
        """Полотнище на стене высотой в 2 блока, верхний блок y. patterns: ("код узора", "цвет")."""
        self.put(x, y, z, "wall_banner", facing_direction=FACING[face])
        self._entity(x, y, z, "Banner", Type=0, Base=COLORS[base], Patterns=[{"Color": COLORS[c], "Pattern": p} for p, c in patterns])

    def portrait(self, x, y, z, face, coat="black"):
        """Портрет в золочёной раме: лицо, сюртук, рама."""
        self.banner(x, y, z, face, "brown", ("hhb", coat), ("mc", "white"), ("bo", "yellow"))

    def bed(self, x, y, z, head, color):
        """Кровать: x, z это ноги, head сторона изголовья."""
        dx, dz = STEP[head]
        for i in (0, 1):
            self.put(x + dx * i, y, z + dz * i, "bed", direction=LEGACY[head], head_piece_bit=bool(i), occupied_bit=False)
            self._entity(x + dx * i, y, z + dz * i, "Bed", color=np.int8(15 - COLORS[color]))

    def bell(self, x, y, z, along="n"):
        self.put(x, y, z, "bell", attachment="hanging", direction=LEGACY[along], toggle_bit=False)
        self._entity(x, y, z, "Bell", Direction=0, Ringing=False, Ticks=0)

    def pot(self, x, y, z, plant):
        self.put(x, y, z, "flower_pot", update_bit=False)
        self._entity(x, y, z, "FlowerPot", PlantBlock={"name": f"minecraft:{plant}", "states": {}, "version": self.w.version})

    def chest(self, x, y, z, face):
        self.put(x, y, z, "chest", minecraft__cardinal_direction=CARDINAL[face])
        self._entity(x, y, z, "Chest", Findable=False, Items=[])

    def facing(self, x, y, z, name, face, **states):
        """Блок с лицевой стороной: печь, кафедра, коптильня."""
        self.put(x, y, z, name, minecraft__cardinal_direction=CARDINAL[face], **states)

    def lectern(self, x, y, z, face):
        self.facing(x, y, z, "lectern", face, powered_bit=False)

    def trapdoor(self, x, y, z, side, name="dark_oak_trapdoor", opened=True, top=False):
        """Люк. Открытый прижат к стороне side."""
        self.put(x, y, z, name, direction=WEIRDO[OPP[side]], open_bit=opened, upside_down_bit=top)

    # --- маски

    def paint(self, m, x0, z0, y0, y1, name, **states):
        for i, k in np.argwhere(m):
            self.box(x0 + i, y0, z0 + k, x0 + i, y1, z0 + k, name, **states)

    def join_walls(self):
        """Стенки в Bedrock хранят соединения в самом блоке, поэтому считаем их после постройки."""
        w = self.w
        wall = w.ids(lambda n: n.endswith("_wall"))
        hold = w.ids(lambda n: n.endswith("_wall") or bool(FULL.search(n)))
        joints = []
        for i, j, k in np.argwhere(wall[w.blocks] & self.own[:, None, :]):
            up = hold[w.blocks[i, j + 1, k]]
            on = {CARDINAL[d]: bool(hold[w.blocks[i + dx, j, k + dz]]) for d, (dx, dz) in STEP.items()}
            line = on["east"] == on["west"] != on["north"] == on["south"]
            states = {f"wall_connection_type_{d}": ("tall" if up else "short") if v else "none" for d, v in on.items()}
            joints.append((i, j, k, states | {"wall_post_bit": not line}))
        for i, j, k, states in joints:
            w.blocks[i, j, k] = w.block(w.names[w.blocks[i, j, k]], **states)

    # --- проверка

    def room(self, name, x, y, z):
        """Место, до которого игрок должен дойти пешком: y это блок, в котором его ноги."""
        self.rooms.append((self.title, name, x, y, z))


def erode(m):
    p = np.pad(m, 1)
    return np.logical_and.reduce([np.roll(p, (a, b), (0, 1)) for a in (-1, 0, 1) for b in (-1, 0, 1)])[1:-1, 1:-1]


def dilate(m, cross=False):
    p = np.pad(m, 1)
    near = [(0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)] if cross else [(a, b) for a in (-1, 0, 1) for b in (-1, 0, 1)]
    return np.logical_or.reduce([np.roll(p, s, (0, 1)) for s in near])[1:-1, 1:-1]


def depth(m):
    """Сколько шагов до края маски: у крайних клеток 1."""
    d, cur = np.zeros(m.shape, int), m.copy()
    while cur.any():
        d[cur] += 1
        cur = erode(cur)
    return d


def load(names):
    """Модули зданий по списку вида «belgrade/saborna belgrade/konak»."""
    out = []
    for n in names.split():
        spec = importlib.util.spec_from_file_location(n.replace("/", "_"), ROOT / "buildings" / f"{n}.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        out.append(mod)
    return out


def build(w, osm, N, D, road, names, shift="0 0 0"):
    """Ставит все здания области. Возвращает Site и id домов OSM, которые заменены."""
    s = Site(w, osm, N, D, road, tuple(map(int, shift.split())))
    ids = set()
    for mod in load(names):
        s.title = mod.TITLE
        mod.build(s)
        ids |= set(mod.OSM)
        print(f"построено: {mod.TITLE}")
    s.join_walls()
    s.settle()
    return s, ids
