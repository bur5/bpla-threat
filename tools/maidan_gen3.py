#!/usr/bin/env python3
"""
Майдан Незалежності, зима 2013–2014 — версия 2 (детализированная).
Оси: x — восток, z — юг, y — вверх. Уровень площади y = G (по нему ходят).
Индексы палитры: 0 = не трогать, 1 = воздух, 2 = подсыпка землёй, 3 = подсыпка камнем.

Референсы: фото и репортажи Евромайдана (палатки с табличками городов, буржуйки справа от входа,
топчаны с одеялами, кухни с котлами у Дома профсоюзов, баррикады из мешков со снегом и кольев),
сталинский ампир Крещатика, Дом профсоюзов (штаб, кухня, медики, пресс-центр, ночлег на этажах).
"""
import numpy as np, struct, sys, math, random, json

W, H, D = 224, 120, 176
G = 14
random.seed(2014)
FACES = {'north': (0, -1), 'south': (0, 1), 'east': (1, 0), 'west': (-1, 0)}
OPP = {'north': 'south', 'south': 'north', 'east': 'west', 'west': 'east'}
LEFT = {'north': 'west', 'south': 'east', 'east': 'north', 'west': 'south'}


class Scene:
    def __init__(s):
        s.g = np.zeros((W, H, D), dtype=np.uint16)
        s.pal = ["#keep", "#air", "#fill_dirt", "#fill_stone"]
        s.pidx = {k: i for i, k in enumerate(s.pal)}
        s.bes = []
        s.spawns = []
        s.fires = []
        s.rally = (112, G, 92)

    def idx(s, st):
        if st not in s.pidx:
            s.pidx[st] = len(s.pal)
            s.pal.append(st)
        return s.pidx[st]

    def inb(s, x, y, z):
        return 0 <= x < W and 0 <= y < H and 0 <= z < D

    def set(s, x, y, z, st):
        if s.inb(x, y, z): s.g[x, y, z] = s.idx(st)

    def get(s, x, y, z):
        return s.pal[s.g[x, y, z]] if s.inb(x, y, z) else None

    def fill(s, x1, y1, z1, x2, y2, z2, st):
        x1, x2 = sorted((x1, x2)); y1, y2 = sorted((y1, y2)); z1, z2 = sorted((z1, z2))
        x1, y1, z1 = max(x1, 0), max(y1, 0), max(z1, 0)
        x2, y2, z2 = min(x2, W - 1), min(y2, H - 1), min(z2, D - 1)
        if x1 > x2 or y1 > y2 or z1 > z2: return
        s.g[x1:x2 + 1, y1:y2 + 1, z1:z2 + 1] = s.idx(st)

    def walls(s, x1, y1, z1, x2, y2, z2, st):
        s.fill(x1, y1, z1, x2, y2, z1, st); s.fill(x1, y1, z2, x2, y2, z2, st)
        s.fill(x1, y1, z1, x1, y2, z2, st); s.fill(x2, y1, z1, x2, y2, z2, st)

    def is_air(s, x, y, z):
        return s.get(x, y, z) in ("#air", "#keep")


S = Scene()
B = lambda n, **p: "minecraft:" + n + ("[" + ",".join(f"{k}={v}" for k, v in p.items()) + "]" if p else "")


PANE_X = dict(east="true", west="true", north="false", south="false", waterlogged="false")
PANE_Z = dict(east="false", west="false", north="true", south="true", waterlogged="false")


def pane(color=None, axis='x'):
    name = f"{color}_stained_glass_pane" if color else "glass_pane"
    return B(name, **(PANE_X if axis == 'x' else PANE_Z))


def wall_post(mat):
    return B(f"{mat}_wall", east="none", north="none", south="none", west="none", up="true", waterlogged="false")


def wall_run(mat, axis='x'):
    if axis == 'x':
        return B(f"{mat}_wall", east="low", west="low", north="none", south="none", up="false", waterlogged="false")
    return B(f"{mat}_wall", east="none", west="none", north="low", south="low", up="false", waterlogged="false")



# ======================= Предметы и мелочи =======================
def chest(x, y, z, facing, loot):
    S.set(x, y, z, B("chest", facing=facing, type="single", waterlogged="false"))
    S.bes.append(('chest', x, y, z, f"bpla_threat:chests/{loot}"))


def barrel(x, y, z, loot=None, facing="up"):
    S.set(x, y, z, B("barrel", facing=facing, open="false"))
    if loot: S.bes.append(('chest', x, y, z, f"bpla_threat:chests/{loot}"))


def sign(x, y, z, facing, lines, wood="spruce"):
    S.set(x, y, z, B(f"{wood}_wall_sign", facing=facing, waterlogged="false"))
    S.bes.append(('sign', x, y, z, (list(lines) + ["", "", "", ""])[:4]))


def post_sign(x, y, z, rot, lines, wood="spruce"):
    S.set(x, y, z, B(f"{wood}_fence", east="false", north="false", south="false", west="false", waterlogged="false"))
    S.set(x, y + 1, z, B(f"{wood}_sign", rotation=rot, waterlogged="false"))
    S.bes.append(('sign', x, y + 1, z, (list(lines) + ["", "", "", ""])[:4]))


def bed(x, y, z, facing, color="white"):
    dx, dz = FACES[facing]
    S.set(x, y, z, B(f"{color}_bed", facing=facing, part="foot", occupied="false"))
    S.set(x + dx, y, z + dz, B(f"{color}_bed", facing=facing, part="head", occupied="false"))


def door(x, y, z, facing, wood="spruce", hinge="left"):
    S.set(x, y, z, B(f"{wood}_door", facing=facing, half="lower", hinge=hinge, open="false", powered="false"))
    S.set(x, y + 1, z, B(f"{wood}_door", facing=facing, half="upper", hinge=hinge, open="false", powered="false"))


def stairs(x, y, z, facing, mat="spruce", half="bottom"):
    S.set(x, y, z, B(f"{mat}_stairs", facing=facing, half=half, shape="straight", waterlogged="false"))


def slab(x, y, z, mat="spruce", t="bottom"):
    S.set(x, y, z, B(f"{mat}_slab", type=t, waterlogged="false"))


def trapdoor(x, y, z, facing, mat="spruce", half="bottom", open_="false"):
    S.set(x, y, z, B(f"{mat}_trapdoor", facing=facing, half=half, open=open_, powered="false", waterlogged="false"))


def fence(x, y, z, mat="spruce"):
    S.set(x, y, z, B(f"{mat}_fence", east="false", north="false", south="false", west="false", waterlogged="false"))


def lantern(x, y, z, hanging=True, soul=False):
    S.set(x, y, z, B("soul_lantern" if soul else "lantern", hanging=str(hanging).lower(), waterlogged="false"))


def candle(x, y, z, color=None, n=1):
    S.set(x, y, z, B(f"{color}_candle" if color else "candle", candles=n, lit="true", waterlogged="false"))


def carpet(x, y, z, color):
    S.set(x, y, z, B(f"{color}_carpet"))


def table(x, y, z, top="spruce"):
    fence(x, y, z, "spruce")
    S.set(x, y + 1, z, B(f"{top}_pressure_plate", powered="false"))


def desk(x, y, z, facing, mat="dark_oak"):
    """Стол-«тумба»: перевёрнутые ступени + стул напротив."""
    stairs(x, y, z, OPP[facing], mat, "top")
    dx, dz = FACES[facing]
    stairs(x + dx, y, z + dz, facing, "spruce")


def chair(x, y, z, facing, mat="spruce"):
    stairs(x, y, z, facing, mat)


def flag_ua(x, y, z, w=6, h=4, axis='x'):
    for i in range(w):
        for j in range(h):
            st = B("blue_wool") if j >= h // 2 else B("yellow_wool")
            S.set(x + i, y + j, z, st) if axis == 'x' else S.set(x, y + j, z + i, st)


