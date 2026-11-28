"""Каталог мебели и предметов (ТЗ, раздел 15) — только ванильные блоки.
Соглашение: facing — куда «смотрит» предмет (лицевая сторона). Стул/кресло/диван: facing — куда смотрит сидящий."""
from core import *

R = CW  # «вправо», если стоять лицом по facing


def fwd(facing, k=1):
    dx, dz = FACES[facing]
    return dx * k, dz * k


def right(facing, k=1):
    return fwd(CW[facing], k)


def free(x, y, z):
    return S.is_air(x, y, z)


def put(x, y, z, st, only_free=True):
    if not only_free or free(x, y, z): S.set(x, y, z, st)


# ---------- сидеть ----------
def chair(x, y, z, look, mat="spruce"):
    """Стул: сидящий смотрит в сторону look (спинка сзади)."""
    put(x, y, z, stairs_st(mat, OPP[look]))


def armchair(x, y, z, look, color="red"):
    put(x, y, z, stairs_st("dark_oak", OPP[look]))
    for side in (CW[look], CCW[look]):
        dx, dz = FACES[side]
        put(x + dx, y, z + dz, trap_st("dark_oak", side, "bottom", True))


def sofa(x, y, z, look, n=3, mat="dark_oak", cushion=None):
    """Диван вдоль оси «вправо» от (x,z); сидящие смотрят в look."""
    rdx, rdz = right(look)
    for i in range(n):
        put(x + rdx * i, y, z + rdz * i, stairs_st(mat, OPP[look]))
    put(x - rdx, y, z - rdz, trap_st(mat, CCW[look], "bottom", True))
    put(x + rdx * n, y, z + rdz * n, trap_st(mat, CW[look], "bottom", True))


def bench(x, y, z, axis='x', n=3, mat="spruce", stone=False):
    dx, dz = (1, 0) if axis == 'x' else (0, 1)
    for i in range(n):
        put(x + dx * i, y, z + dz * i, slab_st("smooth_stone" if stone else mat))
    if stone:
        put(x - dx, y, z - dz, B("stone_brick_wall", east="none", west="none", north="none", south="none", up="true", waterlogged="false"))


# ---------- столы ----------
def desk(x, y, z, facing, mat="dark_oak", with_chair=True, items=True):
    """Письменный стол 2×1 (столешница — верхняя плита, тумба — бочка), стул со стороны facing."""
    rdx, rdz = right(facing)
    put(x, y, z, slab_st(mat, "top"))
    put(x + rdx, y, z + rdz, B("barrel", facing=facing, open="false"))
    if items:
        r = random.random()
        if r < 0.35: put(x, y + 1, z, lantern_st(False))                                 # настольная лампа
        elif r < 0.6: put(x, y + 1, z, trap_st("dark_oak", OPP[facing], "bottom", True))  # «монитор»
        elif r < 0.8: put(x, y + 1, z, B("candle", candles="2", lit="false", waterlogged="false"))
        if random.random() < 0.4: put(x + rdx, y + 1, z + rdz, B("potted_fern") if random.random() < 0.5 else B("flower_pot"))
    if with_chair:
        fdx, fdz = fwd(facing)
        chair(x + fdx, y, z + fdz, OPP[facing])


def work_table(x, y, z, w=3, d=2, top="dark_oak", axis='x'):
    for i in range(w):
        for j in range(d):
            X, Z = (x + i, z + j) if axis == 'x' else (x + j, z + i)
            put(X, y, Z, slab_st(top, "top"))
    # ножки-бочки по углам
    put(x, y, z, B("barrel", facing="up", open="false"))


def kitchen_table(x, y, z, w=3, axis='x'):
    dx, dz = (1, 0) if axis == 'x' else (0, 1)
    for i in range(w):
        put(x + dx * i, y, z + dz * i, B("iron_block") if i % 2 == 0 else slab_st("smooth_quartz", "top"))
        if random.random() < 0.4:
            put(x + dx * i, y + 1, z + dz * i, random.choice([B("cauldron"), B("flower_pot"), B("candle", candles="3", lit="false", waterlogged="false")]))


