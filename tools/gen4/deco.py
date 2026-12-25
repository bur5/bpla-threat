"""Сущности и данные блоков: картины, рамки с предметами, костры с едой, печи с продуктами, ванильные деревья.
Всё в мировых координатах шаблона. Учёт для отчёта — STATS."""
from core import *
from collections import Counter

STATS = Counter()
NOFOOD = False       # в этой комнате еды быть не должно (техпомещения, аптека, склад медикаментов…)
NONFOOD_ITEMS = ["paper", "book", "glass_bottle", "iron_ingot", "string", "shears", "clock", "bucket", "map"]
FOOD_ITEMS = {"bread", "apple", "carrot", "potato", "baked_potato", "beetroot", "cooked_beef", "cooked_porkchop",
              "cooked_chicken", "cooked_mutton", "cooked_cod", "cookie", "pumpkin_pie", "melon_slice", "beetroot_soup",
              "mushroom_stew", "beef", "porkchop", "chicken", "mutton", "cod", "salmon", "sweet_berries", "cooked_salmon",
              "honey_bottle", "dried_kelp", "rabbit_stew", "golden_carrot"}
# размеры картин (ширина × высота)
PAINT = {"kebab": (1, 1), "plant": (1, 1), "alban": (1, 1), "wasteland": (1, 1), "meditative": (1, 1), "aztec": (1, 1),
         "wanderer": (1, 2), "graham": (1, 2), "prairie_ride": (1, 2),
         "pool": (2, 1), "courbet": (2, 1), "sea": (2, 1), "sunset": (2, 1), "creebet": (2, 1),
         "baroque": (2, 2), "humble": (2, 2), "bust": (2, 2), "match": (2, 2), "orb": (4, 4), "pointer": (4, 4),
         "lowmist": (4, 2), "passage": (4, 2), "changing": (4, 2), "finding": (4, 2),
         "pond": (3, 4), "backyard": (3, 4), "bouquet": (3, 3), "sunflowers": (3, 3), "fern": (3, 3), "tides": (3, 3), "cotan": (3, 3)}
BIG_LOW = ["lowmist", "passage", "changing", "finding", "baroque", "humble", "bust", "lowmist", "passage"]
BIG_HIGH = ["pond", "backyard", "bouquet", "sunflowers", "fern", "tides", "cotan"]
CCW_ = {'north': 'west', 'west': 'south', 'south': 'east', 'east': 'north'}
_ENT_CELLS = {}      # (x,y,z) -> вид сущности (чтобы не ставить две в одну клетку)


def _airish(x, y, z):
    v = S.get(x, y, z)
    return v == "#air"


def support_ok(x, y, z):
    """Опора для рамки/картины: «твёрдый» блок (ванильный isSolid ≈ полный или почти полный блок)."""
    v = S.get(x, y, z) or "#air"
    if v.startswith("#"): return v in ("#fill_dirt", "#fill_stone")
    bad = ("_sign", "lantern", "_door", "pressure_plate", "end_rod", "campfire", "torch", "_bed", "carpet", "snow[", "_pane",
           "iron_chain", "candle", "_button", "flower_pot", "potted_", "_banner", "lever", "air", "_wall[", "fence", "trapdoor",
           "glass_pane", "cauldron", "lectern", "brewing", "bell", "lightning_rod", "anvil", "grindstone", "cake", "decorated_pot",
           "hopper", "_rod", "ladder", "vine", "scaffolding", "composter")
    if any(b in v for b in bad): return False
    if "_slab" in v and "type=bottom" in v: return False
    return True


REAL_ON = True
# рамок меньше: ресурсы и посуда теперь лежат в сундуках и бочках (доля пропуска по предмету)
SKIP_P = {"bucket": 0.7, "milk_bucket": 0.7, "string": 0.75, "shears": 0.7, "iron_ingot": 0.7, "compass": 0.6, "lead": 0.7,
          "bowl": 0.7, "potato": 0.6, "carrot": 0.6, "beetroot": 0.6, "cod": 0.6, "beef": 0.6, "chicken": 0.6,
          "clock": 0.55, "paper": 0.45, "map": 0.4, "glass_bottle": 0.5, "leather_boots": 0.5, "book": 0.35,
          "cake": 0.6, "pumpkin_pie": 0.6, "cookie": 0.6, "bread": 0.35, "apple": 0.35}
WALL_THIN = {"bread", "apple", "carrot", "potato", "cookie", "paper", "book", "flower_pot", "decorated_pot", "beetroot", "baked_potato",
             "leather_chestplate", "leather_leggings", "leather_helmet", "leather_boots", "glass_bottle"}