def flag_eu(x, y, z, w=6, h=4, axis='x'):
    stars = {(1, 1), (w - 2, 1), (1, h - 2), (w - 2, h - 2), (w // 2, 0), (w // 2 - 1, h - 1)}
    for i in range(w):
        for j in range(h):
            st = B("yellow_wool") if (i, j) in stars else B("blue_wool")
            S.set(x + i, y + j, z, st) if axis == 'x' else S.set(x, y + j, z + i, st)


def flag_pole(x, z, y=G, h=9, kind='ua', axis='x'):
    S.fill(x, y, z, x, y + h, z, wall_post("polished_blackstone"))
    S.set(x, y + h + 1, z, B("gold_block") if h > 6 else B("polished_blackstone_slab", type="bottom", waterlogged="false"))
    (flag_ua if kind == 'ua' else flag_eu)(x + 1 if axis == 'x' else x, y + h - 3, z if axis == 'x' else z + 1, 5, 3, axis)


def spawn(x, y, z, role="regular"):
    S.spawns.append((x, y, z, role))


def fire_barrel(x, y, z):
    """Бочка-«буржуйка» на улице: железная бочка с огнём, вокруг дрова и ящики-сиденья."""
    S.set(x, y, z, B("cauldron"))
    S.set(x, y + 1, z, B("campfire", lit="true", signal_fire="false", facing="north", waterlogged="false"))
    S.fires.append((x, y + 2, z))
    for (dx, dz, f) in ((2, 0, 'west'), (-2, 0, 'east'), (0, 2, 'north')):
        if random.random() < 0.7 and S.is_air(x + dx, y, z + dz): stairs(x + dx, y, z + dz, f, "spruce")
    if S.is_air(x + 1, y, z - 2): S.set(x + 1, y, z - 2, B("oak_log", axis="x"))


def street_lamp(x, z, y=G, double=True):
    """Киевский фонарь: чугунная опора и два плафона."""
    S.fill(x, y, z, x, y, z, B("polished_blackstone_wall", east="none", north="none", south="none", west="none", up="true", waterlogged="false"))
    S.fill(x, y + 1, z, x, y + 4, z, wall_post("polished_blackstone"))
    S.set(x, y + 5, z, B("polished_blackstone_slab", type="bottom", waterlogged="false"))
    if double:
        for dx in (-1, 1):
            S.set(x + dx, y + 5, z, B("polished_blackstone_wall", east="none", north="none", south="none", west="none", up="true", waterlogged="false"))
            S.set(x + dx, y + 4, z, B("lantern", hanging="true", waterlogged="false"))
    else:
        S.set(x, y + 6, z, B("lantern", hanging="false", waterlogged="false"))


def chestnut(x, z, y=G):
    """Каштан Крещатика (зимой — голые ветви, немного сухой листвы)."""
    S.fill(x, y - 1, z, x, y - 1, z, B("coarse_dirt"))
    S.walls(x - 1, y - 1, z - 1, x + 1, y - 1, z + 1, B("polished_andesite"))
    S.set(x, y - 1, z, B("coarse_dirt"))
    h = random.randint(5, 7)
    S.fill(x, y, z, x, y + h, z, B("dark_oak_log", axis="y"))
    for dx in range(-3, 4):
        for dz in range(-3, 4):
            for dy in range(h - 2, h + 3):
                r = math.sqrt(dx * dx + dz * dz + (dy - h) ** 2 * 1.6)
                if r < 3.2 and random.random() < (0.22 if r > 2 else 0.12):
                    S.set(x + dx, y + dy, z + dz, B("dark_oak_fence", east="false", north="false", south="false", west="false", waterlogged="false"))
                elif r < 2.6 and random.random() < 0.06:
                    S.set(x + dx, y + dy, z + dz, B("dark_oak_leaves", distance="1", persistent="true", waterlogged="false"))


# ======================= Основание и улицы =======================
S.fill(0, 0, 0, W - 1, G - 5, D - 1, "#fill_stone")
S.fill(0, G - 4, 0, W - 1, G - 2, D - 1, "#fill_dirt")
S.fill(0, G - 1, 0, W - 1, G - 1, D - 1, B("grass_block", snowy="false"))
S.fill(0, G, 0, W - 1, H - 1, D - 1, "#air")

# Крещатик: z 66..100, проезжая часть 70..96
ROAD1, ROAD2 = 70, 96
S.fill(0, G - 1, 62, W - 1, G - 1, 101, B("polished_andesite"))
S.fill(0, G - 1, ROAD1, W - 1, G - 1, ROAD2, B("gray_concrete"))
S.fill(0, G - 1, ROAD1 - 1, W - 1, G - 1, ROAD1 - 1, B("smooth_stone"))          # бордюр
S.fill(0, G - 1, ROAD2 + 1, W - 1, G - 1, ROAD2 + 1, B("smooth_stone"))
for x in range(2, W - 2, 7):
    S.fill(x, G - 1, 83, x + 3, G - 1, 83, B("white_concrete"))               # разметка
# тротуары — плитка в шахматку
for x in range(0, W):
    for z in list(range(62, ROAD1 - 1)) + list(range(ROAD2 + 2, 102)):
        S.set(x, G - 1, z, B("polished_andesite") if (x + z) % 2 else B("andesite"))
# площадь: гранит + диорит, лучи от монумента
MX, MZ = 112, 126
for x in range(6, W - 6):
    for z in range(102, 152):
        a = math.atan2(z - MZ, x - MX)
        ray = int((a + math.pi) / (2 * math.pi) * 24) % 2
        ring = int(math.hypot(x - MX, z - MZ) / 6) % 2
        S.set(x, G - 1, z, B("polished_granite") if ray ^ ring else B("polished_diorite"))
S.fill(0, G - 1, 152, W - 1, G - 1, D - 1, B("polished_andesite"))
# Институтская (на юг, вверх к гостинице)
S.fill(138, G - 1, 140, 162, G - 1, D - 1, B("gray_concrete"))

# каштаны и фонари вдоль Крещатика
for x in range(8, W - 6, 12):
    chestnut(x, 66)
    chestnut(x + 6, 99)
for x in range(2, W - 2, 12):
    street_lamp(x, 67)
    street_lamp(x + 6, 98)


# ======================= Мебель и интерьеры =======================
def kitchen_line(x1, x2, z, y, face):
    """Линия кухни: плиты, котлы, разделочные столы, полки сверху."""
    for x in range(x1, x2 + 1):
        k = (x - x1) % 4
        if k == 0: S.set(x, y, z, B("smoker", facing=face, lit="true"))
        elif k == 1: S.set(x, y, z, B("water_cauldron", level="3"))
        elif k == 2: S.set(x, y, z, B("furnace", facing=face, lit="true"))
        else: barrel(x, y, z, "maidan_kitchen", face)
        trapdoor(x, y + 2, z, face, "spruce", "top")
        if random.random() < 0.4: S.set(x, y + 3, z, B("decorated_pot", facing=face, cracked="false", waterlogged="false"))


def dining_hall(x1, z1, x2, z2, y):
    for x in range(x1 + 1, x2, 4):
        for z in range(z1 + 1, z2, 3):
            S.fill(x, y, z, x + 2, y, z, B("spruce_fence", east="true", west="true", north="false", south="false", waterlogged="false"))
            for i in range(3):
                S.set(x + i, y + 1, z, B("spruce_pressure_plate", powered="false"))
                if S.is_air(x + i, y, z - 1): chair(x + i, y, z - 1, 'south')
                if S.is_air(x + i, y, z + 1): chair(x + i, y, z + 1, 'north')
            if random.random() < 0.3: S.set(x + 1, y + 1, z, B("cake", bites="2"))


def dorm(x1, z1, x2, z2, y, colors=("gray", "brown", "green", "blue", "light_gray", "black", "cyan")):
    """Ночлег на полу: каремати (ковры), спальники, рюкзаки, вещи."""
    for x in range(x1, x2 + 1, 2):
        for z in range(z1, z2 + 1, 4):
            c = random.choice(colors)
            if S.is_air(x, y, z) and S.is_air(x, y, z + 1):
                carpet(x, y, z, c); carpet(x, y, z + 1, c)
                r = random.random()
                if r < 0.15: barrel(x, y, z + 2, "maidan_tent")
                elif r < 0.25: S.set(x, y, z + 2, B("brown_wool"))
                elif r < 0.32: S.set(x, y, z + 2, B("white_wool"))


def medical(x1, z1, x2, z2, y):
    """Медпункт: койки за занавесками, шкафы с лекарствами, столик медсестры, красный крест."""
    for x in range(x1 + 1, x2 - 1, 4):
        bed(x, y, z1 + 1, 'south', 'white')
        S.fill(x + 2, y, z1 + 1, x + 2, y + 1, z1 + 3, B("white_stained_glass"))
        if random.random() < 0.6: chest(x + 1, y, z1 + 1, 'south', "maidan_medic")
    for x in range(x1 + 2, x2 - 2, 5):
        S.set(x, y, z2 - 1, B("brewing_stand", has_bottle_0="true", has_bottle_1="false", has_bottle_2="true"))
        barrel(x + 1, y, z2 - 1, "maidan_medic")
        S.set(x + 2, y, z2 - 1, B("water_cauldron", level="3"))
    # красный крест на стене
    cx = (x1 + x2) // 2
    S.fill(cx - 2, y + 1, z2, cx + 2, y + 1, z2, B("red_wool")); S.fill(cx, y, z2, cx, y + 2, z2, B("red_wool"))


def hq_room(x1, z1, x2, z2, y):
    """Штаб: большой стол с картами, рации, флаги, доска объявлений."""
    cx, cz = (x1 + x2) // 2, (z1 + z2) // 2
    for x in range(cx - 4, cx + 5):
        S.fill(x, y, cz - 1, x, y, cz + 1, B("dark_oak_planks"))
        S.set(x, y + 1, cz, B("cartography_table") if x % 3 == 0 else B("white_carpet"))
        chair(x, y, cz - 2, 'south', "dark_oak"); chair(x, y, cz + 2, 'north', "dark_oak")
    for x in range(x1 + 2, x2 - 1, 3):
        S.set(x, y, z1 + 1, B("lectern", facing="south", has_book="false", powered="false"))
        S.set(x + 1, y, z1 + 1, B("note_block", instrument="harp", note="0", powered="false"))  # «рация»
    chest(x2 - 2, y, z2 - 1, 'north', "maidan_hq"); chest(x2 - 3, y, z2 - 1, 'north', "maidan_hq")
    S.fill(x1 + 2, y + 1, z2, x1 + 7, y + 2, z2, B("white_concrete"))  # доска
    flag_ua(x1 + 9, y + 1, z2, 4, 2)


def press_center(x1, z1, x2, z2, y):
    """Пресс-центр: ряды стульев, стол спикеров, задник с флагами, «камеры» на штативах."""
    for x in range(x1 + 2, x2 - 1):
        S.set(x, y, z2 - 2, B("dark_oak_planks")); S.set(x, y + 1, z2 - 2, B("white_carpet"))
        if x % 3 == 0: S.set(x, y + 1, z2 - 2, B("end_rod", facing="up"))
    flag_ua(x1 + 3, y + 1, z2, 4, 3); flag_eu(x2 - 7, y + 1, z2, 4, 3)
    for z in range(z1 + 2, z2 - 4, 2):
        for x in range(x1 + 2, x2 - 1):
            if x % 5: chair(x, y, z, 'south', "spruce")
    for x in (x1 + 3, x2 - 3):
        fence(x, y, z1 + 1); S.set(x, y + 1, z1 + 1, B("observer", facing="south", powered="false"))


def negotiation_hall(x1, z1, x2, z2, y):
    cz = (z1 + z2) // 2
    for x in range(x1 + 3, x2 - 2):
        S.set(x, y, cz, B("dark_oak_planks")); S.set(x, y + 1, cz, B("green_carpet"))
        chair(x, y, cz - 1, 'south', "dark_oak"); chair(x, y, cz + 1, 'north', "dark_oak")
    flag_ua(x1 + 1, y + 1, cz - 1, 3, 2, 'z'); flag_eu(x2 - 1, y + 1, cz - 1, 3, 2, 'z')


def storage(x1, z1, x2, z2, y):
    for x in range(x1 + 1, x2, 2):
        for z in (z1 + 1, z2 - 1):
            r = random.random()
            trapdoor(x, y, z, 'north', "spruce")   # поддон
            if r < 0.3: chest(x, y + 1, z, 'south' if z == z1 + 1 else 'north', "maidan_storage")
            elif r < 0.55: barrel(x, y + 1, z, "maidan_storage")
            elif r < 0.75: S.fill(x, y + 1, z, x, y + 2, z, B("oak_log", axis="x"))
            else: S.fill(x, y + 1, z, x, y + 1 + random.randint(0, 1), z, B("white_wool"))  # мешки


def office(x1, z1, x2, z2, y, loot="maidan_hq"):
    for x in range(x1 + 1, x2 - 1, 4):
        desk(x, y, z1 + 1, 'south')
        if random.random() < 0.5: S.set(x + 1, y, z1 + 1, B("bookshelf"))
        if random.random() < 0.35: chest(x + 2, y, z1 + 1, 'south', loot)
        S.set(x, y + 1, z1 + 1, B("potted_fern") if random.random() < 0.3 else B("candle", candles="1", lit="false", waterlogged="false"))
    carpet((x1 + x2) // 2, y, (z1 + z2) // 2, "red")


def hotel_room(x1, z1, x2, z2, y, face):
    """Номер гостиницы: кровать, тумбочка с лампой, стол, шкаф, ковёр."""
    bed(x1 + 1, y, z1 + 1, 'south', 'light_gray')
    barrel(x1 + 2, y, z1 + 1, None); lantern(x1 + 2, y + 1, z1 + 1, False)
    desk(x2 - 1, y, z1 + 1, 'south', "spruce")
    S.fill(x2 - 1, y, z2 - 1, x2 - 1, y + 1, z2 - 1, B("spruce_planks"))
    for x in range(x1 + 1, x2):
        for z in range(z1 + 3, z2 - 1):
            if S.is_air(x, y, z) and random.random() < 0.8: carpet(x, y, z, "red")
    if random.random() < 0.4: chest(x1 + 3, y, z1 + 1, 'south', "maidan_hotel")


def tent(x1, z1, kind="living", label=None, w=6, l=10):
    """Армейская палатка: тёмный брезент, вход на юг, буржуйка справа от входа с трубой,
    топчаны с одеялами, пакеты с продуктами вдоль стены, поддоны на полу."""
    x2, z2 = x1 + w - 1, z1 + l - 1
    cloth = random.choice([B("green_wool"), B("green_wool"), B("gray_wool"), B("brown_wool")])
    S.fill(x1, G - 1, z1, x2, G - 1, z2, B("spruce_planks"))
    for x in range(x1 + 1, x2):
        for z in range(z1 + 1, z2):
            trapdoor(x, G, z, 'north', "spruce")                            # поддоны
    for z in range(z1, z2 + 1):
        for (xx, yy) in ((x1, G), (x1, G + 1), (x2, G), (x2, G + 1), (x1 + 1, G + 2), (x2 - 1, G + 2), (x1 + 2, G + 3), (x2 - 2, G + 3)):
            S.set(xx, yy, z, cloth)
    for zz in (z1, z2):
        S.fill(x1, G, zz, x2, G + 1, zz, cloth); S.fill(x1 + 1, G + 2, zz, x2 - 1, G + 2, zz, cloth); S.fill(x1 + 2, G + 3, zz, x2 - 2, G + 3, zz, cloth)
    S.fill(x1 + 2, G, z2, x1 + 3, G + 1, z2, "#air")                     # вход
    S.fill(x1 + 2, G, z2, x1 + 3, G, z2, B("spruce_trapdoor", facing="north", half="bottom", open="false", powered="false", waterlogged="false"))
    S.set(x1 + 2, G + 1, z2, "#air"); S.set(x1 + 3, G + 1, z2, "#air"); S.set(x1 + 2, G, z2, "#air"); S.set(x1 + 3, G, z2, "#air")
    # полиэтилен на крыше
    for z in range(z1, z2 + 1):
        if random.random() < 0.5: S.set(x1 + 3, G + 4, z, B("light_gray_carpet"))
    lantern(x1 + 3, G + 2, z1 + 4)
    if kind == "living":
        # буржуйка справа от входа (с востока), труба через крышу
        S.set(x2 - 1, G, z2 - 1, B("blast_furnace", facing="west", lit="true"))
        S.fill(x2 - 1, G + 1, z2 - 1, x2 - 1, G + 3, z2 - 1, B("cobblestone_wall", east="none", north="none", south="none", west="none", up="true", waterlogged="false"))
        S.set(x2 - 1, G + 2, z2 - 1, B("cobblestone_wall", east="none", north="none", south="none", west="none", up="true", waterlogged="false"))
        S.set(x2 - 1, G + 4, z2 - 1, B("campfire", lit="true", signal_fire="false", facing="north", waterlogged="false"))
        S.set(x2, G + 2, z2 - 1, cloth)
        # топчаны с одеялами вдоль правой стены
        for k in range(4):
            z = z1 + 1 + k * 2
            slab(x2 - 1, G, z, "spruce", "bottom") if False else None
            S.set(x2 - 1, G, z, B("spruce_slab", type="bottom", waterlogged="false"))
            carpet(x2 - 1, G + 1, z, random.choice(["brown", "gray", "red", "blue"])) if False else None
        for k in range(3):
            bed(x2 - 1, G, z1 + 1 + k * 2, 'south', random.choice(["brown", "gray", "green", "red", "blue"])) if k < 2 else None
        for k in range(3):
            S.set(x1 + 1, G, z1 + 2 + k * 2, B("brown_carpet"))                 # каремат
            S.set(x1 + 1, G, z1 + 3 + k * 2, B("gray_carpet"))
        # продукты вдоль стены
        barrel(x1 + 1, G, z1 + 1, "maidan_tent")
        chest(x1 + 2, G, z1 + 1, 'south', "maidan_tent")
        if random.random() < 0.5: S.set(x2 - 2, G, z1 + 1, B("white_wool"))
        spawn(x1 + 3, G, z1 + 5, random.choice(["regular", "regular", "selfdefense"]))
    elif kind == "kitchen":
        kitchen_line(x1 + 1, x2 - 1, z1 + 1, G, 'south')
        for z in range(z1 + 3, z2 - 1, 2):
            S.set(x1 + 1, G, z, B("water_cauldron", level="3")); S.set(x1 + 1, G - 0, z, B("water_cauldron", level="3"))
            S.set(x2 - 1, G, z, B("barrel", facing="up", open="false"))
        chest(x2 - 1, G, z1 + 3, 'west', "maidan_kitchen")
        spawn(x1 + 3, G, z1 + 5, "volunteer")
    elif kind == "medic":
        bed(x1 + 1, G, z1 + 1, 'south', 'white'); bed(x2 - 1, G, z1 + 1, 'south', 'white')
        S.set(x1 + 2, G, z1 + 5, B("brewing_stand", has_bottle_0="true", has_bottle_1="true", has_bottle_2="false"))
        chest(x2 - 1, G, z1 + 5, 'west', "maidan_medic"); barrel(x2 - 1, G, z1 + 6, "maidan_medic")
        S.fill(x1 + 2, G + 2, z2, x1 + 3, G + 2, z2, B("red_wool"))
        spawn(x1 + 3, G, z1 + 6, "volunteer")
    elif kind == "clothes":   # пункт сбора тёплых вещей
        for z in range(z1 + 1, z2 - 1):
            chest(x1 + 1, G, z, 'east', "maidan_tent") if z % 2 else S.fill(x1 + 1, G, z, x1 + 1, G + 1, z, B(random.choice(["white_wool", "gray_wool", "brown_wool", "black_wool"])))
        spawn(x1 + 3, G, z1 + 4, "trader")
    elif kind == "chapel":    # походная часовня
        S.fill(x1 + 2, G, z1 + 1, x1 + 3, G, z1 + 1, B("spruce_planks"))
        S.set(x1 + 2, G + 1, z1 + 1, B("gold_block")); S.set(x1 + 3, G + 1, z1 + 1, B("gold_block"))
        S.set(x1 + 2, G + 2, z1 + 1, B("yellow_wool")); S.set(x1 + 3, G + 2, z1 + 1, B("yellow_wool"))
        for z in range(z1 + 2, z2 - 1, 2):
            for x in (x1 + 1, x2 - 1):
                candle(x, G, z, None, random.randint(1, 4))
        for z in range(z1 + 3, z2 - 1, 2):
            chair(x1 + 2, G, z, 'north'); chair(x1 + 3, G, z, 'north')
    elif kind == "legal":     # юридическая консультация / волонтёры
        desk(x1 + 2, G, z1 + 2, 'south'); desk(x1 + 4, G, z1 + 2, 'south', "spruce")
        S.set(x1 + 1, G, z1 + 1, B("lectern", facing="east", has_book="false", powered="false"))
        chest(x2 - 1, G, z1 + 1, 'west', "maidan_hq")
        spawn(x1 + 3, G, z1 + 5, "volunteer")
    if label:
        post_sign(x1 + 1, G, z2 + 1, 0, label)
    return (x1, z1, x2, z2)



# ======================= Здания v3: объёмные фасады и обжитые интерьеры =======================
# Приёмы из лучших строительных модов и наборов: толстые стены (2 блока) с утопленными окнами,
# подоконники и сандрики, пилястры с базой и капителью, рустованный цоколь, арочные витрины,
# многослойный карниз и аттик-балюстрада, балконы. Внутри: паркет, панели, двери с фрамугой,
# батареи под окнами, люстры, мебель из нескольких блоков. Лестницы — в отдельных маршах у торца коридора.

class Facade:
    """Система координат фасада: u — вдоль фасада, d — наружу от плоскости стены (0 — плоскость, <0 — внутрь)."""

    def __init__(s, face, plane, u0, u1):
        s.face, s.plane, s.u0, s.u1 = face, plane, u0, u1
        s.out = face
        s.inn = OPP[face]
        s.axis = 'x' if face in ('south', 'north') else 'z'
        # «направо» вдоль фасада, если смотреть на него снаружи
        s.along_pos = 'east' if s.axis == 'x' else 'south'
        s.along_neg = OPP[s.along_pos]

    def xyz(s, u, y, d):
        if s.face == 'south': return (u, y, s.plane + d)
        if s.face == 'north': return (u, y, s.plane - d)
        if s.face == 'east': return (s.plane + d, y, u)
        return (s.plane - d, y, u)

    def set(s, u, y, d, st):
        x, yy, z = s.xyz(u, y, d)
        S.set(x, yy, z, st)

    def get(s, u, y, d):
        x, yy, z = s.xyz(u, y, d)
        return S.get(x, yy, z)

    def stair(s, u, y, d, mat, facing_key, half="bottom"):
        f = {'out': s.out, 'in': s.inn, 'pos': s.along_pos, 'neg': s.along_neg}[facing_key]
        s.set(u, y, d, B(f"{mat}_stairs", facing=f, half=half, shape="straight", waterlogged="false"))

    def pane(s, color=None):
        return pane(color, s.axis)


# ---------- палитры ----------
CREAM = dict(wall="smooth_sandstone", wall2="sandstone", trim="smooth_quartz", trim_st="smooth_quartz", pil="cut_sandstone",
             cap="chiseled_sandstone", base="polished_granite", base2="granite", base_st="polished_granite", bal="sandstone",
             frame="dark_oak")
WHITE = dict(wall="white_terracotta", wall2="white_concrete", trim="smooth_quartz", trim_st="smooth_quartz", pil="quartz_pillar",
             cap="chiseled_quartz_block", base="polished_granite", base2="granite", base_st="polished_granite", bal="diorite",
             frame="dark_oak")
SAND = dict(wall="sandstone", wall2="smooth_sandstone", trim="smooth_sandstone", trim_st="smooth_sandstone", pil="cut_sandstone",
            cap="chiseled_sandstone", base="polished_granite", base2="granite", base_st="polished_granite", bal="sandstone",
            frame="spruce")


def blk(name):
    if name == "quartz_pillar": return B("quartz_pillar", axis="y")
    return B(name)


def stalin_facade(F, y_ground, gh, floors, fh, P, shops=None, balcony_floor=3, piano=1, door_bays=(), corner_pylons=True):
    """Фасад сталинского дома.
    F — Facade, y_ground — уровень пола 1 этажа (G), gh — высота 1 этажа от пола до пола, fh — высота остальных.
    floors — число этажей над первым. P — палитра. shops — подписи витрин по пролётам."""
    u0, u1 = F.u0, F.u1
    n = u1 - u0 + 1
    BAY = 5
    top = y_ground - 1 + gh + floors * fh          # уровень крыши
    # --- 1 этаж: рустованный цоколь, арочные витрины, входы ---
    for u in range(u0, u1 + 1):
        for y in range(y_ground - 1, y_ground + gh - 1):
            k = (y - y_ground) % 2
            F.set(u, y, 0, blk(P['base'] if k == 0 else P['base2']))
            F.set(u, y, -1, blk(P['base']))
        F.stair(u, y_ground - 1, 1, P['base_st'], 'in')                # цокольный выступ
    bays = list(range(u0 + 1, u1 - BAY + 1, BAY))
    for bi, b in enumerate(bays):
        is_door = bi in door_bays
        # проём 4 x 3 + арка
        for u in range(b + 1, b + 5):
            for y in range(y_ground, y_ground + 3):
                F.set(u, y, 0, "#air")
                F.set(u, y, -1, "#air" if is_door else F.pane())
            F.set(u, y_ground + 3, -1, F.pane())
            F.set(u, y_ground + 3, 0, "#air")
        F.stair(b + 1, y_ground + 3, 0, P['base_st'], 'neg', 'top')
        F.stair(b + 4, y_ground + 3, 0, P['base_st'], 'pos', 'top')
        # рама витрины
        for y in range(y_ground, y_ground + 3):
            F.set(b + 1, y, -1, B(f"stripped_{P['frame']}_log", axis="y")) if not is_door else None
            F.set(b + 4, y, -1, B(f"stripped_{P['frame']}_log", axis="y")) if not is_door else None
        if is_door:
            for u, h in ((b + 2, "left"), (b + 3, "right")):
                x, y, z = F.xyz(u, y_ground, -1)
                S.set(x, y, z, B(f"{P['frame']}_door", facing=F.out, half="lower", hinge=h, open="false", powered="false"))
                S.set(x, y + 1, z, B(f"{P['frame']}_door", facing=F.out, half="upper", hinge=h, open="false", powered="false"))
                F.set(u, y_ground + 2, -1, F.pane())
            for u in (b + 1, b + 4):
                for y in range(y_ground, y_ground + 3): F.set(u, y, -1, blk(P['base']))
            F.stair(b + 2, y_ground - 1, 1, "polished_granite", 'out'); F.stair(b + 3, y_ground - 1, 1, "polished_granite", 'out')
            lantern(*F.xyz(b + 1, y_ground + 2, 1), hanging=False) if False else None
        else:
            # подоконник витрины
            for u in range(b + 2, b + 4): F.set(u, y_ground, -1, F.pane())
        # вывеска над витриной
        if shops:
            label = shops[bi % len(shops)]
            if label:
                F.set(b + 2, y_ground + gh - 2, 0, B("dark_oak_planks"))
                F.set(b + 3, y_ground + gh - 2, 0, B("dark_oak_planks"))
                x, y, z = F.xyz(b + 2, y_ground + gh - 2, 1)
                if S.is_air(x, y, z): sign(x, y, z, F.out, label, wood="dark_oak")
    # пояс между 1 и 2 этажом
    yb = y_ground - 1 + gh
    for u in range(u0, u1 + 1):
        F.stair(u, yb, 1, P['trim_st'], 'in', 'top')
    # --- верхние этажи ---
    for f in range(1, floors + 1):
        yF = y_ground - 1 + gh + (f - 1) * fh                    # уровень пола этажа (блок перекрытия)
        for u in range(u0, u1 + 1):
            for y in range(yF, yF + fh):
                if F.get(u, y, 0) in (None, "#air", "#keep") or True:
                    v = (u * 7 + y * 3) % 11
                    F.set(u, y, 0, blk(P['wall2'] if v == 0 else P['wall']))
                    F.set(u, y, -1, blk(P['wall']))
        for b in bays:
            for wu in (b + 2, b + 3):
                F.set(wu, yF + 1, 0, "#air"); F.set(wu, yF + 2, 0, "#air")
                F.set(wu, yF + 1, -1, F.pane()); F.set(wu, yF + 2, -1, F.pane())
                F.set(wu, yF, 1, B(f"{P['trim']}_slab", type="top", waterlogged="false"))           # подоконник
            # сандрик/фронтон
            if f == piano:
                F.stair(b + 2, yF + 3, 1, P['trim_st'], 'pos'); F.stair(b + 3, yF + 3, 1, P['trim_st'], 'neg')
                F.set(b + 2, yF + 4, 1, "#air") if False else None
            else:
                F.stair(b + 2, yF + 3, 1, P['trim_st'], 'in', 'top'); F.stair(b + 3, yF + 3, 1, P['trim_st'], 'in', 'top')
            # наличники сбоку окна
            F.set(b + 1, yF + 1, 1, B(f"{P['trim']}_slab", type="top", waterlogged="false")) if f == piano else None
            # балкон
            if f == balcony_floor and (bays.index(b) % 2 == 1):
                for u in range(b + 1, b + 5):
                    F.set(u, yF, 1, blk(P['trim']))
                    F.set(u, yF, 2, B(f"{P['trim']}_slab", type="top", waterlogged="false"))
                    F.stair(u, yF - 1, 1, P['trim_st'], 'in', 'top')
                    F.set(u, yF + 1, 2, wall_run(P['bal'], F.axis))
                for u in (b + 1, b + 4):
                    F.set(u, yF + 1, 2, wall_post(P['bal']))
                    F.set(u, yF + 1, 1, wall_run(P['bal'], 'z' if F.axis == 'x' else 'x'))
                # балконная дверь
                F.set(b + 2, yF + 1, -1, "#air"); F.set(b + 2, yF + 2, -1, "#air")
                x, y, z = F.xyz(b + 2, yF + 1, -1)
                S.set(x, y, z, B("spruce_door", facing=F.inn, half="lower", hinge="left", open="false", powered="false"))
                S.set(x, y + 1, z, B("spruce_door", facing=F.inn, half="upper", hinge="left", open="false", powered="false"))
                if random.random() < 0.5:
                    x, y, z = F.xyz(b + 4, yF + 1, 1)
                    S.set(x, y, z, B("potted_spruce_sapling") if random.random() < 0.5 else B("flower_pot"))
        # пилястры (выступают на 1, с базой и капителью)
        for b in bays + [bays[-1] + BAY] if bays else []:
            if b > u1: continue
            F.set(b, yF, 1, blk(P['pil']) if f > 1 else blk(P['cap']))
            for y in range(yF + 1, yF + fh): F.set(b, y, 1, blk(P['pil']))
            if f == floors: F.set(b, yF + fh - 1, 1, blk(P['cap']))
    # углы — пилоны во всю высоту
    if corner_pylons:
        for u in (u0, u1):
            for y in range(yb, top + 1):
                F.set(u, y, 1, blk(P['trim'] if (y - yb) % 2 == 0 else P['wall']))
    # --- карниз в три слоя и аттик-балюстрада ---
    for u in range(u0 - 1, u1 + 2):
        F.stair(u, top, 1, P['trim_st'], 'in', 'top')
        F.stair(u, top + 1, 2, P['trim_st'], 'in', 'top')
        F.set(u, top + 1, 1, blk(P['trim']))
        F.set(u, top + 2, 2, B(f"{P['trim']}_slab", type="bottom", waterlogged="false"))
        F.set(u, top + 2, 1, wall_run(P['bal'], F.axis) if (u - u0) % BAY else blk(P['trim']))
        if (u - u0) % BAY == 0: F.set(u, top + 3, 1, B(f"{P['trim']}_slab", type="bottom", waterlogged="false"))
    return top


def plain_side(F, y_ground, gh, floors, fh, P, every=4):
    """Боковой/дворовый фасад: окна в толстой стене, подоконники, без пилястр."""
    top = y_ground - 1 + gh + floors * fh
    for u in range(F.u0, F.u1 + 1):
        for y in range(y_ground - 1, top + 1):
            F.set(u, y, 0, blk(P['base'] if y < y_ground - 1 + gh else P['wall']))
            F.set(u, y, -1, blk(P['wall']))
    for f in range(0, floors + 1):
        yF = y_ground - 1 if f == 0 else y_ground - 1 + gh + (f - 1) * fh
        for u in range(F.u0 + 2, F.u1 - 1, every):
            F.set(u, yF + 1, 0, "#air"); F.set(u, yF + 2, 0, "#air")
            F.set(u, yF + 1, -1, F.pane()); F.set(u, yF + 2, -1, F.pane())
            if f > 0: F.set(u, yF, 1, B(f"{P['trim']}_slab", type="top", waterlogged="false"))
            F.stair(u, yF + 3, 1, P['trim_st'], 'in', 'top') if f > 0 else None
    for u in range(F.u0 - 1, F.u1 + 2):
        F.stair(u, top, 1, P['trim_st'], 'in', 'top')
        F.set(u, top + 1, 1, B(f"{P['trim']}_slab", type="bottom", waterlogged="false"))
    return top


# ---------- интерьер ----------
def parquet(x1, z1, x2, z2, y, kind="oak"):
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            if kind == "oak":
                st = B("oak_planks") if ((x // 2) + (z // 2)) % 2 == 0 else B("spruce_planks")
            elif kind == "dark":
                st = B("dark_oak_planks") if (x + z) % 3 else B("spruce_planks")
            elif kind == "tile":
                st = B("polished_diorite") if (x + z) % 2 else B("polished_andesite")
            elif kind == "marble":
                st = B("smooth_quartz") if (x + z) % 2 else B("polished_diorite")
            else:
                st = B(kind)
            S.set(x, y, z, st)


def room_walls(x1, z1, x2, z2, y0, h, wall="white_terracotta", wains="spruce_planks"):
    """Перегородки комнаты: снизу панели, выше штукатурка, под потолком карниз."""
    for (a, b, c, d) in ((x1, z1, x2, z1), (x1, z2, x2, z2), (x1, z1, x1, z2), (x2, z1, x2, z2)):
        for x in range(min(a, c), max(a, c) + 1):
            for z in range(min(b, d), max(b, d) + 1):
                if S.get(x, y0, z) in ("#air", "#keep", None) or True:
                    cur = S.get(x, y0 + 1, z) or ""
                    if "pane" in cur or "door" in cur: continue
                    S.set(x, y0, z, B(wains))
                    for y in range(y0 + 1, y0 + h): S.set(x, y, z, B(wall))


def interior_door(x, y, z, facing, wood="spruce", transom=True):
    S.set(x, y, z, B(f"{wood}_door", facing=facing, half="lower", hinge="left", open="false", powered="false"))
    S.set(x, y + 1, z, B(f"{wood}_door", facing=facing, half="upper", hinge="left", open="false", powered="false"))
    if transom:
        S.set(x, y + 2, z, pane(None, 'x' if facing in ('north', 'south') else 'z'))


def chandelier(x, y_ceiling, z, big=False):
    """Люстра: подвес, рожки-свечи, фонарь."""
    S.set(x, y_ceiling - 1, z, B("iron_chain", axis="y", waterlogged="false"))
    S.set(x, y_ceiling - 2, z, B("lantern", hanging="true", waterlogged="false"))
    if big:
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if S.is_air(x + dx, y_ceiling - 1, z + dz):
                S.set(x + dx, y_ceiling - 1, z + dz, B("lantern", hanging="true", waterlogged="false"))


def radiator(x, y, z, facing):
    S.set(x, y, z, B("iron_trapdoor", facing=facing, half="bottom", open="true", powered="false", waterlogged="false"))


def sofa(x, y, z, facing, n=3, color="red"):
    """Диван: ступени + подлокотники-люки."""
    dx, dz = {'north': (1, 0), 'south': (1, 0), 'east': (0, 1), 'west': (0, 1)}[facing]
    for i in range(n):
        S.set(x + dx * i, y, z + dz * i, B("dark_oak_stairs", facing=OPP[facing], half="bottom", shape="straight", waterlogged="false"))
    S.set(x - dx, y, z - dz, B("dark_oak_trapdoor", facing=('west' if dx else 'north'), half="bottom", open="true", powered="false", waterlogged="false")) if S.is_air(x - dx, y, z - dz) else None
    S.set(x + dx * n, y, z + dz * n, B("dark_oak_trapdoor", facing=('east' if dx else 'south'), half="bottom", open="true", powered="false", waterlogged="false")) if S.is_air(x + dx * n, y, z + dz * n) else None


def office_desk(x, y, z, facing, mat="dark_oak"):
    """Письменный стол: столешница-ступень, тумба-бочка, стул, на столе свеча/книга/лампа."""
    dx, dz = FACES[facing]
    S.set(x, y, z, B(f"{mat}_stairs", facing=OPP[facing], half="top", shape="straight", waterlogged="false"))
    lx, lz = (z * 0, 0)
    side = {'north': (1, 0), 'south': (-1, 0), 'east': (0, 1), 'west': (0, -1)}[facing]
    if S.is_air(x + side[0], y, z + side[1]):
        S.set(x + side[0], y, z + side[1], B("barrel", facing=facing, open="false"))
        if random.random() < 0.5: S.set(x + side[0], y + 1, z + side[1], B("potted_fern") if random.random() < 0.4 else B("candle", candles="2", lit="false", waterlogged="false"))
    S.set(x + dx, y, z + dz, B("spruce_stairs", facing=OPP[facing], half="bottom", shape="straight", waterlogged="false")) if S.is_air(x + dx, y, z + dz) else None
    S.set(x, y + 1, z, random.choice([B("candle", candles="1", lit="false", waterlogged="false"), B("air"), B("lantern", hanging="false", waterlogged="false")]))


def bookcase_wall(x1, z1, x2, z2, y, h=2):
    for x in range(min(x1, x2), max(x1, x2) + 1):
        for z in range(min(z1, z2), max(z1, z2) + 1):
            for k in range(h):
                S.set(x, y + k, z, B("bookshelf") if random.random() < 0.7 else B("chiseled_bookshelf", facing="north",
                      slot_0_occupied="true", slot_1_occupied="false", slot_2_occupied="true", slot_3_occupied="true",
                      slot_4_occupied="false", slot_5_occupied="true"))


def dining_table(x, y, z, n=3, axis='x'):
    for i in range(n):
        X, Z = (x + i, z) if axis == 'x' else (x, z + i)
        S.set(X, y, Z, B("spruce_fence", east="true" if axis == 'x' and i < n - 1 else "false", west="true" if axis == 'x' and i > 0 else "false",
                         north="true" if axis == 'z' and i > 0 else "false", south="true" if axis == 'z' and i < n - 1 else "false", waterlogged="false"))
        S.set(X, y + 1, Z, B("white_carpet"))
        for (ox, oz, f) in (((0, -1, 'south'), (0, 1, 'north')) if axis == 'x' else ((-1, 0, 'east'), (1, 0, 'west'))):
            if S.is_air(X + ox, y, Z + oz): stairs(X + ox, y, Z + oz, f, "spruce")
        if random.random() < 0.3: S.set(X, y + 1, Z, B("candle", candles="1", lit="true", waterlogged="false"))


# Комнаты: rect = (x1, z1, x2, z2) внутреннее пространство, y — уровень пола (на котором стоят), door — сторона двери.
def furnish(kind, x1, z1, x2, z2, y, door, h=3):
    W_ = x2 - x1 + 1; D_ = z2 - z1 + 1
    # «задняя» стена — напротив двери
    back = OPP[door]
    cx, cz = (x1 + x2) // 2, (z1 + z2) // 2
    if kind in ("office", "hq", "security", "post_office"):
        parquet(x1, z1, x2, z2, y - 1, "oak")
        for x in range(x1 + 1, x2, 3):
            zz = z1 if back == 'north' else z2
            office_desk(x, y, zz + (1 if back == 'north' else -1), 'south' if back == 'north' else 'north')
        bookcase_wall(x1, z1 if back == 'north' else z2, x1 + min(2, W_ - 1), z1 if back == 'north' else z2, y, 2)
        if kind == "hq":
            for x in range(cx - 2, cx + 3):
                S.set(x, y, cz, B("dark_oak_planks")); S.set(x, y + 1, cz, B("white_carpet") if x % 2 else B("cartography_table") if False else B("green_carpet"))
            chest(x2, y, cz, 'west', "maidan_hq") if W_ > 4 else None
            S.set(x1, y, cz, B("lectern", facing="east", has_book="false", powered="false"))
        if kind == "security":
            for z in range(z1 + 1, z2):
                if random.random() < 0.5: S.set(x2, y, z, B("barrel", facing="west", open="false"))
            chest(x2, y, z1, 'west', "maidan_hq")
        if kind == "post_office":
            for x in range(x1, x2 + 1, 2): barrel(x, y, z2 if back == 'south' else z1, "maidan_post")
        carpet(cx, y, cz, random.choice(["red", "brown", "green"])) if S.is_air(cx, y, cz) else None
    elif kind == "apartment":
        parquet(x1, z1, x2, z2, y - 1, "oak")
        bed(x1, y, z1, 'south', random.choice(["red", "blue", "light_gray", "brown"]))
        S.set(x1 + 1, y, z1, B("barrel", facing="up", open="false")); lantern(x1 + 1, y + 1, z1, False)
        sofa(x2 - 3, y, z2, 'north', 3, "red") if W_ >= 5 else None
        S.set(x2, y, z1, B("spruce_planks")); S.set(x2, y + 1, z1, B("spruce_trapdoor", facing="west", half="top", open="false", powered="false", waterlogged="false"))
        for x in range(x1 + 1, x2):
            for z in range(z1 + 2, z2):
                if S.is_air(x, y, z) and random.random() < 0.85: carpet(x, y, z, "red" if (x + z) % 4 else "orange")
        if random.random() < 0.5: chest(x1, y, z2, 'east', "maidan_hotel")
    elif kind == "dorm":
        parquet(x1, z1, x2, z2, y - 1, "oak")
        cols = ["gray", "brown", "green", "blue", "light_gray", "black", "cyan"]
        for x in range(x1, x2 + 1, 2):
            for z in (z1, z2 - 1):
                c = random.choice(cols)
                if S.is_air(x, y, z) and S.is_air(x, y, z + 1):
                    carpet(x, y, z, c); carpet(x, y, z + 1, c)
        for z in range(z1 + 1, z2):
            if random.random() < 0.3 and S.is_air(x2, y, z): barrel(x2, y, z, "maidan_tent")
            elif random.random() < 0.2 and S.is_air(x2, y, z): S.set(x2, y, z, B(random.choice(["brown_wool", "white_wool", "gray_wool"])))
    elif kind == "kitchen":
        parquet(x1, z1, x2, z2, y - 1, "tile")
        zz = z1 if back == 'north' else z2
        for x in range(x1, x2 + 1):
            k = (x - x1) % 5
            st_ = [B("smoker", facing="south" if back == 'north' else "north", lit="true"), B("water_cauldron", level="3"),
                   B("furnace", facing="south" if back == 'north' else "north", lit="true"), B("crafting_table"), B("barrel", facing="up", open="false")][k]
            S.set(x, y, zz, st_)
            S.set(x, y + 2, zz, B("spruce_trapdoor", facing="south" if back == 'north' else "north", half="top", open="false", powered="false", waterlogged="false"))
            if random.random() < 0.5: S.set(x, y + 3, zz, B("decorated_pot", facing="south", cracked="false", waterlogged="false")) if h > 3 else None
        for x in range(x1 + 1, x2, 3):
            S.set(x, y, cz, B("campfire", lit="true", signal_fire="false", facing="north", waterlogged="false")) if D_ > 5 else None
        chest(x2, y, cz + (1 if D_ > 6 else 0), 'west', "maidan_kitchen")
        barrel(x1, y, cz + 1, "maidan_kitchen") if D_ > 4 else None
    elif kind == "dining":
        parquet(x1, z1, x2, z2, y - 1, "dark")
        for x in range(x1 + 1, x2 - 2, 4):
            for z in range(z1 + 1, z2 - 1, 3):
                dining_table(x, y, z, 3, 'x')
    elif kind == "medic":
        parquet(x1, z1, x2, z2, y - 1, "tile")
        for x in range(x1, x2, 3):
            bed(x, y, z1, 'south', 'white')
            if x + 1 <= x2: S.set(x + 1, y, z1, B("white_stained_glass_pane", **PANE_Z)); S.set(x + 1, y + 1, z1, B("white_stained_glass_pane", **PANE_Z))
        for x in range(x1 + 1, x2, 4):
            S.set(x, y, z2, B("brewing_stand", has_bottle_0="true", has_bottle_1="false", has_bottle_2="true"))
            chest(x + 1, y, z2, 'north', "maidan_medic") if x + 1 < x2 else None
        S.fill(cx - 1, y + 1, z2 if back == 'south' else z1, cx + 1, y + 1, z2 if back == 'south' else z1, B("red_concrete"))
    elif kind == "press":
        parquet(x1, z1, x2, z2, y - 1, "dark")
        zz = z1 if back == 'north' else z2
        for x in range(x1 + 1, x2):
            stairs(x, y, zz + (1 if back == 'north' else -1), 'north' if back == 'south' else 'south', "dark_oak", "top")
        flag_ua(x1 + 1, y + 1, zz, 3, 2) if W_ > 8 else None
        flag_eu(x2 - 3, y + 1, zz, 3, 2) if W_ > 8 else None
        for z in range(min(z1, z2) + 2, max(z1, z2) - 1, 2):
            for x in range(x1 + 1, x2):
                if x != cx and S.is_air(x, y, z): stairs(x, y, z, back, "spruce")
    elif kind == "hall":       # зал заседаний/переговоров
        parquet(x1, z1, x2, z2, y - 1, "dark")
        for x in range(x1 + 2, x2 - 1):
            S.set(x, y, cz, B("dark_oak_planks")); S.set(x, y + 1, cz, B("green_carpet"))
            stairs(x, y, cz - 1, 'south', "dark_oak"); stairs(x, y, cz + 1, 'north', "dark_oak")
    elif kind == "storage":
        parquet(x1, z1, x2, z2, y - 1, "polished_andesite")
        for x in range(x1, x2 + 1, 2):
            for z in (z1, z2):
                r = random.random()
                trapdoor(x, y, z, 'north', "spruce")
                if r < 0.3: chest(x, y + 1, z, 'south' if z == z1 else 'north', "maidan_storage")
                elif r < 0.55: barrel(x, y + 1, z, "maidan_storage")
                elif r < 0.75: S.fill(x, y + 1, z, x, y + 2, z, B("oak_log", axis="x"))
                else: S.fill(x, y + 1, z, x, y + 1 + random.randint(0, 1), z, B("white_wool"))
    elif kind in ("shop_food", "shop_pharm", "shop_cafe", "shop_books", "shop_gifts"):
        parquet(x1, z1, x2, z2, y - 1, "tile" if kind != "shop_cafe" else "dark")
        # полки — вдоль стены коридора (с улицы витрины должны оставаться открытыми), проход к двери свободен
        back = door
        zz = z1 if back == 'north' else z2
        fc = 'south' if back == 'north' else 'north'
        for x in range(x1, x2 + 1):
            if abs(x - cx) <= 1: continue
            if kind == "shop_books": S.set(x, y, zz, B("bookshelf")); S.set(x, y + 1, zz, B("bookshelf"))
            elif kind == "shop_pharm": S.set(x, y, zz, B("white_concrete")); S.set(x, y + 1, zz, B("brewing_stand", has_bottle_0="true", has_bottle_1="true", has_bottle_2="false"))
            elif kind == "shop_cafe": S.set(x, y, zz, B("smoker", facing=fc, lit="true") if x % 3 == 0 else B("barrel", facing="up", open="false"))
            else: S.set(x, y, zz, B("barrel", facing="up", open="false")); S.set(x, y + 1, zz, B("spruce_trapdoor", facing=fc, half="top", open="false", powered="false", waterlogged="false"))
        # прилавок
        zc = zz + (2 if back == 'north' else -2)
        for x in range(x1 + 1, x2):
            stairs(x, y, zc, fc, "dark_oak", "top")
        if kind == "shop_cafe":
            for x in range(x1 + 1, x2, 3):
                zt = zc + (2 if back == 'north' else -2)
                if min(z1, z2) <= zt <= max(z1, z2): table(x, y, zt);
        chest(x1, y, zc, fc, "maidan_shop"); barrel(x2, y, zc, "maidan_shop")
        spawn(cx, y, zz + (1 if back == 'north' else -1), "trader")
    elif kind == "lobby":
        parquet(x1, z1, x2, z2, y - 1, "marble")
        for x in range(x1 + 2, x2 - 1, 6):
            for z in (z1 + 1, z2 - 1):
                S.fill(x, y, z, x, y + h - 1, z, B("quartz_pillar", axis="y"))
        for x in range(cx - 2, cx + 3): stairs(x, y, cz, 'south', "dark_oak", "top")
        S.set(cx, y + 1, cz, B("lectern", facing="south", has_book="false", powered="false"))
        sofa(x1 + 1, y, z2 - 1, 'north', 3) if W_ > 8 else None


def corridor(x1, x2, zc, y, yN, w=3, runner="red"):
    parquet(x1, zc, x2, zc + w - 1, y - 1, "tile")
    for x in range(x1, x2 + 1):
        S.set(x, y, zc + w // 2, B(f"{runner}_carpet"))
    for x in range(x1 + 2, x2, 6):
        S.set(x, yN - 1, zc + w // 2, B("lantern", hanging="true", waterlogged="false"))


def stair_core(sx, zc, y_floors, lanes=(0, 2), mat="stone_brick"):
    """Лестница у торца коридора: две дорожки (zc и zc+2), марши по оси x, чередуются по этажам.
    y_floors — уровни перекрытий (y блока пола) снизу вверх."""
    for i in range(len(y_floors) - 1):
        yF, yN = y_floors[i], y_floors[i + 1]
        n = yN - yF                     # число ступеней (последняя — уже пол следующего этажа)
        up = i % 2 == 0
        lz = zc + (lanes[0] if up else lanes[1])
        for k in range(n - 1):
            x = sx + k if up else sx + (n - 2) - k
            S.set(x, yF + 1 + k, lz, B(f"{mat}_stairs", facing="east" if up else "west", half="bottom", shape="straight", waterlogged="false"))
            for yy in range(yF + 2 + k, yF + 5 + k):
                if yy <= yN + 1: S.set(x, yy, lz, "#air")
            S.set(x, yN, lz, "#air")


def interior_block(x1, z1, x2, z2, y_floors, plan, wall_mat="white_terracotta", stair_x=None, zc=None, lobby=False):
    """Коридорная планировка: коридор по оси x (zc..zc+2), комнаты по обе стороны, лестница у торца.
    plan(f) -> (список видов комнат северной стороны, южной стороны)."""
    if zc is None: zc = (z1 + z2) // 2 - 1
    if stair_x is None: stair_x = x2 - 6
    for i in range(len(y_floors) - 1):
        yF, yN = y_floors[i], y_floors[i + 1]
        y = yF + 1
        h = yN - yF - 1
        S.fill(x1, y, z1, x2, yN - 1, z2, "#air")
        S.fill(x1, yF, z1, x2, yF, z2, B("spruce_planks"))
        S.fill(x1, yN, z1, x2, yN, z2, B("spruce_planks"))
        corridor(x1, x2, zc, y, yN)
        north, south = plan(i)
        # северные комнаты
        for side, kinds, (za, zb), door_z, door_face in (("n", north, (z1, zc - 2), zc - 1, 'south'), ("s", south, (zc + 4, z2), zc + 3, 'north')):
            if not kinds: continue
            avail = stair_x - 2 - x1
            nroom = len(kinds)
            wroom = max(4, avail // nroom)
            for ri, kind in enumerate(kinds):
                rx1 = x1 + ri * wroom
                rx2 = min(stair_x - 2, rx1 + wroom - 2) if ri < nroom - 1 else stair_x - 2
                if rx2 - rx1 < 2: continue
                # стена коридора
                for x in range(rx1 - 1 if ri else x1, rx2 + 2):
                    S.set(x, y, door_z, B("spruce_planks"))
                    for yy in range(y + 1, y + h): S.set(x, yy, door_z, B(wall_mat))
                # стена между комнатами
                xw = rx2 + 1
                for z in range(min(za, zb), max(za, zb) + 1):
                    S.set(xw, y, z, B("spruce_planks"))
                    for yy in range(y + 1, y + h): S.set(xw, yy, z, B(wall_mat))
                dx_ = (rx1 + rx2) // 2
                interior_door(dx_, y, door_z, door_face, "spruce", h >= 3)
                furnish(kind, rx1, min(za, zb), rx2, max(za, zb), y, door_face if side == "n" else 'north', h)
                # люстра
                lz = (za + zb) // 2
                if S.is_air(dx_, yN - 1, lz) and S.is_air(dx_, yN - 2, lz): chandelier(dx_, yN, lz, kind in ("hall", "press", "dining", "lobby"))
        # таблички у дверей ставит вызывающий код
    # лестница
    stair_core(stair_x, zc, y_floors)
    # стены лестничной клетки (поперёк здания у торца) и угловые комнаты за ними (вход из последней комнаты)
    for i in range(len(y_floors) - 1):
        yF, yN = y_floors[i], y_floors[i + 1]
        y = yF + 1
        for yy in range(yF + 1, yN):
            for z in list(range(z1, zc)) + list(range(zc + 3, z2 + 1)):
                S.set(stair_x - 1, yy, z, B(wall_mat))
        for (za, zb) in ((z1, zc - 2), (zc + 4, z2)):
            if zb - za < 2 or x2 - stair_x < 2: continue
            # стена со стороны лестницы
            zw = zc - 1 if zb < zc else zc + 3
            for x in range(stair_x - 1, x2 + 1):
                S.set(x, y, zw, B("spruce_planks"))
                for yy in range(y + 1, yN): S.set(x, yy, zw, B(wall_mat))
            interior_door(stair_x - 1, y, (za + zb) // 2, 'east', "spruce", yN - y >= 3)
            furnish("storage" if i == 0 else random.choice(["dorm", "storage", "office"]), stair_x, za, x2, zb, y, 'west', yN - y)


def radiators_under_windows(F, y_floors, inner_d=-2):
    """Под каждым окном изнутри — батарея."""
    for yF in y_floors[:-1]:
        for u in range(F.u0, F.u1 + 1):
            if "pane" in (F.get(u, yF + 1, -1) or ""):
                x, y, z = F.xyz(u, yF + 1, inner_d)
                if S.is_air(x, y, z): radiator(x, y, z, F.inn)


# ======================= Головпоштамт =======================
PO = (6, 18, 54, 54)          # x1, z1, x2, z2 (внешние стены)
GH, FH = 6, 4
po_floors = 5
y_floors_po = [G - 1, G - 1 + GH] + [G - 1 + GH + k * FH for k in range(1, po_floors + 1)]
F_po = Facade('south', PO[3], PO[0], PO[2])
top_po = stalin_facade(F_po, G, GH, po_floors, FH, WHITE, shops=[None, ["ПОШТА"], None, ["ТЕЛЕГРАФ"], None, ["ПОСИЛКИ"], None, None, None],
                       balcony_floor=4, door_bays=(4,))
for face, plane, a, b in (('west', PO[0], PO[1], PO[3]), ('east', PO[2], PO[1], PO[3]), ('north', PO[1], PO[0], PO[2])):
    plain_side(Facade(face, plane, a, b), G, GH, po_floors, FH, WHITE)
S.fill(PO[0], top_po, PO[1], PO[2], top_po, PO[3], B("smooth_stone"))
interior_block(PO[0] + 2, PO[1] + 2, PO[2] - 2, PO[3] - 2, y_floors_po,
               lambda f: (["post_office", "storage", "post_office"], ["lobby", "post_office"]) if f == 0 else
               (["office", "office", "dorm"], ["office", "hq", "dorm"]) if f < 3 else (["dorm", "dorm", "apartment"], ["dorm", "apartment"]),
               wall_mat="white_terracotta")
radiators_under_windows(F_po, y_floors_po)
# портик с колоннадой и купол-ротонда на углу (как у почтамта на Майдане)
for x in range(PO[0] + 3, PO[2] - 2, 4):
    S.fill(x, G, PO[3] + 3, x, G + 9, PO[3] + 3, B("quartz_pillar", axis="y"))
    S.set(x, G - 1, PO[3] + 3, B("chiseled_quartz_block")); S.set(x, G + 10, PO[3] + 3, B("chiseled_quartz_block"))
for x in range(PO[0] + 1, PO[2]):
    for z in range(PO[3] + 1, PO[3] + 5):
        S.set(x, G + 11, z, B("smooth_quartz"))
    stairs(x, G + 11, PO[3] + 5, 'north', "smooth_quartz", "top")
    S.set(x, G + 12, PO[3] + 4, wall_run("diorite", 'x') if x % 3 else wall_post("diorite"))
    for z in range(PO[3] + 1, PO[3] + 5): S.set(x, G - 1, z, B("polished_diorite") if (x + z) % 2 else B("smooth_quartz"))
for x in range(PO[0] + 6, PO[2] - 5, 8):
    lantern(x, G + 10, PO[3] + 2)
cx_po = PO[0] + 4
for y in range(top_po + 1, top_po + 8):
    for x in range(cx_po - 3, cx_po + 4):
        for z in range(PO[1] + 3 - 3, PO[1] + 3 + 4):
            r = math.hypot(x - cx_po, z - (PO[1] + 3))
            if 2.6 <= r <= 3.4 and y < top_po + 6:
                S.set(x, y, z, B("quartz_pillar", axis="y") if (x + z) % 2 == 0 else "#air")
S.set(cx_po, top_po + 7, PO[1] + 3, B("gold_block"))
flag_pole(PO[0] + 25, PO[1] + 4, top_po + 1, 8, 'ua')
spawn(25, G, 40, "regular"); spawn(35, G + GH, 30, "regular"); spawn(15, G, 36, "volunteer")

# ======================= Сталинский дом с башней (угол Крещатика) =======================
SH = (58, 20, 106, 58)
sh_floors = 6
y_floors_sh = [G - 1, G - 1 + GH] + [G - 1 + GH + k * FH for k in range(1, sh_floors + 1)]
F_sh = Facade('south', SH[3], SH[0], SH[2])
top_sh = stalin_facade(F_sh, G, GH, sh_floors, FH, CREAM,
                       shops=[["ГАСТРОНОМ"], ["КАВ'ЯРНЯ"], ["АПТЕКА"], ["КНИГИ"], ["СУВЕНІРИ"], ["КАВ'ЯРНЯ"], ["ГАСТРОНОМ"], ["АПТЕКА"], ["КНИГИ"]],
                       balcony_floor=3, door_bays=(2, 6))
for face, plane, a, b in (('west', SH[0], SH[1], SH[3]), ('east', SH[2], SH[1], SH[3]), ('north', SH[1], SH[0], SH[2])):
    plain_side(Facade(face, plane, a, b), G, GH, sh_floors, FH, CREAM)
S.fill(SH[0], top_sh, SH[1], SH[2], top_sh, SH[3], B("smooth_stone"))
interior_block(SH[0] + 2, SH[1] + 2, SH[2] - 2, SH[3] - 2, y_floors_sh,
               lambda f: (["storage", "kitchen", "storage"], ["shop_food", "shop_cafe", "shop_pharm", "shop_books"]) if f == 0 else
               (["apartment", "apartment", "apartment"], ["apartment", "apartment", "apartment"]) if f < 4 else
               (["dorm", "apartment", "dorm"], ["apartment", "dorm", "apartment"]),
               wall_mat="white_terracotta")
radiators_under_windows(F_sh, y_floors_sh)
# угловая башня со шпилем («сталинский торт»)
tx, tz = SH[2] - 6, SH[3] - 6
for stage, (r, h) in enumerate(((6, 6), (4, 5), (3, 4))):
    yb = top_sh + 1 + sum(hh for _, hh in ((6, 6), (4, 5), (3, 4))[:stage])
    for y in range(yb, yb + h):
        for x in range(tx - r, tx + r + 1):
            for z in range(tz - r, tz + r + 1):
                edge = abs(x - tx) == r or abs(z - tz) == r
                if not edge: continue
                corner = abs(x - tx) == r and abs(z - tz) == r
                if corner: S.set(x, y, z, B("cut_sandstone"))
                elif y - yb in (1, 2, 3) and (x + z) % 2 == 0 and h >= 5: S.set(x, y, z, B("glass"))
                elif (x - tx + z - tz) % 2 == 0: S.set(x, y, z, B("smooth_sandstone"))
                else: S.set(x, y, z, B("sandstone"))
    for x in range(tx - r - 1, tx + r + 2):
        for z in range(tz - r - 1, tz + r + 2):
            if abs(x - tx) == r + 1 or abs(z - tz) == r + 1:
                S.set(x, yb + h, z, B("smooth_quartz_slab", type="bottom", waterlogged="false"))
    S.fill(tx - r + 1, yb + h - 1, tz - r + 1, tx + r - 1, yb + h - 1, tz + r - 1, B("smooth_sandstone"))
ys = top_sh + 1 + 15
for k, st_ in enumerate([B("chiseled_quartz_block"), B("smooth_quartz"), B("smooth_quartz"), wall_post("diorite"), wall_post("diorite"),
                         wall_post("diorite"), B("gold_block"), B("end_rod", facing="up")]):
    S.set(tx, ys + k, tz, st_)
for x in range(tx - 1, tx + 2):
    for z in range(tz - 1, tz + 2):
        if (x, z) != (tx, tz): S.set(x, ys, z, B("smooth_quartz_stairs", facing=('east' if x < tx else 'west' if x > tx else 'south' if z < tz else 'north'), half="bottom", shape="straight", waterlogged="false"))
spawn(70, G, 50, "trader"); spawn(90, G + GH, 45, "regular"); spawn(80, G, 30, "volunteer")

# ======================= Дом профсоюзов (модернизм 1980) =======================
# Узнаваемые черты: белые вертикальные рёбра во всю высоту, тёмное стекло между ними, первый этаж утоплен
# за колоннаду, широкий козырёк входа, большой экран и часы на крыше. Внутри (2013–14): вестибюль с регистрацией,
# кухня и столовая, медпункт, штаб, пресс-центр, зала переговоров, служба безопасности, этажи для ночлега, склады.
TU = (110, 14, 208, 58)
tu_floors = 8
y_floors_tu = [G - 1 + k * 4 for k in range(tu_floors + 1)]
top_tu = y_floors_tu[-1]
S.fill(TU[0], G - 1, TU[1], TU[2], top_tu, TU[3], "#air")
for face, plane, a, b in (('south', TU[3], TU[0], TU[2]), ('north', TU[1], TU[0], TU[2]), ('west', TU[0], TU[1], TU[3]), ('east', TU[2], TU[1], TU[3])):
    F = Facade(face, plane, a, b)
    for u in range(a, b + 1):
        for y in range(G - 1, top_tu + 1):
            fin = (u - a) % 3 == 0
            ground = y < G + 3
            if ground and face == 'south':
                # первый этаж утоплен: стекло витража на 2 блока глубже, перед ним колонны
                F.set(u, y, 0, "#air"); F.set(u, y, -1, "#air")
                F.set(u, y, -2, B("light_gray_concrete") if fin else F.pane("light_blue") if y > G - 1 else B("polished_andesite"))
                if fin and (u - a) % 6 == 0: F.set(u, y, 0, B("white_concrete"))
            elif fin:
                F.set(u, y, 0, B("white_concrete")); F.set(u, y, 1, B("white_concrete")); F.set(u, y, -1, B("light_gray_concrete"))
            else:
                yy = (y - (G - 1)) % 4
                F.set(u, y, 0, F.pane("gray") if yy in (1, 2) else B("light_gray_concrete") if yy == 0 else B("gray_concrete"))
                F.set(u, y, -1, B("light_gray_concrete") if yy in (0, 3) else "#air")
    # парапет
    for u in range(a, b + 1):
        F.set(u, top_tu + 1, 0, B("white_concrete")); F.set(u, top_tu + 1, 1, B("smooth_quartz_slab", type="bottom", waterlogged="false"))
    if face == 'south':
        # козырёк над входом и входные двери в витраже
        for u in range(148, 170):
            for d in range(-1, 5): F.set(u, G + 3, d, B("smooth_stone_slab", type="top", waterlogged="false"))
        for u in range(152, 166, 3):
            x, y, z = F.xyz(u, G, -2)
            S.set(x, y, z, B("dark_oak_door", facing="south", half="lower", hinge="left", open="false", powered="false"))
            S.set(x, y + 1, z, B("dark_oak_door", facing="south", half="upper", hinge="left", open="false", powered="false"))
        for u in range(a, b + 1):
            F.set(u, G - 1, 0, B("polished_andesite")); F.set(u, G - 1, -1, B("polished_andesite"))
S.fill(TU[0] + 1, top_tu, TU[1] + 1, TU[2] - 1, top_tu, TU[3] - 1, B("gray_concrete"))

def tu_plan(f):
    if f == 0: return (["kitchen", "kitchen", "dining", "medic", "medic"], ["lobby", "lobby", "storage"])
    if f == 1: return (["hq", "press", "hall"], ["security", "office", "office", "office"])
    if f in (2, 3, 4, 5): return (["dorm"] * 4, ["dorm"] * 4)
    if f == 6: return (["storage"] * 3, ["storage", "storage", "dorm"])
    return (["office", "storage", "office"], ["office", "office", "storage"])

interior_block(TU[0] + 2, TU[1] + 2, TU[2] - 2, TU[3] - 3, y_floors_tu, tu_plan, wall_mat="white_concrete")
# вестибюль: стойка регистрации волонтёров
for x in range(150, 160):
    stairs(x, G, TU[3] - 6, 'south', "dark_oak", "top") if S.is_air(x, G, TU[3] - 6) else None
sign(161, G + 2, TU[3] + 1, 'south', ["Обігрів, поселення", "теплий одяг, чай", "кухня, інфоцентр", "агітація"]) if not S.is_air(161, G + 2, TU[3]) else None
sign(155, G + 2, TU[3] + 1, 'south', ["БУДИНОК", "ПРОФСПІЛОК", "Штаб", "Євромайдану"]) if not S.is_air(155, G + 2, TU[3]) else None
spawn(152, G, TU[3] - 5, "volunteer"); spawn(160, G, TU[3] - 5, "volunteer"); spawn(170, G, TU[3] - 5, "regular")
for (x, y, lines) in ((122, G, ["КУХНЯ", "Їдальня", "Гарячий чай"]), (190, G, ["МЕДПУНКТ", "Медична служба", "Майдану"]),
                      (128, G + 4, ["ШТАБ", "національного", "спротиву"]), (164, G + 4, ["ПРЕС-ЦЕНТР"]), (195, G + 4, ["ЗАЛА", "ПЕРЕГОВОРІВ"]),
                      (150, G + 8, ["НОЧІВЛЯ", "Поверхи 3–6", "Тиша після 23:00"]), (150, G + 24, ["СКЛАД", "Дрова, одяг,", "ліки, вода"])):
    zc_tu = (TU[1] + 2 + TU[3] - 3) // 2 - 1
    if not S.is_air(x, y + 2, zc_tu - 1) and S.is_air(x, y + 2, zc_tu): sign(x, y + 2, zc_tu, 'south', lines)
for i in range(3): spawn(TU[0] + 10 + i * 6, G, TU[1] + 6, "volunteer")
for f in (1, 2, 3, 4, 5):
    for i in range(3): spawn(TU[0] + 15 + i * 25, G + f * 4, (TU[1] + TU[3]) // 2, random.choice(["regular", "regular", "selfdefense"]))
# экран и часы на крыше
S.fill(116, top_tu + 1, TU[3] - 3, 168, top_tu + 12, TU[3] - 1, B("black_concrete"))
S.fill(118, top_tu + 2, TU[3], 166, top_tu + 11, TU[3], B("cyan_stained_glass"))
for x0 in range(124, 160, 9):
    S.fill(x0, top_tu + 4, TU[3], x0 + 4, top_tu + 9, TU[3], B("white_stained_glass"))
    S.fill(x0 + 1, top_tu + 5, TU[3], x0 + 3, top_tu + 8, TU[3], B("light_blue_stained_glass"))
S.fill(196, top_tu + 1, 40, 204, top_tu + 14, 48, B("light_gray_concrete"))
S.fill(195, top_tu + 8, 42, 195, top_tu + 14, 46, B("white_concrete"))
S.set(195, top_tu + 11, 44, B("black_concrete")); S.fill(195, top_tu + 11, 45, 195, top_tu + 11, 46, B("black_concrete")); S.fill(195, top_tu + 12, 44, 195, top_tu + 13, 44, B("black_concrete"))
flag_pole(140, TU[3] - 6, top_tu + 1, 8, 'ua'); flag_pole(180, TU[3] - 6, top_tu + 1, 8, 'eu')
flag_ua(126, G + 18, TU[3] + 2, 12, 8)

# ======================= Гостиница «Украина» (на холме, фасадом к площади) =======================
HX1, HX2, HZ1, HZ2 = 170, 220, 150, 174
TER = 4
S.fill(164, G, 144, W - 1, G + TER - 1, D - 1, B("stone_bricks"))
S.fill(164, G + TER - 1, 144, W - 1, G + TER - 1, D - 1, B("polished_andesite"))
for x in range(164, W):
    stairs(x, G + TER - 1, 143, 'north', "stone_brick", "top") if not (186 <= x <= 202) else None
    S.set(x, G + TER, 144, wall_run("stone_brick", 'x') if x % 4 else wall_post("stone_brick")) if not (186 <= x <= 202) else None
for k in range(TER):
    S.fill(186, G + k, 143 - (TER - 1 - k), 202, G + k, 143 - (TER - 1 - k), B("stone_brick_stairs", facing="south", half="bottom", shape="straight", waterlogged="false"))
H0 = G + TER
h_floors = 10
y_floors_h = [H0 - 1, H0 - 1 + GH] + [H0 - 1 + GH + k * FH for k in range(1, h_floors + 1)]
F_h = Facade('north', HZ1, HX1, HX2)
htop = stalin_facade(F_h, H0, GH, h_floors, FH, SAND, shops=[None, None, None, None, ["ГОТЕЛЬ", "«УКРАЇНА»"], None, None, None, None],
                     balcony_floor=2, door_bays=(4,))
for face, plane, a, b in (('west', HX1, HZ1, HZ2), ('east', HX2, HZ1, HZ2), ('south', HZ2, HX1, HX2)):
    plain_side(Facade(face, plane, a, b), H0, GH, h_floors, FH, SAND)
S.fill(HX1, htop, HZ1, HX2, htop, HZ2, B("smooth_stone"))
interior_block(HX1 + 2, HZ1 + 2, HX2 - 2, HZ2 - 2, y_floors_h,
               lambda f: (["lobby", "dining"], ["kitchen", "medic", "storage"]) if f == 0 else
               (["press", "medic"], ["apartment", "apartment", "apartment"]) if f == 1 else
               (["apartment"] * 4, ["apartment"] * 4),
               wall_mat="white_terracotta")
radiators_under_windows(F_h, y_floors_h)
# центральная башня со шпилем
cxh = (HX1 + HX2) // 2
for stage, (rx, rz, h) in enumerate(((9, 6, 8), (6, 4, 6), (4, 3, 5))):
    yb = htop + 1 + sum(hh for _, _, hh in ((9, 6, 8), (6, 4, 6), (4, 3, 5))[:stage])
    czh = HZ1 + 2 + 6
    for y in range(yb, yb + h):
        for x in range(cxh - rx, cxh + rx + 1):
            for z in range(czh - rz, czh + rz + 1):
                if abs(x - cxh) != rx and abs(z - czh) != rz: continue
                if abs(x - cxh) == rx and abs(z - czh) == rz: S.set(x, y, z, B("cut_sandstone")); continue
                win = 1 <= y - yb <= h - 3 and (x + z) % 2 == 0
                S.set(x, y, z, B("glass") if win else B("smooth_sandstone"))
    for x in range(cxh - rx - 1, cxh + rx + 2):
        for z in range(czh - rz - 1, czh + rz + 2):
            if abs(x - cxh) == rx + 1 or abs(z - czh) == rz + 1:
                S.set(x, yb + h, z, B("smooth_sandstone_slab", type="bottom", waterlogged="false"))
    S.fill(cxh - rx + 1, yb + h - 1, czh - rz + 1, cxh + rx - 1, yb + h - 1, czh + rz - 1, B("smooth_sandstone"))
ysp = htop + 1 + 19
for k, st_ in enumerate([B("chiseled_sandstone"), B("smooth_sandstone"), wall_post("sandstone"), wall_post("sandstone"), wall_post("sandstone"),
                         wall_post("sandstone"), wall_post("sandstone"), B("gold_block"), B("end_rod", facing="up")]):
    S.set(cxh, ysp + k, HZ1 + 8, st_)
spawn(185, H0, 165, "regular"); spawn(205, H0, 165, "volunteer"); spawn(195, H0 + GH, 158, "volunteer")

# ======================= Монумент Независимости =======================
for t, (r, st) in enumerate([(15, B("polished_granite")), (12, B("smooth_quartz")), (9, B("polished_diorite"))]):
    S.fill(MX - r, G + t, MZ - r, MX + r, G + t, MZ + r, st)
    for k in range(-r, r + 1):
        for (x, z, f) in ((MX + k, MZ - r - 1, 'south'), (MX + k, MZ + r + 1, 'north'), (MX - r - 1, MZ + k, 'east'), (MX + r + 1, MZ + k, 'west')):
            if S.is_air(x, G + t, z): stairs(x, G + t, z, f, "polished_granite" if t == 0 else "smooth_quartz" if t == 1 else "polished_diorite")
# колоннада-павильон («храм-ротонда») с куполом
for a in range(0, 360, 30):
    x = MX + int(round(7 * math.cos(math.radians(a)))); z = MZ + int(round(7 * math.sin(math.radians(a))))
    S.fill(x, G + 3, z, x, G + 10, z, B("quartz_pillar", axis="y"))
    S.set(x, G + 11, z, B("chiseled_quartz_block"))
for x in range(MX - 8, MX + 9):
    for z in range(MZ - 8, MZ + 9):
        d = math.hypot(x - MX, z - MZ)
        if d <= 8.4: S.set(x, G + 12, z, B("smooth_quartz_slab", type="bottom", waterlogged="false"))
        if 7.4 <= d <= 8.4: S.set(x, G + 11, z, B("quartz_bricks"))
S.fill(MX - 3, G + 3, MZ - 3, MX + 3, G + 11, MZ + 3, B("smooth_quartz"))
# колонна с каннелюрами
col_top = G + 12 + 46
for y in range(G + 12, col_top):
    for dx in range(-3, 4):
        for dz in range(-3, 4):
            dd = dx * dx + dz * dz
            if dd <= 9:
                fl = (dd >= 8 and (dx + dz) % 2 == 0)
                S.set(MX + dx, y, MZ + dz, B("calcite") if fl else B("smooth_quartz") if (y // 6) % 4 else B("chiseled_quartz_block"))
S.fill(MX - 4, col_top, MZ - 4, MX + 4, col_top + 1, MZ + 4, B("chiseled_quartz_block"))
for (dx, dz) in ((-4, -4), (4, -4), (-4, 4), (4, 4)):
    S.set(MX + dx, col_top + 2, MZ + dz, B("gold_block"))
S.fill(MX - 3, col_top + 2, MZ - 3, MX + 3, col_top + 2, MZ + 3, B("gold_block"))
# Берегиня: силуэт фигуры в длинном платье с поднятыми руками и ветвью калины (позолота)
by = col_top + 3
for y in range(0, 7):
    r = 2 if y < 2 else 1
    S.fill(MX - r, by + y, MZ - r + (1 if y >= 2 else 0), MX + r, by + y, MZ + r - (1 if y >= 2 else 0), B("gold_block"))
S.fill(MX, by + 7, MZ, MX, by + 8, MZ, B("gold_block")); S.set(MX, by + 9, MZ, B("raw_gold_block"))
for k in range(1, 5):
    S.set(MX - 1 - k // 2, by + 5 + k, MZ, B("gold_block")); S.set(MX + 1 + k // 2, by + 5 + k, MZ, B("gold_block"))
for (x, y) in ((MX + 4, by + 10), (MX + 4, by + 11), (MX + 5, by + 11), (MX + 3, by + 11)):
    S.set(x, y, MZ, B("gold_block"))
for (x, y) in ((MX + 5, by + 12), (MX + 3, by + 12), (MX + 4, by + 12)):
    S.set(x, y, MZ, B("red_concrete"))
sign(MX, G + 3, MZ - 4, 'north', ["МОНУМЕНТ", "НЕЗАЛЕЖНОСТІ", "2001"])

# ======================= Сцена (на Крещатике перед монументом) =======================
SX1, SX2, SZ1, SZ2 = 92, 132, 101, 110
S.fill(SX1, G, SZ1, SX2, G + 2, SZ2, B("spruce_planks"))
for x in range(SX1, SX2 + 1):
    trapdoor(x, G + 2, SZ1, 'north', "dark_oak", "top", "true")
S.fill(SX1, G + 3, SZ2, SX2, G + 18, SZ2, B("black_concrete"))
S.fill(SX1 + 4, G + 6, SZ2 - 1, SX2 - 4, G + 15, SZ2 - 1, B("light_blue_stained_glass"))   # экран
for x in range(SX1 + 6, SX2 - 5, 7):
    S.fill(x, G + 8, SZ2 - 1, x + 4, G + 13, SZ2 - 1, B("white_stained_glass"))
# фермы из «труб»
for x in (SX1, SX2):
    for z in (SZ1, SZ2 - 1):
        S.fill(x, G + 3, z, x, G + 19, z, wall_post("polished_blackstone"))
S.fill(SX1, G + 19, SZ1, SX2, G + 19, SZ1, wall_run("polished_blackstone", 'x'))
S.fill(SX1, G + 20, SZ1, SX2, G + 20, SZ2, B("black_concrete"))
for x in range(SX1 + 3, SX2 - 2, 4):
    lantern(x, G + 18, SZ1 + 1); S.set(x, G + 19, SZ1 + 1, B("sea_lantern"))
for x in (SX1 + 1, SX1 + 2, SX2 - 2, SX2 - 1):
    S.fill(x, G + 3, SZ1 + 1, x, G + 9, SZ1 + 1, B("note_block", instrument="bass", note="0", powered="false"))
    S.set(x, G + 10, SZ1 + 1, B("black_concrete"))
S.set(112, G + 3, SZ1 + 2, B("end_rod", facing="up")); S.set(110, G + 3, SZ1 + 3, B("end_rod", facing="up"))
flag_ua(SX1 + 5, G + 16, SZ2 - 1, 6, 4); flag_eu(SX2 - 11, G + 16, SZ2 - 1, 6, 4)
S.fill(SX1 + 13, G + 17, SZ2 - 1, SX2 - 13, G + 17, SZ2 - 1, B("yellow_concrete"))
sign(112, G + 1, SZ1 - 1, 'north', ["ЄВРОМАЙДАН", "Україна —", "це Європа!"])
for k in range(3):
    stairs(SX1 - 3 + k, G + k, SZ1 + 3, 'east', "spruce"); stairs(SX1 - 3 + k, G + k, SZ1 + 4, 'east', "spruce")
S.rally = (112, G, 90)
spawn(112, G + 3, SZ1 + 4, "regular")

# ======================= Ёлка-каркас с флагами и плакатами =======================
YX, YZ, YH = 54, 122, 30
for y in range(0, YH):
    r = 9.5 * (1 - y / YH) + 0.8
    for a in range(0, 360, 4 if r > 5 else 8):
        x = YX + int(round(r * math.cos(math.radians(a)))); z = YZ + int(round(r * math.sin(math.radians(a))))
        if y % 3 == 0 or a % 40 == 0:
            S.set(x, G + y, z, wall_post("polished_deepslate"))
        elif random.random() < 0.62:
            S.set(x, G + y, z, random.choice([B("blue_wool"), B("yellow_wool"), B("blue_wool"), B("yellow_wool"),
                                              B("white_wool"), B("red_wool"), B("black_wool"), B("white_concrete")]))
S.fill(YX, G + YH, YZ, YX, G + YH + 4, YZ, wall_post("polished_deepslate"))
flag_ua(YX + 1, G + YH + 2, YZ, 4, 3)
post_sign(YX, G, YZ - 12, 8, ["Разом нас", "багато!", "Нас не", "подолати!"])

# ======================= Лядские ворота с архангелом Михаилом =======================
LX, LZ = 20, 124
S.fill(LX - 7, G, LZ - 3, LX + 7, G + 13, LZ + 3, B("stone_bricks"))
S.fill(LX - 3, G, LZ - 3, LX + 3, G + 8, LZ + 3, "#air")
for k in range(4):
    S.fill(LX - 3 + k, G + 9 + (1 if k > 1 else 0), LZ - 3, LX + 3 - k, G + 9 + (1 if k > 1 else 0), LZ + 3, "#air") if k < 2 else None
S.fill(LX - 7, G + 13, LZ - 3, LX + 7, G + 13, LZ + 3, B("stone_brick_slab", type="bottom", waterlogged="false"))
for (dx, dz) in ((-7, -3), (7, -3), (-7, 3), (7, 3)):
    S.set(LX + dx, G + 14, LZ + dz, B("chiseled_stone_bricks"))
S.fill(LX - 1, G + 14, LZ - 1, LX + 1, G + 14, LZ + 1, B("chiseled_stone_bricks"))
S.fill(LX, G + 15, LZ, LX, G + 19, LZ, B("gold_block"))
for (dx, dy) in ((-1, 18), (1, 18), (-2, 19), (2, 19), (-3, 20), (3, 20)):
    S.set(LX + dx, G + dy, LZ, B("gold_block"))
S.fill(LX + 1, G + 20, LZ, LX + 1, G + 23, LZ, B("end_rod", facing="up"))
S.set(LX, G + 20, LZ, B("raw_gold_block"))

# ======================= Фонтан «Основатели Киева» (сухой) =======================
FX, FZ = 168, 122
S.fill(FX - 9, G - 1, FZ - 6, FX + 9, G - 1, FZ + 6, B("polished_diorite"))
for x in range(FX - 9, FX + 10):
    for z in (FZ - 6, FZ + 6):
        slab(x, G, z, "smooth_quartz")
for z in range(FZ - 6, FZ + 7):
    slab(FX - 9, G, z, "smooth_quartz"); slab(FX + 9, G, z, "smooth_quartz")
S.fill(FX - 5, G, FZ - 1, FX + 5, G, FZ + 1, B("oxidized_cut_copper"))     # ладья
S.fill(FX - 6, G + 1, FZ, FX - 6, G + 3, FZ, B("oxidized_copper")); S.fill(FX + 6, G + 1, FZ, FX + 6, G + 3, FZ, B("oxidized_copper"))
for i, x in enumerate((FX - 3, FX - 1, FX + 1)):
    S.fill(x, G + 1, FZ, x, G + 3, FZ, B("weathered_copper")); S.set(x, G + 4, FZ, B("weathered_cut_copper"))
S.fill(FX + 4, G + 1, FZ, FX + 4, G + 5, FZ, B("weathered_copper"))
S.set(FX + 4, G + 6, FZ, B("weathered_cut_copper")); S.set(FX + 5, G + 5, FZ, B("weathered_copper"))

# ======================= «Глобус»: подземный ТЦ, переход под Крещатиком, купола =======================
GX1, GX2, GZ1, GZ2 = 56, 172, 134, 162
FLOOR, CEIL = 2, 12
S.fill(GX1, FLOOR, GZ1, GX2, CEIL, GZ2, B("smooth_stone"))
S.fill(GX1 + 1, FLOOR + 1, GZ1 + 1, GX2 - 1, CEIL - 1, GZ2 - 1, "#air")
for x in range(GX1 + 1, GX2):
    for z in range(GZ1 + 1, GZ2):
        S.set(x, FLOOR, z, B("polished_diorite") if (x + z) % 2 else B("smooth_quartz"))
for x in range(GX1 + 4, GX2 - 2, 6):
    for z in range(GZ1 + 4, GZ2 - 2, 6):
        S.set(x, CEIL, z, B("sea_lantern"))
# колонны
for x in range(GX1 + 10, GX2 - 8, 12):
    for z in (GZ1 + 10, GZ2 - 10):
        S.fill(x, FLOOR + 1, z, x, CEIL - 1, z, B("quartz_pillar", axis="y"))


def dome(cx, cz, r, base_y):
    for x in range(cx - r, cx + r + 1):
        for z in range(cz - r, cz + r + 1):
            for y in range(0, r + 1):
                d = math.sqrt((x - cx) ** 2 + (z - cz) ** 2 + y * y)
                if r - 1 <= d <= r:
                    # чистое стекло, у основания — голубое кольцо (без металлического каркаса)
                    S.set(x, base_y + y, z, B("light_blue_stained_glass") if y == 0 else B("glass"))
                elif d < r - 1:
                    S.set(x, base_y + y, z, "#air")


S.fill(103, FLOOR + 1, 140, 121, G - 1, 158, "#air")                       # атриум
dome(112, 149, 10, G)
for x in range(109, 116):
    for y in range(G + 11, G + 18):
        for z in range(146, 153):
            if (x - 112) ** 2 + (y - G - 14) ** 2 + (z - 149) ** 2 <= 9:
                S.set(x, y, z, B("light_blue_concrete") if (y + x) % 3 else B("lime_concrete"))
for (cx, cz) in ((82, 154), (142, 154)):
    S.fill(cx - 3, FLOOR + 1, cz - 3, cx + 3, G - 1, cz + 3, "#air")
    dome(cx, cz, 5, G)


def shop(x, zw, zf, face, kind):
    """Магазин в «Глобусе»: стеклянная витрина, прилавок, полки, товар."""
    zfront = zf if face == "south" else zw
    S.fill(x, FLOOR + 1, zw, x, FLOOR + 5, zf, B("white_concrete"))
    S.fill(x + 9, FLOOR + 1, zw, x + 9, FLOOR + 5, zf, B("white_concrete"))
    S.fill(x + 1, FLOOR + 1, zfront, x + 8, FLOOR + 4, zfront, B("glass"))
    S.fill(x + 1, FLOOR + 5, zfront, x + 8, FLOOR + 5, zfront, B(random.choice(["red_concrete", "blue_concrete", "yellow_concrete", "green_concrete"])))
    S.fill(x + 4, FLOOR + 1, zfront, x + 5, FLOOR + 2, zfront, "#air")
    back = zw + 1 if face == "south" else zf - 1
    mid = (zw + zf) // 2
    for k in range(1, 9):
        if kind == "cafe":
            S.set(x + k, FLOOR + 1, back, B("smoker", facing=face, lit="true") if k % 3 == 0 else B("barrel", facing="up", open="false"))
        else:
            S.set(x + k, FLOOR + 1, back, B("bookshelf") if kind == "books" else B("barrel", facing="up", open="false"))
            trapdoor(x + k, FLOOR + 3, back, face, "spruce", "top")
            if random.random() < 0.5: S.set(x + k, FLOOR + 4, back, B("flower_pot") if kind == "gifts" else B("candle", candles="3", lit="false", waterlogged="false"))
    for k in range(2, 8):
        stairs(x + k, FLOOR + 1, mid, face, "dark_oak", "top")                 # прилавок
    chest(x + 1, FLOOR + 1, mid, face, "maidan_shop"); barrel(x + 8, FLOOR + 1, mid, "maidan_shop")
    spawn(x + 4, FLOOR + 1, back + (1 if face == "south" else -1), "trader")


kinds = ["cafe", "clothes", "books", "gifts", "cafe", "clothes", "gifts", "books", "cafe", "gifts"]
i = 0
for x in range(GX1 + 8, GX2 - 16, 10):
    shop(x, GZ1 + 1, GZ1 + 7, "south", kinds[i % len(kinds)]); i += 1
    if abs(x + 4 - 82) > 8 and abs(x + 4 - 142) > 8 and not (100 <= x + 4 <= 124):
        shop(x, GZ2 - 7, GZ2 - 1, "north", kinds[i % len(kinds)]); i += 1
for x in range(104, 121, 4):
    for z in (143, 155):
        table(x, FLOOR + 1, z); chair(x - 1, FLOOR + 1, z, 'east'); chair(x + 1, FLOOR + 1, z, 'west')
for (zz, face, zs) in ((GZ1 + 9, "south", GZ1 + 10), (GZ2 - 9, "north", GZ2 - 10)):
    S.fill(94, FLOOR + 1, zz, 94, CEIL - 1, zz, B("smooth_stone"))
    sign(94, FLOOR + 4, zs, face, ["ТЦ «ГЛОБУС»", "УКРИТТЯ", "Укрытие", "Shelter"])
# входы: стеклянные павильоны со спусками
for (ex, ez) in ((60, 136), (168, 136)):
    S.fill(ex - 2, G, ez - 3, ex + 2, G + 4, ez + 12, B("glass"))
    S.fill(ex - 2, G + 5, ez - 3, ex + 2, G + 5, ez + 12, B("smooth_stone_slab", type="bottom", waterlogged="false"))
    S.fill(ex - 1, G, ez - 2, ex + 1, G + 3, ez + 11, "#air")
    for k in range(0, 11):
        yy = G - 1 - k
        S.fill(ex - 1, yy, ez + k, ex + 1, yy, ez + k, B("stone_brick_stairs", facing="north", half="bottom", shape="straight", waterlogged="false"))
        S.fill(ex - 1, yy + 1, ez + k, ex + 1, yy + 4, ez + k, "#air")
    S.fill(ex - 1, G, ez - 3, ex + 1, G + 1, ez - 3, "#air")
    sign(ex, G + 3, ez - 4, 'north', ["ВХІД", "ТЦ «Глобус»", "УКРИТТЯ"])
# метро «Майдан Незалежності» и переход под Крещатиком (z 72..94), связан с «Глобусом»
PX1, PX2 = 136, 160
S.fill(PX1, FLOOR, 70, PX2, CEIL - 3, 100, B("smooth_stone"))
S.fill(PX1 + 1, FLOOR + 1, 71, PX2 - 1, CEIL - 4, 99, "#air")
for x in range(PX1 + 1, PX2):
    for z in range(71, 100):
        S.set(x, FLOOR, z, B("polished_granite") if (x // 2 + z // 2) % 2 else B("polished_diorite"))
for z in range(74, 98, 5): S.set((PX1 + PX2) // 2, CEIL - 3, z, B("sea_lantern"))
S.fill(146, FLOOR, 100, 150, CEIL - 3, 134, B("smooth_stone"))            # коридор к «Глобусу»
S.fill(147, FLOOR + 1, 100, 149, CEIL - 4, 134, "#air")
for z in range(103, 133, 6): S.set(148, CEIL - 3, z, B("sea_lantern"))
for x in range(PX1 + 2, PX2 - 1, 4):                                      # киоски в переходе
    barrel(x, FLOOR + 1, 72, "maidan_shop" if x % 8 == 0 else None)
    S.set(x + 1, FLOOR + 1, 72, B("lectern", facing="south", has_book="false", powered="false"))
for (ex, ez, f, dirz) in ((140, 66, 'south', -1), (156, 101, 'north', 1)):   # спуски в переход
    for k in range(0, 11):
        zz = ez - dirz * 0 + (k if dirz < 0 else -k) if False else (ez + k if dirz < 0 else ez - k)
        yy = G - 1 - k
        S.fill(ex, yy, zz, ex + 2, yy, zz, B("stone_brick_stairs", facing=OPP[f] if dirz < 0 else f, half="bottom", shape="straight", waterlogged="false"))
        S.fill(ex, yy + 1, zz, ex + 2, yy + 4, zz, "#air")
    for xx in (ex - 1, ex + 3):
        S.fill(xx, G, ez - (0 if dirz < 0 else 10), xx, G, ez + (10 if dirz < 0 else 0), B("polished_blackstone_wall", east="none", north="none", south="none", west="none", up="true", waterlogged="false"))
    S.set(ex - 1, G + 1, ez, B("red_concrete")); S.set(ex - 1, G + 2, ez, B("red_concrete"))   # «М»
sign(141, FLOOR + 4, 99, 'north', ["МЕТРО", "«МАЙДАН", "НЕЗАЛЕЖНОСТІ»", "УКРИТТЯ"])
for i in range(4): spawn(140 + i * 5, FLOOR + 1, 85, random.choice(["regular", "trader"]))

# ======================= Палаточный городок =======================
cities = ["Львів", "Тернопіль", "Ів.-Франківськ", "Харків", "Дніпро", "Одеса", "Донецьк", "Київ", "Луцьк",
          "Рівне", "Полтава", "Черкаси", "Житомир", "Ужгород", "Чернівці", "Вінниця", "Хмельницький", "Суми",
          "Запоріжжя", "Миколаїв", "Херсон", "Кропивницький", "Чернігів", "Крим", "КПІ", "Могилянка", "ЛНУ", "КНУ"]
ci = 0
special = {18: ("kitchen", ["ПОЛЬОВА", "КУХНЯ", "Чай, борщ,", "каша"]), 42: ("medic", ["МЕДИКИ", "Перша", "допомога"]),
           66: ("clothes", ["ТЕПЛІ РЕЧІ", "Пункт збору", "і видачі"]), 162: ("kitchen", ["ПОЛЬОВА", "КУХНЯ"]),
           178: ("chapel", ["КАПЛИЦЯ", "Молитва", "за Україну"]), 194: ("legal", ["ЮРИДИЧНА", "ДОПОМОГА", "Волонтери"])}
for x in range(10, 214, 8):
    if 78 <= x <= 146: continue
    kind, lab = special.get(x, ("living", None))
    if lab is None:
        lab = [cities[ci % len(cities)], "Сотня " + str(ci % 16 + 1)]; ci += 1
    tent(x, ROAD1 + 1, kind, lab)
    if kind == "living" or x in (162,):
        lab2 = [cities[ci % len(cities)], "Сотня " + str(ci % 16 + 1)]; ci += 1
        tent(x, ROAD1 + 14, "living", lab2)
for x in range(10, 50, 8):
    tent(x, 140, "medic" if x == 10 else "kitchen" if x == 26 else "living",
         ["МЕДИКИ"] if x == 10 else ["КУХНЯ"] if x == 26 else [cities[(ci + x) % len(cities)], "Сотня"])
# генераторы и дрова у палаток
for x in range(14, 214, 16):
    if 78 <= x <= 146: continue
    S.set(x, G, ROAD1 + 12, B("blast_furnace", facing="south", lit="true")); S.set(x + 1, G, ROAD1 + 12, B("lever", face="floor", facing="south", powered="false"))
    S.fill(x + 3, G, ROAD1 + 12, x + 5, G + 1, ROAD1 + 12, B("oak_log", axis="x"))
# сувенирные лотки на тротуаре
for x in range(20, 200, 24):
    S.fill(x, G, 63, x + 3, G, 63, B("spruce_planks"))
    for k in range(4):
        S.set(x + k, G + 1, 63, B(random.choice(["blue_carpet", "yellow_carpet", "white_carpet"])))
    fence(x, G + 1, 64); fence(x + 3, G + 1, 64); S.fill(x, G + 2, 64, x + 3, G + 2, 64, B("yellow_wool"))
    spawn(x + 1, G, 65, "trader")
# бочки с огнём
for (x, z) in [(82, 74), (90, 86), (100, 76), (124, 78), (136, 88), (146, 74), (40, 101), (70, 104), (150, 104),
               (190, 102), (30, 134), (48, 152), (180, 130), (200, 138), (16, 82), (210, 82), (112, 92),
               (92, 116), (132, 116), (44, 112), (64, 82), (176, 88)]:
    if S.is_air(x, G, z):
        fire_barrel(x, G, z)
        for k in range(2):
            spawn(x + random.choice([-2, 2]), G, z + random.choice([-2, 2]), random.choice(["regular", "regular", "selfdefense"]))
# толпа перед сценой
for i in range(24):
    spawn(98 + random.randint(0, 28), G, 82 + random.randint(0, 14), random.choice(["regular"] * 4 + ["selfdefense"]))


# ======================= Баррикады =======================
def barricade(x1, z1, x2, z2, h=5, gate=None, outward='west'):
    """Мешки со снегом, шины, доски, полиэтилен, детали ёлки; снаружи — колья."""
    for x in range(min(x1, x2), max(x1, x2) + 1):
        for z in range(min(z1, z2), max(z1, z2) + 1):
            hh = h - (1 if random.random() < 0.3 else 0)
            for y in range(G, G + hh):
                r = random.random()
                st = (B("white_wool") if r < 0.22 else B("snow_block") if r < 0.34 else
                      B("black_concrete") if r < 0.5 else B("coal_block") if r < 0.56 else
                      B("spruce_slab", type="bottom", waterlogged="false") if r < 0.64 else B("spruce_planks") if r < 0.7 else
                      B("dark_oak_planks") if r < 0.77 else
                      B("light_gray_stained_glass") if r < 0.82 else B("packed_mud") if r < 0.9 else B("blue_wool"))
                S.set(x, y, z, st)
            if random.random() < 0.3: S.set(x, G + hh, z, B("snow", layers="2"))
    # колья наружу
    ox = {'west': -1, 'east': 1}.get(outward, 0); oz = {'north': -1, 'south': 1}.get(outward, 0)
    for x in range(min(x1, x2), max(x1, x2) + 1, 2):
        for z in range(min(z1, z2), max(z1, z2) + 1, 2):
            px, pz = (min(x1, x2) - 1 if ox < 0 else max(x1, x2) + 1 if ox > 0 else x), (min(z1, z2) - 1 if oz < 0 else max(z1, z2) + 1 if oz > 0 else z)
            if ox and z % 2 == 0 or oz and x % 2 == 0:
                S.fill(px, G, pz, px, G + 1, pz, B("spruce_fence", east="false", north="false", south="false", west="false", waterlogged="false") if random.random() < 0.5 else B("stripped_spruce_log", axis="y"))
    if gate:
        gx1, gz1, gx2, gz2 = gate
        S.fill(gx1, G, gz1, gx2, G + h, gz2, "#air")
        S.fill(gx1, G + h, gz1, gx2, G + h, gz2, B("spruce_planks"))


barricade(1, 61, 5, 101, 6, gate=(1, 81, 5, 85), outward='west')
barricade(W - 6, 61, W - 2, 101, 6, gate=(W - 6, 81, W - 2, 85), outward='east')
barricade(136, 166, 164, 169, 6, gate=(148, 166, 152, 169), outward='south')
flag_pole(3, 70, G + 6, 6, 'ua'); flag_pole(W - 4, 92, G + 6, 6, 'ua'); flag_pole(150, 167, G + 6, 6, 'eu')
sign(3, G + 3, 80, 'west', ["МАЙДАН", "Ласкаво", "просимо!"])
sign(W - 4, G + 3, 86, 'east', ["МАЙДАН", "Схід і Захід", "разом!"])
# плакаты на стенах
sign(140, G + 2, TU[3] + 1, 'south', ["Україна —", "це Європа!"])
sign(176, G + 2, TU[3] + 1, 'south', ["Разом —", "ми сила!"])
sign(47, G + 2, 55, 'south', ["Слава", "Україні!"])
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
    roles = {"regular": 0, "selfdefense": 1, "volunteer": 2, "trader": 3}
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
        d.ellipse([x * 4, z * 4, x * 4 + 3, z * 4 + 3], fill=(255, 40, 40) if r == "selfdefense" else (255, 255, 255) if r == "regular" else (40, 255, 60) if r == "volunteer" else (255, 200, 0))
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

