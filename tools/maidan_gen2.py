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
    S.fill(x, y, z, x, y + h, z, B("iron_bars", east="false", north="false", south="false", west="false", waterlogged="false"))
    S.set(x, y + h + 1, z, B("gold_block") if h > 6 else B("iron_bars", east="false", north="false", south="false", west="false", waterlogged="false"))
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
    S.fill(x, y + 1, z, x, y + 4, z, B("iron_bars", east="false", north="false", south="false", west="false", waterlogged="false"))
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


# ======================= Сталинский фасад (общий конструктор) =======================
def stalin_building(x1, z1, x2, z2, floors, fh=5, face='south', wall="smooth_sandstone", trim="sandstone",
                    tower=None, name=None, arcade=True):
    """Короб с фасадом в духе послевоенного Крещатика: цоколь, арки 1 этажа, пилястры, наличники, карниз, балюстрада."""
    top = G + floors * fh
    S.fill(x1, G, z1, x2, top, z2, "#air")
    S.walls(x1, G, z1, x2, top, z2, B(wall))
    for f in range(floors + 1):
        y = G - 1 + f * fh
        S.fill(x1 + 1, y, z1 + 1, x2 - 1, y, z2 - 1, B("spruce_planks") if f else B("polished_andesite"))
    S.fill(x1, top, z1, x2, top, z2, B("smooth_stone"))
    # цоколь из гранита
    S.walls(x1, G, z1, x2, G, z2, B("polished_granite"))
    fz = z2 if face == 'south' else z1
    out = 1 if face == 'south' else -1
    # фасад: пилястры через 4, окна 2 шириной, наличники и подоконники
    for f in range(floors):
        y0 = G + f * fh
        for x in range(x1 + 2, x2 - 1):
            k = (x - x1 - 2) % 4
            if k == 0:   # пилястра (выступает наружу)
                S.fill(x, y0, fz + out, x, y0 + fh - 1, fz + out, B("quartz_pillar", axis="y") if f >= 1 else B("polished_granite"))
            elif f == 0 and arcade:
                # витрины-арки первого этажа
                S.fill(x, y0 + 1, fz, x, y0 + fh - 2, fz, B("gray_stained_glass"))
            elif k in (1, 2) or (k == 3 and False):
                if f > 0 and k in (1, 2):
                    S.fill(x, y0 + 1, fz, x, y0 + 2, fz, B("glass"))
                    stairs(x, y0 + 3, fz + out, OPP[face], trim, "top")                   # сандрик
                    slab(x, y0, fz + out, "smooth_sandstone", "top")                     # подоконник
            if f > 0 and k == 3:
                S.set(x, y0 + 1, fz + out, B("sandstone_wall", east="none", north="none", south="none", west="none", up="true", waterlogged="false")) if f == 2 else None
        # межэтажный пояс
        if f in (1, floors - 1):
            for x in range(x1, x2 + 1):
                stairs(x, y0 - 1 + (fh if f == floors - 1 else 0), fz + out, OPP[face], trim, "top")
    # окна на торцах и задней стене
    for f in range(1, floors):
        y0 = G + f * fh
        for z in range(z1 + 2, z2 - 1, 3):
            S.fill(x1, y0 + 1, z, x1, y0 + 2, z, B("glass")); S.fill(x2, y0 + 1, z, x2, y0 + 2, z, B("glass"))
        bz = z1 if face == 'south' else z2
        for x in range(x1 + 2, x2 - 1, 3):
            S.fill(x, y0 + 1, bz, x, y0 + 2, bz, B("glass"))
    # карниз и балюстрада
    for x in range(x1 - 1, x2 + 2):
        stairs(x, top, fz + out, OPP[face], trim, "top")
        S.set(x, top + 1, fz + out, B("sandstone_wall", east="none", north="none", south="none", west="none", up="true", waterlogged="false") if x % 2 else B("smooth_sandstone_slab", type="bottom", waterlogged="false"))
    S.fill(x1 - 1, top + 1, fz + out, x1 - 1, top + 2, fz + out, B("smooth_sandstone"))
    S.fill(x2 + 1, top + 1, fz + out, x2 + 1, top + 2, fz + out, B("smooth_sandstone"))
    # лестница: широкий пролёт у задней стены (ступени по этажам)
    sx = x2 - 4
    for f in range(floors):
        y0 = G + f * fh
        zb = z1 + 1 if face == 'south' else z2 - fh
        for k in range(fh):
            zz = zb + k
            stairs(sx, y0 + k, zz, 'south' if face == 'south' else 'south', "stone_brick")
            stairs(sx + 1, y0 + k, zz, 'south', "stone_brick")
            S.fill(sx, y0 + k + 1, zz, sx + 1, y0 + k + 3, zz, "#air")
    # освещение
    for f in range(floors):
        yc = G + (f + 1) * fh - 2
        for x in range(x1 + 4, x2 - 2, 6):
            for z in range(z1 + 4, z2 - 2, 6):
                if S.is_air(x, yc, z): lantern(x, yc, z)
    if tower:
        tx, tz, th = tower
        S.fill(tx - 3, top, tz - 3, tx + 3, top + th, tz + 3, B(wall))
        for y in range(top + 2, top + th, 3):
            S.fill(tx - 3, y, tz - 1, tx + 3, y, tz + 1, B("glass")); S.fill(tx - 1, y, tz - 3, tx + 1, y, tz + 3, B("glass"))
        S.fill(tx - 4, top + th, tz - 4, tx + 4, top + th, tz + 4, B("smooth_sandstone_slab", type="bottom", waterlogged="false"))
        S.fill(tx - 2, top + th + 1, tz - 2, tx + 2, top + th + 4, tz + 2, B(wall))
        S.fill(tx - 1, top + th + 5, tz - 1, tx + 1, top + th + 7, tz + 1, B("quartz_block" if trim == "quartz" else trim))
        S.fill(tx, top + th + 8, tz, tx, top + th + 16, tz, B("iron_bars", east="false", north="false", south="false", west="false", waterlogged="false"))
        S.set(tx, top + th + 17, tz, B("gold_block"))
    return top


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