def _real_block(item):
    """Настоящий блок вместо лежачей рамки: посуда, торт, горшки, свечи, стопка бумаги."""
    r = random.random()
    pot = B("decorated_pot", facing=random.choice(["north", "east", "south", "west"]), cracked="false", waterlogged="false")
    cnd = B(random.choice(["white_candle", "candle", "yellow_candle"]), candles=str(random.randint(1, 3)), lit="true", waterlogged="false")
    if item in FOOD_ITEMS or item in ("bowl", "honey_bottle"):
        if (item in ("pumpkin_pie", "cake") and r < 0.5) or r < 0.03: return B("cake", bites=str(random.randint(1, 5)))
        if item in ("bowl", "beetroot_soup", "mushroom_stew"): return None
        if r < 0.7: return B(random.choice(["white_carpet", "white_carpet", "light_gray_carpet"]))      # тарелка/салфетка
        return cnd
    if item in ("paper", "map", "writable_book"): return B(random.choice(["white_carpet", "light_gray_carpet"]))
    if item in ("book", "glass_bottle", "honey_bottle"): return cnd
    if item in ("flower_pot", "decorated_pot"): return B(random.choice(["potted_fern", "potted_red_tulip", "flower_pot", "potted_azure_bluet"]))
    return None


def frame(x, y, z, facing, item, glow=False, rot=0, need=True):
    """Рамка в клетке (x,y,z), прикреплена к блоку с противоположной стороны facing. facing='up' — лежит на блоке снизу."""
    if not S.inb(x, y, z) or not _airish(x, y, z): return False
    if NOFOOD and item in FOOD_ITEMS: item = random.choice(NONFOOD_ITEMS)
    dx, dy, dz = {'up': (0, -1, 0), 'down': (0, 1, 0), 'north': (0, 0, 1), 'south': (0, 0, -1), 'east': (-1, 0, 0), 'west': (1, 0, 0)}[facing]
    if not support_ok(x + dx, y + dy, z + dz): return False
    key = (x, y, z)
    if key in _ENT_CELLS: return False
    if REAL_ON and facing == 'up' and need and random.random() < 0.5 and S.is_air(x, y, z):
        blk = _real_block(item)
        if blk:
            S.set(x, y, z, blk); STATS['frames_to_blocks'] += 1
            if item in FOOD_ITEMS: STATS['food_visible'] += 1
            return True
    sk = SKIP_P.get(item, 0.0)
    if REAL_ON and need and sk and random.random() < sk:
        STATS['frames_skipped'] += 1
        return False
    if REAL_ON and facing not in ('up', 'down') and need and item not in ("shield", "clock", "map") and random.random() < (0.75 if item in WALL_THIN else 0.4):
        STATS['frames_skipped'] += 1
        return False
    _ENT_CELLS[key] = 'frame'
    S.ents.append(('frame', x, y, z, facing, "minecraft:" + item, glow, rot))
    STATS['frames'] += 1
    if item in FOOD_ITEMS: STATS['food_visible'] += 1
    return True


def drop_loose():
    """Перед записью шаблона: рамки, из-под которых позже убрали стол (проход в столовой), в игре сразу упали бы на пол предметом."""
    under = {'up': (0, -1, 0), 'down': (0, 1, 0), 'north': (0, 0, 1), 'south': (0, 0, -1), 'east': (-1, 0, 0), 'west': (1, 0, 0)}
    S.ents[:] = [e for e in S.ents if e[0] != 'frame' or support_ok(*(a + b for a, b in zip(e[1:4], under[e[4]])))]


