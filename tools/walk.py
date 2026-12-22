"""Проверка своих зданий: пешком без прыжков от проезжей части до каждой комнаты, свет ночью, ничего не висит в воздухе."""
import re

import numpy as np

from bedrock import MIN_Y
from craft import STEP

THIN = re.compile(r"^air$|carpet$|_door$|^wooden_door$|fence_gate$|light_block|torch|banner|button|pressure|sign$|short_grass|tall_grass|^fern$|snow_layer"
                  r"|ladder|tulip|poppy|dandelion|petals|leaf_litter|^web$|vine|candle$|hook|^frame$|rail$|cornflower|daisy|bluet|allium|^bush$")
SHARP = re.compile(r"fence|_wall$|iron_bars|_pane$|lava|water|iron_chain|leaves")
CLEAR = re.compile(THIN.pattern + r"|glass|fence|_wall$|bars|chain|lantern|pot$|slab$|stairs$|trapdoor|bell|end_rod|leaves|lectern|brewing|cauldron|bed$|chest$|water")
LIGHT = [(r"lantern$|glowstone|lit_redstone_lamp|light_block_15|campfire", 15), (r"end_rod|^torch", 14), (r"candle$", 9)]
NEED_FLOOR = re.compile(r"carpet$|candle$|pressure_plate$|_door$|pot$")