# ======================= Дом профсоюзов (модернизм 1980) =======================
TUx1, TUz1, TUx2, TUz2 = 110, 14, 208, 58
FH = 4
FLOORS = 8
top_tu = G + FLOORS * FH
S.fill(TUx1, G, TUz1, TUx2, top_tu, TUz2, "#air")
S.walls(TUx1, G, TUz1, TUx2, top_tu, TUz2, B("light_gray_concrete"))
for f in range(FLOORS + 1):
    y = G - 1 + f * FH
    S.fill(TUx1 + 1, y, TUz1 + 1, TUx2 - 1, y, TUz2 - 1, B("smooth_stone") if f else B("polished_andesite"))
S.fill(TUx1, top_tu, TUz1, TUx2, top_tu, TUz2, B("gray_concrete"))
# фасад: вертикальные рёбра через 3, тёмное стекло, горизонтальные пояса
for side_z, out in ((TUz2, 1), (TUz1, -1)):
    for x in range(TUx1, TUx2 + 1):
        if (x - TUx1) % 3 == 0:
            S.fill(x, G + 1, side_z + out, x, top_tu, side_z + out, B("white_concrete"))
        else:
            for f in range(FLOORS):
                y0 = G + f * FH
                S.fill(x, y0 + 1, side_z, x, y0 + 2, side_z, B("gray_stained_glass") if f > 0 else B("light_blue_stained_glass"))
for x in (TUx1, TUx2):
    for z in range(TUz1 + 2, TUz2 - 1):
        if (z - TUz1) % 3:
            for f in range(1, FLOORS):
                S.fill(x, G + f * FH + 1, z, x, G + f * FH + 2, z, B("gray_stained_glass"))
# вход с козырьком
for x in range(150, 166):
    S.fill(x, G + 3, TUz2 + 1, x, G + 3, TUz2 + 4, B("smooth_stone_slab", type="bottom", waterlogged="false"))
