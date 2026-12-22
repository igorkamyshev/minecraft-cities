"""Плавные перепады: на мощёных поверхностях соседние блоки отличаются не больше чем на полблока.

Высота считается в половинках блока. Между уровнями появляется полоса полублоков из того же
материала шириной 3 блока, у бордюра в один блок. Обрывы больше MAX_STEP не трогаем: это стены.
"""
import re

import numpy as np


MAX_STEP = 4  # половинки: перепад до двух блоков сглаживаем
ROUNDS = 40
SLABS = [  # чем мостить полублок; первое совпадение
    (r"^(gray_concrete_powder|cyan_terracotta|gray_concrete|black_concrete|deepslate|polished_deepslate|tuff)$", "polished_deepslate_slab"),
    (r"^cobbled_deepslate$", "cobbled_deepslate_slab"), (r"^deepslate_tiles$", "deepslate_tile_slab"),
    (r"^(polished_andesite|light_gray_concrete_powder)$", "polished_andesite_slab"), (r"^(andesite|gravel)$", "andesite_slab"),
    (r"^(stone_bricks|cracked_stone_bricks|chiseled_stone_bricks)$", "stone_brick_slab"),
    (r"^(smooth_stone|light_gray_concrete|clay)$", "smooth_stone_slab"), (r"^stone$|^normal_stone_stairs$", "normal_stone_slab"),
    (r"^mossy_stone_bricks$", "mossy_stone_brick_slab"), (r"^(cobblestone|mossy_cobblestone)$", "cobblestone_slab"),
    (r"^(white_concrete|quartz_block|smooth_quartz|calcite)$", "smooth_quartz_slab"), (r"^polished_diorite$", "polished_diorite_slab"),
    (r"^(brick_block|red_terracotta|red_concrete|hardened_clay)$", "brick_slab"), (r"^(granite|polished_granite)$", "polished_granite_slab"),
    (r"^(mud_bricks|dirt|coarse_dirt|grass_path|packed_mud|podzol)$", "mud_brick_slab"),
    (r"^(sandstone|smooth_sandstone|sand|yellow_concrete)$", "smooth_sandstone_slab"), (r"^nether_brick$", "nether_brick_slab"),
    (r"^(oak_planks|spruce_planks|birch_planks|dark_oak_planks)$", "{}_slab"),
]
FULL = {"stone_brick_slab": "stone_bricks", "polished_deepslate_slab": "gray_concrete_powder", "normal_stone_slab": "stone"}
ROAD = re.compile(r"^(gray_concrete_powder|cyan_terracotta|white_concrete|yellow_concrete|black_concrete|gray_concrete)$")


def slab_for(name):
    for pat, slab in SLABS:
        if re.search(pat, name):
            return slab.format(name.removesuffix("_planks"))
    return None


def surface(w):
    """Верх сплошной корки земли в каждом столбце (индекс по высоте, 0 если столбца нет)."""
    air = w.blocks == w.air
    base = np.argmax(~air[:, 1:], axis=1) + 1
    y = np.arange(air.shape[1])[None, :, None]
    top = np.argmax(air & (y > base[:, None, :]), axis=1) - 1
    return np.where(air[:, 1:].all(axis=1), 0, top), base


def jumps(T, D):
    """Сколько соседних пар мощёных блоков требуют прыжка: (всего пар, перепад от целого блока до двух)."""
    pairs = bad = 0
    for ax in (0, 1):
        a, b = (np.take(T, range(i, T.shape[ax] - 1 + i), ax) for i in (0, 1))
        both = np.logical_and(*(np.take(D, range(i, D.shape[ax] - 1 + i), ax) for i in (0, 1)))
        d = np.abs(a - b)[both]
        pairs += both.sum()
        bad += ((d >= 2) & (d <= MAX_STEP)).sum()
    return int(pairs), int(bad)


def level(N, D, group, rounds=2):
    """Убирает одиночные бугры и ямки: медиана 5×5 по соседям той же поверхности."""
    for _ in range(rounds):
        stack = []
        for dx in range(-2, 3):
            for dz in range(-2, 3):
                n, d, g = (np.roll(v, (dx, dz), (0, 1)) for v in (N, D, group))
                same = D & d & (g == group) & (np.abs(n - N) <= MAX_STEP)
                stack.append(np.where(same, n, N).astype(np.int16))
        N = np.where(D, np.sort(stack, axis=0)[12], N).astype(np.int32)
    return N