def dining_table(x, y, z, n=3, axis='x', chairs=True, top="spruce"):
    """Стол из верхних плит на n блоков, стулья по обе стороны (смотрят на стол)."""
    dx, dz = (1, 0) if axis == 'x' else (0, 1)
    for i in range(n):
        X, Z = x + dx * i, z + dz * i
        put(X, y, Z, slab_st(top, "top"))
        if chairs:
            if axis == 'x':
                if random.random() < 0.85: chair(X, y, Z - 1, 'south')
                if random.random() < 0.85: chair(X, y, Z + 1, 'north')
            else:
                if random.random() < 0.85: chair(X - 1, y, Z, 'east')
                if random.random() < 0.85: chair(X + 1, y, Z, 'west')
        if random.random() < 0.25: put(X, y + 1, Z, B("candle", candles="1", lit="true", waterlogged="false"))


def coffee_table(x, y, z):
    put(x, y, z, slab_st("dark_oak"))


# ---------- хранение ----------
def wardrobe(x, y, z, facing, w=2, h=2, mat="spruce"):
    rdx, rdz = right(facing)
    for i in range(w):
        for k in range(h):
            put(x + rdx * i, y + k, z + rdz * i, B("barrel", facing=facing, open="false"))
        put(x + rdx * i, y + h, z + rdz * i, slab_st(mat))


def bookcase(x, y, z, facing, w=2, h=2):
    rdx, rdz = right(facing)
    for i in range(w):
        for k in range(h):
            if random.random() < 0.75: st = B("bookshelf")
            else: st = B("chiseled_bookshelf", facing=facing, slot_0_occupied="true", slot_1_occupied="false",
                         slot_2_occupied="true", slot_3_occupied="true", slot_4_occupied="false", slot_5_occupied="true")
            put(x + rdx * i, y + k, z + rdz * i, st)
        put(x + rdx * i, y + h, z + rdz * i, slab_st("dark_oak"))


def shelf(x, y, z, facing, w=3, decor="mixed", mat="spruce", loot=None):
    """Стеллаж: низ — бочки/сундуки, полка — люк, сверху — товар/декор."""
    rdx, rdz = right(facing)
    for i in range(w):
        X, Z = x + rdx * i, z + rdz * i
        if loot and i == 0: barrel(X, y, Z, loot, facing)
        else: put(X, y, Z, B("barrel", facing=facing, open="false"))
        put(X, y + 1, Z, trap_st(mat, OPP[facing], "top"))
        r = random.random()
        if decor == "food": st = random.choice([B("decorated_pot", facing=facing, cracked="false", waterlogged="false"), B("hay_block", axis="y"), B("melon"), B("pumpkin")])
        elif decor == "pharm": st = random.choice([B("brewing_stand", has_bottle_0="true", has_bottle_1="false", has_bottle_2="true"), B("flower_pot"), B("white_candle", candles="3", lit="false", waterlogged="false")])
        elif decor == "tools": st = random.choice([B("anvil", facing=facing), B("grindstone", face="floor", facing=facing), B("lightning_rod", facing="up", powered="false", waterlogged="false"), B("chain", axis="y", waterlogged="false") if False else B("flower_pot")])
        elif decor == "clothes": st = random.choice([B("white_wool"), B("gray_wool"), B("brown_wool"), B("black_wool"), B("blue_wool")])
        elif decor == "books": st = B("bookshelf")
        else: st = random.choice([B("flower_pot"), B("decorated_pot", facing=facing, cracked="false", waterlogged="false"), B("candle", candles="2", lit="false", waterlogged="false"), "#air"])
        if st != "#air" and r < 0.85: put(X, y + 2, Z, st)


def counter(x, y, z, facing, w=5, mat="dark_oak", top="smooth_quartz"):
    """Прилавок/стойка: тело — перевёрнутые ступени, сверху — плиты."""
    rdx, rdz = right(facing)
    for i in range(w):
        put(x + rdx * i, y, z + rdz * i, stairs_st(mat, OPP[facing], "top"))