for x in (150, 165):
    S.fill(x, G, TUz2 + 4, x, G + 2, TUz2 + 4, B("polished_blackstone_wall", east="none", north="none", south="none", west="none", up="true", waterlogged="false"))
for x in range(152, 164, 3):
    door(x, G, TUz2, 'south', "dark_oak"); door(x + 1, G, TUz2, 'south', "dark_oak", "right")
sign(157, G + 2, TUz2 + 1, 'south', ["БУДИНОК", "ПРОФСПІЛОК", "Штаб", "Євромайдану"])
sign(161, G + 2, TUz2 + 1, 'south', ["Обігрів, поселення", "теплий одяг, чай", "кухня, інфоцентр", "агітація"])
# гигантский экран + часы на крыше (угол к Майдану)
S.fill(116, top_tu + 1, TUz2 - 2, 168, top_tu + 12, TUz2, B("black_concrete"))
S.fill(118, top_tu + 2, TUz2 + 1, 166, top_tu + 11, TUz2 + 1, B("cyan_stained_glass"))
for i, x0 in enumerate(range(124, 160, 9)):
    S.fill(x0, top_tu + 4, TUz2 + 1, x0 + 4, top_tu + 9, TUz2 + 1, B("white_stained_glass"))
    S.fill(x0 + 1, top_tu + 5, TUz2 + 1, x0 + 3, top_tu + 8, TUz2 + 1, B("cyan_stained_glass"))
S.fill(196, top_tu + 1, 40, 204, top_tu + 14, 48, B("light_gray_concrete"))   # башня с часами
S.fill(195, top_tu + 9, 43, 195, top_tu + 13, 45, B("white_concrete")); S.set(195, top_tu + 11, 44, B("black_concrete"))
S.fill(195, top_tu + 11, 45, 195, top_tu + 11, 45, B("black_concrete")); S.set(195, top_tu + 12, 44, B("black_concrete"))
flag_pole(140, TUz2 - 6, top_tu + 1, 8, 'ua'); flag_pole(180, TUz2 - 6, top_tu + 1, 8, 'eu')
flag_ua(126, G + 18, TUz2 + 2, 12, 8)

# внутренние стены: коридор z 34..38, комнаты по сторонам
for f in range(FLOORS):
    y = G + f * FH
    S.fill(TUx1 + 1, y, 33, TUx2 - 1, y + FH - 2, 33, B("white_concrete"))
    S.fill(TUx1 + 1, y, 39, TUx2 - 1, y + FH - 2, 39, B("white_concrete"))
    for x in range(TUx1 + 12, TUx2 - 4, 12):
        S.fill(x, y, TUz1 + 1, x, y + FH - 2, 32, B("white_concrete"))
        S.fill(x, y, 40, x, y + FH - 2, TUz2 - 1, B("white_concrete"))
    for x in range(TUx1 + 6, TUx2 - 4, 12):
        door(x, y, 33, 'north', "spruce"); door(x, y, 39, 'south', "spruce")
    for x in range(TUx1 + 3, TUx2 - 2, 8):
        lantern(x, y + 2, 36)
        if f >= 2 and random.random() < 0.6: carpet(x + 2, y, 36, random.choice(["gray", "brown", "green"]))
# лестницы (широкие марши) у обоих торцов в коридоре
for sx in (TUx1 + 2, TUx2 - 3):
    for f in range(FLOORS):
        y0 = G + f * FH
        for k in range(FH):
            stairs(sx, y0 + k, 34 + k, 'south', "stone_brick"); stairs(sx + 1, y0 + k, 34 + k, 'south', "stone_brick")
            S.fill(sx, y0 + k + 1, 34 + k, sx + 1, y0 + k + 3, 34 + k, "#air")
