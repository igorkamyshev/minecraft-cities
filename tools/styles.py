"""Как выглядит типовой дом: назначение, время постройки, материалы и ритм окон.

Год и материал в OSM указаны редко, поэтому стиль выбирается по этажности и id дома:
при пересборке дом остаётся тем же.
"""
import random
import re
from types import SimpleNamespace

KEEP = set("""church cathedral chapel mosque synagogue monastery religious temple shrine train_station stadium grandstand garage garages shed kiosk ruins
construction greenhouse bunker roof carport service transformer_tower tower castle palace museum theatre wall bridge parking houseboat ship silo hangar
gatehouse guardhouse toilets boathouse military farm_auxiliary container tent hut cabin storage_tank water_tower fortification gate no triumphal_arch pavilion""".split())
KEEP_AMENITY = {"theatre", "cinema", "place_of_worship", "fuel", "parking", "marketplace", "arts_centre", "toilets", "shelter"}
KEEP_TOURISM = {"museum", "attraction", "gallery"}

FLATS, HOUSE, HALL = "flats", "house", "hall"
USES = {
    "house": HOUSE, "detached": HOUSE, "semidetached_house": HOUSE, "terrace": HOUSE, "farm": HOUSE, "bungalow": HOUSE,
    "office": "office", "commercial": "office", "government": "office", "public": "office", "civic": "office", "library": "office",
    "school": "school", "university": "university", "college": "university", "kindergarten": "kindergarten", "hospital": "hospital", "clinic": "hospital",
    "hotel": "hotel", "dormitory": "hotel", "retail": HALL, "supermarket": HALL, "warehouse": HALL, "industrial": HALL, "sports_centre": HALL, "sports_hall": HALL,
}
BY_AMENITY = {"school": "school", "kindergarten": "kindergarten", "university": "university", "college": "university", "hospital": "hospital", "clinic": "hospital",
              "townhall": "office", "police": "office", "courthouse": "office", "embassy": "office", "bank": "office", "library": "office", "post_office": "office", "research_institute": "university"}


def use_of(tags, around, floors, area):
    """Назначение дома. around: чему принадлежит участок, на котором он стоит."""
    kind = tags["building"]
    if tags.get("amenity") in BY_AMENITY:
        return BY_AMENITY[tags["amenity"]]
    if tags.get("tourism") in ("hotel", "hostel", "guest_house"):
        return "hotel"
    if tags.get("office") or "diplomatic" in tags:
        return "office"
    if kind in USES:
        return USES[kind]
    if kind == "yes" and around in BY_AMENITY:
        return BY_AMENITY[around]
    if kind == "yes" and "wikidata" in tags:
        return "office"
    return HOUSE if floors <= 2 and area < 260 else FLATS


ROOFS = [("brick_block", "brick"), ("brick_block", "brick"), ("mangrove_planks", "mangrove"), ("acacia_planks", "acacia"), ("dark_oak_planks", "dark_oak")]
# стена, отделка (блок), отделка (плиты и ступени), цоколь
LOOKS = {
    "old": [("smooth_sandstone", "smooth_quartz", "smooth_quartz", "stone_bricks"), ("calcite", "polished_diorite", "polished_diorite", "polished_andesite"),
            ("end_bricks", "smooth_quartz", "smooth_quartz", "stone_bricks"), ("white_terracotta", "smooth_quartz", "smooth_quartz", "polished_andesite"),
            ("light_gray_concrete", "smooth_quartz", "smooth_quartz", "stone_bricks"), ("yellow_terracotta", "smooth_sandstone", "smooth_sandstone", "polished_andesite"),
            ("pink_terracotta", "smooth_quartz", "smooth_quartz", "stone_bricks"), ("mushroom_stem", "smooth_quartz", "smooth_quartz", "stone_bricks")],
    "interwar": [("light_gray_concrete", "smooth_stone", "smooth_stone", "polished_andesite"), ("mushroom_stem", "smooth_sandstone", "smooth_sandstone", "stone_bricks"),
                 ("calcite", "smooth_stone", "smooth_stone", "polished_andesite"), ("smooth_stone", "polished_diorite", "polished_diorite", "polished_andesite"),
                 ("smooth_sandstone", "mushroom_stem", "smooth_sandstone", "stone_bricks"), ("polished_diorite", "smooth_stone", "smooth_stone", "polished_andesite"),
                 ("white_terracotta", "smooth_stone", "smooth_stone", "stone_bricks")],
    "postwar": [("brick_block", "light_gray_concrete", "smooth_stone", "stone_bricks"), ("light_gray_concrete", "smooth_stone", "smooth_stone", "stone_bricks"),
                ("mud_bricks", "calcite", "smooth_stone", "polished_andesite"), ("end_bricks", "light_gray_concrete", "smooth_stone", "stone_bricks"),
                ("polished_granite", "calcite", "smooth_stone", "polished_andesite"), ("smooth_stone", "white_concrete", "smooth_stone", "stone_bricks"),
                ("mushroom_stem", "light_gray_concrete", "smooth_stone", "polished_andesite")],
    "block": [("light_gray_concrete", "white_concrete", "smooth_stone", "polished_andesite"), ("smooth_stone", "brick_block", "smooth_stone", "stone_bricks"),
              ("white_concrete", "gray_concrete", "smooth_stone", "polished_andesite"), ("mud_bricks", "white_concrete", "smooth_stone", "stone_bricks"),
              ("white_concrete", "brown_terracotta", "smooth_stone", "polished_andesite")],
    "new": [("white_concrete", "smooth_stone", "smooth_stone", "polished_andesite"), ("mushroom_stem", "brown_terracotta", "smooth_sandstone", "polished_granite"),
            ("yellow_terracotta", "white_concrete", "smooth_quartz", "polished_andesite"), ("orange_terracotta", "smooth_sandstone", "smooth_sandstone", "polished_granite"),
            ("pink_terracotta", "white_concrete", "smooth_quartz", "polished_andesite"), ("calcite", "gray_concrete", "smooth_stone", "polished_andesite")],
    "house": [("calcite", "smooth_quartz", "smooth_quartz", "stone_bricks"), ("smooth_sandstone", "calcite", "smooth_sandstone", "stone_bricks"),
              ("yellow_terracotta", "calcite", "smooth_quartz", "stone_bricks"), ("brick_block", "calcite", "smooth_quartz", "stone_bricks"),
              ("orange_terracotta", "calcite", "smooth_sandstone", "stone_bricks"), ("light_gray_concrete", "white_concrete", "smooth_stone", "stone_bricks"),
              ("white_concrete", "calcite", "smooth_quartz", "polished_andesite")],
    "office": [("gray_concrete", "light_gray_concrete", "smooth_stone", "polished_andesite"), ("light_gray_concrete", "white_concrete", "smooth_stone", "polished_andesite"),
               ("smooth_stone", "gray_concrete", "smooth_stone", "polished_andesite"), ("smooth_sandstone", "smooth_quartz", "smooth_quartz", "stone_bricks")],
    "school": [("yellow_terracotta", "calcite", "smooth_quartz", "stone_bricks"), ("smooth_sandstone", "calcite", "smooth_quartz", "stone_bricks"),
               ("brick_block", "calcite", "smooth_quartz", "stone_bricks"), ("light_gray_concrete", "white_concrete", "smooth_stone", "stone_bricks")],
}
# шаг окон, ширина окна, высота окна, плоская крыша, балконы (доля осей)
RHYTHM = {"old": (3, 1, 2, 0.0, 0.12), "interwar": (4, 2, 2, 0.45, 0.2), "postwar": (4, 2, 2, 0.6, 0.4), "block": (4, 2, 2, 1.0, 0.5), "new": (4, 2, 2, 0.35, 0.5),
          "house": (4, 2, 2, 0.05, 0.1), "office": (3, 2, 2, 0.85, 0.0), "school": (4, 3, 2, 0.4, 0.0)}


