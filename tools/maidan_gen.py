#!/usr/bin/env python3
"""
Генератор Майдана (ядро площади, ~1:1). Сцена строится в массиве [x, y, z],
затем экспортируется в компактный бинарный формат для мода (maidan.bin) + превью.

Оси: x — восток, z — юг, y — вверх. Уровень площади: y = G (по нему ходят), покрытие — y = G-1.
Индексы палитры: 0 = не трогать, 1 = воздух, 2 = подсыпка землёй, 3 = подсыпка камнем.
"""
import numpy as np, struct, sys, math, random, json

W, H, D = 224, 112, 176
G = 14
random.seed(2013)


class Scene:
    def __init__(s):
        s.g = np.zeros((W, H, D), dtype=np.uint16)
        s.pal = ["#keep", "#air", "#fill_dirt", "#fill_stone"]
        s.pidx = {k: i for i, k in enumerate(s.pal)}
        s.bes = []      # блок-сущности: ('chest', x,y,z, loot) | ('sign', x,y,z, [4 строки])
        s.spawns = []   # (x,y,z, role, fire_index)
        s.fires = []    # (x,y,z)
        s.rally = (112, G, 92)

    def idx(s, st):
        if st not in s.pidx:
            s.pidx[st] = len(s.pal)
            s.pal.append(st)
        return s.pidx[st]

    def inb(s, x, y, z):
        return 0 <= x < W and 0 <= y < H and 0 <= z < D

    def set(s, x, y, z, st):
        if s.inb(x, y, z):
            s.g[x, y, z] = s.idx(st) if not st.startswith('#') else s.pidx[st]

    def get(s, x, y, z):
        return s.pal[s.g[x, y, z]] if s.inb(x, y, z) else None

    def fill(s, x1, y1, z1, x2, y2, z2, st):
        x1, x2 = sorted((x1, x2)); y1, y2 = sorted((y1, y2)); z1, z2 = sorted((z1, z2))
        x1, y1, z1 = max(x1, 0), max(y1, 0), max(z1, 0)
        x2, y2, z2 = min(x2, W - 1), min(y2, H - 1), min(z2, D - 1)
        if x1 > x2 or y1 > y2 or z1 > z2: return
        s.g[x1:x2 + 1, y1:y2 + 1, z1:z2 + 1] = s.idx(st) if not st.startswith('#') else s.pidx[st]

    def walls(s, x1, y1, z1, x2, y2, z2, st):
        s.fill(x1, y1, z1, x2, y2, z1, st); s.fill(x1, y1, z2, x2, y2, z2, st)
        s.fill(x1, y1, z1, x1, y2, z2, st); s.fill(x2, y1, z1, x2, y2, z2, st)

    # ---- предметы ----
    def chest(s, x, y, z, facing, loot):
        s.set(x, y, z, f"minecraft:chest[facing={facing},type=single,waterlogged=false]")
        s.bes.append(('chest', x, y, z, f"bpla_threat:chests/{loot}"))

    def barrel_loot(s, x, y, z, loot):
        s.set(x, y, z, "minecraft:barrel[facing=up,open=false]")
        s.bes.append(('chest', x, y, z, f"bpla_threat:chests/{loot}"))

    def sign(s, x, y, z, facing, lines, wood="spruce"):
        s.set(x, y, z, f"minecraft:{wood}_wall_sign[facing={facing},waterlogged=false]")
        lines = (list(lines) + ["", "", "", ""])[:4]
        s.bes.append(('sign', x, y, z, lines))

    def bed(s, x, y, z, facing, color="white"):
        dx, dz = {'north': (0, -1), 'south': (0, 1), 'east': (1, 0), 'west': (-1, 0)}[facing]
        s.set(x, y, z, f"minecraft:{color}_bed[facing={facing},part=foot,occupied=false]")
        s.set(x + dx, y, z + dz, f"minecraft:{color}_bed[facing={facing},part=head,occupied=false]")

    def door(s, x, y, z, facing, wood="spruce"):
        s.set(x, y, z, f"minecraft:{wood}_door[facing={facing},half=lower,hinge=left,open=false,powered=false]")
        s.set(x, y + 1, z, f"minecraft:{wood}_door[facing={facing},half=upper,hinge=left,open=false,powered=false]")

    def fire_barrel(s, x, y, z):
        s.set(x, y, z, "minecraft:barrel[facing=up,open=false]")
        s.set(x, y + 1, z, "minecraft:campfire[lit=true,signal_fire=false,facing=north,waterlogged=false]")
        s.fires.append((x, y + 2, z))

    def spawn(s, x, y, z, role="regular"):
        s.spawns.append((x, y, z, role))

    def ladder(s, x, y1, y2, z, facing):
        for y in range(y1, y2 + 1):
            s.set(x, y, z, f"minecraft:ladder[facing={facing},waterlogged=false]")

    def lamp_post(s, x, z, y=G):
        s.fill(x, y, z, x, y + 3, z, "minecraft:polished_blackstone_wall")
        s.set(x, y + 4, z, "minecraft:lantern[hanging=false,waterlogged=false]")


S = Scene()


def post_sign(x, y, z, rotation, lines):
    S.set(x, y, z, "minecraft:spruce_fence[east=false,north=false,south=false,west=false,waterlogged=false]")
    S.set(x, y + 1, z, f"minecraft:spruce_sign[rotation={rotation},waterlogged=false]")
    S.bes.append(('sign', x, y + 1, z, (list(lines) + ["", "", "", ""])[:4]))

# ======================= Основание =======================
S.fill(0, 0, 0, W - 1, G - 5, D - 1, "#fill_stone")
S.fill(0, G - 4, 0, W - 1, G - 2, D - 1, "#fill_dirt")
S.fill(0, G - 1, 0, W - 1, G - 1, D - 1, "minecraft:grass_block[snowy=false]")
S.fill(0, G, 0, W - 1, H - 1, D - 1, "#air")

# мостовая и площадь
S.fill(4, G - 1, 4, W - 5, G - 1, D - 5, "minecraft:polished_andesite")
# Крещатик: проезжая часть z 68..92, тротуары
S.fill(0, G - 1, 64, W - 1, G - 1, 96, "minecraft:polished_andesite")
S.fill(0, G - 1, 68, W - 1, G - 1, 92, "minecraft:gray_concrete")
for x in range(2, W - 2, 6):
    S.fill(x, G - 1, 80, x + 2, G - 1, 80, "minecraft:white_concrete")