def reception(x, y, z, facing, w=5, d=2):
    """Стойка регистрации 5×2: Г-образная, кварц и тёмное дерево."""
    rdx, rdz = right(facing)
    bdx, bdz = fwd(OPP[facing])
    for i in range(w):
        put(x + rdx * i, y, z + rdz * i, stairs_st("dark_oak", OPP[facing], "top"))
    for j in range(1, d):
        put(x + bdx * j, y, z + bdz * j, slab_st("smooth_quartz", "top"))
        put(x + rdx * (w - 1) + bdx * j, y, z + rdz * (w - 1) + bdz * j, slab_st("smooth_quartz", "top"))
    put(x + rdx * (w // 2), y + 1, z + rdz * (w // 2), B("lectern", facing=facing, has_book="false", powered="false"))
    put(x + rdx, y + 1, z + rdz, B("bell", attachment="floor", facing=facing, powered="false"))


def coat_rack(x, y, z, axis='x', n=4):
    """Гардероб: ряд стоячих флагов-«пальто»."""
    dx, dz = (1, 0) if axis == 'x' else (0, 1)
    for i in range(n):
        c = random.choice(["black", "gray", "brown", "blue", "light_gray", "green"])
        put(x + dx * i, y, z + dz * i, B(f"{c}_banner", rotation=str(0 if axis == 'x' else 4)))


# ---------- отопление и свет ----------
def radiator(x, y, z, facing):
    """Батарея: железный люк, прижатый к стене (facing — от стены в комнату)."""
    put(x, y, z, trap_st("iron", facing, "bottom", True))


def chandelier(x, y_ceiling, z, big=False):
    """Люстра: цепь, рожки из концевых стержней, свечи/фонарь."""
    put(x, y_ceiling - 1, z, B("iron_chain", axis="y", waterlogged="false"))
    put(x, y_ceiling - 2, z, lantern_st(True))
    if big:
        for side in ('north', 'south', 'east', 'west'):
            dx, dz = FACES[side]
            put(x + dx, y_ceiling - 2, z + dz, B("end_rod", facing=side))
            put(x + dx, y_ceiling - 1, z + dz, B("candle", candles="1", lit="true", waterlogged="false")) if False else None


def ceiling_light(x, y_ceiling, z):
    S.set(x, y_ceiling, z, B("sea_lantern"))


def stove_burzhuika(x, y, z, facing, chimney=3):
    """Буржуйка: печь, труба из стенок чернокамня, дрова рядом."""
    put(x, y, z, B("blast_furnace", facing=facing, lit="true"), False)
    for k in range(1, chimney + 1):
        put(x, y + k, z, wall_post("polished_blackstone"))
    rdx, rdz = right(facing)
    put(x + rdx, y, z + rdz, log("oak", "x" if FACES[facing][1] else "z"))


# ---------- кухня ----------
def industrial_stove(x, y, z, facing, w=4):
    """Промышленная плита: ряд коптилен/печей, над ними вытяжка из железных люков."""
    rdx, rdz = right(facing)
    for i in range(w):
        X, Z = x + rdx * i, z + rdz * i
        put(X, y, Z, B("smoker" if i % 2 == 0 else "furnace", facing=facing, lit="true"), False)
        put(X, y + 1, Z, B("cauldron") if i % 3 == 1 else "#air", False) if False else None
        put(X, y + 2, Z, trap_st("iron", facing, "top"))


def big_pot(x, y, z):
    put(x, y, z, B("campfire", lit="true", signal_fire="false", facing="north", waterlogged="false"))
    put(x, y + 1, z, B("water_cauldron", level="3"))


def sink(x, y, z, facing):
    put(x, y, z, B("water_cauldron", level="3"))
    put(x, y + 1, z, B("tripwire_hook", facing=facing, attached="false", powered="false")) if False else None


def fridge(x, y, z, facing):
    """Холодильник: железная дверь в белой нише."""
    put(x, y, z, B("iron_door", facing=OPP[facing], half="lower", hinge="left", open="false", powered="false"), False)
    put(x, y + 1, z, B("iron_door", facing=OPP[facing], half="upper", hinge="left", open="false", powered="false"), False)


def food_boxes(x, y, z, n=3, axis='x', loot=None):
    dx, dz = (1, 0) if axis == 'x' else (0, 1)
    for i in range(n):
        X, Z = x + dx * i, z + dz * i
        r = random.random()
        if loot and i == 0: barrel(X, y, Z, loot)
        elif r < 0.4: put(X, y, Z, B("barrel", facing="up", open="false"))
        elif r < 0.7: put(X, y, Z, B(random.choice(["white_wool", "sandstone", "smooth_sandstone"])))   # мешки
        else: put(X, y, Z, B("composter", level="0"))
        if random.random() < 0.35: put(X, y + 1, Z, B("barrel", facing="up", open="false"))


def trolley(x, y, z, facing):
    put(x, y, z, trap_st("iron", facing, "top"))


# ---------- медицина ----------
def med_couch(x, y, z, facing):
    """Кушетка: белая кровать, у изголовья тумбочка."""
    bed(x, y, z, facing, "white")
    rdx, rdz = right(facing)
    hdx, hdz = fwd(facing)
    put(x + hdx + rdx, y, z + hdz + rdz, B("barrel", facing="up", open="false"))


def stretcher(x, y, z, axis='x'):
    dx, dz = (1, 0) if axis == 'x' else (0, 1)
    for i in range(2):
        put(x + dx * i, y, z + dz * i, trap_st("spruce", 'north' if axis == 'x' else 'west', "top"))
        put(x + dx * i, y + 1, z + dz * i, B("white_carpet"))


def screen(x, y, z, axis='x', n=2, color="white"):
    dx, dz = (1, 0) if axis == 'x' else (0, 1)
    for i in range(n):
        for k in range(2):
            put(x + dx * i, y + k, z + dz * i, pane(color, axis))


def med_cabinet(x, y, z, facing, loot="maidan_medic"):
    rdx, rdz = right(facing)
    chest(x, y, z, facing, loot)
    put(x + rdx, y, z + rdz, B("white_concrete"))
    put(x, y + 1, z, pane("white", 'x' if FACES[facing][1] else 'z'))
    put(x + rdx, y + 1, z + rdz, B("brewing_stand", has_bottle_0="true", has_bottle_1="true", has_bottle_2="false"))


# ---------- быт лагеря ----------
def sleeping_bag(x, y, z, axis='x', color=None):
    c = color or random.choice(["green", "blue", "gray", "brown", "red", "cyan", "black", "orange"])
    dx, dz = (1, 0) if axis == 'x' else (0, 1)
    put(x, y, z, B(f"{c}_carpet")); put(x + dx, y, z + dz, B(f"{c}_carpet"))


def clothes_bag(x, y, z):
    put(x, y, z, B(random.choice(["gray_wool", "brown_wool", "black_wool", "blue_wool", "green_wool"])))


def generator(x, y, z, facing):
    put(x, y, z, B("smoker", facing=facing, lit="false"))
    rdx, rdz = right(facing)
    put(x + rdx, y, z + rdz, B("iron_block"))
    put(x, y + 1, z, trap_st("iron", facing, "bottom"))


def firewood(x, y, z, n=3, axis='x', h=1):
    dx, dz = (1, 0) if axis == 'x' else (0, 1)
    woods = ["oak", "spruce", "birch", "dark_oak"]
    for i in range(n):
        for k in range(h):
            put(x + dx * i, y + k, z + dz * i, log(random.choice(woods), axis))


def drying_line(x, y, z, axis='x', n=4):
    """Сушилка: два столбика, между ними цепь, на цепи — флаги-одежда."""
    dx, dz = (1, 0) if axis == 'x' else (0, 1)
    put(x, y, z, fence_st("spruce")); put(x, y + 1, z, fence_st("spruce"))
    put(x + dx * (n + 1), y, z + dz * (n + 1), fence_st("spruce")); put(x + dx * (n + 1), y + 1, z + dz * (n + 1), fence_st("spruce"))
    for i in range(1, n + 1):
        put(x + dx * i, y + 1, z + dz * i, B("iron_chain", axis=axis, waterlogged="false"))


def heating_barrel(x, y, z):
    """Место обогрева: металлическая бочка с огнём (котёл + костёр), вокруг сиденья и дрова."""
    put(x, y, z, B("cauldron"), False)
    put(x, y + 1, z, B("campfire", lit="true", signal_fire="false", facing="north", waterlogged="false"), False)
    S.fires.append((x, y + 2, z))
    for (dx, dz, look) in ((2, 0, 'west'), (-2, 0, 'east'), (0, 2, 'north'), (0, -2, 'south')):
        if random.random() < 0.55: chair(x + dx, y, z + dz, look, "spruce")
    firewood(x + 1, y, z - 2, 2, 'x')