# 1 этаж: вестибюль с регистрацией волонтёров, кухня (котлы), столовая, медпункт
y = G
S.fill(TUx1 + 1, y, 40, TUx2 - 1, y + FH - 2, TUz2 - 1, "#air")       # вестибюль во всю длину фасада
for x in range(150, 166, 3):
    S.set(x, y, 50, B("spruce_planks")); S.set(x, y + 1, 50, B("white_carpet"))
sign(158, y + 2, 40, 'south', ["РЕЄСТРАЦІЯ", "ВОЛОНТЕРІВ", "Інфоцентр"])
spawn(152, y, 52, "volunteer"); spawn(160, y, 52, "volunteer"); spawn(170, y, 47, "regular")
kitchen_line(TUx1 + 1, TUx1 + 22, TUz1 + 1, y, 'south')
for x in range(TUx1 + 2, TUx1 + 22, 3):                                   # большие котлы на огне
    S.set(x, y, TUz1 + 4, B("campfire", lit="true", signal_fire="false", facing="north", waterlogged="false"))
dining_hall(TUx1 + 24, TUz1 + 1, TUx1 + 46, 32, y)
sign(TUx1 + 12, y + 2, 34, 'south', ["КУХНЯ", "Їдальня", "Гарячий чай"])
for i in range(3): spawn(TUx1 + 6 + i * 6, y, TUz1 + 6, "volunteer")
medical(TUx1 + 60, TUz1 + 1, TUx1 + 95, 32, y)
sign(TUx1 + 78, y + 2, 34, 'south', ["МЕДПУНКТ", "Медична служба", "Майдану"])
spawn(TUx1 + 70, y, 28, "volunteer"); spawn(TUx1 + 85, y, 28, "volunteer")
# 2 этаж: штаб, пресс-центр, переговорная, служба охраны
y = G + FH
hq_room(TUx1 + 1, TUz1 + 1, TUx1 + 35, 32, y)
sign(TUx1 + 18, y + 2, 34, 'south', ["ШТАБ", "національного", "спротиву"])
press_center(TUx1 + 37, TUz1 + 1, TUx1 + 71, 32, y)
sign(TUx1 + 54, y + 2, 34, 'south', ["ПРЕС-ЦЕНТР"])
negotiation_hall(TUx1 + 73, TUz1 + 1, TUx2 - 1, 32, y)
sign(TUx1 + 85, y + 2, 34, 'south', ["ЗАЛА", "ПЕРЕГОВОРІВ"])
office(TUx1 + 1, 40, TUx2 - 1, TUz2 - 1, y, "maidan_hq")
sign(TUx1 + 30, y + 2, 38, 'north', ["СЛУЖБА", "БЕЗПЕКИ", "Самооборона"])
for i in range(4): spawn(TUx1 + 10 + i * 20, y, 36, random.choice(["regular", "selfdefense"]))
# 3–6 этажи: ночлег (каремати, спальники) + склад тёплых вещей
for f in range(2, 6):
    y = G + f * FH
    dorm(TUx1 + 2, TUz1 + 2, TUx2 - 2, 31, y)
    dorm(TUx1 + 2, 41, TUx2 - 2, TUz2 - 2, y)
    for i in range(3): spawn(TUx1 + 15 + i * 30, y, 36, random.choice(["regular", "regular", "selfdefense"]))
sign(TUx1 + 40, G + 2 * FH + 2, 34, 'south', ["НОЧІВЛЯ", "Поверхи 3–6", "Тиша після 23:00"])
# 7 этаж: склады
y = G + 6 * FH
storage(TUx1 + 1, TUz1 + 1, TUx2 - 1, 32, y); storage(TUx1 + 1, 40, TUx2 - 1, TUz2 - 1, y)
sign(TUx1 + 40, y + 2, 34, 'south', ["СКЛАД", "Дрова, одяг,", "ліки, вода"])
# 8 этаж: техслужбы, генераторы, радиоузел
y = G + 7 * FH
for x in range(TUx1 + 4, TUx2 - 4, 6):
    S.set(x, y, TUz1 + 2, B("blast_furnace", facing="south", lit="true"))
    S.set(x + 1, y, TUz1 + 2, B("lever", face="floor", facing="south", powered="false"))
    S.set(x, y, TUz2 - 2, B("note_block", instrument="harp", note="0", powered="false"))
    S.set(x + 1, y, TUz2 - 2, B("redstone_lamp", lit="true"))
