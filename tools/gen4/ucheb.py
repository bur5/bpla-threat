"""Учебный центр ТЦК («учебка») — отдельное измерение, плоская земля, лес вокруг.
Оси шаблона: x — восток, z — юг, y — вверх; G — уровень земли (верх газона = G-1).
Состав: двойной забор с колючей проволокой и вышками, КПП со шлюзом и ВЛК, три казармы, штаб со складом шкафчиков,
столовая, плац с трибуной и флагштоком, смуга перешкод, стрельбище, спортзал, спортплощадка, збройова кімната (охрана),
гауптвахта, автопарк с ремзоной (ножницы), курилка, котельня с трубой, водонапорная башня, пожарный водоём с каналом
к реке (подводный лаз), 4 возможных слабых места в заборе.
Метки для мода (позиции, зоны, маршруты) пишутся в training_camp.json."""
import os, sys, json, math, random
os.environ["BPLA_SCENE"] = "ucheb"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core import *
from furniture import *

random.seed(1991)
assert W == 300 and G == 10

# ---------------------------------------------------------------- геометрия
OUT = (30, 26, 269, 213)          # внешний забор x1,z1,x2,z2
INN = (34, 30, 265, 209)          # внутренний забор
CLR = (12, 8, 284, 238)           # вырубка (выше земли — воздух: лес срезается)
YARD = (136, 213, 176, 228)       # шлюз КПП: внешний забор обходит двор с юга
GATE_X = (146, 153)               # ворота (внутренние z=209 и внешние z=228)
RIVER_X = 291                     # ось реки

M = {                             # метки для мода
    "ground": G, "size": [W, H, D], "outer": list(OUT), "inner": list(INN), "yard": list(YARD),
    "escape_margin": 16, "gates": {}, "weak": [], "towers": [], "lights": [], "posts": [], "patrol": [],
    "zones": {}, "spots": {}, "beds": [], "formation": [], "range_lanes": [], "obstacle": [], "bus": {},
}
ZONE = M["zones"]


def zone(name, x1, z1, x2, z2, y1=None, y2=None, restricted=True):
    ZONE.setdefault(name, []).append([min(x1, x2), y1 if y1 is not None else G - 3, min(z1, z2), max(x1, x2),
                                      y2 if y2 is not None else G + 30, max(z1, z2), 1 if restricted else 0])


def spot(name, x, y, z, yaw=0):
    M["spots"][name] = [x, y, z, yaw]


def noise(x, z, s=0):
    return noise2(x, z, s)


def asphalt(x1, z1, x2, z2, y=G - 1, worn=True):
    for x in range(min(x1, x2), max(x1, x2) + 1):
        for z in range(min(z1, z2), max(z1, z2) + 1):
            n = noise(x * 1.7, z * 1.7, 11)
            st = "gray_concrete"
            if worn and n > 0.78: st = "cyan_terracotta"            # латки
            elif worn and n < 0.17: st = "light_gray_concrete_powder" if random.random() < 0.3 else "gray_concrete_powder"
            S.set(x, y, z, B(st))