def smooth(w, outdoors):
    """outdoors: маска столбцов вне домов."""
    slab_of = [slab_for(n) for n in w.names]
    ok = np.array([s is not None for s in slab_of])
    road = w.ids(lambda n: bool(ROAD.search(n)))
    stairs = w.ids(lambda n: n == "normal_stone_stairs")
    free = w.ids(lambda n: n == "air" or "light_block" in n)
    top, _ = surface(w)
    i, k = np.indices(top.shape)
    here = w.blocks[i, top, k]
    clear = free[w.blocks[i, top + 1, k]] & free[w.blocks[i, top + 2, k]] & free[w.blocks[i, top + 3, k]]
    D = outdoors & (top > 0) & ok[here] & clear
    T = 2 * top.astype(np.int32) - stairs[here]
    group = np.where(road[here], 1, np.where(stairs[here], 2, 0))
    before = jumps(T, D)

    # У входов высоту не меняем: иначе в дверь не войти. Остальное подстраивается под них.
    door = np.zeros(D.shape, bool)
    x, y, z = np.nonzero(w.ids(lambda n: n.endswith("_door"))[w.blocks])
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        a, c = np.clip(x + dx, 0, D.shape[0] - 1), np.clip(z + dz, 0, D.shape[1] - 1)
        near = np.abs(y - 1 - top[a, c]) <= 1
        door[a[near], c[near]] = True
    door &= D
    low, high = np.where(door, T, -1e6), np.where(door, T, 1e6)

    lo, hi = T.astype(float), T.astype(float)
    pads = []
    for ax in (0, 1):
        a = tuple(slice(None, -1) if j == ax else slice(None) for j in (0, 1))
        b = tuple(slice(1, None) if j == ax else slice(None) for j in (0, 1))
        edge = D[a] & D[b] & (np.abs(T[a] - T[b]) <= MAX_STEP)
        slope = np.where(edge, np.where(group[a] == group[b], 0.5, 1.0), 1e6)
        pads.append((a, b, slope))
    for _ in range(ROUNDS):
        for a, b, s in pads:
            lo[a] = np.minimum(lo[a], lo[b] + s)
            lo[b] = np.minimum(lo[b], lo[a] + s)
            hi[a] = np.maximum(hi[a], hi[b] - s)
            hi[b] = np.maximum(hi[b], hi[a] - s)
            low[a] = np.maximum(low[a], low[b] - s)
            low[b] = np.maximum(low[b], low[a] - s)
            high[a] = np.minimum(high[a], high[b] + s)
            high[b] = np.minimum(high[b], high[a] + s)
    N = np.where(D, np.floor((lo + hi) / 2 + 1e-6), T).astype(np.int32)
    N = level(N, D, group)
    N = np.floor(np.minimum(np.maximum(N, low), high) + 1e-6).astype(np.int32)
    N = np.where(door, T, N)

    slab_id = {s: w.block(s, minecraft__vertical_half="bottom") for s in {x for x in slab_of if x}}
    changed = np.argwhere(D & (N != T))
    for x, z in changed:
        t, n, old = top[x, z], N[x, z], here[x, z]
        full = n // 2  # верхний целый блок
        slab = slab_of[old]
        body = old if not stairs[old] else w.block("stone")
        w.blocks[x, min(t, full + 1) : max(t, full + 1) + 1, z] = w.air
        for y in range(min(t, full), full + 1):
            w.blocks[x, y, z] = body
        if n % 2:
            w.blocks[x, full + 1, z] = slab_id[slab]
    after = jumps(N, D)
    print(f"перепады: мощёных блоков {D.sum()}, изменено {len(changed)}; пар соседей с прыжком было {before[1]}, стало {after[1]} (из {before[0]})")
    return N, D, D & (group == 1)


def seal(w):
    """Корка земли у Arnis в 3 блока. На крутом склоне сбоку видна пустота под ней: доращиваем корку вниз до соседей."""
    X, _, Z = w.blocks.shape
    low = np.zeros((X, Z), np.int32)  # нижний блок столбца, не считая бедрока; 0 если столбец пустой
    for x in range(0, X, 128):
        some = w.blocks[x : x + 128, 1:] != w.air
        low[x : x + 128] = np.where(some.any(1), some.argmax(1) + 1, 0)
    p = np.pad(np.where(low > 0, low, 9999), 1, constant_values=9999)
    need = np.minimum.reduce([p[2:, 1:-1], p[:-2, 1:-1], p[1:-1, 2:], p[1:-1, :-2]])
    todo = (low > 0) & (need < low)
    stone = w.block("stone")
    for x, z in np.argwhere(todo):
        w.blocks[x, need[x, z] : low[x, z], z] = stone
    print(f"склоны: закрыто столбцов с пустотой сбоку {int(todo.sum())}")