office(TUx1 + 40, 40, TUx1 + 70, TUz2 - 1, y, "maidan_hq")

# ======================= Головпоштамт (сталинский, с колоннадой) =======================
top_po = stalin_building(4, 18, 54, 56, 6, 5, 'south', "white_concrete", "quartz", tower=(29, 30, 10))
for x in range(8, 52, 4):
    S.fill(x, G, 58, x, G + 10, 58, B("quartz_pillar", axis="y"))
    S.set(x, G + 11, 58, B("chiseled_quartz_block"))
S.fill(6, G + 12, 57, 52, G + 12, 59, B("smooth_quartz"))
door(28, G, 56, 'south', "dark_oak"); door(29, G, 56, 'south', "dark_oak", "right")
sign(29, G + 3, 57, 'south', ["ГОЛОВПОШТАМТ"])
y = G
for x in range(8, 52, 5):
    desk(x, y, 46, 'south', "dark_oak")
    S.set(x, y, 48, B("lectern", facing="south", has_book="false", powered="false"))
for x in range(8, 50, 3): barrel(x, y, 20, "maidan_post")
chest(10, y, 30, 'east', "maidan_post"); chest(40, y, 30, 'west', "maidan_post")
for f in range(1, 6):
    office(5, 19, 30, 36, G + f * 5, "maidan_post" if f < 3 else "maidan_hotel")
    office(30, 19, 50, 36, G + f * 5, "maidan_hq")
    dorm(6, 40, 48, 54, G + f * 5) if f in (2, 3) else None
spawn(25, G, 40, "regular"); spawn(35, G + 5, 30, "regular")
flag_pole(29, 22, top_po + 1, 8, 'ua')

# ======================= «Сталинский дом» с башней (угол Крещатика) =======================
top_st = stalin_building(58, 22, 106, 60, 7, 5, 'south', "smooth_sandstone", "sandstone", tower=(100, 30, 12))
# магазины на 1 этаже: сувениры, кофейня
y = G
for x in range(60, 104, 8):
    for k in range(4):
        barrel(x + k, y, 56, "maidan_shop" if k % 2 else None)
    desk(x + 2, y, 52, 'south', "spruce")
door(82, y, 60, 'south', "spruce")
sign(83, y + 2, 61, 'south', ["КАВ'ЯРНЯ", "Сувеніри", "стрічки, прапори"])
for f in range(1, 7):
    y = G + f * 5
    for x0 in range(60, 100, 10):
        hotel_room(x0, 24, x0 + 8, 34, y, 'south')
    dorm(60, 40, 98, 56, y) if f in (1, 2) else office(60, 40, 98, 56, y, "maidan_hotel")
spawn(70, G, 50, "trader"); spawn(90, G + 5, 45, "regular")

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
        S.fill(x, G + 3, z, x, G + 19, z, B("iron_bars", east="false", north="false", south="false", west="false", waterlogged="false"))
S.fill(SX1, G + 19, SZ1, SX2, G + 19, SZ1, B("iron_bars", east="true", west="true", north="false", south="false", waterlogged="false"))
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
            S.set(x, G + y, z, B("iron_bars", east="false", north="false", south="false", west="false", waterlogged="false"))
        elif random.random() < 0.62:
            S.set(x, G + y, z, random.choice([B("blue_wool"), B("yellow_wool"), B("blue_wool"), B("yellow_wool"),
                                              B("white_wool"), B("red_wool"), B("black_wool"), B("white_concrete")]))