class Walk:
    def __init__(self, w, x0, z0, x1, z1):
        self.w = w
        i, _, k = w.at(x0, 0, z0)
        self.x0, self.z0 = x0, z0
        self.sub = sub = w.blocks[i : i + x1 - x0 + 1, 1:180, k : k + z1 - z0 + 1]
        n = len(w.names)
        lo, hi, self.up, stand = np.ones(n, bool), np.ones(n, bool), np.full(n, -1), np.ones(n, bool)
        for a, (name, st) in enumerate(zip(w.names, w.states)):
            if THIN.search(name):
                lo[a] = hi[a] = False
            elif name.endswith("_slab") and "double" not in name:
                top = st.get("minecraft:vertical_half") == "top"
                lo[a], hi[a] = top is False, top
            elif name.endswith("stairs") and not st.get("upside_down_bit"):
                self.up[a] = st["weirdo_direction"]
            elif name.endswith("trapdoor") and not st.get("open_bit"):
                lo[a], hi[a] = not st.get("upside_down_bit"), bool(st.get("upside_down_bit"))
            stand[a] = not SHARP.search(name)
        X, Y, Z = sub.shape
        self.solid = np.zeros((X, 2 * Y, Z), bool)  # по половинкам блока
        self.solid[:, 0::2], self.solid[:, 1::2] = lo[sub], hi[sub]
        top = np.zeros_like(self.solid)
        top[:, 0::2], top[:, 1::2] = lo[sub] & stand[sub], hi[sub] & stand[sub]
        free = ~self.solid
        ok = np.zeros_like(free)
        ok[:, 1:-3] = top[:, :-4] & free[:, 1:-3] & free[:, 2:-2] & free[:, 3:-1] & free[:, 4:]
        self.ok, self.free = ok, free
        self.dirs = [(*STEP[d], i) for i, d in enumerate("ewsn")]

    def key(self, x, y, z):
        return x - self.x0, 2 * (y - MIN_Y - 1), z - self.z0

    def reach(self, seeds):
        """Все места, куда можно дойти: вверх на полблока или по ступеням, вниз до трёх блоков."""
        X, H, Z = self.ok.shape
        seen = np.zeros_like(self.ok)
        stack = [s for s in seeds if self.ok[s]]
        for s in stack:
            seen[s] = True
        while stack:
            x, h, z = stack.pop()
            for dx, dz, d in self.dirs:
                a, c = x + dx, z + dz
                if not (0 <= a < X and 0 <= c < Z):
                    continue
                for g in range(min(h + 2, H - 7), max(h - 7, 0), -1):
                    if not self.ok[a, g, c]:
                        continue
                    if g == h + 2:
                        up = self.up[self.sub[a, (g - 1) // 2, c]]
                        if up < 0 or up == d ^ 1 or not self.free[x, h : h + 6, z].all():
                            continue
                    elif g == h + 1:
                        if not self.free[x, h : h + 5, z].all():
                            continue
                    elif not self.free[a, g : h + 4, c].all():
                        continue
                    if not seen[a, g, c]:
                        seen[a, g, c] = True
                        stack.append((a, g, c))
        return seen

    def light(self):
        """Свет от ламп, без неба."""
        w = self.w
        src = np.zeros(len(w.names), np.int8)
        for pat, v in LIGHT:
            src[w.ids(lambda n: bool(re.search(pat, n)))] = v
        through = w.ids(lambda n: bool(CLEAR.search(n)))[self.sub]
        base = src[self.sub]
        lit = base.copy()
        for _ in range(15):
            p = np.pad(lit, 1)
            near = np.maximum.reduce([p[2:, 1:-1, 1:-1], p[:-2, 1:-1, 1:-1], p[1:-1, 2:, 1:-1], p[1:-1, :-2, 1:-1], p[1:-1, 1:-1, 2:], p[1:-1, 1:-1, :-2]])
            lit = np.maximum(base, np.where(through, near - 1, 0))
        return lit


def loose(site, x0, z0, x1, z1):
    """Блоки, которые в игре отвалятся: ковёр без пола, фонарь без крюка, табличка без стены."""
    w, out = site.w, []
    i0, _, k0 = w.at(x0, 0, z0)
    sub = w.blocks[i0 : i0 + x1 - x0 + 1, :, k0 : k0 + z1 - z0 + 1]
    want = w.ids(lambda n: bool(NEED_FLOOR.search(n)) or n.endswith(("lantern", "wall_sign", "wall_banner")) or n == "bell")
    side = {2: (0, 1), 3: (0, -1), 4: (1, 0), 5: (-1, 0)}
    for i, j, k in np.argwhere(want[sub]):
        if not site.own[i0 + i, k0 + k]:
            continue
        name, st = w.names[sub[i, j, k]], w.states[sub[i, j, k]]
        if name.endswith(("wall_sign", "wall_banner")):
            a, c = side[st["facing_direction"]]
            base = w.names[w.blocks[i0 + i + a, j, k0 + k + c]]
        elif st.get("hanging") or name == "bell":
            base = w.names[sub[i, j + 1, k]]
        else:
            base = w.names[sub[i, j - 1, k]]
            if name.endswith("_door") and base == name:
                continue
        if THIN.search(base):
            out.append((name, int(x0 + i), int(j + MIN_Y), int(z0 + k), base))
    return out


def check(site, edges=(44, 104, 280)):
    """Проверяет все здания. Возвращает список ошибок."""
    errors = []
    w = site.w
    for title in dict.fromkeys(r[0] for r in site.rooms):
        rooms = [r[1:] for r in site.rooms if r[0] == title]
        xs, zs = [r[1] for r in rooms], [r[3] for r in rooms]
        for edge in edges:  # крепость далеко от проезжей части, тогда смотрим шире
            x0, x1 = max(min(xs) - edge, w.ox + 1), min(max(xs) + edge, w.ox + site.own.shape[0] - 2)
            z0, z1 = max(min(zs) - edge, w.oz + 1), min(max(zs) + edge, w.oz + site.own.shape[1] - 2)
            cut = (slice(x0 - w.ox, x1 - w.ox + 1), slice(z0 - w.oz, z1 - w.oz + 1))
            k = Walk(w, x0, z0, x1, z1)
            own = site.own[cut]
            lev = np.round((site.level[cut] - MIN_Y - 1) * 2).astype(int)
            seeds = [(int(a), int(lev[a, c]), int(c)) for a, c in np.argwhere(site.road[cut] & ~own)]  # идём от проезжей части
            seen = k.reach(seeds)
            lost_rooms = []
            for name, x, y, z in rooms:
                a, h, c = k.key(x, y, z)
                if not seen[max(a - 1, 0) : a + 2, h - 1 : h + 3, max(c - 1, 0) : c + 2].any():
                    lost_rooms.append(f"{title}: не дойти до «{name}» ({x}, {y}, {z}), там {site.name(x, y - 1, z)} / {site.name(x, y, z)}")
            if not lost_rooms:
                break
        errors += lost_rooms
        near = np.zeros_like(own)  # соседнее своё здание в этот отчёт не берём
        near[max(min(xs) - 24 - x0, 0) : max(xs) + 25 - x0, max(min(zs) - 24 - z0, 0) : max(zs) + 25 - z0] = True
        lit = k.light()
        roofed = np.cumsum(k.solid[:, ::-1], axis=1)[:, ::-1] > 0
        sky = ~roofed[:, ::2] & (k.sub == w.air)  # под навесом и карнизом светло от неба
        for _ in range(4):
            q = np.pad(sky, ((1, 1), (0, 0), (1, 1)))
            sky |= (k.sub == w.air) & (q[2:, :, 1:-1] | q[:-2, :, 1:-1] | q[1:-1, :, 2:] | q[1:-1, :, :-2])
        inside = k.ok & roofed & (own & near)[:, None, :] & ~np.repeat(sky, 2, axis=1)
        got = seen & inside
        a, h, c = np.nonzero(got)
        if not len(a):
            errors.append(f"{title}: внутрь не войти")
            continue
        v = lit[a, h // 2, c]
        dark = v < 4
        lost = inside & ~seen
        a2, h2, c2 = np.nonzero(lost)
        print(f"{title}: комнат {len(rooms)}, под крышей доступно {got.sum()} мест, свет ночью: медиана {np.median(v):.0f}, темнее 4 {dark.mean():.0%}")
        if dark.any():
            print("  темно:", [(int(x0 + p), int(q // 2 + MIN_Y + 1), int(z0 + r)) for p, q, r in list(zip(a[dark], h[dark], c[dark]))[:: max(1, dark.sum() // 6)][:7]])
        levels = {}
        for p, q, r in zip(a2, h2, c2):
            levels.setdefault(int(q // 2 + MIN_Y + 1), []).append((int(x0 + p), int(z0 + r)))
        solid = np.cumsum(k.sub != w.air, axis=1) > 0
        gap = np.pad(~solid, ((1, 1), (0, 0), (1, 1)))  # пустота до самого дна мира рядом с тем местом, где стоит игрок
        side = gap[2:, :, 1:-1] | gap[:-2, :, 1:-1] | gap[1:-1, :, 2:] | gap[1:-1, :, :-2]
        a3, h3, c3 = np.nonzero(seen & (own & near)[:, None, :])
        hole = side[a3, h3 // 2, c3]
        if hole.any():
            errors.append(f"{title}: рядом дыра в пустоту, мест {hole.sum()}, например {[(int(x0 + a), int(h // 2 + MIN_Y + 1), int(z0 + c)) for a, h, c in list(zip(a3[hole], h3[hole], c3[hole]))[:: max(1, hole.sum() // 4)][:5]]}")
        big = {y: (len(p), p[0]) for y, p in sorted(levels.items()) if len(p) >= 9}
        if big:
            print("  недоступные места под крышей, y: (сколько, пример):", big)
        for item in loose(site, x0, z0, x1, z1):
            errors.append(f"{title}: {item[0]} в {item[1:4]} держится на {item[4]}")
    for (x, y, z), (was, raw) in w.entities.items():  # вывеска, кровать или сундук, которые потом чем-то стёрли
        kind = re.search(rb"\x02\x00id..(\w+)", raw, re.S)[1].decode()
        name = w.names[w.blocks[w.at(x, y, z)]]
        if was is None and kind.lower() not in name.replace("_", ""):
            errors.append(f"стёрто: {kind} в {x, y, z}, там {name}")
    return errors