# площадь: узор из гранита
for x in range(8, W - 8):
    for z in range(97, 150):
        S.set(x, G - 1, z, "minecraft:polished_granite" if (x // 3 + z // 3) % 2 == 0 else "minecraft:smooth_stone")
# Институтская (на юг, к гостинице)
S.fill(140, G - 1, 150, 162, G - 1, D - 1, "minecraft:gray_concrete")

# фонари вдоль Крещатика
for x in range(6, W - 4, 16):
    S.lamp_post(x, 65)
    S.lamp_post(x, 95)


# ======================= Здания: общий конструктор =======================
def building(x1, z1, x2, z2, floors, fh, wall, trim, window="minecraft:glass", roof="minecraft:gray_concrete",
             floor_block="minecraft:spruce_planks", door_side='south', doors=(), win_every=3):
    """Коробка с этажами, окнами, лестничными шахтами (лестницы-ладдеры у торцов)."""
    top = G + floors * fh
    S.fill(x1, G, z1, x2, top, z2, "#air")
    S.walls(x1, G, z1, x2, top, z2, wall)
    for f in range(floors + 1):
        y = G - 1 + f * fh
        S.fill(x1, y, z1, x2, y, z2, floor_block if f > 0 else "minecraft:polished_andesite")
        if f > 0: S.walls(x1, y, z1, x2, y, z2, trim)
    S.fill(x1, top, z1, x2, top, z2, roof)
    # окна
    for f in range(floors):
        y0 = G + f * fh + 1
        for x in range(x1 + 2, x2 - 1):
            if (x - x1) % win_every != 0:
                S.fill(x, y0, z1, x, y0 + fh - 3, z1, window)
                S.fill(x, y0, z2, x, y0 + fh - 3, z2, window)
        for z in range(z1 + 2, z2 - 1):
            if (z - z1) % win_every != 0:
                S.fill(x1, y0, z, x1, y0 + fh - 3, z, window)
                S.fill(x2, y0, z, x2, y0 + fh - 3, z, window)
    # лестничные шахты с лестницами у западного и восточного торцов
    for lx in (x1 + 2, x2 - 2):
        lz = (z1 + z2) // 2
        for f in range(1, floors + 1):
            y = G - 1 + f * fh
            S.set(lx, y, lz, "#air")
        S.fill(lx, G, lz + 1, lx, top - 1, lz + 1, wall)
        S.ladder(lx, G, top, lz, "north")
        S.set(lx, top, lz, "#air")
        S.set(lx, top, lz, "minecraft:spruce_trapdoor[facing=north,half=top,open=false,powered=false,waterlogged=false]")
    for (dx, dz) in doors:
        S.door(dx, G, dz, door_side)
        S.door(dx + 1, G, dz, door_side)
    # освещение: фонари под потолком
    for f in range(floors):
        yc = G + (f + 1) * fh - 2
        for x in range(x1 + 4, x2 - 2, 7):
            for z in range(z1 + 4, z2 - 2, 7):
                S.set(x, yc, z, "minecraft:lantern[hanging=true,waterlogged=false]")
    return top


def table(x, y, z):
    S.set(x, y, z, "minecraft:spruce_fence[east=false,north=false,south=false,west=false,waterlogged=false]")
    S.set(x, y + 1, z, "minecraft:spruce_pressure_plate[powered=false]")


# ======================= Дом профсоюзов =======================
TUx1, TUz1, TUx2, TUz2 = 112, 18, 206, 60
FH = 4
top_tu = building(TUx1, TUz1, TUx2, TUz2, 8, FH, "minecraft:white_concrete", "minecraft:light_gray_concrete",
                  doors=[(156, TUz2), (162, TUz2)])
# центральный коридор (стены комнат) на этажах 2..8
for f in range(8):
    y = G + f * FH
    if f >= 2:
        S.fill(TUx1 + 1, y, 36, TUx2 - 1, y + FH - 2, 36, "minecraft:white_concrete")
        S.fill(TUx1 + 1, y, 42, TUx2 - 1, y + FH - 2, 42, "minecraft:white_concrete")
        for x in range(TUx1 + 6, TUx2 - 4, 10):
            S.fill(x, y, 37, x, y + 1, 37, "#air"); S.fill(x, y, 41, x, y + 1, 41, "#air")
            S.fill(x, y, 36, x, y + 1, 36, "#air"); S.fill(x, y, 42, x, y + 1, 42, "#air")
            S.fill(x + 5, y, TUz1 + 1, x + 5, y + FH - 2, 35, "minecraft:white_concrete")
            S.fill(x + 5, y, 43, x + 5, y + FH - 2, TUz2 - 1, "minecraft:white_concrete")

# 1 этаж: столовая (запад) и медпункт (восток)
y = G
for x in range(TUx1 + 4, 150, 6):
    for z in range(TUz1 + 4, TUz2 - 4, 5):
        table(x, y, z); S.set(x - 1, y, z, "minecraft:spruce_stairs[facing=east,half=bottom,shape=straight,waterlogged=false]")
        S.set(x + 1, y, z, "minecraft:spruce_stairs[facing=west,half=bottom,shape=straight,waterlogged=false]")
for z in range(TUz1 + 2, TUz1 + 14):
    S.set(TUx1 + 1, y, z, "minecraft:smoker[facing=east,lit=true]" if z % 3 else "minecraft:water_cauldron[level=3]")
S.chest(TUx1 + 2, y, TUz1 + 15, "east", "maidan_kitchen")
S.chest(TUx1 + 2, y, TUz1 + 17, "east", "maidan_kitchen")
S.barrel_loot(TUx1 + 2, y, TUz1 + 19, "maidan_kitchen")
S.sign(TUx1 + 10, y + 2, TUz2 - 1, "north", ["КУХНЯ", "Їдальня", "Столовая"])
for x in range(170, TUx2 - 3, 4):
    S.bed(x, y, TUz1 + 3, "south", "white"); S.bed(x, y, TUz2 - 5, "north", "white")
S.set(176, y, 38, "minecraft:brewing_stand[has_bottle_0=false,has_bottle_1=false,has_bottle_2=false]")
S.chest(178, y, 38, "south", "maidan_medic"); S.chest(180, y, 38, "south", "maidan_medic")
S.set(182, y, 38, "minecraft:water_cauldron[level=3]")
S.sign(186, y + 2, TUz2 - 1, "north", ["МЕДПУНКТ", "Медична служба", "Майдану"])
for i in range(4): S.spawn(130 + i * 4, y, 40, "volunteer")
for i in range(2): S.spawn(178 + i * 6, y, 44, "volunteer")
S.sign(158, y + 3, TUz2 + 1, "south", ["БУДИНОК", "ПРОФСПІЛОК"])

# 2 этаж: штаб
y = G + FH
for x in range(TUx1 + 6, TUx2 - 6, 8):
    S.set(x, y, 26, "minecraft:lectern[facing=south,has_book=false,powered=false]")
    S.set(x + 2, y, 26, "minecraft:crafting_table")
    S.set(x + 4, y, 26, "minecraft:cartography_table")
    S.chest(x + 1, y, 31, "north", "maidan_hq")
    S.set(x, y, 48, "minecraft:bookshelf"); S.set(x + 1, y, 48, "minecraft:bookshelf")
    table(x + 3, y, 50)
S.sign(158, y + 1, TUz1 + 1, "south", ["ШТАБ", "Національного", "спротиву"])
for i in range(4): S.spawn(130 + i * 18, y, 39, "regular")

# 3..6 этажи: спальни
colors = ["green", "lime", "brown", "gray", "blue", "yellow", "white", "light_gray"]
for f in range(2, 6):
    y = G + f * FH
    for x in range(TUx1 + 6, TUx2 - 4, 10):
        for (z0, fz, cz) in ((TUz1 + 2, "south", 34), (TUz2 - 3, "north", 44)):
            for k in range(3):
                S.bed(x + 1 + k, y, z0, fz, random.choice(colors))
            if random.random() < 0.6:
                S.chest(x + 4, y, cz, "south" if fz == "south" else "north", "maidan_tent")
            else:
                S.barrel_loot(x + 4, y, cz, "maidan_storage")
    S.spawn(130 + f * 10, y, 39, "regular")

# 7 этаж: склад
y = G + 6 * FH
for x in range(TUx1 + 4, TUx2 - 4, 3):
    for z in (TUz1 + 2, TUz1 + 4, TUz2 - 4, TUz2 - 2):
        if random.random() < 0.35:
            S.chest(x, y, z, "south", "maidan_storage")
        elif random.random() < 0.5:
            S.barrel_loot(x, y, z, "maidan_storage")
        else:
            S.fill(x, y, z, x, y + 1, z, "minecraft:spruce_log[axis=y]")
S.sign(161, y + 1, 37, "south", ["СКЛАД", "Дрова, одяг,", "ліки"])

# 8 этаж: пресс-центр
y = G + 7 * FH
for x in range(TUx1 + 6, TUx2 - 6, 6):
    S.set(x, y, 30, "minecraft:lectern[facing=north,has_book=false,powered=false]")
    S.set(x, y, 48, "minecraft:bookshelf")
    table(x + 2, y, 48)
S.chest(140, y, 39, "south", "maidan_hq")
S.sign(161, y + 1, 37, "south", ["ПРЕС-ЦЕНТР"])

# крыша: большой экран с часами и флаги
S.fill(138, top_tu + 1, 20, 182, top_tu + 10, 22, "minecraft:black_concrete")
S.fill(140, top_tu + 2, 23, 180, top_tu + 9, 23, "minecraft:blue_stained_glass")
for i, ch in enumerate([(149, "1"), (155, "2"), (163, "0"), (169, "0")]):
    x0 = ch[0]
    S.fill(x0, top_tu + 3, 23, x0 + 3, top_tu + 8, 23, "minecraft:white_concrete")
    S.fill(x0 + 1, top_tu + 4, 23, x0 + 2, top_tu + 7, 23, "minecraft:blue_stained_glass")
S.fill(161, top_tu + 4, 23, 161, top_tu + 4, 23, "minecraft:white_concrete")
S.fill(161, top_tu + 7, 23, 161, top_tu + 7, 23, "minecraft:white_concrete")


def flag_ua(x, y, z, w=6, h=4, axis='x'):
    for i in range(w):
        for j in range(h):
            st = "minecraft:blue_wool" if j >= h // 2 else "minecraft:yellow_wool"
            if axis == 'x': S.set(x + i, y + j, z, st)
            else: S.set(x, y + j, z + i, st)


def flag_eu(x, y, z, w=6, h=4, axis='x'):
    for i in range(w):
        for j in range(h):
            dot = (i, j) in ((1, 1), (w - 2, 1), (1, h - 2), (w - 2, h - 2), (w // 2, 0), (w // 2 - 1, h - 1))
            st = "minecraft:yellow_wool" if dot else "minecraft:blue_wool"
            if axis == 'x': S.set(x + i, y + j, z, st)
            else: S.set(x, y + j, z + i, st)


def flag_pole(x, z, y=G, h=9, kind='ua', axis='x'):
    S.fill(x, y, z, x, y + h, z, "minecraft:iron_bars")
    (flag_ua if kind == 'ua' else flag_eu)(x + 1 if axis == 'x' else x, y + h - 3, z if axis == 'x' else z + 1, 5, 3, axis)


flag_pole(130, 24, top_tu + 1, 8, 'ua'); flag_pole(190, 24, top_tu + 1, 8, 'eu')
# большой флаг на фасаде
flag_ua(126, G + 20, TUz2 + 1, 10, 6)

# ======================= Головпоштамт (запад) =======================
POx1, POz1, POx2, POz2 = 8, 18, 60, 58
top_po = building(POx1, POz1, POx2, POz2, 5, 5, "minecraft:smooth_quartz", "minecraft:quartz_bricks",
                  doors=[(32, POz2), (34, POz2)])
for x in range(12, 58, 5):  # колоннада
    S.fill(x, G, POz2 + 1, x, G + 9, POz2 + 1, "minecraft:quartz_pillar[axis=y]")
S.fill(10, G + 10, POz2 + 1, 58, G + 10, POz2 + 2, "minecraft:smooth_quartz")
S.sign(33, G + 3, POz2 + 1, "south", ["ГОЛОВПОШТАМТ"])
y = G
for x in range(14, 56, 4):
    S.set(x, y, 30, "minecraft:lectern[facing=south,has_book=false,powered=false]")
    S.barrel_loot(x, y, 22, "maidan_post")
S.chest(20, y, 45, "north", "maidan_post"); S.chest(44, y, 45, "north", "maidan_post")
for f in range(1, 5):
    y = G + f * 5
    for x in range(14, 56, 8):
        table(x, y, 25); S.set(x + 1, y, 25, "minecraft:spruce_stairs[facing=west,half=bottom,shape=straight,waterlogged=false]")
        if random.random() < 0.6: S.chest(x + 3, y, 52, "north", "maidan_hq")
        S.set(x, y, 52, "minecraft:bookshelf")
S.spawn(30, G, 36, "regular"); S.spawn(40, G + 5, 36, "regular")
flag_pole(34, POz1 + 4, top_po + 1, 8, 'ua')

# ======================= Кафе (между почтой и профсоюзами) =======================
top_cafe = building(66, 34, 104, 60, 2, 5, "minecraft:bricks", "minecraft:spruce_planks", doors=[(84, 60)])
y = G
for x in range(70, 100, 5):
    for z in (42, 50):
        table(x, y, z)
        S.set(x - 1, y, z, "minecraft:spruce_stairs[facing=east,half=bottom,shape=straight,waterlogged=false]")
for z in range(37, 45):
    S.set(101, y, z, "minecraft:smoker[facing=west,lit=true]" if z % 2 else "minecraft:barrel[facing=up,open=false]")
S.chest(101, y, 47, "west", "maidan_kitchen")
S.sign(85, G + 2, 61, "south", ["КАВ'ЯРНЯ", "Гарячий чай", "для майданівців"])
y = G + 5
for x in range(70, 100, 6):
    S.bed(x, y, 38, "south", random.choice(colors)); S.bed(x + 2, y, 38, "south", random.choice(colors))
    if random.random() < 0.5: S.chest(x + 1, y, 56, "north", "maidan_tent")
S.spawn(80, G, 46, "volunteer"); S.spawn(90, G, 54, "regular")

# ======================= Монумент Независимости =======================
MX, MZ = 112, 120
for t, (r, st) in enumerate([(14, "minecraft:polished_granite"), (11, "minecraft:smooth_quartz"), (8, "minecraft:polished_diorite")]):
    S.fill(MX - r, G + t, MZ - r, MX + r, G + t, MZ + r, st)
# колоннада-павильон на постаменте
for (dx, dz) in ((-7, -7), (7, -7), (-7, 7), (7, 7), (0, -7), (0, 7), (-7, 0), (7, 0)):
    S.fill(MX + dx, G + 3, MZ + dz, MX + dx, G + 9, MZ + dz, "minecraft:quartz_pillar[axis=y]")
S.fill(MX - 8, G + 10, MZ - 8, MX + 8, G + 10, MZ + 8, "minecraft:smooth_quartz_slab[type=bottom,waterlogged=false]")
S.fill(MX - 3, G + 3, MZ - 3, MX + 3, G + 9, MZ + 3, "minecraft:smooth_quartz")
# колонна ~52 блока
col_top = G + 11 + 50
for y in range(G + 10, col_top):
    for dx in range(-3, 4):
        for dz in range(-3, 4):
            if dx * dx + dz * dz <= 9 + (1 if y < G + 14 else 0):
                S.set(MX + dx, y, MZ + dz, "minecraft:calcite" if (y // 4) % 3 else "minecraft:smooth_quartz")
# капитель
S.fill(MX - 4, col_top, MZ - 4, MX + 4, col_top + 1, MZ + 4, "minecraft:chiseled_quartz_block")
S.fill(MX - 3, col_top + 2, MZ - 3, MX + 3, col_top + 2, MZ + 3, "minecraft:gold_block")
# Берегиня (пиксельная фигура ~10 блоков, позолота)
by = col_top + 3
S.fill(MX - 1, by, MZ - 1, MX + 1, by + 4, MZ + 1, "minecraft:gold_block")           # платье
S.fill(MX - 2, by, MZ - 2, MX + 2, by + 1, MZ + 2, "minecraft:gold_block")
S.fill(MX, by + 5, MZ, MX, by + 6, MZ, "minecraft:gold_block")                       # голова/шея
S.set(MX, by + 7, MZ, "minecraft:raw_gold_block")
for k in range(1, 4):                                                                  # поднятые руки
    S.set(MX - 1 - (k // 2), by + 4 + k, MZ, "minecraft:gold_block")
    S.set(MX + 1 + (k // 2), by + 4 + k, MZ, "minecraft:gold_block")
S.fill(MX + 3, by + 8, MZ - 1, MX + 3, by + 9, MZ + 1, "minecraft:gold_block")         # ветка калины
S.set(MX + 3, by + 10, MZ, "minecraft:red_concrete"); S.set(MX + 4, by + 9, MZ, "minecraft:red_concrete")
S.sign(MX, G + 3, MZ - 4, "north", ["МОНУМЕНТ", "НЕЗАЛЕЖНОСТІ"])

# ======================= Сцена =======================
SX1, SX2, SZ1, SZ2 = 94, 130, 98, 106
S.fill(SX1, G, SZ1, SX2, G + 2, SZ2, "minecraft:spruce_planks")
S.fill(SX1, G + 3, SZ2, SX2, G + 16, SZ2, "minecraft:black_concrete")       # задник
S.fill(SX1 + 4, G + 7, SZ2 - 1, SX2 - 4, G + 14, SZ2 - 1, "minecraft:light_blue_stained_glass")  # экран
for i in range(SX1 + 6, SX2 - 5, 6):
    S.fill(i, G + 9, SZ2 - 1, i + 3, G + 12, SZ2 - 1, "minecraft:white_concrete")
S.fill(SX1, G + 17, SZ1, SX2, G + 17, SZ2, "minecraft:black_concrete")      # навес
for (x, z) in ((SX1, SZ1), (SX2, SZ1), (SX1, SZ2 - 1), (SX2, SZ2 - 1)):
    S.fill(x, G + 3, z, x, G + 16, z, "minecraft:iron_bars")
for x in (SX1 + 1, SX1 + 2, SX2 - 2, SX2 - 1):                               # колонки
    S.fill(x, G + 3, SZ1 + 1, x, G + 8, SZ1 + 1, "minecraft:note_block")
S.set(112, G + 3, SZ1 + 1, "minecraft:end_rod[facing=up]")                    # микрофон
for x in range(SX1 + 4, SX2 - 3, 4):
    S.set(x, G + 16, SZ1 + 1, "minecraft:sea_lantern")
flag_ua(SX1 + 6, G + 13, SZ2 - 1, 5, 3); flag_eu(SX2 - 11, G + 13, SZ2 - 1, 5, 3)
S.fill(SX1 + 14, G + 16, SZ2 - 1, SX2 - 14, G + 16, SZ2 - 1, "minecraft:yellow_concrete")
S.sign(112, G + 1, SZ1 - 1, "north", ["ЄВРОМАЙДАН", "Україна —", "це Європа!"])
S.rally = (112, G, 92)
for i in range(SX1 + 2, SX2 - 1, 3):  # ступени на сцену
    pass
S.fill(SX1 - 3, G, SZ1 + 2, SX1 - 1, G, SZ1 + 2, "minecraft:spruce_stairs[facing=east,half=bottom,shape=straight,waterlogged=false]")
S.fill(SX1 - 2, G + 1, SZ1 + 3, SX1 - 1, G + 1, SZ1 + 3, "minecraft:spruce_stairs[facing=east,half=bottom,shape=straight,waterlogged=false]")
S.spawn(112, G + 3, SZ1 + 3, "regular")

# ======================= Ёлка-каркас =======================
YX, YZ, YH = 58, 118, 28
for y in range(0, YH):
    r = int(9 * (1 - y / YH)) + 1
    for a in range(0, 360, 6 if r > 4 else 12):
        x = YX + int(round(r * math.cos(math.radians(a)))); z = YZ + int(round(r * math.sin(math.radians(a))))
        if y % 3 == 0 or a % 36 == 0:
            S.set(x, G + y, z, "minecraft:iron_bars")
        elif random.random() < 0.55:
            S.set(x, G + y, z, random.choice(["minecraft:blue_wool", "minecraft:yellow_wool", "minecraft:blue_wool",
                                               "minecraft:yellow_wool", "minecraft:white_wool", "minecraft:red_wool",
                                               "minecraft:black_wool"]))
S.fill(YX, G + YH, YZ, YX, G + YH + 3, YZ, "minecraft:iron_bars")
flag_ua(YX + 1, G + YH + 1, YZ, 4, 3)
post_sign(YX, G, YZ - 12, 8, ["Разом нас", "багато!", "Нас не", "подолати!"])

# ======================= Лядские ворота с архангелом =======================
LX, LZ = 22, 118
S.fill(LX - 6, G, LZ - 3, LX + 6, G + 12, LZ + 3, "minecraft:stone_bricks")
S.fill(LX - 3, G, LZ - 3, LX + 3, G + 8, LZ + 3, "#air")
S.fill(LX - 2, G + 9, LZ - 3, LX + 2, G + 9, LZ + 3, "#air")
S.fill(LX - 1, G + 13, LZ - 1, LX + 1, G + 13, LZ + 1, "minecraft:stone_bricks")
S.fill(LX, G + 14, LZ, LX, G + 18, LZ, "minecraft:gold_block")
S.set(LX - 1, G + 17, LZ, "minecraft:gold_block"); S.set(LX + 1, G + 17, LZ, "minecraft:gold_block")
S.set(LX - 2, G + 18, LZ, "minecraft:gold_block"); S.set(LX + 2, G + 18, LZ, "minecraft:gold_block")
S.fill(LX + 1, G + 19, LZ, LX + 1, G + 21, LZ, "minecraft:iron_bars")  # копьё

# ======================= Фонтан «Основатели Киева» (зимой сухой) =======================
FX, FZ = 168, 120
S.fill(FX - 8, G - 1, FZ - 5, FX + 8, G - 1, FZ + 5, "minecraft:polished_diorite")
S.walls(FX - 8, G, FZ - 5, FX + 8, G, FZ + 5, "minecraft:smooth_quartz_slab[type=bottom,waterlogged=false]")
S.fill(FX - 4, G, FZ - 1, FX + 4, G + 1, FZ + 1, "minecraft:copper_block")
S.fill(FX - 2, G + 2, FZ, FX + 2, G + 4, FZ, "minecraft:oxidized_copper")
S.set(FX + 4, G + 2, FZ, "minecraft:oxidized_copper"); S.set(FX + 5, G + 3, FZ, "minecraft:oxidized_copper")

# ======================= «Глобус»: подземный ТЦ и купола =======================
GX1, GX2, GZ1, GZ2 = 58, 172, 128, 156
FLOOR, CEIL = 2, 12
S.fill(GX1, FLOOR, GZ1, GX2, CEIL, GZ2, "minecraft:smooth_stone")
S.fill(GX1 + 1, FLOOR + 1, GZ1 + 1, GX2 - 1, CEIL - 1, GZ2 - 1, "#air")
S.fill(GX1 + 1, FLOOR, GZ1 + 1, GX2 - 1, FLOOR, GZ2 - 1, "minecraft:polished_diorite")
for x in range(GX1 + 4, GX2 - 2, 6):
    for z in range(GZ1 + 4, GZ2 - 2, 6):
        S.set(x, CEIL, z, "minecraft:sea_lantern")


def dome(cx, cz, r, base_y, glass="minecraft:glass", rib="minecraft:iron_bars"):
    for x in range(cx - r, cx + r + 1):
        for z in range(cz - r, cz + r + 1):
            for y in range(0, r + 1):
                d = math.sqrt((x - cx) ** 2 + (z - cz) ** 2 + (y * 1.0) ** 2)
                if r - 1 <= d <= r:
                    S.set(x, base_y + y, z, rib if (x - cx) % 4 == 0 or (z - cz) % 4 == 0 else glass)
                elif d < r - 1:
                    S.set(x, base_y + y, z, "#air")


# большой купол с глобусом — над атриумом ТЦ
S.fill(103, FLOOR + 1, 137, 121, G - 1, 155, "#air")
dome(112, 146, 10, G)
for x in range(110, 115):
    for y in range(G + 11, G + 16):
        for z in range(144, 149):
            if (x - 112) ** 2 + (y - G - 13) ** 2 + (z - 146) ** 2 <= 5:
                S.set(x, y, z, "minecraft:light_blue_concrete")
S.set(112, G + 10, 146, "minecraft:iron_bars")
# малые купола
for (cx, cz) in ((84, 150), (140, 150)):
    S.fill(cx - 3, FLOOR + 1, cz - 3, cx + 3, G - 1, cz + 3, "#air")
    dome(cx, cz, 5, G)
# магазины вдоль северной и южной стен (концы оставлены под спуски)
for x in range(GX1 + 8, GX2 - 16, 10):
    for (zw, zf, face) in ((GZ1 + 1, GZ1 + 7, "south"), (GZ2 - 7, GZ2 - 1, "north")):
        if face == "north" and (abs(x + 4 - 84) < 9 or abs(x + 4 - 140) < 9): continue  # под малыми куполами — витрины-киоски
        z_front = zf if face == "south" else zw
        S.fill(x, FLOOR + 1, zw, x, FLOOR + 5, zf, "minecraft:white_concrete")
        S.fill(x + 9, FLOOR + 1, zw, x + 9, FLOOR + 5, zf, "minecraft:white_concrete")
        S.fill(x + 1, FLOOR + 1, z_front, x + 8, FLOOR + 5, z_front, "minecraft:glass")
        S.fill(x + 4, FLOOR + 1, z_front, x + 5, FLOOR + 2, z_front, "#air")
        zc = zw + 1 if face == "south" else zf - 1
        for k in range(1, 9, 2):
            if random.random() < 0.45: S.chest(x + k, FLOOR + 1, zc, face, "maidan_shop")
            else: S.barrel_loot(x + k, FLOOR + 1, zc, "maidan_shop")
        S.set(x + 6, FLOOR + 1, zc + (2 if face == "south" else -2), "minecraft:lectern[facing=%s,has_book=false,powered=false]" % face)
# фуд-корт под большим куполом
for x in range(104, 121, 5):
    for z in (140, 152):
        table(x, FLOOR + 1, z)
for (x, z) in ((84, 150), (140, 150)):
    S.barrel_loot(x - 2, FLOOR + 1, z, "maidan_shop"); S.chest(x + 2, FLOOR + 1, z, "north", "maidan_shop")
# указатели «Укрытие» на колоннах
for (zz, face, zs) in ((GZ1 + 9, "south", GZ1 + 10), (GZ2 - 9, "north", GZ2 - 10)):
    S.fill(96, FLOOR + 1, zz, 96, CEIL - 1, zz, "minecraft:smooth_stone")
    S.sign(96, FLOOR + 4, zs, face, ["ТЦ «ГЛОБУС»", "УКРИТТЯ", "Укрытие", "Shelter"])
for i in range(5): S.spawn(70 + i * 22, FLOOR + 1, 142, "volunteer" if i % 2 == 0 else "regular")
# входы в ТЦ: стеклянные павильоны и лестницы вниз (на концах галереи)
for (ex, ez) in ((62, 132), (165, 132)):
    S.fill(ex - 2, G, ez - 3, ex + 2, G + 4, ez + 12, "minecraft:glass")
    S.fill(ex - 1, G, ez - 2, ex + 1, G + 3, ez + 11, "#air")
    for k in range(0, 11):
        yy = G - 1 - k
        S.fill(ex - 1, yy, ez + k, ex + 1, yy, ez + k, "minecraft:stone_brick_stairs[facing=north,half=bottom,shape=straight,waterlogged=false]")
        S.fill(ex - 1, yy + 1, ez + k, ex + 1, yy + 4, ez + k, "#air")
    S.fill(ex - 1, G, ez - 3, ex + 1, G + 1, ez - 3, "#air")
    S.sign(ex, G + 3, ez - 4, "north", ["ВХІД", "ТЦ «Глобус»", "УКРИТТЯ"])

# ======================= Гостиница «Украина» (на холме) =======================
HX1, HX2, HZ1, HZ2 = 168, 220, 152, 174
TER = 4
S.fill(164, G, 146, W - 2, G + TER - 1, D - 2, "minecraft:stone_bricks")
S.fill(164, G + TER - 1, 146, W - 2, G + TER - 1, D - 2, "minecraft:polished_andesite")
for k in range(TER):  # лестница на террасу
    S.fill(186 + 0, G + k, 145 - (TER - 1 - k) + 0, 200, G + k, 145 - (TER - 1 - k), "minecraft:stone_brick_stairs[facing=south,half=bottom,shape=straight,waterlogged=false]")
H0 = G + TER
HFL, HFH = 15, 4
htop = H0 + HFL * HFH
S.fill(HX1, H0, HZ1, HX2, htop, HZ2, "#air")
S.walls(HX1, H0, HZ1, HX2, htop, HZ2, "minecraft:smooth_sandstone")
for f in range(HFL + 1):
    yy = H0 - 1 + f * HFH
    S.fill(HX1, yy, HZ1, HX2, yy, HZ2, "minecraft:spruce_planks" if f else "minecraft:polished_andesite")
    if f: S.walls(HX1, yy, HZ1, HX2, yy, HZ2, "minecraft:cut_sandstone")
S.fill(HX1, htop, HZ1, HX2, htop, HZ2, "minecraft:smooth_sandstone")
for f in range(HFL):
    y0 = H0 + f * HFH + 1
    for x in range(HX1 + 2, HX2 - 1):
        if (x - HX1) % 3:
            S.fill(x, y0, HZ1, x, y0 + 1, HZ1, "minecraft:glass")
            S.fill(x, y0, HZ2, x, y0 + 1, HZ2, "minecraft:glass")
# центральная башня со шпилем
S.fill(188, htop, 158, 200, htop + 8, 168, "minecraft:smooth_sandstone")
S.fill(192, htop + 9, 161, 196, htop + 12, 165, "minecraft:cut_sandstone")
S.fill(194, htop + 13, 163, 194, htop + 24, 163, "minecraft:iron_bars")
S.set(194, htop + 25, 163, "minecraft:red_concrete")
S.sign(194, H0 + 3, HZ1 - 1, "north", ["ГОТЕЛЬ", "«УКРАЇНА»"])
S.door(193, H0, HZ1, "north"); S.door(195, H0, HZ1, "north")
# лобби
for x in range(172, 216, 6):
    S.set(x, H0, 158, "minecraft:red_wool"); S.set(x + 1, H0, 158, "minecraft:red_wool")
    table(x + 3, H0, 162)
S.set(194, H0, 170, "minecraft:lectern[facing=north,has_book=false,powered=false]")
S.chest(196, H0, 171, "north", "maidan_hotel")
S.sign(194, H0 + 2, 173, "north", ["Рецепція", "Прес-центр", "Майдану"])
S.spawn(185, H0, 165, "regular"); S.spawn(205, H0, 165, "volunteer")
# номера на этажах 1..14: коридор по центру (z=163), номера с обеих сторон
for f in range(1, HFL):
    yy = H0 + f * HFH
    S.fill(HX1 + 1, yy, 160, HX2 - 1, yy + HFH - 2, 160, "minecraft:smooth_sandstone")
    S.fill(HX1 + 1, yy, 166, HX2 - 1, yy + HFH - 2, 166, "minecraft:smooth_sandstone")
    for x in range(HX1 + 4, HX2 - 4, 6):
        S.fill(x + 5, yy, HZ1 + 1, x + 5, yy + HFH - 2, 159, "minecraft:smooth_sandstone")
        S.fill(x + 5, yy, 167, x + 5, yy + HFH - 2, HZ2 - 1, "minecraft:smooth_sandstone")
        S.door(x + 2, yy, 160, "north"); S.door(x + 2, yy, 166, "south")
        S.bed(x + 1, yy, HZ1 + 2, "south", "light_gray")
        S.bed(x + 1, yy, HZ2 - 2, "north", "light_gray")
        if (x + f) % 3 == 0: S.chest(x + 3, yy, HZ1 + 1, "south", "maidan_hotel")
        if (x + f) % 3 == 1: S.chest(x + 3, yy, HZ2 - 1, "north", "maidan_hotel")
        S.set(x + 4, yy, HZ1 + 1, "minecraft:lantern[hanging=false,waterlogged=false]")
# лестничные шахты гостиницы
for lx in (HX1 + 2, HX2 - 2):
    for f in range(1, HFL + 1):
        S.set(lx, H0 - 1 + f * HFH, 163, "#air")
    S.fill(lx, H0, 164, lx, htop - 1, 164, "minecraft:smooth_sandstone")
    S.ladder(lx, H0, htop, 163, "north")
    S.set(lx, htop, 163, "minecraft:spruce_trapdoor[facing=north,half=top,open=false,powered=false,waterlogged=false]")

# ======================= Палаточный городок на Крещатике =======================
cities = ["Львів", "Тернопіль", "Івано-Франківськ", "Харків", "Дніпро", "Одеса", "Донецьк", "Київ",
          "Луцьк", "Рівне", "Полтава", "Черкаси", "Житомир", "Ужгород", "Чернівці", "Вінниця", "Хмельницький",
          "Суми", "Запоріжжя", "Миколаїв", "Херсон", "Кропивницький", "Чернігів", "Крим"]
tent_i = 0


def tent(x1, z1, kind="living"):
    """Армейская палатка 6x10 с двускатной крышей, вход на юг."""
    global tent_i
    x2, z2 = x1 + 5, z1 + 9
    wool = random.choice(["minecraft:green_wool", "minecraft:green_wool", "minecraft:brown_wool", "minecraft:gray_wool"])
    S.fill(x1, G - 1, z1, x2, G - 1, z2, "minecraft:spruce_planks")
    for z in range(z1, z2 + 1):
        S.set(x1, G, z, wool); S.set(x2, G, z, wool)
        S.set(x1, G + 1, z, wool); S.set(x2, G + 1, z, wool)
        S.set(x1 + 1, G + 2, z, wool); S.set(x2 - 1, G + 2, z, wool)
        S.set(x1 + 2, G + 3, z, wool); S.set(x2 - 2, G + 3, z, wool)
    for x in range(x1, x2 + 1):
        for yy in range(G, G + 4):
            if S.get(x, yy, z1 + 1) and (x1 < x < x2):
                pass
        S.set(x, G, z1, wool); S.set(x, G + 1, z1, wool)
    S.fill(x1 + 1, G + 2, z1, x2 - 1, G + 2, z1, wool); S.fill(x1 + 2, G + 3, z1, x2 - 2, G + 3, z1, wool)
    S.fill(x1 + 1, G + 2, z2, x2 - 1, G + 2, z2, wool); S.fill(x1 + 2, G + 3, z2, x2 - 2, G + 3, z2, wool)
    S.fill(x1, G, z2, x2, G + 1, z2, wool)
    S.fill(x1 + 2, G, z2, x1 + 3, G + 1, z2, "#air")       # вход
    if kind == "living":
        for k in range(3):
            S.bed(x1 + 1, G, z1 + 1 + k * 2, "east", random.choice(colors))
        S.chest(x2 - 1, G, z1 + 1, "west", "maidan_tent")
        S.set(x2 - 1, G, z1 + 3, "minecraft:smoker[facing=west,lit=true]")   # буржуйка
        S.set(x2 - 1, G + 1, z1 + 3, "minecraft:cobblestone_wall")
        S.barrel_loot(x2 - 1, G, z1 + 6, "maidan_storage" if random.random() < 0.5 else "maidan_tent")
        S.spawn(x1 + 3, G, z1 + 5, random.choice(["regular", "regular", "selfdefense"]))
    elif kind == "kitchen":
        for k in range(1, 8):
            S.set(x1 + 1, G, z1 + k, "minecraft:smoker[facing=east,lit=true]" if k % 2 else "minecraft:water_cauldron[level=3]")
        S.chest(x2 - 1, G, z1 + 2, "west", "maidan_kitchen"); S.chest(x2 - 1, G, z1 + 5, "west", "maidan_kitchen")
        S.spawn(x1 + 3, G, z1 + 4, "volunteer")
    elif kind == "medic":
        S.bed(x1 + 1, G, z1 + 1, "east", "white"); S.bed(x1 + 1, G, z1 + 4, "east", "white")
        S.set(x2 - 1, G, z1 + 1, "minecraft:brewing_stand[has_bottle_0=false,has_bottle_1=false,has_bottle_2=false]")
        S.chest(x2 - 1, G, z1 + 3, "west", "maidan_medic")
        S.spawn(x1 + 3, G, z1 + 5, "volunteer")
    sign_text = {"living": [cities[tent_i % len(cities)], "Сотня " + str(tent_i % 16 + 1)],
                 "kitchen": ["ПОЛЬОВА", "КУХНЯ", "Чай, борщ"], "medic": ["МЕДИКИ", "Червоний", "хрест"]}[kind]
    S.set(x1 + 1, G, z2 + 1, "minecraft:spruce_fence[east=false,north=false,south=false,west=false,waterlogged=false]")
    S.set(x1 + 1, G + 1, z2 + 1, "minecraft:spruce_sign[rotation=0,waterlogged=false]")
    S.bes.append(('sign', x1 + 1, G + 1, z2 + 1, (sign_text + ["", "", "", ""])[:4]))
    tent_i += 1


# два ряда палаток по Крещатику, проход посередине; перед сценой оставляем место
for x in range(10, 214, 8):
    if 76 <= x <= 146: continue
    kind = "kitchen" if x in (34, 162, 194) else "medic" if x in (58, 178) else "living"
    tent(x, 68, kind)
    if x not in (34, 58):
        tent(x, 82 + 1 - 1, "living" if kind == "living" else "living")
# медицинские и складские палатки на юго-западе площади
for x in range(14, 54, 8):
    tent(x, 150, "medic" if x == 14 else "kitchen" if x == 30 else "living")

# бочки с огнём, дрова
for (x, z) in [(80, 72), (90, 84), (100, 74), (124, 76), (136, 86), (146, 72), (40, 97), (70, 100), (150, 100),
               (190, 98), (30, 132), (52, 142), (180, 132), (200, 140), (16, 80), (210, 80), (112, 88),
               (96, 112), (128, 112), (46, 110)]:
    S.fire_barrel(x, G, z)
    for k in range(2):
        S.spawn(x + random.choice([-2, 2]), G, z + random.choice([-2, 2]), random.choice(["regular", "regular", "selfdefense"]))
for (x, z) in [(84, 96), (140, 96), (72, 112), (152, 112), (26, 96), (200, 96)]:
    S.fill(x, G, z, x + 3, G + 1, z, "minecraft:oak_log[axis=x]")
    S.fill(x, G + 2, z, x + 2, G + 2, z, "minecraft:oak_log[axis=x]")

# толпа перед сценой
for i in range(22):
    S.spawn(100 + random.randint(0, 24), G, 84 + random.randint(0, 12), random.choice(["regular"] * 4 + ["selfdefense"]))


# ======================= Баррикады =======================
def barricade(x1, z1, x2, z2, h=4, gate=None):
    for x in range(min(x1, x2), max(x1, x2) + 1):
        for z in range(min(z1, z2), max(z1, z2) + 1):
            for y in range(G, G + h - (1 if random.random() < 0.3 else 0)):
                r = random.random()
                st = ("minecraft:smooth_sandstone" if r < 0.35 else "minecraft:packed_mud" if r < 0.5 else
                      "minecraft:black_concrete" if r < 0.68 else "minecraft:coal_block" if r < 0.75 else
                      "minecraft:spruce_slab[type=bottom,waterlogged=false]" if r < 0.85 else
                      "minecraft:spruce_planks" if r < 0.92 else "minecraft:iron_bars")
                S.set(x, y, z, st)
    if gate:
        gx1, gz1, gx2, gz2 = gate
        S.fill(gx1, G, gz1, gx2, G + h, gz2, "#air")


barricade(2, 63, 5, 97, 5, gate=(2, 78, 5, 82))
barricade(W - 6, 63, W - 3, 97, 5, gate=(W - 6, 78, W - 3, 82))
barricade(138, 160, 164, 162, 5, gate=(149, 160, 153, 162))
flag_pole(4, 70, G + 5, 6, 'ua'); flag_pole(W - 5, 88, G + 5, 6, 'ua'); flag_pole(150, 161, G + 5, 6, 'eu')
S.sign(3, G + 2, 77, "west", ["МАЙДАН", "Ласкаво", "просимо"])
S.sign(W - 4, G + 2, 83, "east", ["МАЙДАН", "Схід і Захід", "разом!"])

# плакаты на стенах
S.sign(140, G + 2, TUz2 + 1, "south", ["Україна —", "це Європа!"])
S.sign(176, G + 2, TUz2 + 1, "south", ["Разом —", "ми сила!"])
S.sign(50, G + 2, POz2 + 1, "south", ["Слава", "Україні!"])

# ======================= Экспорт =======================
assert len(S.pal) < 65536
print("palette", len(S.pal), "chests", sum(1 for b in S.bes if b[0] == 'chest'),
      "signs", sum(1 for b in S.bes if b[0] == 'sign'), "spawns", len(S.spawns), "fires", len(S.fires))


def nearest_fire(x, z):
    best, bd = 0, 1e9
    for i, (fx, fy, fz) in enumerate(S.fires):
        d = (fx - x) ** 2 + (fz - z) ** 2
        if d < bd: best, bd = i, d
    return best


def wvar(out, v):
    while True:
        b = v & 0x7f; v >>= 7
        if v: out.append(b | 0x80)
        else: out.append(b); break


def wstr(out, s):
    b = s.encode('utf-8'); out += struct.pack('>H', len(b)); out += b


def export(path):
    out = bytearray(b"MDN1")
    out += struct.pack('>HHHH', W, H, D, G)
    out += struct.pack('>H', len(S.pal))
    for p in S.pal: wstr(out, p)
    # колонки x, z: RLE по y
    for x in range(W):
        for z in range(D):
            col = S.g[x, :, z]
            runs = []
            cur, n = int(col[0]), 0
            for v in col:
                v = int(v)
                if v == cur: n += 1
                else: runs.append((n, cur)); cur, n = v, 1
            runs.append((n, cur))
            wvar(out, len(runs))
            for (n, v) in runs: wvar(out, n); wvar(out, v)
    out += struct.pack('>H', len(S.bes))
    for b in S.bes:
        if b[0] == 'chest':
            out += struct.pack('>BHHH', 1, b[1], b[2], b[3]); wstr(out, b[4])
        else:
            out += struct.pack('>BHHH', 2, b[1], b[2], b[3])
            for l in b[4]: wstr(out, l)
    roles = {"regular": 0, "selfdefense": 1, "volunteer": 2}
    out += struct.pack('>HHH', *S.rally)
    out += struct.pack('>H', len(S.fires))
    for f in S.fires: out += struct.pack('>HHH', *f)
    out += struct.pack('>H', len(S.spawns))
    for (x, y, z, role) in S.spawns:
        out += struct.pack('>HHHBH', x, y, z, roles[role], nearest_fire(x, z))
    open(path, 'wb').write(out)
    print("exported", path, len(out), "bytes")


def is_air(x, y, z):
    st = S.get(x, y, z)
    return st in ("#air", "#keep") or (st is not None and ("air" in st or "_sign" in st or "lantern" in st or "carpet" in st or "pressure_plate" in st))


def is_solid(x, y, z):
    st = S.get(x, y, z)
    if st is None or st in ("#air", "#keep"): return False
    for w in ("_sign", "lantern", "ladder", "_door", "pressure_plate", "end_rod", "campfire", "torch", "_bed", "air"):
        if w in st: return False
    return True


def validate():
    # блок-сущности: на месте ли блок
    keep = []
    for b in S.bes:
        st = S.get(b[1], b[2], b[3]) or ""
        if b[0] == 'chest' and ("chest" in st or "barrel" in st): keep.append(b)
        elif b[0] == 'sign' and "_sign" in st:
            if "wall_sign" in st:
                f = st.split("facing=")[1].split(",")[0].split("]")[0]
                dx, dz = {'north': (0, 1), 'south': (0, -1), 'east': (-1, 0), 'west': (1, 0)}[f]
                if not is_solid(b[1] + dx, b[2], b[3] + dz):
                    print("WARN sign without support", b[1:4], b[4][0]); continue
            keep.append(b)
        else:
            print("WARN lost block entity", b[0], b[1:4], st)
    S.bes[:] = keep
    # спавны: найти свободное место рядом
    ok = []
    for (x, y, z, role) in S.spawns:
        found = None
        for r in range(0, 4):
            for dx in range(-r, r + 1):
                for dz in range(-r, r + 1):
                    for dy in (0, 1, -1):
                        X, Y, Z = x + dx, y + dy, z + dz
                        if is_air(X, Y, Z) and is_air(X, Y + 1, Z) and is_solid(X, Y - 1, Z):
                            found = (X, Y, Z); break
                    if found: break
                if found: break
            if found: break
        if found: ok.append((*found, role))
        else: print("WARN spawn dropped", x, y, z)
    S.spawns[:] = ok


COLORS = {"grass": (95, 150, 70), "andesite": (130, 130, 130), "gray_concrete": (70, 72, 78), "white_concrete": (230, 230, 230),
          "granite": (150, 105, 90), "smooth_stone": (160, 160, 160), "quartz": (235, 230, 225), "calcite": (225, 225, 225),
          "gold": (240, 200, 60), "glass": (170, 210, 230), "iron_bars": (110, 110, 110), "green_wool": (80, 110, 40),
          "brown_wool": (110, 75, 50), "gray_wool": (100, 100, 100), "blue": (40, 70, 200), "yellow": (240, 210, 40),
          "spruce": (110, 80, 50), "black": (25, 25, 30), "sandstone": (215, 200, 150), "bricks": (150, 75, 60),
          "stone_bricks": (120, 120, 120), "copper": (80, 160, 140), "diorite": (200, 200, 200), "mud": (140, 110, 80),
          "coal": (20, 20, 20), "bed": (160, 40, 40), "chest": (160, 110, 40), "barrel": (130, 90, 50), "lantern": (255, 220, 120)}


def color_of(st):
    for k, c in COLORS.items():
        if k in st: return c
    return (200, 120, 200)


def preview(path):
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (W * 4, D * 4))
    px = img.load()
    for x in range(W):
        for z in range(D):
            col = S.g[x, :, z]
            top = 0
            for y in range(H - 1, -1, -1):
                st = S.pal[col[y]]
                if not st.startswith('#'):
                    top = y; break
            st = S.pal[col[top]]
            c = color_of(st)
            sh = 0.55 + 0.45 * min(1.0, (top - G + 12) / 60.0)
            c = tuple(int(v * sh) for v in c)
            for i in range(4):
                for j in range(4): px[x * 4 + i, z * 4 + j] = c
    d = ImageDraw.Draw(img)
    for (x, y, z, r) in S.spawns:
        d.ellipse([x * 4, z * 4, x * 4 + 3, z * 4 + 3], fill=(255, 40, 40) if r == "selfdefense" else (255, 255, 255) if r == "regular" else (40, 255, 60))
    img.save(path)
    # срез на уровне ТЦ (y=4) и этажа гостиницы
    for (yy, name) in ((4, "_mall"), (G, "_ground"), (G + 4 + 8, "_hotel3")):
        im2 = Image.new("RGB", (W * 3, D * 3))
        p2 = im2.load()
        for x in range(W):
            for z in range(D):
                st = S.pal[S.g[x, yy, z]]
                c = (20, 20, 20) if st.startswith('#air') else (60, 50, 40) if st.startswith('#') else color_of(st)
                for i in range(3):
                    for j in range(3): p2[x * 3 + i, z * 3 + j] = c
        im2.save(path.replace(".png", name + ".png"))


if __name__ == "__main__":
    validate()
    print("after validate: bes", len(S.bes), "spawns", len(S.spawns))
    export(sys.argv[1])
    preview("/tmp/maidan_top.png")
    np.save('/tmp/maidan_grid.npy', S.g)
    json.dump(S.pal, open('/tmp/maidan_pal.json', 'w'))