def painting(x0, y0, z0, facing, variant):
    """Картина: (x0,y0,z0) — нижняя клетка картины со стороны CCW(facing)-минимума; facing — куда смотрит картина.
    Проверяет опору за всеми клетками и пустоту перед ними. Возвращает True при успехе."""
    w, h = PAINT[variant]
    ccw = CCW_[facing]
    cdx, cdz = FACES[ccw]
    bdx, bdz = FACES[OPP[facing]]
    cells = []
    for i in range(w):
        for j in range(h):
            X, Y, Z = x0 + cdx * i, y0 + j, z0 + cdz * i
            if not S.inb(X, Y, Z) or not _airish(X, Y, Z) or (X, Y, Z) in _ENT_CELLS: return False
            if not support_ok(X + bdx, Y, Z + bdz): return False
            cells.append((X, Y, Z))
    ai = (w // 2 - 1) if w % 2 == 0 else w // 2
    aj = (h // 2 - 1) if h % 2 == 0 else h // 2
    ax, ay, az = x0 + cdx * ai, y0 + aj, z0 + cdz * ai
    for c in cells: _ENT_CELLS[c] = 'painting'
    S.ents.append(('painting', ax, ay, az, facing, "minecraft:" + variant))
    STATS['paintings'] += 1
    return True


def gbe(x, y, z, snbt):
    S.gbes.append((x, y, z, snbt))


def items_snbt(items):
    """[(slot, id, count)] → список Items."""
    return "[" + ",".join(f'{{Slot:{s}b,id:"minecraft:{i}",count:{c}}}' for (s, i, c) in items) + "]"


def campfire_food(x, y, z, foods, soul=False):
    """Костёр с готовящейся едой: время готовки огромное — еда не выпадает и не размножается."""
    S.set(x, y, z, B("soul_campfire" if soul else "campfire", lit="true", signal_fire="false", facing="north", waterlogged="false"))
    foods = foods[:4]
    its = [(i, f, 1) for i, f in enumerate(foods)]
    big = 2000000000
    gbe(x, y, z, "{Items:" + items_snbt(its) + f",CookingTimes:[I;0,0,0,0],CookingTotalTimes:[I;{big},{big},{big},{big}]}}")
    STATS['campfires_food'] += 1
    STATS['food_visible'] += len(foods)


def stove_food(x, y, z, facing, kind="smoker", raw=None, cooked=None, lit=True):
    """Печь/коптильня с продуктами: горит долго, сама еду не создаёт (только готовит то, что внутри)."""
    S.set(x, y, z, B(kind, facing=facing, lit=str(lit).lower()))
    its = []
    if raw: its.append((0, raw[0], raw[1]))
    if cooked: its.append((2, cooked[0], cooked[1]))
    lt = 1000000000 if lit else 0      # горит «вечно», но сама еду не создаёт
    gbe(x, y, z, "{Items:" + items_snbt(its) + f",lit_time_remaining:{lt},lit_total_time:{max(lt, 1)},cooking_time_spent:0,cooking_total_time:200}}")
    STATS['stoves_food'] += 1


def _leaf(x, y, z, kind):
    if S.is_air(x, y, z):
        S.set(x, y, z, B(f"{kind}_leaves", distance="1", persistent="true", waterlogged="false"))


def tree(x, y, z, kind="spruce"):
    """Взрослое дерево, построенное блоками (сразу большое, а не саженец): ствол, ветви и крона из «постоянных» листьев."""
    import math
    S.set(x, y - 1, z, B("grass_block", snowy="false"))
    r = random.random
    if kind == "spruce":
        h = random.randint(10, 13)
        for k in range(h): S.set(x, y + k, z, B("spruce_log", axis="y"))
        for k in range(2, h + 1):
            rad = max(0, int(round((h - k) / (h - 2) * 3.4)) - (k % 2))
            for dx in range(-rad, rad + 1):
                for dz in range(-rad, rad + 1):
                    if dx * dx + dz * dz <= rad * rad + 0.5 and not (dx == 0 and dz == 0 and k < h): _leaf(x + dx, y + k, z + dz, "spruce")
        _leaf(x, y + h, z, "spruce"); _leaf(x, y + h + 1, z, "spruce")
    elif kind == "birch":
        h = random.randint(7, 9)
        for k in range(h): S.set(x, y + k, z, B("birch_log", axis="y"))
        for k in range(h - 4, h + 2):
            rad = 2 if k < h else 1
            for dx in range(-rad, rad + 1):
                for dz in range(-rad, rad + 1):
                    if abs(dx) == rad and abs(dz) == rad and r() < 0.7: continue
                    _leaf(x + dx, y + k, z + dz, "birch")
    else:   # oak / fancy_oak: ствол, 2–4 ветви, крупная неровная крона
        big = kind == "fancy_oak" or r() < 0.4
        h = random.randint(7, 9) if big else random.randint(5, 6)
        for k in range(h): S.set(x, y + k, z, B("oak_log", axis="y"))
        blobs = [(x, y + h, z, 3.2 if big else 2.6)]
        if big:
            for a in random.sample([0, 90, 180, 270], 3):
                bx = x + int(round(2.5 * math.cos(math.radians(a)))); bz = z + int(round(2.5 * math.sin(math.radians(a))))
                by = y + h - random.randint(1, 3)
                for t in (1, 2):
                    S.set(x + int(round(t * 1.2 * math.cos(math.radians(a)))), by - 2 + t, z + int(round(t * 1.2 * math.sin(math.radians(a)))),
                          B("oak_log", axis="x" if a in (0, 180) else "z"))
                blobs.append((bx, by + 1, bz, 2.3))
        for (cx, cy, cz, rad) in blobs:
            R = int(math.ceil(rad))
            for dx in range(-R, R + 1):
                for dy in range(-R + 1, R):
                    for dz in range(-R, R + 1):
                        d = math.sqrt(dx * dx + (dy * 1.3) ** 2 + dz * dz)
                        if d <= rad and (d < rad - 0.6 or r() < 0.75): _leaf(cx + dx, cy + dy, cz + dz, "oak")
    STATS['trees'] += 1


def mannequin(x, y, z, facing, rgb=None, mask=None):
    """Манекен: стойка для брони в окрашенной кожаной одежде (mask: 1 шапка, 2 куртка, 4 брюки, 8 ботинки)."""
    if not (_airish(x, y, z) and _airish(x, y + 1, z)) or (x, y, z) in _ENT_CELLS: return False
    _ENT_CELLS[(x, y, z)] = 'stand'; _ENT_CELLS[(x, y + 1, z)] = 'stand'
    rgb = rgb or random.choice(["3b3b3b", "1d2d50", "6b4226", "7a1f1f", "2f4f2f", "8a8a8a", "c8b890", "203040"])
    S.ents.append(('stand', x, y, z, facing, rgb, mask if mask is not None else random.choice([6, 7, 14, 15, 2])))
    STATS['mannequins'] += 1
    return True