S.fill(YX, G + YH, YZ, YX, G + YH + 4, YZ, B("iron_bars", east="false", north="false", south="false", west="false", waterlogged="false"))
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
S.fill(LX + 1, G + 20, LZ, LX + 1, G + 23, LZ, B("iron_bars", east="false", north="false", south="false", west="false", waterlogged="false"))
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
                    S.set(x, base_y + y, z, B("iron_bars", east="false", north="false", south="false", west="false", waterlogged="false")
                          if (x - cx) % 4 == 0 or (z - cz) % 4 == 0 or y % 3 == 0 else B("glass"))
                elif d < r - 1:
                    S.set(x, base_y + y, z, "#air")


S.fill(103, FLOOR + 1, 140, 121, G - 1, 158, "#air")                       # атриум
dome(112, 149, 10, G)
for x in range(109, 116):
    for y in range(G + 11, G + 18):
        for z in range(146, 153):
            if (x - 112) ** 2 + (y - G - 14) ** 2 + (z - 149) ** 2 <= 9:
                S.set(x, y, z, B("light_blue_concrete") if (y + x) % 3 else B("lime_concrete"))
S.set(112, G + 10, 149, B("iron_bars", east="false", north="false", south="false", west="false", waterlogged="false"))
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

# ======================= Гостиница «Украина» (на холме) =======================
HX1, HX2, HZ1, HZ2 = 170, 220, 150, 174
TER = 4
S.fill(164, G, 144, W - 1, G + TER - 1, D - 1, B("stone_bricks"))
S.fill(164, G + TER - 1, 144, W - 1, G + TER - 1, D - 1, B("polished_andesite"))
for k in range(TER):
    S.fill(186, G + k, 143 - (TER - 1 - k), 202, G + k, 143 - (TER - 1 - k), B("stone_brick_stairs", facing="south", half="bottom", shape="straight", waterlogged="false"))
H0 = G + TER
HFL, HFH = 14, 4
htop = H0 + HFL * HFH
S.fill(HX1, H0, HZ1, HX2, htop, HZ2, "#air")
S.walls(HX1, H0, HZ1, HX2, htop, HZ2, B("smooth_sandstone"))
for f in range(HFL + 1):
    yy = H0 - 1 + f * HFH
    S.fill(HX1 + 1, yy, HZ1 + 1, HX2 - 1, yy, HZ2 - 1, B("spruce_planks") if f else B("polished_andesite"))
S.fill(HX1, htop, HZ1, HX2, htop, HZ2, B("smooth_stone"))
for f in range(HFL):
    y0 = H0 + f * HFH + 1
    for x in range(HX1 + 1, HX2):
        if (x - HX1) % 3 == 0:
            S.fill(x, y0 - 1, HZ1 - 1, x, y0 + 2, HZ1 - 1, B("sandstone_wall", east="none", north="none", south="none", west="none", up="true", waterlogged="false"))
        else:
            S.fill(x, y0, HZ1, x, y0 + 1, HZ1, B("glass")); S.fill(x, y0, HZ2, x, y0 + 1, HZ2, B("glass"))
            stairs(x, y0 + 2, HZ1 - 1, 'south', "sandstone", "top")
for x in range(HX1 - 1, HX2 + 2):
    stairs(x, htop, HZ1 - 1, 'south', "sandstone", "top")
    S.set(x, htop + 1, HZ1 - 1, B("sandstone_wall", east="none", north="none", south="none", west="none", up="true", waterlogged="false") if x % 2 else B("smooth_sandstone_slab", type="bottom", waterlogged="false"))
# центральная башня со шпилем
S.fill(188, htop, 157, 202, htop + 9, 168, B("smooth_sandstone"))
for x in range(189, 202, 2): S.fill(x, htop + 2, 156, x, htop + 7, 156, B("glass"))
S.fill(191, htop + 10, 159, 199, htop + 14, 166, B("cut_sandstone"))
S.fill(193, htop + 15, 161, 197, htop + 18, 164, B("chiseled_sandstone"))
S.fill(195, htop + 19, 162, 195, htop + 30, 162, B("iron_bars", east="false", north="false", south="false", west="false", waterlogged="false"))
S.set(195, htop + 31, 162, B("gold_block"))
sign(195, H0 + 3, HZ1 - 1, 'north', ["ГОТЕЛЬ", "«УКРАЇНА»"])
for x in range(192, 199, 2): door(x, H0, HZ1, 'north', "dark_oak")
# лобби (госпиталь/пресс-зона), ресепшн
for x in range(174, 216, 6):
    S.set(x, H0, 158, B("red_wool")); S.set(x + 1, H0, 158, B("red_wool"))
    stairs(x, H0, 159, 'north', "dark_oak"); stairs(x + 1, H0, 159, 'north', "dark_oak")
    table(x + 3, H0, 163)