def curb(x1, z1, x2, z2, y=G - 1):
    """Побелённый бордюр (по-армейски): белый с серыми вставками."""
    pts = []
    if z1 == z2: pts = [(x, z1) for x in range(min(x1, x2), max(x1, x2) + 1)]
    else: pts = [(x1, z) for z in range(min(z1, z2), max(z1, z2) + 1)]
    for i, (x, z) in enumerate(pts):
        S.set(x, y, z, B("white_concrete" if (i // 2) % 2 == 0 else "smooth_stone"))
        S.set(x, y + 1, z, B("smooth_stone_slab", type="bottom", waterlogged="false") if (i // 2) % 2 == 0 else B("white_concrete"))


def _curb_cell(x, z, i):
    v = S.get(x, G - 1, z) or "#keep"
    if not (v == "#keep" or "grass_block" in v or "dirt" in v or "podzol" in v): return
    if not S.is_air(x, G, z): return
    S.set(x, G - 1, z, B("white_concrete") if (i // 2) % 2 == 0 else B("black_concrete"))     # побелённый бордюр «зеброй»


def road(x1, z1, x2, z2, curbs=True):
    asphalt(x1, z1, x2, z2)
    if not curbs: return
    if x2 - x1 > z2 - z1:      # вдоль x
        for i, x in enumerate(range(x1, x2 + 1)):
            for z in (z1 - 1, z2 + 1): _curb_cell(x, z, i)
    else:
        for i, z in enumerate(range(z1, z2 + 1)):
            for x in (x1 - 1, x2 + 1): _curb_cell(x, z, i)


def lawn(x1, z1, x2, z2):
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            if (S.get(x, G - 1, z) or "#keep") != "#keep": continue
            r = random.random()
            S.set(x, G - 1, z, B("grass_block", snowy="false"))
            if S.is_air(x, G, z):
                if r < 0.05: S.set(x, G, z, B("short_grass"))
                elif r < 0.058: S.set(x, G, z, B(random.choice(["dandelion", "white_tulip", "oxeye_daisy"])))


# ---------------------------------------------------------------- земля и вырубка
def terrain():
    x1, z1, x2, z2 = CLR
    S.fill(x1, G, z1, x2, H - 1, z2, "#air")
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            S.set(x, G - 1, z, B("grass_block", snowy="false"))
            n = noise(x * 2.3, z * 2.3, 3)
            if n > 0.9: S.set(x, G - 1, z, B("coarse_dirt"))
            elif n < 0.08: S.set(x, G - 1, z, B("podzol", snowy="false"))
    # пни на краю вырубки
    for _ in range(70):
        x = random.randint(x1, x2); z = random.randint(z1, z2)
        inside = OUT[0] - 4 <= x <= OUT[2] + 4 and OUT[1] - 4 <= z <= YARD[3] + 4
        if inside or RIVER_X - 8 < x < RIVER_X + 8: continue
        S.set(x, G, z, B(random.choice(["oak_log", "spruce_log", "birch_log"]), axis="y"))
        if random.random() < 0.4: S.set(x, G + 1, z, B("moss_carpet"))


def river():
    """Река вдоль восточного края (вне забора); на юге уходит в старицу."""
    for z in range(0, D):
        cx = RIVER_X + int(round(2.5 * math.sin(z / 23.0) + 1.2 * math.sin(z / 9.0)))
        for dx in range(-7, 8):
            x = cx + dx
            if not (0 <= x < W): continue
            a = abs(dx)
            if a <= 4:
                depth = 3 if a <= 2 else 2
                for y in range(G - depth, G):
                    S.set(x, y, z, B("water", level="0"))
                S.set(x, G - depth - 1, z, B(random.choice(["gravel", "sand", "clay", "gravel", "dirt"])))
                for y in range(G, G + 4): S.set(x, y, z, "#air")
                if a <= 1 and random.random() < 0.015: S.set(x, G, z, B("lily_pad"))
            elif a <= 6:
                S.set(x, G - 1, z, B(random.choice(["sand", "gravel", "mud", "grass_block", "coarse_dirt"])) if a == 5 else B("grass_block", snowy="false"))
                for y in range(G, G + 4): S.set(x, y, z, "#air")
                if a == 5 and random.random() < 0.18:
                    for k in range(random.randint(1, 3)): S.set(x, G + k, z, B("sugar_cane", age="0"))
    M["river"] = {"x": RIVER_X, "w": 9}


# ---------------------------------------------------------------- забор
def bars(x, y, z, axis, copper=False):
    name = "exposed_copper_bars" if copper else "iron_bars"
    if axis == 'x': S.set(x, y, z, B(name, east="true", west="true", north="false", south="false", waterlogged="false"))
    else: S.set(x, y, z, B(name, east="false", west="false", north="true", south="true", waterlogged="false"))


def fence_line(x1, z1, x2, z2, height=3, wire=True, skip=()):
    """Забор: бетонные столбы через 3 блока, решётка, сверху — колючая проволока (цепь + «спираль» из паутины)."""
    axis = 'x' if z1 == z2 else 'z'
    pts = [(x, z1) for x in range(min(x1, x2), max(x1, x2) + 1)] if axis == 'x' else [(x1, z) for z in range(min(z1, z2), max(z1, z2) + 1)]
    for i, (x, z) in enumerate(pts):
        if (x, z) in skip: continue
        post = i % 4 == 0 or i == len(pts) - 1
        S.set(x, G - 1, z, B("gravel"))
        if post:
            for y in range(G, G + height + 1): S.set(x, y, z, B("smooth_stone") if y < G + height else B("stone_brick_wall", up="true", north="none", south="none", east="none", west="none", waterlogged="false"))
        else:
            for y in range(G, G + height): bars(x, y, z, axis)
            if wire:
                S.set(x, G + height, z, B("cobweb") if (i % 4) == 2 else B("iron_chain", axis=axis, waterlogged="false"))


def tower(cx, cz, idx):
    """Вышка: четыре опоры, лестница, кабина с окнами и прожектором."""
    yP = G + 9
    for (dx, dz) in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        for y in range(G, yP): S.set(cx + dx, y, cz + dz, B("dark_oak_log", axis="y"))
    for y in range(G + 2, yP, 3):
        for d in (-1, 0, 1):
            S.set(cx + d, y, cz - 1, B("dark_oak_fence", east="true", west="true", north="false", south="false", waterlogged="false")) if d == 0 else None
    for y in range(G, yP): S.set(cx, y, cz + 1, B("ladder", facing="north", waterlogged="false")) if False else None
    # лестница по южной стороне центральной стойки
    for y in range(G, yP + 1): S.set(cx, y, cz, B("ladder", facing="south", waterlogged="false"))
    S.set(cx, yP, cz, B("spruce_trapdoor", facing="south", half="top", open="false", powered="false", waterlogged="false"))
    for x in range(cx - 2, cx + 3):
        for z in range(cz - 2, cz + 3):
            if (x, z) != (cx, cz): S.set(x, yP, z, B("spruce_planks"))
    for x in range(cx - 2, cx + 3):
        for z in range(cz - 2, cz + 3):
            edge = abs(x - cx) == 2 or abs(z - cz) == 2
            if not edge: continue
            corner = abs(x - cx) == 2 and abs(z - cz) == 2
            S.set(x, yP + 1, z, B("dark_oak_log", axis="y") if corner else B("spruce_planks"))
            S.set(x, yP + 2, z, B("dark_oak_log", axis="y") if corner else pane(None, 'x' if abs(z - cz) == 2 else 'z'))
            S.set(x, yP + 3, z, B("dark_oak_log", axis="y") if corner else pane(None, 'x' if abs(z - cz) == 2 else 'z'))
    for x in range(cx - 3, cx + 4):
        for z in range(cz - 3, cz + 4):
            S.set(x, yP + 4, z, B("dark_oak_slab", type="bottom", waterlogged="false") if abs(x - cx) == 3 or abs(z - cz) == 3 else B("dark_oak_planks"))
    S.set(cx, yP + 5, cz, B("lightning_rod", facing="up", powered="false", waterlogged="false"))
    # прожектор на углу кабины, обращён внутрь лагеря
    ccx, ccz = (OUT[0] + OUT[2]) // 2, (OUT[1] + OUT[3]) // 2
    sx = cx + (1 if ccx > cx else -1); sz = cz + (1 if ccz > cz else -1)
    S.set(sx, yP + 1, sz, B("redstone_lamp", lit="true"))
    S.set(sx, yP + 2, sz, B("iron_trapdoor", facing="north", half="bottom", open="false", powered="false", waterlogged="false"))
    S.set(cx, yP + 3, cz, B("lantern", hanging="true", waterlogged="false"))
    spawn(cx + (1 if ccx > cx else -1), yP + 1, cz, "tower")
    M["towers"].append([cx, yP + 1, cz])
    M["lights"].append([sx, yP + 1, sz])


def fences():
    ox1, oz1, ox2, oz2 = OUT
    ix1, iz1, ix2, iz2 = INN
    yx1, yz1, yx2, yz2 = YARD
    gx1, gx2 = GATE_X
    # внутренний забор (ворота КПП и стены здания КПП — пропуск)
    skip_in = {(x, iz2) for x in range(gx1, gx2 + 1)} | {(x, iz2) for x in range(156, 173)}
    fence_line(ix1, iz1, ix2, iz1); fence_line(ix1, iz2, ix2, iz2, skip=skip_in)
    fence_line(ix1, iz1, ix1, iz2); fence_line(ix2, iz1, ix2, iz2)
    # внешний: по периметру, с юга — вокруг двора КПП
    skip_out = {(x, oz2) for x in range(yx1 + 1, yx2)}
    fence_line(ox1, oz1, ox2, oz1); fence_line(ox1, oz1, ox1, oz2); fence_line(ox2, oz1, ox2, oz2)
    fence_line(ox1, oz2, ox2, oz2, skip=skip_out)
    fence_line(yx1, oz2, yx1, yz2); fence_line(yx2, oz2, yx2, yz2)
    fence_line(yx1, yz2, yx2, yz2, skip={(x, yz2) for x in range(gx1, gx2 + 1)})
    # полоса между заборами: укатанный гравий, местами витки «спирали» на земле
    for x in range(ox1 + 1, ox2):
        for z in range(oz1 + 1, oz2):
            if ix1 <= x <= ix2 and iz1 <= z <= iz2: continue
            S.set(x, G - 1, z, B("gravel" if noise(x, z, 7) > 0.35 else "coarse_dirt"))
            if random.random() < 0.035 and S.is_air(x, G, z): S.set(x, G, z, B("cobweb"))
    # ворота: решётки, которые мод убирает при проезде буса (метки)
    M["gates"]["inner"] = [[x, y, iz2] for x in range(gx1, gx2 + 1) for y in range(G, G + 3)]
    M["gates"]["outer"] = [[x, y, yz2] for x in range(gx1, gx2 + 1) for y in range(G, G + 3)]
    for g in ("inner", "outer"):
        for (x, y, z) in M["gates"][g]:
            S.set(x, y, z, B("iron_bars", east="true", west="true", north="false", south="false", waterlogged="false"))
        z = M["gates"][g][0][2]
        for x in (gx1 - 1, gx2 + 1):
            for y in range(G, G + 4): S.set(x, y, z, B("polished_andesite"))
            S.set(x, G + 4, z, B("redstone_lamp", lit="true")) if g == "outer" else S.set(x, G + 4, z, B("polished_andesite_slab", type="bottom", waterlogged="false"))
        # над воротами: перекладина и табличка
        for x in range(gx1 - 1, gx2 + 2): S.set(x, G + 4, z, B("polished_andesite_slab", type="bottom", waterlogged="false"))
    sign(gx1 + 3, G + 3, yz2 + 1, "south", ["НАВЧАЛЬНИЙ", "ЦЕНТР", "в/ч А-0000", ""], "dark_oak") if False else None
    # шлагбаум перед внешними воротами
    for x in range(gx1 - 1, gx2 + 1): S.set(x, G + 1, yz2 + 3, B("white_concrete") if (x // 2) % 2 else B("red_concrete")) if False else None
    # вышки
    pts = [(ox1 + 2, oz1 + 2), (ox2 - 2, oz1 + 2), (ox1 + 2, oz2 - 2), (ox2 - 2, oz2 - 2),
           ((ox1 + ox2) // 2, oz1 + 2), (ox1 + 2, (oz1 + oz2) // 2), (ox2 - 2, (oz1 + oz2) // 2)]
    for i, (x, z) in enumerate(pts): tower(x, z, i)
    zone("strip", ox1, oz1, ix1, oz2); zone("strip", ix2, oz1, ox2, oz2); zone("strip", ox1, oz1, ox2, iz1); zone("strip", ox1, iz2, ox2, oz2)
    # маршрут патруля по полосе
    M["patrol"].append([[ox1 + 2, G, oz1 + 6], [ox1 + 2, G, oz2 - 6], [ox2 - 2, G, oz2 - 6], [ox2 - 2, G, oz1 + 6]])


def weak_spots():
    """Четыре кандидата в «слабое место»: в каждом прибытии мод выбирает одно и делает его заметным
    (рыжие медные прутья, провисшая проволока, протоптанная трава) — тут их положения и подсказки."""
    ox1, oz1, ox2, oz2 = OUT
    ix1, iz1, ix2, iz2 = INN
    cands = [
        ("garage", 'z', ix1, ox1, 188, "за гаражем паркан іржавий,|вночі там ніхто не ходить"),
        ("barracks", 'x', iz1, oz1, 66, "за першою казармою|сітка ледь тримається"),
        ("boiler", 'x', iz2, oz2, 188, "біля котельні паркан|старий, прутки гнилі"),
        ("guardhouse", 'z', ix2, ox2, 150, "за гауптвахтою|можна пролізти"),
    ]
    for name, axis, inner, outer, c, hint in cands:
        cells = []
        for k in (-1, 0, 1):
            for line in (inner, outer):
                x, z = (line, c + k) if axis == 'z' else (c + k, line)
                # столбы не попадают в слабое место — сдвигаем решётку
                for y in range(G, G + 3):
                    bars(x, y, z, 'z' if axis == 'z' else 'x')
                    cells.append([x, y, z])
                S.set(x, G + 3, z, B("iron_chain", axis=axis, waterlogged="false"))
        # подходы (протоптанная трава) — внутри лагеря и в полосе
        trail = []
        for k in (-1, 0, 1):
            for t in range(1, 5):
                if axis == 'z':
                    trail.append([inner + t, G - 1, c + k]); trail.append([inner - t if inner - t > outer else outer + 1, G - 1, c + k])
                else:
                    trail.append([c + k, G - 1, inner + (t if inner == iz1 else -t)])
        wire = [[c + k, G + 3, l] if axis == 'x' else [l, G + 3, c + k] for k in (-1, 0, 1) for l in (inner, outer)]
        M["weak"].append({"name": name, "axis": axis, "bars": cells, "trail": trail, "wire": wire, "hint": hint.split("|")})


def culvert():
    """Пожарный водоём у восточного забора и канал под обоими заборами к реке.
    В решётках водопропуска внизу (под водой) не хватает одного прутка — лаз."""
    px1, pz1, px2, pz2 = 232, 172, 252, 192
    for x in range(px1, px2 + 1):
        for z in range(pz1, pz2 + 1):
            e = min(x - px1, px2 - x, z - pz1, pz2 - z)
            if e == 0:
                S.set(x, G - 1, z, B("stone_bricks")); S.set(x, G, z, B("stone_brick_slab", type="bottom", waterlogged="false"))
            else:
                for y in range(G - 4, G): S.set(x, y, z, B("water", level="0"))
                S.set(x, G - 5, z, B(random.choice(["mud", "clay", "gravel"])))
                if random.random() < 0.02: S.set(x, G, z, B("lily_pad"))
    for x in range(px1 + 1, px2):
        for z in (pz1, pz2):
            if x % 3 == 0: S.set(x, G + 1, z, B("iron_chain", axis="y", waterlogged="false")) if False else None
    post_sign(px1 - 1, G, pz1 + 3, 4, ["ПОЖЕЖНА", "ВОДОЙМА", "КУПАТИСЯ", "ЗАБОРОНЕНО"])
    # канал к реке
    cz1, cz2 = 181, 183
    gaps = {}
    for x in range(px2, RIVER_X):
        for z in range(cz1, cz2 + 1):
            for y in range(G - 3, G): S.set(x, y, z, B("water", level="0"))
            S.set(x, G - 4, z, B("stone_bricks"))
            for y in range(G, G + 4):
                if (S.get(x, y, z) or "").startswith("minecraft:iron_bars") or "chain" in (S.get(x, y, z) or "") or "cobweb" in (S.get(x, y, z) or ""): continue
                S.set(x, y, z, "#air")
        for z in (cz1 - 1, cz2 + 1):
            S.set(x, G - 1, z, B("stone_bricks")); S.set(x, G - 2, z, B("stone_bricks")); S.set(x, G - 3, z, B("stone_bricks"))
    # водопропуски: бетонная рама, решётка на всю высоту воды, сверху мостик патруля
    for gx, gap_z in ((INN[2], 182), (OUT[2], 181)):
        for z in range(cz1 - 1, cz2 + 2):
            S.set(gx, G, z, B("smooth_stone"))
        for z in range(cz1, cz2 + 1):
            for y in range(G - 3, G):
                if not (y == G - 3 and z == gap_z): bars(gx, y, z, 'z')
                else: S.set(gx, y, z, B("water", level="0"))
        for xx in (gx - 1, gx + 1):
            for z in range(cz1, cz2 + 1): S.set(xx, G, z, B("smooth_stone_slab", type="top", waterlogged="true"))
        gaps[str(gx)] = [gx, G - 3, gap_z]
        # забор над мостиком продолжается
        for z in range(cz1 - 1, cz2 + 2):
            for y in range(G + 1, G + 4): bars(gx, y, z, 'z')
    M["culvert"] = {"gaps": list(gaps.values())}
    zone("pond", px1, pz1, px2 + 2, pz2, restricted=False)


# ---------------------------------------------------------------- основа
def roads():
    ix1, iz1, ix2, iz2 = INN
    gx1, gx2 = GATE_X
    road(gx1, YARD[1] + 1, gx2, D - 1, curbs=False)                  # дорога от ворот на юг, в лес
    for x in range(gx1 - 1, gx2 + 2):
        for z in range(YARD[3] + 1, D):
            if x in (gx1 - 1, gx2 + 1): S.set(x, G - 1, z, B("coarse_dirt"))
    for z in range(YARD[3] + 1, D):
        if z % 4 < 2: S.set((gx1 + gx2) // 2, G - 1, z, B("white_concrete"))
    road(YARD[0] + 1, YARD[1] + 1, YARD[2] - 1, YARD[3] - 1, curbs=False)       # двор КПП
    road(gx1, 168, gx2, iz2, curbs=True)                              # от ворот к плацу
    road(40, 63, 256, 68)                                             # вдоль казарм
    road(40, 106, 256, 111)
    road(40, 166, 256, 171)
    road(196, 68, 201, 166)                                           # продольная к штабу/столовой
    road(116, 111, 121, 166)                                          # к стрельбищу
    road(98, 171, 103, 200)                                           # к гаражу
    for (x1, z1, x2, z2) in ((42, 59, 86, 62), (94, 59, 138, 62), (146, 59, 190, 62)):
        asphalt(x1 + 18, z1, x2 - 18, z2)                              # площадки у входов в казармы


def lamp_post(x, z, face='south', lit=True):
    for y in range(G, G + 5): S.set(x, y, z, B("polished_deepslate_wall", up="true", north="none", south="none", east="none", west="none", waterlogged="false") if y < G + 4 else B("polished_deepslate"))
    dx, dz = FACES[face]
    S.set(x + dx, G + 4, z + dz, B("polished_deepslate_slab", type="top", waterlogged="false"))
    S.set(x + dx, G + 3, z + dz, B("lantern", hanging="true", waterlogged="false") if lit else B("chain", axis="y") if False else B("lantern", hanging="true", waterlogged="false"))


def lamps():
    for x in range(44, 256, 14):
        for z, f in ((62, 'south'), (112, 'north'), (165, 'south')):
            if S.is_air(x, G, z) and S.is_air(x, G + 4, z): lamp_post(x, z, f)
    for z in range(120, 166, 14):
        if S.is_air(195, G, z): lamp_post(195, z, 'east')
    for z in range(172, 208, 9):
        if S.is_air(145, G, z): lamp_post(145, z, 'east')


def army_tree(x, z, h=None):
    """Дерево «по-армейски»: низ ствола побелён (берёзовая кора без коры = белый), крона — шаром/тополем."""
    h = h or random.randint(5, 7)
    if not all(S.is_air(x, G + k, z) for k in range(h + 3)): return False
    for k in range(h):
        S.set(x, G + k, z, B("stripped_birch_log", axis="y") if k < 2 else B("oak_log", axis="y"))
    poplar = random.random() < 0.45
    leaves = B("oak_leaves", distance="1", persistent="true", waterlogged="false")
    top = G + h
    if poplar:
        for y in range(top - 3, top + 4):
            r = 1 if y < top + 2 else 0
            for dx in range(-r, r + 1):
                for dz in range(-r, r + 1):
                    if (dx, dz) != (0, 0) or y >= top:
                        if S.is_air(x + dx, y, z + dz): S.set(x + dx, y, z + dz, leaves)
    else:
        for y in range(top - 2, top + 3):
            r = 2 if top - 1 <= y <= top else 1
            for dx in range(-r, r + 1):
                for dz in range(-r, r + 1):
                    if abs(dx) == 2 and abs(dz) == 2: continue
                    if (dx, dz) == (0, 0) and y < top: continue
                    if random.random() < 0.08: continue
                    if S.is_air(x + dx, y, z + dz): S.set(x + dx, y, z + dz, leaves)
    # побелённый бордюр-кружок вокруг ствола
    for (dx, dz) in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        v = S.get(x + dx, G - 1, z + dz) or ""
        if "grass" in v or v == "#keep": S.set(x + dx, G - 1, z + dz, B("coarse_dirt"))
    return True


def trees():
    """Аллеи вдоль дорог: побелённые стволы, тополя и липы; кусты у зданий."""
    for x in range(46, 252, 9):
        for z in (70, 104, 164):
            if random.random() < 0.85: army_tree(x + random.randint(-1, 1), z)
    for z in range(76, 162, 9):
        army_tree(203, z)
        army_tree(114, z) if random.random() < 0.7 else None
    # кусты-«живая изгородь» у штаба и столовой
    for x in range(204, 247, 2):
        for z in (64,):
            if S.is_air(x, G, z): S.set(x, G, z, B("oak_leaves", distance="1", persistent="true", waterlogged="false"))


def sandbags(x, z, face, w=5):
    """Огневая точка из мешков с песком (полукругом), маскировочная сетка сверху."""
    dx, dz = FACES[face]
    ux, uz = (1, 0) if face in ('north', 'south') else (0, 1)
    for i in range(-w // 2, w // 2 + 1):
        for h in (0, 1):
            px, pz = x + ux * i + dx * 2, z + uz * i + dz * 2
            if abs(i) == w // 2: px, pz = px - dx, pz - dz
            S.set(px, G + h, pz, B("mud_brick_slab", type="bottom", waterlogged="false") if h == 1 else B("packed_mud"))
    for i in range(-w // 2 - 1, w // 2 + 2):
        for k in range(-1, 3):
            px, pz = x + ux * i + dx * k, z + uz * i + dz * k
            n = noise2(px * 2.3, pz * 2.3, 17)
            if S.is_air(px, G + 3, pz): S.set(px, G + 3, pz, B("green_carpet" if n > 0.5 else "brown_carpet" if n > 0.25 else "black_carpet"))
    for (i, k) in ((-w // 2 - 1, -1), (w // 2 + 1, -1), (-w // 2 - 1, 2), (w // 2 + 1, 2)):
        for y in range(G, G + 3): S.set(x + ux * i + dx * k, y, z + uz * i + dz * k, B("spruce_fence", east="false", west="false", north="false", south="false", waterlogged="false"))


# ---------------------------------------------------------------- здания
import interior as _I
_I.MAP['canteen'] = 'T10'
import ucheb_rooms as R
import ucheb_bld as BL
from arch import parquet, wall_line, Room, furnish
from furniture import ceiling_light


def door_to_iron(rooms, kind):
    """Двери камер — железные (без рычага не открыть)."""
    for f, r in rooms:
        if r.kind != kind: continue
        z = r.z1 - 1 if r.door_side == 'north' else r.z2 + 1
        for y in (r.y, r.y + 1):
            v = S.get(r.door_x, y, z) or ""
            if "_door" in v: S.set(r.door_x, y, z, v.replace("spruce_door", "iron_door"))
        M.setdefault("cells", []).append([(r.x1 + r.x2) // 2, r.y, (r.z1 + r.z2) // 2])


def room_zone(rooms, kind, name, restricted=True):
    for f, r in rooms:
        if r.kind == kind: zone(name, r.x1, r.z1, r.x2, r.z2, r.y - 1, r.y + r.h, restricted)


def buildings():
    BAR_PLANS = [
        ([("kapterka", 8), ("wash", 9), ("barrack", 16)], [("commander", 8), ("orderly", 9), ("info", 9), ("class", 6)]),
        ([("barrack", 17), ("barrack", 16)], [("barrack", 17), ("wash", 8), ("kapterka", 7)]),
    ]
    for i, (x1, style) in enumerate(((42, "brick"), (94, "silicate"), (146, "brick"))):
        rooms, top = BL.building(x1, 40, x1 + 44, 58, 2, style, BAR_PLANS, name=["КАЗАРМА", f"№ {i + 1}", "навчальна рота", ""],
                                 labels={"kapterka": ["КАПТЕРКА"], "wash": ["УМИВАЛЬНИК"], "commander": ["КОМАНДИР", "РОТИ"],
                                         "info": ["КІМНАТА", "ІНФОРМУВАННЯ"], "class": ["НАВЧАЛЬНИЙ", "КЛАС"]})
        for f, r in rooms:
            if r.kind == "barrack": M["beds"].append([r.x1, r.y, r.z1, r.x2, r.z2])
        zone("barracks", x1, 40, x1 + 44, 58, G - 1, top, restricted=False)
        M.setdefault("barracks_doors", []).append([BL.entry_x(x1 + 1, BAR_PLANS[0][1], "orderly"), G, 60])
    # штаб
    HQ = [
        ([("lockers", 12), ("camp_store", 9), ("office", 10)], [("office", 9), ("orderly", 11), ("office", 9), ("archive", 4)]),
        ([("commander", 13), ("office", 9), ("class", 9)], [("office", 9), ("office", 11), ("office", 9), ("archive", 4)]),
        ([("class", 13), ("office", 9), ("info", 9)], [("archive", 9), ("office", 11), ("office", 9), ("camp_store", 4)]),
    ]
    rooms, top = BL.building(202, 38, 248, 62, 3, "plaster", HQ, name=["ШТАБ", "навчального", "центру", ""],
                             labels={"lockers": ["КАМЕРА", "СХОВУ"], "commander": ["НАЧАЛЬНИК", "ЦЕНТРУ"], "archive": ["АРХІВ"]})
    room_zone(rooms, "lockers", "lockers")
    zone("hq", 202, 38, 248, 62, G - 1, top, restricted=False)
    for f, r in rooms:
        if r.kind == "lockers": spot("lockers", (r.x1 + r.x2) // 2, r.y, (r.z1 + r.z2) // 2)
    flag_pole(225, 66, G, 10)
    # столовая
    CANT = [([("kitchen", 20), ("camp_store", 9), ("wash", 14)], [("canteen", 45)])]
    rooms, top = BL.building(202, 74, 248, 104, 1, "yellow", CANT, name=["ЇДАЛЬНЯ", "", "", ""], entry="canteen", runner="gray")
    zone("canteen", 202, 74, 248, 104, G - 1, top, restricted=False)
    for f, r in rooms:
        if r.kind == "canteen": spot("canteen", (r.x1 + r.x2) // 2, r.y, (r.z1 + r.z2) // 2)
    # спортзал
    GYM = [([("gym", 33)], [("gym", 21), ("wash", 11)])]
    rooms, top = BL.building(126, 74, 160, 98, 1, "silicate", GYM, name=["СПОРТЗАЛ", "", "", ""], entry="gym", cw=3)
    for f, r in rooms:
        if r.kind == "gym": spot("gym", (r.x1 + r.x2) // 2, r.y, (r.z1 + r.z2) // 2)
    # оружейка
    ARM = [([("armory", 19)], [("duty", 9), ("armory", 9)])]
    rooms, top = BL.building(206, 118, 226, 134, 1, "concrete", ARM, name=["КІМНАТА", "ЗБЕРІГАННЯ", "ЗБРОЇ", "вхід заборонено"],
                             roof="flat", entry="duty", bars=True, cw=3)
    room_zone(rooms, "armory", "armory")
    spot("armory_door", BL.entry_x(207, ARM[0][1], "duty"), G, 136)
    # гауптвахта
    GH = [([("cell", 5), ("cell", 5), ("cell", 5), ("cell", 6)], [("duty", 9), ("orderly", 7), ("camp_store", 7)])]
    rooms, top = BL.building(232, 116, 258, 140, 1, "concrete", GH, name=["ГАУПТВАХТА", "", "", ""], roof="flat", entry="duty", bars=True)
    door_to_iron(rooms, "cell")
    zone("guardhouse", 232, 116, 258, 140, G - 1, top)
    # медпункт
    MED = [([("vlk", 15)], [("orderly", 7), ("camp_store", 7)])]
    BL.building(120, 176, 136, 190, 1, "plaster", MED, name=["МЕДПУНКТ", "", "", ""], cw=3)


# ---------------------------------------------------------------- КПП и ВЛК
def kpp():
    """КПП на линии внутреннего забора: южная часть выходит во двор-шлюз (вход для прибывших),
    вестибюль с окном чергового и камерой хранения, коридор ВЛК с тремя кабинетами, выход в лагерь на север."""
    x1, z1, x2, z2 = 156, 194, 172, 216
    P = BL.STYLES["silicate"]
    top = BL.shell(x1, z1, x2, z2, 1, P, door_cells={('south', 164), ('north', 164)})
    S.fill(x1 + 1, G, z1 + 1, x2 - 1, top - 1, z2 - 1, "#air")
    parquet(x1 + 1, z1 + 1, x2 - 1, z2 - 1, G - 1, "linoleum")
    S.fill(x1 + 1, top, z1 + 1, x2 - 1, top, z2 - 1, B("smooth_stone"))
    BL.flat_roof(x1, z1, x2, z2, top, P)
    # южный вход (со двора)
    BL.porch(164, z2, 'south', 2, P, label=["КПП", "навчального", "центру", ""], double=False)
    # вестибюль (z 207..215): стойка чергового за стеклом (запад), камера хранения (восток)
    wall_line(x1 + 1, 206, x2 - 1, 206, G, 4, "white_terracotta")
    for z in range(207, 216): S.set(161, G, z, B("stripped_dark_oak_wood", axis="y")); S.set(161, G + 1, z, pane(None, 'z')); S.set(161, G + 2, z, pane(None, 'z')); S.set(161, G + 3, z, B("white_terracotta"))
    S.set(161, G + 1, 211, B("air")) if False else None
    duty = Room("duty", x1 + 1, 207, 160, 215, G, 4, 'north', 159)
    for y in (G, G + 1): S.set(161, y, 213, "#air")
    door(161, G, 213, 'east', "spruce")
    furnish(duty)
    spawn(159, G, 211, "duty")
    spot("duty", 160, G, 211, -90)
    zone("kpp_duty", x1 + 1, 207, 160, 215, G - 1, top, restricted=False)
    # турникет (проход только через ВЛК): проём в стене 206
    for y in (G, G + 1): S.set(164, y, 206, "#air"); S.set(165, y, 206, "#air")
    S.set(164, G + 2, 206, B("white_terracotta")); S.set(165, G + 2, 206, B("white_terracotta"))
    S.set(163, G, 207, B("iron_bars", east="false", west="false", north="true", south="true", waterlogged="false"))
    S.set(166, G, 207, B("iron_bars", east="false", west="false", north="true", south="true", waterlogged="false"))
    # стойка приёма вещей (камера хранения) у восточной стены
    for z in range(209, 214): S.set(171, G, z, stairs_st("dark_oak", 'west', 'top'))
    sign(170, G + 2, 215, 'north', ["ЗДАЧА", "ОСОБИСТИХ", "РЕЧЕЙ", "→ шафка у штабі"], "dark_oak") if False else None
    S.set(171, G + 2, 211, B("dark_oak_wall_sign", facing="west", waterlogged="false"))
    S.bes.append(('sign', 171, G + 2, 211, ["ЗДАЧА", "ОСОБИСТИХ РЕЧЕЙ", "видача — склад", "у штабі"]))
    zone("kpp_hall", 162, 207, 171, 215, G - 1, top, restricted=False)
    # коридор ВЛК (z 195..205): кабинеты по обе стороны, стол «ПРИДАТНИЙ» у выхода
    for z in range(195, 206):
        for x in (161, 167): S.set(x, G, z, B("stripped_dark_oak_wood", axis="y")); [S.set(x, y, z, B("white_terracotta")) for y in range(G + 1, top)]
    rooms = [("vlk", 157, 195, 160, 199, 'east', 161, 197), ("vlk", 157, 201, 160, 205, 'east', 161, 203),
             ("vlk", 168, 195, 171, 199, 'west', 167, 197), ("vlk", 168, 201, 171, 205, 'west', 167, 203)]
    labels = [["ТЕРАПЕВТ"], ["ХІРУРГ"], ["ОКУЛІСТ"], ["ПСИХІАТР"]]
    for k, (kind, a1, b1, a2, b2, face, dx, dz) in enumerate(rooms):
        if b2 > 205 or b1 < 195: continue
        wall_line(a1, (b1 + b2) // 2 + 3, a2, (b1 + b2) // 2 + 3, G, 4, "white_terracotta") if b1 == 195 else None
        door(dx, G, dz, face, "birch")
        r = Room("vlk", a1, b1, a2, b2, G, 4, 'north', (a1 + a2) // 2)
        furnish(r)
        lx = dx + (1 if face == 'west' else -1) * 0
        S.set(dx, G + 2, dz + 1, B("birch_wall_sign", facing=face, waterlogged="false")) if False else None
        sx = dx - 1 if face == 'east' else dx + 1
        if S.is_air(sx, G + 1, dz + 1) or True:
            S.set(sx if False else (dx + (1 if face == 'east' else -1)) * 0 + (162 if face == 'east' else 166), G + 2, dz, B("birch_wall_sign", facing=face, waterlogged="false"))
            S.bes.append(('sign', 162 if face == 'east' else 166, G + 2, dz, (labels[k] + ["", "", "", ""])[:4]))
    for z in range(200, 201):
        for x in range(157, 161): S.set(x, G, z, B("white_terracotta")); [S.set(x, y, z, B("white_terracotta")) for y in range(G + 1, top)]
        for x in range(168, 172): S.set(x, G, z, B("white_terracotta")); [S.set(x, y, z, B("white_terracotta")) for y in range(G + 1, top)]
    # стол комиссии у выхода и выход в лагерь
    for x in range(162, 167): S.set(x, G, 196, stairs_st("dark_oak", 'south', 'top')) if x not in (164, 165) else None
    S.set(162, G + 1, 196, B("lectern", facing="south", has_book="false", powered="false"))
    spawn(163, G, 195, "doctor")
    door(164, G, z1, 'north', "dark_oak", "left"); door(165, G, z1, 'north', "dark_oak", "right")
    for x in (164, 165):
        S.set(x, G, 195, "#air"); S.set(x, G + 1, 195, "#air")
    S.set(162, G + 2, 195, B("dark_oak_wall_sign", facing="south", waterlogged="false"))
    S.bes.append(('sign', 162, G + 2, 195, ["ВІЙСЬКОВО-", "ЛІКАРСЬКА", "КОМІСІЯ", ""]))
    zone("vlk", 162, 195, 166, 205, G - 1, top, restricted=False)
    # свет, лавки ожидания, доски с плакатами, дорожка в коридоре ВЛК и в вестибюле
    for z in range(196, 206, 3): ceiling_light(164, top, z)
    for (x, z) in ((165, 209), (165, 213), (168, 211)): ceiling_light(x, top, z)
    ceiling_light(158, top, 211)
    for z in (201, 202): S.set(162, G, z, stairs_st("spruce", 'east')); S.set(166, G, z, stairs_st("spruce", 'west'))
    for z in range(195, 206):
        if S.is_air(164, G, z): S.set(164, G, z, B("green_carpet")) if (z % 2) else S.set(164, G, z, B("lime_carpet")) if False else S.set(164, G, z, B("green_carpet"))
    for (x, z, f, lines) in ((162, 198, 'east', ["МЕДИЧНИЙ", "ОГЛЯД", "черга →", ""]), (166, 199, 'west', ["ВЛК", "з 8:00", "до 17:00", ""]),
                             (166, 204, 'west', ["ПОВІСТКУ", "пред'являти", "лікарю", ""])):
        S.set(x, G + 2, z, B("birch_wall_sign", facing=f, waterlogged="false")); S.bes.append(('sign', x, G + 2, z, lines))
    for (x, z) in ((163, 214), (167, 214)): S.set(x, G, z, stairs_st("spruce", 'north'))
    from deco import frame
    for z in (196, 199, 203):
        frame(162, G + 2, z, 'east', random.choice(["paper", "map", "paper"]))
        frame(166, G + 2, z + 1, 'west', random.choice(["paper", "book", "paper"]))
    S.set(165, G, 205, B("potted_fern")) if S.is_air(165, G, 205) else None
    kpp_hall_details(top)


def kpp_hall_details(top):
    """Вестибюль КПП (x 162..171, z 207..215): ряд стульев у входа, кулер, флаги, доска объявлений,
    камера наблюдения, коврик у двери, металлоискатель на турникете, больше света."""
    from deco import frame
    for x in (166, 167, 168, 169, 170):                                 # стулья ожидания вдоль южной стены
        if S.is_air(x, G, 215): S.set(x, G, 215, stairs_st("spruce", 'south'))
    for x in (162, 163):
        if S.is_air(x, G, 215): S.set(x, G, 215, stairs_st("spruce", 'south'))
    S.set(164, G, 215, B("gray_carpet")) if S.is_air(164, G, 215) else None                       # коврик у двери
    S.set(171, G, 208, B("smooth_quartz")); S.set(171, G + 1, 208, B("light_blue_stained_glass"))   # кулер
    S.set(170, G, 207, B("potted_spruce_sapling")) if S.is_air(170, G, 207) else None
    for (x, c) in ((168, "blue"), (169, "yellow")): banner_wall(x, G + 2, 207, 'south', c)       # флаг на стене турникета
    for (z, it) in ((214, "paper"), (213, "map"), (208, "paper")):                                  # доска объявлений над стойкой
        frame(171, G + 2, z, 'west', it)
    sign(170, G + 2, 215, 'north', ["ВХІД ЛИШЕ", "ЗА ПОВІСТКОЮ", "", "Черговий КПП"], "dark_oak") if S.is_air(170, G + 2, 215) else None
    # металлоискатель: рамка над проходом турникета
    for x in (163, 166):
        S.set(x, G + 1, 207, B("light_gray_concrete"))
    for x in range(163, 167): S.set(x, G + 2, 207, B("light_gray_concrete"))
    S.set(164, G + 2, 207, B("redstone_lamp", lit="true")) if False else None
    # камера наблюдения в углу под потолком
    S.set(171, top - 1, 215, B("observer", facing="north", powered="false"))
    for (x, z) in ((163, 209), (169, 214), (163, 213)): ceiling_light(x, top, z)


def army_tent(x0, z0, L, front='south', inside="store"):
    """Армейская палатка 7×L вдоль z: стенки в 2 блока, скаты, конёк на высоте 4; вход по центру с торца front."""
    wool, dark = "green_wool", "green_terracotta"
    for z in range(z0, z0 + L):
        for x in range(x0, x0 + 7):
            for y in range(G, G + 5): S.set(x, y, z, "#air")
        for y in (G, G + 1): S.set(x0, y, z, B(wool)); S.set(x0 + 6, y, z, B(wool))
        S.set(x0 + 1, G + 2, z, B(wool)); S.set(x0 + 5, G + 2, z, B(wool))
        S.set(x0 + 2, G + 3, z, B(wool)); S.set(x0 + 4, G + 3, z, B(wool))
        S.set(x0 + 3, G + 4, z, B(dark))
        for x in range(x0 + 1, x0 + 6): S.set(x, G - 1, z, B("spruce_planks"))          # настил
    for z in (z0, z0 + L - 1):                                                             # торцы
        S.set(x0 + 1, G, z, B(wool)); S.set(x0 + 1, G + 1, z, B(wool)); S.set(x0 + 5, G, z, B(wool)); S.set(x0 + 5, G + 1, z, B(wool))
        S.set(x0 + 2, G + 2, z, B(wool)); S.set(x0 + 4, G + 2, z, B(wool)); S.set(x0 + 3, G + 3, z, B(wool))
        door_end = (z == z0 + L - 1) == (front == 'south')
        for x in (x0 + 2, x0 + 3, x0 + 4):
            for y in (G, G + 1):
                S.set(x, y, z, "#air" if door_end and x == x0 + 3 else B(wool))
        if door_end:
            S.set(x0 + 2, G + 1, z, B("green_carpet")) if False else None
    zi = z0 + L - 2 if front == 'south' else z0 + 1
    S.set(x0 + 3, G + 3, z0 + L // 2, B("lantern", hanging="true", waterlogged="false"))
    if inside == "store":                                                                  # склад: ящики, бочки, мешки
        for z in range(z0 + 1, z0 + L - 1):
            barrel(x0 + 1, G, z, "camp_store" if z == z0 + 2 else None, "east")
            if z % 2: barrel(x0 + 1, G + 1, z, None, "up")
            S.set(x0 + 5, G, z, B("chest", facing="west", type="single", waterlogged="false")) if z == z0 + 3 else S.set(x0 + 5, G, z, B("hay_block", axis="y")) if z % 3 == 0 else barrel(x0 + 5, G, z, None, "west")
        S.bes.append(('chest', x0 + 5, G, z0 + 3, "bpla_threat:chests/camp_kapterka"))
    else:                                                                                  # жилая: раскладушки
        for z in range(z0 + 1, z0 + L - 2, 2):
            bed(x0 + 1, G, z, 'south', "green")
            bed(x0 + 5, G, z, 'south', "green")
        barrel(x0 + 3, G, z0 + 1, None, "up")


def supply_yard():
    """Хозяйственный двор (x 197..209, z 186..204): сетка-ограда, две армейские палатки, поддоны с ящиками, мешки."""
    x1, z1, x2, z2 = 197, 186, 210, 205
    for y in (G, G + 1):
        for x in range(x1, x2 + 1):
            for z in (z1, z2):
                if not (z == z1 and x in (203, 204)): bars(x, y, z, 'x')
        for z in range(z1 + 1, z2):
            for x in (x1, x2): bars(x, y, z, 'z')
    for x in range(x1 + 1, x2):
        for z in range(z1 + 1, z2):
            S.set(x, G - 1, z, B("gravel") if noise(x, z, 3) > 0.35 else B("coarse_dirt"))
    army_tent(x1 + 1, z1 + 2, 8, 'south', "store")
    army_tent(x1 + 1, z1 + 11, 7, 'north', "barrack")
    # поддоны с ящиками и мешки вдоль восточной ограды
    for z in range(z1 + 2, z2 - 1, 3):
        for (dx, dz) in ((0, 0), (1, 0), (0, 1), (1, 1)):
            S.set(x2 - 2 + dx, G, z + dz, slab_st("spruce"))
        S.set(x2 - 2, G + 1, z, B("barrel", facing="up", open="false")) if z % 2 else S.set(x2 - 2, G + 1, z, B("composter", level="0"))
        S.set(x2 - 1, G + 1, z + 1, B("barrel", facing="north", open="false"))
    sandbags(x1 + 9, z1 + 1, 'north', 3) if 'sandbags' in globals() else None
    sign(203, G + 1, z1 - 1, 'north', ["СКЛАД", "МТЗ", "", "вхід за дозволом"], "spruce") if False else None
    S.set(205, G, z1 - 1, B("spruce_fence", north="false", south="false", east="false", west="false", waterlogged="false"))
    S.set(205, G + 1, z1 - 1, B("spruce_sign", rotation="8", waterlogged="false"))
    S.bes.append(('sign', 205, G + 1, z1 - 1, ["СКЛАД МТЗ", "", "вхід — з дозволу", "командира"]))
    zone("supply", x1, z1, x2, z2, G - 1, G + 6, restricted=False)
    S.set(163, G, 205, B("water_cauldron", level="3")) if S.is_air(163, G, 205) else None
    M["vlk_stamp"] = [162, G - 1, 195, 167, G + 3, 198]
    spot("arrive", 164, G, 222, 0)
    spot("kpp_south_door", 164, G, 217, 0)
    spot("camp_entry", 164, G, 192, 180)
    # будка у ворот и шлагбаум во дворе
    for x in range(140, 144):
        for z in range(220, 224):
            edge = x in (140, 143) or z in (220, 223)
            for y in range(G, G + 3): S.set(x, y, z, (pane(None, 'x' if z in (220, 223) else 'z') if y == G + 1 and not (x in (140, 143) and z in (220, 223)) else B("white_terracotta")) if edge else "#air")
        for z in range(219, 225): S.set(x, G + 3, z, B("smooth_stone_slab", type="bottom", waterlogged="false"))
    door(141, G, 223, 'south', "spruce")
    spawn(141, G, 221, "guard")
    for x in range(GATE_X[0], GATE_X[1] + 1): S.set(x, G - 1, 224, B("yellow_concrete") if (x % 2) else B("black_concrete"))
    zone("yard", YARD[0], YARD[1], YARD[2], YARD[3])
    M["bus"]["arrive_stop"] = [149.5, G, 221.5, 0]


# ---------------------------------------------------------------- автопарк
def garage():
    """Автопарк: ангар на 3 бокса с воротами на восток, ремзона (верстак, наковальня, тиски, ящик с ножницами),
    яма, бочки ГСМ, стоянка буса, мойка."""
    x1, z1, x2, z2 = 44, 176, 92, 198
    P = BL.STYLES["hangar"]
    top = G - 1 + 8
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            edge = x in (x1, x2) or z in (z1, z2)
            for y in range(G - 1, top + 1):
                if edge: S.set(x, y, z, B(P["base"]) if y <= G else B(P["wall"] if (x + y) % 9 else P["wall2"]))
                elif y == G - 1: S.set(x, y, z, B("smooth_stone") if (x + z) % 7 else B("gray_concrete"))
                else: S.set(x, y, z, "#air")
    # дугообразная кровля (жесть)
    for x in range(x1 - 1, x2 + 2):
        for z in range(z1 - 1, z2 + 2):
            d = abs(z - (z1 + z2) / 2) / ((z2 - z1) / 2 + 1)
            yy = top + int(round(3 * (1 - d * d)))
            S.set(x, yy, z, B("weathered_cut_copper"))
            for y in range(top + 1, yy):
                if x in (x1, x2) and z1 <= z <= z2: S.set(x, y, z, B(P["wall"]))
    # ворота боксов с востока (открытые проёмы 5×5) и окна под крышей
    bays = [(z1 + 2, z1 + 6), (z1 + 9, z1 + 13), (z1 + 16, z1 + 20)]
    for (a, b) in bays:
        for z in range(a, b + 1):
            for y in range(G, G + 5): S.set(x2, y, z, "#air")
            S.set(x2, G + 5, z, B("yellow_concrete") if z % 2 else B("black_concrete"))
        # разметка бокса и бус на стоянке (ставит мод)
        for x in range(x2 - 14, x2):
            for z in (a - 1, b + 1):
                if z1 < z < z2: S.set(x, G - 1, z, B("yellow_concrete"))
    for x in range(x1 + 2, x2 - 1, 4):
        for z in (z1, z2):
            S.set(x, top - 1, z, pane(None, 'x')); S.set(x + 1, top - 1, z, pane(None, 'x'))
    # вывеска над боксами и номера боксов
    S.set(x2 + 1, G + 6, (z1 + z2) // 2, B("dark_oak_wall_sign", facing="east", waterlogged="false"))
    S.bes.append(('sign', x2 + 1, G + 6, (z1 + z2) // 2, ["АВТОПАРК", "в/ч А-0000", "", ""]))
    for k, (a, b) in enumerate(bays):
        S.set(x2 + 1, G + 5, (a + b) // 2, B("spruce_wall_sign", facing="east", waterlogged="false"))
        S.bes.append(("sign", x2 + 1, G + 5, (a + b) // 2, [f"БОКС № {k + 1}", "", "", ""]))
    # ремзона у западной стены: верстак, наковальня, точило, ящик с инструментом (ножницы), стеллажи, яма
    rx = x1 + 1
    S.set(rx, G, z1 + 3, B("crafting_table")); S.set(rx, G, z1 + 4, B("anvil", facing="north"))
    S.set(rx, G, z1 + 5, B("grindstone", face="floor", facing="east")); S.set(rx, G, z1 + 6, B("smithing_table"))
    chest(rx, G, z1 + 7, 'east', "camp_garage_tools")
    M["shears_chest"] = [rx, G, z1 + 7]
    for z in range(z1 + 9, z1 + 16):
        S.set(rx, G, z, B("barrel", facing="east", open="false")); S.set(rx, G + 1, z, B("smooth_stone_slab", type="top", waterlogged="false"))
        if z % 2: S.set(rx, G + 2, z, B("chain", axis="y") if False else B("lantern", hanging="false", waterlogged="false"))
    for z in range(z1 + 3, z1 + 8): S.set(rx, G + 2, z, B("spruce_trapdoor", facing="east", half="top", open="true", powered="false", waterlogged="false"))
    sign(rx + 1, G + 2, z1 + 2, 'east', ["РЕМОНТНА", "ЗОНА", "сторонним", "вхід заборонено"]) if False else None
    S.set(rx + 1, G + 2, z1 + 2, B("spruce_wall_sign", facing="east", waterlogged="false")) if False else None
    # смотровая яма в среднем боксе
    a, b = bays[1]
    for x in range(x2 - 12, x2 - 4):
        for z in (a + 2,):
            S.set(x, G - 1, z, "#air"); S.set(x, G - 2, z, "#air"); S.set(x, G - 3, z, B("black_concrete"))
    for (x, z) in ((x2 - 3, z2 - 2), (x2 - 4, z2 - 2), (x2 - 3, z2 - 3)):
        S.set(x, G, z, B("barrel", facing="up", open="false"))
    zone("garage_repair", x1, z1, x1 + 6, z2, G - 1, top)
    zone("garage", x1, z1, x2, z2, G - 1, top + 4)
    # бусы: стоянки в боксах (мод ставит бусы и отправляет по расписанию)
    M["bus"]["bays"] = [[x2 - 7.5, G, (a + b) / 2 + 0.5, 90] for (a, b) in bays]
    M["bus"]["route_out"] = [[x2 + 4, G, (bays[0][0] + bays[0][1]) / 2], [100.5, G, 187.5], [100.5, G, 168.5], [149.5, G, 168.5],
                             [149.5, G, 205.5], [149.5, G, 221.5], [149.5, G, 247.5], [149.5, G, 300.5]]
    M["bus"]["depart_stop"] = [149.5, G, 200.5, 0]
    spawn(x1 + 3, G, z1 + 5, "driver")
    spawn(x2 - 6, G, z1 + 12, "driver")
    # ГСМ и мойка снаружи
    for z in range(z2 + 2, z2 + 6):
        S.set(x1 + 2, G, z, B("barrel", facing="up", open="false")); S.set(x1 + 3, G, z, B("red_concrete") if z % 2 else B("barrel", facing="up", open="false"))
    post_sign(x1 + 5, G, z2 + 3, 4, ["ПАЛЬНЕ", "не палити!", "", ""])
    post_sign(x2 + 2, G, z1 - 1, 12, ["ВИЇЗД", "автобуса", "8:00 та 16:00", "у КПП"])


def boiler_house():
    """Котельня с кирпичной трубой (ориентир на весь лагерь), угольная куча."""
    x1, z1, x2, z2 = 178, 180, 194, 196
    P = BL.STYLES["brick"]
    top = BL.shell(x1, z1, x2, z2, 1, P, door_cells={('north', 186)})
    S.fill(x1 + 1, G, z1 + 1, x2 - 1, top - 1, z2 - 1, "#air")
    S.fill(x1 + 1, G - 1, z1 + 1, x2 - 1, G - 1, z2 - 1, B("smooth_stone"))
    BL.flat_roof(x1, z1, x2, z2, top, P)
    door(186, G, z1, 'north', "iron") if False else door(186, G, z1, 'north', "spruce")
    for (x, z) in ((181, 184), (181, 190), (191, 184)):
        S.fill(x, G, z, x + 2, G + 2, z + 2, B("blast_furnace", facing="north", lit="true"))
    for z in range(z1 + 2, z2 - 1): S.set(x2 - 1, G + 3, z, B("iron_chain", axis="z", waterlogged="false")) if False else None
    cx, cz = x2 - 3, z2 + 3
    for y in range(G - 1, G + 30):
        r = 2 if y < G + 18 else 1
        for dx in range(-r, r + 1):
            for dz in range(-r, r + 1):
                if max(abs(dx), abs(dz)) == r: S.set(cx + dx, y, cz + dz, B("bricks") if (y // 4) % 5 else B("white_concrete"))
                else: S.set(cx + dx, y, cz + dz, "#air" if y > G else B("bricks"))
    for y in range(G, G + 3): S.set(cx, y, cz - 2, B("bricks"))
    for dx in range(-3, 4):
        for dz in range(4, 8):
            h = 3 - abs(dx) // 2 - (dz - 4) // 2
            for y in range(G - 1, G - 1 + max(0, h)): S.set(x1 + 3 + dx, y + 1, z2 + dz, B("coal_block"))
    M["chimney"] = [cx, G + 30, cz]
    zone("boiler", x1, z1, x2, z2, G - 1, top)


def water_tower(cx, cz):
    for (dx, dz) in ((-2, -2), (2, -2), (-2, 2), (2, 2)):
        for y in range(G, G + 14): S.set(cx + dx, y, cz + dz, B("iron_bars", east="false", west="false", north="false", south="false", waterlogged="false") if False else B("polished_deepslate_wall", up="true", north="none", south="none", east="none", west="none", waterlogged="false"))
    for y in range(G + 14, G + 20):
        for dx in range(-3, 4):
            for dz in range(-3, 4):
                if max(abs(dx), abs(dz)) == 3 or y in (G + 14, G + 19):
                    S.set(cx + dx, y, cz + dz, B("light_gray_concrete") if (y - G) % 3 else B("cyan_terracotta"))
    for y in range(G, G + 15): S.set(cx, y, cz - 3, B("ladder", facing="north", waterlogged="false")) if False else None


# ---------------------------------------------------------------- плац, трибуна, спорт
def parade():
    x1, z1, x2, z2 = 122, 118, 194, 162
    asphalt(x1, z1, x2, z2)
    # разметка: периметр, «коробки» строя, линия для командира
    for x in range(x1 + 2, x2 - 1):
        for z in (z1 + 2, z2 - 2): S.set(x, G - 1, z, B("white_concrete"))
    for z in range(z1 + 2, z2 - 1):
        for x in (x1 + 2, x2 - 2): S.set(x, G - 1, z, B("white_concrete"))
    form = []
    for b in range(3):                       # три «коробки» по 4×6
        bx = 130 + b * 20
        for i in range(6):
            for j in range(4):
                x, z = bx + i * 2, 136 + j * 2
                S.set(x, G - 1, z, B("yellow_concrete") if (i + j) % 2 == 0 else B("white_concrete"))
                form.append([x, G, z])
    M["formation"] = form
    # трибуна на севере плаца (лицом на юг)
    tx1, tx2, tz = 146, 170, 118
    for x in range(tx1, tx2 + 1):
        for z in range(tz - 4, tz + 1):
            for y in range(G - 1, G + 2): S.set(x, y, z, B("polished_andesite") if y < G + 1 else B("smooth_stone"))
        S.set(x, G + 2, tz, B("polished_andesite_wall", up="true", east="low", west="low", north="none", south="none", waterlogged="false") if x not in (157, 158, 159) else "#air")
        S.set(x, G + 1, tz + 1, stairs_st("polished_andesite", 'north')) if x in (157, 158, 159) else None
    for x in (157, 158, 159): S.set(x, G, tz + 2, stairs_st("polished_andesite", 'north'))
    for x in range(tx1, tx2 + 1):
        if x % 4 == 2: S.set(x, G + 2, tz - 4, B("blue_wall_banner", facing="south") if (x // 4) % 2 else B("yellow_wall_banner", facing="south"))
        S.set(x, G + 2, tz - 5, B("polished_andesite")); S.set(x, G + 3, tz - 5, B("polished_andesite")); S.set(x, G + 4, tz - 5, B("polished_andesite_slab", type="bottom", waterlogged="false"))
    for x in range(tx1 + 4, tx2 - 3):
        if S.is_air(x, G + 3, tz - 4) and x % 2 == 0: S.set(x, G + 3, tz - 4, B("yellow_wall_banner", facing="south") if x % 4 else B("blue_wall_banner", facing="south"))
    S.set(158, G + 4, tz - 4, B("dark_oak_wall_sign", facing="south", waterlogged="false"))
    S.bes.append(('sign', 158, G + 4, tz - 4, ["СЛАВА", "УКРАЇНІ!", "", ""]))
    S.set(158, G + 2, tz - 2, B("lectern", facing="south", has_book="false", powered="false"))
    spawn(158, G + 2, tz - 3, "officer")
    spot("commander", 158.5, G + 2, tz - 2.5, 0)
    # флагшток
    flag_pole(158, 126, G, 14)
    for (dx, dz) in ((-1, 0), (1, 0), (0, -1), (0, 1)): S.set(158 + dx, G, 126 + dz, B("polished_andesite_slab", type="bottom", waterlogged="false"))
    # стенды с плакатами по краю плаца
    for z in range(124, 160, 9):
        x = x2 + 2
        for y in range(G, G + 3): S.set(x, y, z, B("dark_oak_fence", east="false", north="true", south="true", west="false", waterlogged="false") if y < G + 2 else B("dark_oak_planks"))
        for dz in (-1, 1):
            for y in range(G + 1, G + 3): S.set(x, y, z + dz, B("white_concrete"))
        S.set(x - 1, G + 1, z, B("dark_oak_wall_sign", facing="west", waterlogged="false"))
        S.bes.append(('sign', x - 1, G + 1, z, random.choice([["ВІЙСЬКОВА", "ПРИСЯГА", "", ""], ["СТРОЙОВИЙ", "СТАТУТ", "ЗСУ", ""],
                                                              ["ТАКТИЧНА", "МЕДИЦИНА", "турнікет за 30 с", ""], ["ЗАХИСТИ", "СВОЮ", "ЗЕМЛЮ", ""]])))
    zone("parade", x1, z1, x2, z2, restricted=False)


def obstacle_course():
    """Смуга перешкод: ров, бревно, стенка, лабиринт, «окоп», шини, сітка."""
    x1, z1, x2, z2 = 42, 76, 118, 102
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            S.set(x, G - 1, z, B("coarse_dirt") if noise(x * 1.5, z * 1.5, 4) > 0.5 else B("dirt"))
    pts = []
    # две дорожки по 4 блока с препятствиями
    for lane, zz in enumerate((80, 92)):
        x = x1 + 3
        # стартовая линия
        for z in range(zz, zz + 6): S.set(x, G - 1, z, B("white_concrete"))
        x += 3
        # ров с водой
        for xx in range(x, x + 3):
            for z in range(zz, zz + 6):
                S.set(xx, G - 1, z, B("water", level="0")); S.set(xx, G - 2, z, B("water", level="0")); S.set(xx, G - 3, z, B("mud"))
        x += 6
        # бревно (балка) — узкий проход над ямой
        for xx in range(x, x + 8):
            for z in range(zz, zz + 6):
                S.set(xx, G - 1, z, "#air"); S.set(xx, G - 2, z, B("mud"))
            S.set(xx, G - 1, zz + 2, B("stripped_spruce_log", axis="x"))
        x += 11
        # стенка 2 блока
        for z in range(zz, zz + 6):
            S.set(x, G, z, B("spruce_planks")); S.set(x, G + 1, z, B("spruce_planks")); S.set(x, G + 2, z, B("spruce_slab", type="bottom", waterlogged="false"))
        x += 4
        # шины
        for xx in range(x, x + 6, 2):
            for z in range(zz, zz + 6, 2): S.set(xx, G, z, B("black_carpet") if False else B("polished_blackstone_slab", type="bottom", waterlogged="false"))
        x += 8
        # сетка (под ней ползком) — паутина-«колючка» на низких стойках
        for xx in range(x, x + 6):
            for z in range(zz, zz + 6):
                S.set(xx, G + 1, z, B("cobweb")) if (xx + z) % 2 == 0 else None
            for z in (zz - 1, zz + 6): S.set(xx, G, z, B("spruce_fence", east="true", west="true", north="false", south="false", waterlogged="false"))
        x += 8
        # окоп
        for xx in range(x, x + 3):
            for z in range(zz, zz + 6):
                S.set(xx, G - 1, z, "#air"); S.set(xx, G - 2, z, B("coarse_dirt"))
        for z in range(zz, zz + 6): S.set(x - 1, G - 1, z, B("spruce_planks")); S.set(x + 3, G - 1, z, B("spruce_planks"))
        x += 6
        # финиш
        for z in range(zz, zz + 6): S.set(x, G - 1, z, B("white_concrete"))
        pts.append([[x1 + 3, G, zz + 3], [x, G, zz + 3]])
    M["obstacle"] = pts
    post_sign(x1 + 1, G, 78, 4, ["СМУГА", "ПЕРЕШКОД", "", ""])


def shooting_range():
    """Стрільбище: вогнева лінія на сході (стрільці дивляться на захід), 8 доріжок з мішенями, бруствер-вал."""
    x1, z1, x2, z2 = 40, 116, 110, 162
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            S.set(x, G - 1, z, B("grass_block", snowy="false") if noise(x * 1.7, z * 1.7, 6) > 0.2 else B("coarse_dirt"))
    # навес над огневым рубежом и деревянные перегородки между доступами
    fx = x2 - 10
    for z in range(z1 + 1, z2):
        for x in range(fx - 1, fx + 4): S.set(x, G - 1, z, B("spruce_planks") if x != fx + 3 else B("stripped_spruce_log", axis="z"))
        S.set(fx + 2, G + 3, z, B("spruce_slab", type="bottom", waterlogged="false")); S.set(fx + 1, G + 3, z, B("spruce_slab", type="bottom", waterlogged="false"))
        S.set(fx, G + 3, z, B("spruce_slab", type="bottom", waterlogged="false")); S.set(fx - 1, G + 3, z, B("spruce_slab", type="bottom", waterlogged="false"))
    for z in range(z1 + 1, z2, 5):
        for y in range(G, G + 3): S.set(fx + 3, y, z, B("spruce_log", axis="y")); S.set(fx - 1, y, z, B("spruce_log", axis="y"))
        for x in range(fx - 4, fx): S.set(x, G, z, B("spruce_fence", east="true", west="true", north="false", south="false", waterlogged="false"))
    # дорожки к мишеням (утоптанная земля) и таблички-дистанции
    for z in range(z1 + 3, z2, 5):
        for x in range(x1 + 8, fx - 4):
            if (x // 2) % 6 == 0: S.set(x, G - 1, z, B("coarse_dirt"))
    for (x, txt) in ((x1 + 20, "100 м"), (x1 + 40, "50 м")):
        post_sign(x, G, z1 + 1, 0, [txt, "", "", ""])
    # вал за мишенями
    for x in range(x1, x1 + 4):
        for z in range(z1, z2 + 1):
            h = 4 - (x - x1)
            for y in range(G - 1, G - 1 + h + 1): S.set(x, y, z, B("dirt") if y < G - 1 + h else B("grass_block", snowy="false"))
    lanes = []
    for k in range(8):
        z = z1 + 3 + k * 5
        # мишень: стойка + «щит»
        S.set(x1 + 6, G, z, B("spruce_fence", east="false", north="false", south="false", west="false", waterlogged="false"))
        S.set(x1 + 6, G + 1, z, B("target", power="0"))
        S.set(x1 + 6, G + 2, z, B("hay_block", axis="y"))
        # вогнева позиція: мішки (бруствер), мат
        S.set(x2 - 8, G, z, B("sandstone_slab", type="bottom", waterlogged="false")) if False else S.set(x2 - 8, G, z, B("brown_wool"))
        S.set(x2 - 7, G - 1, z, B("green_wool"))
        for dz in (-2, 2): S.set(x2 - 8, G, z + dz, B("spruce_fence", east="false", north="true", south="true", west="false", waterlogged="false"))
        lanes.append([x2 - 7, G, z, x1 + 6, G + 1, z])
        # номер доріжки
        S.set(x2 - 6, G, z + 1, B("spruce_fence", east="false", north="false", south="false", west="false", waterlogged="false"))
        S.set(x2 - 6, G + 1, z + 1, B("spruce_sign", rotation="4", waterlogged="false"))
        S.bes.append(('sign', x2 - 6, G + 1, z + 1, [f"{k + 1}", "", "", ""]))
    M["range_lanes"] = lanes
    # вышка керівника стрільб
    for y in range(G, G + 4):
        for (dx, dz) in ((0, 0), (2, 0), (0, 2), (2, 2)): S.set(x2 - 3 + dx, y, z2 - 6 + dz, B("spruce_log", axis="y"))
    for dx in range(-1, 4):
        for dz in range(-1, 4): S.set(x2 - 3 + dx, G + 4, z2 - 6 + dz, B("spruce_planks") if (dx, dz) != (1, 1) else B("spruce_trapdoor", facing="south", half="top", open="false", powered="false", waterlogged="false"))
    for y in range(G, G + 5): S.set(x2 - 2, y, z2 - 5, B("ladder", facing="south", waterlogged="false")) if False else None
    S.set(x2 - 2, G + 5, z2 - 5, B("red_banner", rotation="0"))
    post_sign(x2 - 2, G, z1 + 1, 0, ["СТРІЛЬБИЩЕ", "стрільба", "без команди", "заборонена"])
    zone("range", x1, z1, x2, z2, restricted=False)


def sports_ground():
    x1, z1, x2, z2 = 166, 76, 192, 100
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1): S.set(x, G - 1, z, B("red_terracotta") if (x in (x1, x2) or z in (z1, z2)) else B("brown_terracotta") if noise(x, z, 2) > 0.5 else B("terracotta"))
    # турники, бруси, шведська стінка
    for k, x in enumerate(range(x1 + 3, x2 - 2, 5)):
        for y in range(G, G + 3):
            S.set(x, y, z1 + 3, B("polished_deepslate_wall", up="true", north="none", south="none", east="none", west="none", waterlogged="false"))
            S.set(x + 2, y, z1 + 3, B("polished_deepslate_wall", up="true", north="none", south="none", east="none", west="none", waterlogged="false"))
        S.set(x + 1, G + 2, z1 + 3, B("iron_chain", axis="x", waterlogged="false"))
    for z in range(z1 + 8, z1 + 14):
        S.set(x1 + 4, G, z, B("spruce_fence", east="false", north="true", south="true", west="false", waterlogged="false"))
        S.set(x1 + 6, G, z, B("spruce_fence", east="false", north="true", south="true", west="false", waterlogged="false"))
    for x in range(x1 + 10, x1 + 18):
        for y in range(G, G + 4): S.set(x, y, z2 - 2, B("spruce_planks") if y == G or x in (x1 + 10, x1 + 17) else B("ladder", facing="north", waterlogged="false") if False else B("spruce_fence", east="true", west="true", north="false", south="false", waterlogged="false"))
    zone("sports", x1, z1, x2, z2, restricted=False)


def smoking_area():
    """Курилка: навіс, лавки, урна-бочка, табличка; на стіні — записка про слабке місце (текст ставить мод)."""
    x1, z1, x2, z2 = 104, 178, 116, 188
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1): S.set(x, G - 1, z, B("gravel") if (x + z) % 3 else B("cobblestone"))
    for (x, z) in ((x1, z1), (x2, z1), (x1, z2), (x2, z2)):
        for y in range(G, G + 3): S.set(x, y, z, B("spruce_log", axis="y"))
    for x in range(x1 - 1, x2 + 2):
        for z in range(z1 - 1, z2 + 2): S.set(x, G + 3, z, B("spruce_slab", type="bottom", waterlogged="false"))
    for x in range(x1 + 2, x2 - 1):
        S.set(x, G, z1 + 1, stairs_st("spruce", 'north')); S.set(x, G, z2 - 1, stairs_st("spruce", 'south'))
    S.set((x1 + x2) // 2, G, (z1 + z2) // 2, B("cauldron"))
    S.set((x1 + x2) // 2, G, (z1 + z2) // 2 + 1, B("campfire", lit="false", signal_fire="false", facing="north", waterlogged="false")) if False else None
    post_sign(x1, G, z1 - 2, 0, ["МІСЦЕ", "ДЛЯ КУРІННЯ", "", ""]) if False else None
    # стена с запиской (мод пишет подсказку на эту табличку)
    for x in range(x1 + 3, x1 + 8):
        for y in range(G, G + 3): S.set(x, y, z1 - 1, B("spruce_planks"))
    S.set(x1 + 5, G + 1, z1, B("birch_wall_sign", facing="south", waterlogged="false"))
    S.bes.append(('sign', x1 + 5, G + 1, z1, ["", "", "", ""]))
    M["hint_sign"] = [x1 + 5, G + 1, z1]
    S.set(x1 + 3, G + 1, z1, B("spruce_wall_sign", facing="south", waterlogged="false"))
    S.bes.append(('sign', x1 + 3, G + 1, z1, ["МІСЦЕ", "ДЛЯ КУРІННЯ", "", ""]))
    # нацарапанные подсказки других путей (на досках курилки)
    S.set(x1 + 7, G + 1, z1, B("birch_wall_sign", facing="south", waterlogged="false"))
    S.bes.append(('sign', x1 + 7, G + 1, z1, ["у водопропуску", "внизу бракує", "одного прута.", "пірнай."]))
    S.set(x1 + 4, G + 2, z1, B("birch_wall_sign", facing="south", waterlogged="false"))
    S.bes.append(('sign', x1 + 4, G + 2, z1, ["черговий КПП", "любить зелені", "камінчики", ""]))
    spot("smoking", (x1 + x2) // 2, G, (z1 + z2) // 2)
    zone("smoking", x1, z1, x2, z2, restricted=False)


def graffiti():
    """Стрелки-граффити рядом с каждым слабым местом (на стене или заборе): мод проявляет только нужную."""
    out = []
    for w in M["weak"]:
        n = w["name"]
        if n == "garage":    # западная стена гаража, стрелка на запад
            base = [(44, G + 2, 186), (44, G + 2, 187), (44, G + 2, 188), (44, G + 3, 187), (44, G + 1, 187)]
            cells = [[x - 0, y, z] for (x, y, z) in base]
        elif n == "barracks":   # северная стена казармы 1, стрелка на север
            cells = [[64, G + 2, 40], [65, G + 2, 40], [66, G + 2, 40], [65, G + 3, 40], [65, G + 1, 40]]
        elif n == "boiler":
            cells = [[188, G + 2, 196], [187, G + 2, 196], [189, G + 2, 196], [188, G + 1, 196], [188, G + 3, 196]]
        else:
            cells = [[258, G + 2, 149], [258, G + 2, 150], [258, G + 2, 151], [258, G + 1, 150], [258, G + 3, 150]]
        w["graffiti"] = cells


def props():
    """Мелочи: урны, пожарные щиты, лавки у казарм, стенды, указатели, клумбы с побелёнными бордюрами."""
    for (x1, x2) in ((42, 86), (94, 138), (146, 190)):
        for x in (x1 + 4, x2 - 6):
            S.set(x, G, 62, stairs_st("spruce", 'north')); S.set(x + 1, G, 62, stairs_st("spruce", 'north'))
            S.set(x + 2, G, 62, B("cauldron"))
        # клумба
        for x in range(x1 + 8, x1 + 14):
            for z in (60, 61):
                if S.is_air(x, G, z):
                    S.set(x, G - 1, z, B("grass_block", snowy="false")); S.set(x, G, z, B(random.choice(["red_tulip", "orange_tulip", "poppy", "dandelion", "cornflower"])))
    # пожарный щит у столовой и автопарка
    for (x, z, f) in ((200, 90, 'west'), (99, 180, 'east'), (150, 112, 'north')):
        S.set(x, G, z, B("red_concrete")); S.set(x, G + 1, z, B("red_concrete"))
        S.set(x + FACES[f][0], G, z + FACES[f][1], B("cauldron") if False else B("red_terracotta"))
    # указатели на перекрёстках
    for (x, z, rot, lines) in ((154, 165, 8, ["↑ ПЛАЦ", "← СТРІЛЬБИЩЕ", "→ ШТАБ", "↓ КПП"]), (195, 70, 4, ["← КАЗАРМИ", "↓ ЇДАЛЬНЯ", "→ ШТАБ", ""])):
        post_sign(x, G, z, rot, lines)


def defenses():
    """Мешки с песком у КПП и оружейки, «ежи» у дороги, маскировочные сети над техникой."""
    sandbags(140, 218, 'south')
    sandbags(216, 138, 'south', 5)
    for (x, z) in ((142, 236), (157, 236), (138, 241), (161, 241)):     # противотанковые «ежи» вдоль дороги
        for d in (-1, 0, 1):
            S.set(x + d, G + (1 if d == 0 else 0), z, B("iron_bars", east="true", west="true", north="false", south="false", waterlogged="false"))
            S.set(x, G + (1 if d == 0 else 0), z + d, B("iron_bars", east="false", west="false", north="true", south="true", waterlogged="false"))
        S.set(x, G, z, B("polished_blackstone"))
    # сетка над стоянкой у гаража
    for x in range(93, 99):
        for z in range(176, 197):
            n = noise2(x * 2.1, z * 2.1, 13)
            if S.is_air(x, G + 4, z): S.set(x, G + 4, z, B("green_carpet" if n > 0.55 else "brown_carpet" if n > 0.3 else "black_carpet" if n < 0.12 else "green_carpet"))
    for (x, z) in ((93, 176), (98, 176), (93, 196), (98, 196), (93, 186), (98, 186)):
        for y in range(G, G + 4): S.set(x, y, z, B("spruce_fence", east="false", west="false", north="false", south="false", waterlogged="false"))


def truck(x, z, face='east', body="green"):
    """Армейский грузовик из блоков (КрАЗ/Урал): кабина, кузов под тентом, колёса, фары, запаска."""
    dx, dz = FACES[face]
    ux, uz = -dz, dx                       # вправо
    def P(a, b, y, st):                    # a — вперёд, b — вбок
        S.set(x + dx * a + ux * b, G + y, z + dz * a + uz * b, st)
    col = {"green": "green_concrete", "olive": "green_terracotta"}[body]
    for a in range(-6, 3):
        for b in (-1, 0, 1):
            P(a, b, 0, B("black_concrete") if a in (-5, -4, -1, 1) and b != 0 else B("gray_concrete"))   # рама и колёса
    for b in (-1, 0, 1):
        for y in (1, 2): P(2, b, y, B(col)); P(1, b, y, B(col))
        P(2, b, 1, B(col)); P(3, b, 1, B(col))
        P(2, b, 2, pane(None, 'x' if face in ('east', 'west') else 'z') if b != 0 else B(col))
        P(1, b, 3, B(col)); P(2, b, 3, B(f"{col}"))
    P(3, -1, 1, B("redstone_lamp", lit="false")); P(3, 1, 1, B("redstone_lamp", lit="false")); P(3, 0, 1, B("iron_bars", east="true", west="true", north="true", south="true", waterlogged="false"))
    for a in range(-6, 0):
        for b in (-1, 0, 1):
            P(a, b, 1, B("spruce_planks") if b == 0 else B(col))
            P(a, b, 2, B("green_wool") if b != 0 else "#air")
            P(a, b, 3, B("green_wool"))
    P(-7, 0, 1, B("black_concrete"))


def extras():
    """Штаб: герб и флаги над входом, антенна; столовая: контейнеры для мусора, ящики у чёрного хода;
    оружейка — своё ограждение; стела «Навчальний центр» у дороги; грузовики в автопарке."""
    for x in (221, 224, 227, 230):
        S.set(x, G + 6, 63, B("blue_wall_banner", facing="south") if x in (221, 230) else B("yellow_wall_banner", facing="south"))
    for y in range(G + 16, G + 22): S.set(244, y, 42, B("iron_bars", east="false", west="false", north="false", south="false", waterlogged="false"))
    S.set(244, G + 22, 42, B("lightning_rod", facing="up", powered="false", waterlogged="false"))
    S.set(206, G + 17, 44, B("light_gray_concrete")); S.set(206, G + 18, 44, B("white_concrete")); S.set(207, G + 18, 44, B("end_rod", facing="east"))
    # мусорные контейнеры у столовой
    for x in (250, 252):
        for z in (78, 79):
            S.set(x, G, z, B("dark_prismarine") if False else B("green_terracotta"))
        S.set(x, G + 1, 78, B("dark_oak_trapdoor", facing="north", half="bottom", open="false", powered="false", waterlogged="false"))
    for z in range(82, 90, 2):
        S.set(250, G, z, B("barrel", facing="up", open="false")); S.set(251, G, z, B("spruce_planks")) if z % 4 == 0 else None
    # ограждение оружейки (решётка с калиткой к двери)
    ax1, az1, ax2, az2 = 203, 115, 229, 140
    for x in range(ax1, ax2 + 1):
        for z in (az1, az2):
            if az2 == z and 209 <= x <= 212: continue
            for y in (G, G + 1): bars(x, y, z, 'x')
    for z in range(az1, az2 + 1):
        for x in (ax1, ax2):
            for y in (G, G + 1): bars(x, y, z, 'z')
    for x in (208, 213):
        for y in range(G, G + 3): S.set(x, y, az2, B("polished_andesite"))
    zone("armory", ax1, az1, ax2, az2)
    # стела у дороги
    sx, sz = 140, 238
    for x in range(sx, sx + 7):
        for y in range(G, G + 4):
            S.set(x, y, sz, B("polished_andesite") if y < G + 3 else B("polished_andesite_slab", type="bottom", waterlogged="false"))
    for x in range(sx + 1, sx + 6):
        S.set(x, G + 2, sz + 1, B("yellow_wall_banner", facing="south") if x % 2 else B("blue_wall_banner", facing="south"))
    S.set(sx + 3, G + 1, sz + 1, B("dark_oak_wall_sign", facing="south", waterlogged="false"))
    S.bes.append(('sign', sx + 3, G + 1, sz + 1, ["НАВЧАЛЬНИЙ", "ЦЕНТР", "в/ч А-0000", ""]))
    # грузовики на стоянке у гаража (под сеткой)
    truck(95, 187, 'north')
    truck(76, 203, 'west', "olive")


def spawns_outdoor():
    """Посты охраны, патрули, новобранцы (их распорядок ведёт мод)."""
    for (x, z) in ((150, 207), (210, 136), (225, 64), (161, 190)):
        spawn(x, G, z, "guard")
        M["posts"].append([x, G, z])
    for k in range(10):
        spawn(130 + (k % 5) * 3, G, 140 + (k // 5) * 3, "recruit")
    M["patrol"].append([[40, G, 110], [255, G, 110], [255, G, 168], [40, G, 168]])
    M["patrol"].append([[198, G, 70], [198, G, 164], [118, G, 164], [118, G, 70]])


def export_markers(path):
    M["spawns"] = len(S.spawns)
    json.dump(M, open(path, "w"), ensure_ascii=False, indent=1)
    print("markers", path)


# ---------------------------------------------------------------- запуск
if __name__ == "__main__":
    terrain()
    river()
    fences()
    weak_spots()
    culvert()
    roads()
    buildings()
    kpp()
    garage()
    boiler_house()
    water_tower(214, 182)
    parade()
    obstacle_course()
    shooting_range()
    sports_ground()
    smoking_area()
    graffiti()
    props()
    extras()
    supply_yard()
    defenses()
    lamps()
    trees()
    spawns_outdoor()
    out = sys.argv[1] if len(sys.argv) > 1 else "../../src/main/resources/bpla_threat/training_camp.bin"
    from deco import drop_loose
    drop_loose()
    export(out)
    export_markers(out.replace(".bin", ".json"))
    import preview
    preview.top(S, "/tmp/camp_top.png", 3)
