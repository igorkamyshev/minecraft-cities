"""Проверка своих зданий: пешком без прыжков от проезжей части до каждой комнаты, свет ночью, ничего не висит в воздухе."""
import multiprocessing
import re
from collections import Counter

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
        sub = w.blocks[i : i + x1 - x0 + 1, 1:, k : k + z1 - z0 + 1]
        top = np.flatnonzero((sub != w.air).any((0, 2)))
        self.sub = sub = sub[:, : (top[-1] if len(top) else 0) + 8]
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
        ok, (X, H, Z) = self.ok, self.ok.shape
        run = np.zeros(ok.shape, np.int8)  # сколько свободных половинок подряд вверх, до 11
        run[:, -1] = 11 * self.free[:, -1]
        for h in range(H - 2, -1, -1):
            run[:, h] = np.where(self.free[:, h], np.minimum(run[:, h + 1] + 1, 11), 0)
        x, h, z = np.nonzero(ok)
        num = np.full(ok.shape, -1, np.int32)
        num[x, h, z] = np.arange(len(x))
        here, src, dst = run[x, h, z], [], []
        for dx, dz, d in self.dirs:
            inside = np.flatnonzero((x + dx >= 0) & (x + dx < X) & (z + dz >= 0) & (z + dz < Z))
            for s in range(-6, 3):
                i = inside[(h[inside] + s > 0) & (h[inside] + s <= H - 7)]
                if s > 0:
                    i = i[here[i] >= 4 + s]
                j = num[x[i] + dx, h[i] + s, z[i] + dz]
                i, j = i[j >= 0], j[j >= 0]
                if s == 2:
                    up = self.up[self.sub[x[j], (h[j] - 1) // 2, z[j]]]
                    m = (up >= 0) & (up != d ^ 1)
                elif s < 1:
                    m = run[x[j], h[j], z[j]] >= 4 - s
                else:
                    m = np.ones(len(j), bool)
                src.append(i[m])
                dst.append(j[m])
        src, dst = np.concatenate(src), np.concatenate(dst)
        dst = dst[np.argsort(src, kind="stable")]
        first = np.concatenate([[0], np.cumsum(np.bincount(src, minlength=len(x)))])
        been = np.zeros(len(x), bool)
        wave = np.unique([num[s] for s in seeds if ok[s]]).astype(np.int64)
        while len(wave):
            been[wave] = True
            size = first[wave + 1] - first[wave]
            step = np.arange(size.sum()) + np.repeat(first[wave] - np.cumsum(size) + size, size)
            near = dst[step]
            wave = np.unique(near[~been[near]])
        seen = np.zeros_like(ok)
        seen[x[been], h[been], z[been]] = True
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


SITE = None  # здания для дочерних процессов: память мира у них общая с родителем


def _inspect(title, edges):
    return inspect(SITE, title, edges)


def inspect(site, title, edges):
    """Проверяет одно здание. Возвращает строки отчёта и ошибки."""
    log, errors, w = [], [], site.w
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
        return log, errors
    v = lit[a, h // 2, c]
    dark = v < 4
    lost = inside & ~seen
    a2, h2, c2 = np.nonzero(lost)
    log.append(f"{title}: комнат {len(rooms)}, под крышей доступно {got.sum()} мест, свет ночью: медиана {np.median(v):.0f}, темнее 4 {dark.mean():.0%}")
    if dark.any():
        log.append("  темно: " + str([(int(x0 + p), int(q // 2 + MIN_Y + 1), int(z0 + r)) for p, q, r in list(zip(a[dark], h[dark], c[dark]))[:: max(1, dark.sum() // 6)][:7]]))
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
        log.append(f"  недоступные места под крышей, y: (сколько, пример): {big}")
    for item in loose(site, x0, z0, x1, z1):
        errors.append(f"{title}: {item[0]} в {item[1:4]} держится на {item[4]}")
    return log, errors


def check(site, edges=(44, 104, 280)):
    """Проверяет все здания, каждое в своём процессе. Возвращает список ошибок."""
    global SITE
    SITE = site
    titles = list(dict.fromkeys(r[0] for r in site.rooms))
    errors = []
    with multiprocessing.get_context("fork").Pool(min(6, len(titles) or 1)) as pool:
        for log, bad in pool.starmap(_inspect, [(t, edges) for t in titles], 1):
            print("\n".join(log))
            errors += bad
    w = site.w
    for (x, y, z), (was, raw) in w.entities.items():  # вывеска, кровать или сундук, которые потом чем-то стёрли
        kind = re.search(rb"\x02\x00id..(\w+)", raw, re.S)[1].decode()
        name = w.names[w.blocks[w.at(x, y, z)]]
        if was is None and kind.lower() not in name.replace("_", ""):
            errors.append(f"стёрто: {kind} в {x, y, z}, там {name}")
    return errors


# --- типовые дома: тысячи построек, поэтому город проверяется плитками

CITY = None  # мир, высоты, дома, дороги и комнаты для дочерних процессов


def _tile(key, size, margin, full):
    w, feet, label, road, rooms, group = CITY
    X, Z = label.shape
    tx, tz = key[0] * size - w.ox, key[1] * size - w.oz  # плитки лежат по сетке мира: у соседних окон города они общие
    x0, z0 = max(tx - margin, 1), max(tz - margin, 1)
    x1, z1 = min(tx + size + margin, X - 2), min(tz + size + margin, Z - 2)
    k = Walk(w, x0 + w.ox, z0 + w.oz, x1 + w.ox, z1 + w.oz)
    cut = np.s_[x0 : x1 + 1, z0 : z1 + 1]
    lev = np.round((feet[cut] - 1) * 2).astype(int)
    seen = k.reach([(int(a), int(lev[a, c]), int(c)) for a, c in np.argwhere(road[cut] & (label[cut] == 0))])
    lost = []
    for i in group[key]:
        a, h, c = k.key(*rooms[i][2:])
        if not seen[max(a - 1, 0) : a + 2, h - 1 : h + 3, max(c - 1, 0) : c + 2].any():
            lost.append(i)
    found = Counter()
    if full:
        core = np.zeros(label[cut].shape, bool)
        core[max(tx - x0, 0) : max(tx + size - x0, 0), max(tz - z0, 0) : max(tz + size - z0, 0)] = True
        near = core & grown(label[cut] > 0)
        sub, air = k.sub, w.air
        thin = np.array([bool(THIN.search(n)) for n in w.names])
        below = np.full_like(sub, air)
        below[:, 1:] = sub[:, :-1]
        above = np.full_like(sub, air)
        above[:, :-1] = sub[:, 1:]
        need = w.ids(lambda n: bool(NEED_FLOOR.search(n)))[sub] & near[:, None, :]
        upper = np.array([bool(s.get("upper_block_bit")) for s in w.states])[sub]
        found["ковёр, дверь или горшок без пола"] = int((need & ~upper & thin[below]).sum())
        hang = np.array([n == "lantern" and bool(s.get("hanging")) for n, s in zip(w.names, w.states)])[sub] & near[:, None, :]
        found["фонарь без потолка"] = int((hang & (above == air)).sum())
        solid = np.cumsum(sub != air, axis=1) > 0
        void = ~solid
        some = solid[:, -1]  # за краем карты пустота и должна быть
        void[some.mean(1) < 0.5] = void[:, :, some.mean(0) < 0.5] = False
        gap = np.pad(void, ((1, 1), (0, 0), (1, 1)))
        side = gap[2:, :, 1:-1] | gap[:-2, :, 1:-1] | gap[1:-1, :, 2:] | gap[1:-1, :, :-2]
        a, h, c = np.nonzero(seen & near[:, None, :])
        m = side[a, h // 2, c]
        found["мест у дыры в пустоту"] = int(m.sum())
        for i in np.flatnonzero(m)[:3]:
            print(f"  дыра в пустоту рядом с ({a[i] + k.x0}, {h[i] // 2 + 1 + MIN_Y}, {c[i] + k.z0})")
        if (key[0] + 2 * key[1]) % 5 == 0:  # свет считаем на каждой пятой плитке, это долго
            lit = k.light()
            roofed = np.cumsum(k.solid[:, ::-1], axis=1)[:, ::-1] > 0
            inside = seen & roofed & (core & (label[cut] > 0))[:, None, :]
            a, h, c = np.nonzero(inside)
            v = lit[a, h // 2, c]
            found["мест под крышей, где измерен свет"] = len(v)
            found["из них темнее 4"] = int((v < 4).sum())
    return lost, found


def grown(m):
    p = np.pad(m, 1)
    return p[1:-1, 1:-1] | p[2:, 1:-1] | p[:-2, 1:-1] | p[1:-1, 2:] | p[1:-1, :-2]


def sweep(w, feet, label, road, rooms, full=False, size=256, workers=9, core=None):
    """До каких комнат типовых домов не дойти от проезжей части. rooms: [(дом, название, x, y, z)].

    core: x0, z0, x1, z1 в блоках мира. Подробности (full) считаются только там."""
    global CITY
    found, todo = Counter(), range(len(rooms))
    for margin in (48, 170):  # не нашли дорогу рядом, смотрим шире
        group = {}
        for i in todo:
            group.setdefault((rooms[i][2] // size, rooms[i][4] // size), []).append(i)
        CITY = w, feet, label, road, rooms, group
        todo = []
        ours = lambda k: core is None or core[0] <= k[0] * size < core[2] and core[1] <= k[1] * size < core[3]
        with multiprocessing.get_context("fork").Pool(workers if margin < 100 else max(1, workers // 2 + 1)) as pool:
            for lost, seen in pool.starmap(_tile, [(k, size, margin, full and margin < 100 and ours(k)) for k in sorted(group, key=lambda k: -len(group[k]))], 1):
                todo += lost
                found += seen
        if not todo:
            break
    return [rooms[i] for i in todo], found