for x in range(190, 201): stairs(x, H0, 168, 'south', "dark_oak", "top")
S.set(195, H0 + 1, 168, B("lectern", facing="north", has_book="false", powered="false"))
chest(197, H0, 171, 'north', "maidan_hotel")
sign(195, H0 + 2, 173, 'north', ["Рецепція", "Прес-зона", "Майдану"])
spawn(185, H0, 165, "regular"); spawn(205, H0, 165, "volunteer")
for f in range(1, HFL):
    yy = H0 + f * HFH
    S.fill(HX1 + 1, yy, 160, HX2 - 1, yy + HFH - 2, 160, B("smooth_sandstone"))
    S.fill(HX1 + 1, yy, 165, HX2 - 1, yy + HFH - 2, 165, B("smooth_sandstone"))
    for x in range(HX1 + 4, HX2 - 6, 7):
        S.fill(x + 6, yy, HZ1 + 1, x + 6, yy + HFH - 2, 159, B("smooth_sandstone"))
        S.fill(x + 6, yy, 166, x + 6, yy + HFH - 2, HZ2 - 1, B("smooth_sandstone"))
        door(x + 3, yy, 160, 'north'); door(x + 3, yy, 165, 'south')
        hotel_room(x, HZ1, x + 6, 160, yy, 'north')
        hotel_room(x, 165, x + 6, HZ2, yy, 'south')
    for x in range(HX1 + 4, HX2 - 2, 6):
        carpet(x, yy, 162, "red"); carpet(x + 1, yy, 162, "red"); lantern(x, yy + 2, 162)
for sx in (HX1 + 1, HX2 - 2):
    for f in range(HFL):
        y0 = H0 + f * HFH
        for k in range(HFH):
            stairs(sx, y0 + k, 161 + k, 'south', "stone_brick")
            S.fill(sx, y0 + k + 1, 161 + k, sx, y0 + k + 3, 161 + k, "#air")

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
                      B("iron_bars", east="true", west="true", north="false", south="false", waterlogged="false") if r < 0.77 else
                      B("light_gray_stained_glass") if r < 0.82 else B("packed_mud") if r < 0.9 else B("blue_wool"))
                S.set(x, y, z, st)
            if random.random() < 0.3: S.set(x, G + hh, z, B("snow", layers="2"))
    # колья наружу
    ox = {'west': -1, 'east': 1}.get(outward, 0); oz = {'north': -1, 'south': 1}.get(outward, 0)
    for x in range(min(x1, x2), max(x1, x2) + 1, 2):
        for z in range(min(z1, z2), max(z1, z2) + 1, 2):
            px, pz = (min(x1, x2) - 1 if ox < 0 else max(x1, x2) + 1 if ox > 0 else x), (min(z1, z2) - 1 if oz < 0 else max(z1, z2) + 1 if oz > 0 else z)
            if ox and z % 2 == 0 or oz and x % 2 == 0:
                S.fill(px, G, pz, px, G + 1, pz, B("spruce_fence", east="false", north="false", south="false", west="false", waterlogged="false") if random.random() < 0.5 else B("iron_bars", east="false", north="false", south="false", west="false", waterlogged="false"))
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
sign(140, G + 2, TUz2 + 1, 'south', ["Україна —", "це Європа!"])
sign(176, G + 2, TUz2 + 1, 'south', ["Разом —", "ми сила!"])
sign(46, G + 2, 57, 'south', ["Слава", "Україні!"])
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