def year(tags):
    for k in ("start_date", "year_of_construction"):
        if m := re.search(r"1[6-9]\d\d|20\d\d", tags.get(k, "")):
            return int(m[0])
    return None


def style(seed, tags, use, floors):
    rnd = random.Random(seed * 7 + 1)
    y = year(tags)
    if use in ("school", "kindergarten", "university", "hospital"):
        kind = "old" if y and y < 1919 else "school"
    elif use == "office" and floors > 3 and not (y and y < 1945):
        kind = "office"
    elif y:
        kind = "old" if y < 1919 else "interwar" if y < 1946 else "postwar" if y < 1971 else "block" if y < 1991 else "new"
        if use == HOUSE and y > 1945:
            kind = "house"
    elif use == HOUSE:
        kind = rnd.choice(["house", "house", "old"])
    elif floors <= 2:
        kind = rnd.choice(["old", "old", "interwar"])
    elif floors <= 5:
        kind = rnd.choices(["old", "interwar", "postwar", "new"], [22, 45, 23, 10])[0]
    elif floors <= 8:
        kind = rnd.choices(["interwar", "postwar", "new"], [35, 45, 20])[0]
    else:
        kind = rnd.choices(["block", "new"], [80, 20])[0]
    wall, trim, edge, base = rnd.choice(LOOKS[kind])
    step, wide, high, flat, balcony = RHYTHM[kind]
    if kind in ("old", "house") and rnd.random() < 0.3:
        wide = 3 - wide
        step = max(step, wide + 2)
    roof = tags.get("roof:shape")
    flat = roof == "flat" if roof else rnd.random() < flat and floors > 1
    tile = rnd.choice(ROOFS)
    if kind == "new" and rnd.random() < 0.4 or kind == "office":
        tile = ("deepslate_tiles", "deepslate_tile")
    mansard = not flat and floors > 2 and (tags.get("roof:levels", "0") not in ("0", "") or roof in ("mansard", "gambrel") or kind == "new" and rnd.random() < 0.5)
    return SimpleNamespace(
        kind=kind, wall=wall, trim=trim, edge=edge, base=base, step=step, wide=wide, high=high, flat=flat, balcony=balcony, tile=tile[0], tile_slab=tile[1], mansard=mansard,
        inner=rnd.choice(["calcite", "mushroom_stem", "smooth_sandstone", "white_concrete", "birch_planks"]),
        floor=rnd.choice(["spruce_planks", "oak_planks", "birch_planks", "dark_oak_planks", "jungle_planks"]),
        hall=rnd.choice([("polished_diorite", "polished_andesite"), ("smooth_stone", "smooth_stone"), ("smooth_sandstone", "polished_granite"), ("polished_andesite", "polished_andesite")]),
        door=rnd.choice(["dark_oak_door", "spruce_door", "mangrove_door", "jungle_door"]), indoor=rnd.choice(["birch_door", "wooden_door", "spruce_door"]),
        rail=rnd.choice(["iron_bars", "iron_bars", "glass_pane", "andesite_wall"]) if kind != "old" else "iron_bars",
        wood=rnd.choice(["spruce", "birch", "oak", "dark_oak", "jungle"]), erker=kind == "interwar" and floors > 2 and rnd.random() < 0.55 or kind == "new" and rnd.random() < 0.25)
