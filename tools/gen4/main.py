import sys, time
import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
t0 = time.time()
from core import *
from furniture import *
from arch import *
from msite import *
import msite as SITE
from buildings import *
from camp import *
from deco import tree, STATS as DSTATS

random.seed(2014)
build_terrain()
grand_steps()
retaining_walls()
print("terrain", round(time.time() - t0, 1))

# ---------- северная сторона Крещатика ----------
stalin_B(16, 50, 51, 83, 'south', G, 6, tower_end='east')
post_office(56, 50, 103, 83)
stalin_A(112, 16, 166, 36, 'south', G + 3, 5, shops=[["КНИГАРНЯ"], ["КАВ'ЯРНЯ"], ["ОПТИКА"], ["ГАСТРОНОМ"]])
stalin_C(170, 16, 224, 36, 'south', G + 3, 5)
trade_unions(230, 52, 281, 83)
stalin_C(285, 52, 303, 83, 'south', G, 5)
# ---------- южная сторона ----------
stalin_A(16, 126, 62, 157, 'north', G, 6, shops=[["АПТЕКА"], ["ГАСТРОНОМ"], ["КАВ'ЯРНЯ"], ["ГОДИННИКИ"]])
hotel(*SITE.HOTEL, HOTEL_Y)
october_palace(254, 196, 300, 226, int(SITE.HTOP[270, 196]) + 1)
# вставки между домами Крещатика (вместо щелей шириной 3–4 блока)
from buildings import gap_infill
gap_infill(52, 55, 50, 83, G, 'south')
gap_infill(167, 169, 16, 36, G + 3, 'south')
gap_infill(282, 284, 52, 83, G, 'south')
print("buildings", round(time.time() - t0, 1))

# ---------- площадь ----------
yP = G + 5
main_stage(138, 160, yP)
independence_monument(150, 184)
glass_vault(70, 132, 99, 149, G, 8)
round_dome(114, 140, 7, G, globe=True)
round_dome(84, 160, 3, G + 4) if False else None
liadski_gate(128, 140, G)
fountain(122, 56, G, 6, 4)
founders_monument(146, 56, G)
yolka(178, 64, G, 28)
underground()
print("square+underground", round(time.time() - t0, 1))

# ---------- лагерь ----------
cycle = ["army_big", "dome", "army_mid", "region", "vestibule", "army_big", "tea", "dome", "army_mid", "hut", "medic",
         "army_big", "chapel", "vestibule", "region", "army_mid", "dome", "kitchen"]
random.shuffle(cycle)
yR = G - 1
for (xa, xb) in ((24, 126), (194, 296)):
    tent_row(xa, xb, 103, yR, 'south', cycle, (2, 4))
    tent_row(xa + 3, xb, 107, yR, 'north', cycle[::-1], (2, 4))
# кухни и обогрев у Дома профсоюзов, медики и часовня в северо-западной части
place_tent("kitchen", 200, 44, G, 'south', ["ПОЛЬОВА", "КУХНЯ"])
place_tent("tea", 214, 70, G, 'west', ["ЧАЙ"])
place_tent("medic", 112, 70, G, 'east', ["МЕДПУНКТ"])
place_tent("chapel", 196, 70, G, 'south', ["КАПЛИЦЯ"])
place_tent("hut", 222, 44, G, 'south')
# нижняя часть площади к востоку от сцены — ряды палаток с проходами
for zz, face in ((128, 'south'), (139, 'north')):
    tent_row(168, 228, zz + (10 if face == 'south' else 0), G, face, ["army_mid", "dome", "region", "vestibule", "army_big", "hut"], (3, 5))
# места обогрева с группами людей (2–5)
heat = [(60, 105), (90, 105), (110, 105), (150, 98), (170, 112), (210, 105), (250, 105), (280, 105), (125, 75), (190, 80),
        (160, 145), (200, 135), (140, 135), (100, 155) if False else (60, 88), (236, 140)]
for (x, z) in heat:
    y = int(SITE.HTOP[x, z]) + 1
    if S.is_air(x, y, z) and S.is_air(x, y + 1, z):
        heating_barrel(x, y, z)
        for k in range(random.randint(2, 4)):
            spawn(x + random.choice([-2, -1, 1, 2]), y, z + random.choice([-2, -1, 1, 2]), random.choice(["regular", "regular", "selfdefense", "volunteer"]))
# толпа перед сценой
for i in range(14):
    x = 140 + random.randint(-12, 14); z = 140 + random.randint(-8, 6)
    spawn(x, int(SITE.HTOP[x, z]) + 1, z, random.choice(["regular"] * 4 + ["selfdefense"]))
# баррикады: концы Крещатика и Институтская
barricade(18, 84, 22, 125, G - 1, 5, 0, gate=(18, 103, 22, 107))
barricade(297, 84, 301, 125, G - 1, 5, 1, gate=(297, 103, 301, 107))
barricade(232, 150, 247, 153, int(SITE.HTOP[240, 150]) + 1, 4, 2, gate=(238, 150, 241, 153))
from mdeco import barricade_supplies
barricade_supplies(18, 84, 22, 125, G - 1, 1, 0)
barricade_supplies(297, 84, 301, 125, G - 1, -1, 0)
barricade_supplies(232, 150, 247, 153, int(SITE.HTOP[240, 150]) + 1, 0, -1)
for (x, z) in ((27, 95), (27, 114), (292, 95), (292, 114), (236, 146), (244, 146)):   # бочки с огнём у баррикад
    y = int(SITE.HTOP[x, z]) + 1
    if S.is_air(x, y, z) and S.is_air(x, y + 1, z): heating_barrel(x, y, z)
print("camp", round(time.time() - t0, 1))

# ---------- благоустройство ----------
kinds = ["chestnut", "chestnut", "linden"]
ti = 0
for x in range(30, 296, 13):
    for z in (87, 122):
        if 100 <= x <= 118 or 102 <= x <= 112: continue
        if any(S.get(x, G, z + dz) not in ("#air", "#keep") for dz in (-1, 0, 1)): continue
        tree(x, G, z, ["oak", "fancy_oak", "oak", "birch"][ti % 4]); ti += 1
for (x, z) in [(120, 46), (160, 44), (186, 48), (214, 58), (70, 190), (40, 200), (52, 175), (30, 220), (90, 215), (110, 228),
               (260, 150), (285, 160), (270, 175), (295, 140), (250, 238) if False else (240, 230), (226, 210)]:
    y = int(SITE.HTOP[x, z]) + 1
    if S.is_air(x, y, z): tree(x, y, z, random.choice(["spruce", "spruce", "oak", "birch", "fancy_oak"])); ti += 1
for x in range(24, 300, 26):           # фонарные столбы реже — свет перенесён к палаткам и на стены
    if 100 <= x <= 118: continue
    lamp_tall(x + 6, 91, G - 1, 'z', 1) if S.is_air(x + 6, G - 1, 91) or True else None
    lamp_tall(x + 6, 118, G - 1, 'z', -1)
for (x, z) in [(115, 50), (135, 70), (160, 50), (190, 66), (215, 76), (80, 128), (100, 147), (125, 147), (175, 147), (200, 147),
               (230, 128), (236, 170), (244, 190), (236, 210), (244, 228)]:
    y = int(SITE.HTOP[x, z]) + 1
    if S.is_air(x, y, z): lamp_historic(x, z, y)
for (x, z, ax) in [(40, 85, 'x'), (74, 85, 'x'), (130, 84, 'x'), (250, 85, 'x'), (40, 124, 'x'), (80, 124, 'x'), (140, 48, 'x'), (170, 48, 'x')]:
    if S.is_air(x, G, z): street_bench(x, z, G, ax)
kiosk(60, 85, G, ["КІОСК", "Преса"], 'south') if False else None
kiosk(80, 121, G, ["ПРЕСА"], 'north')
kiosk(268, 86, G, ["КІОСК"], 'south') if S.is_air(268, G, 86) else None
for (x, z, f, lines) in ((26, 86, 'south', ["ХРЕЩАТИК"]), (120, 84, 'south', ["МАЙДАН", "НЕЗАЛЕЖНОСТІ"]), (240, 128, 'north', ["ВУЛИЦЯ", "ІНСТИТУТСЬКА"])):
    y = int(SITE.HTOP[x, z]) + 1
    if S.is_air(x, y, z): post_sign(x, y, z, {'south': 0, 'north': 8}[f], lines)
flag_pole(170, 152, G + 5, 9, 'ua') if False else None
snow_pass(SITE.HTOP, SITE.ZONE, (BELT, W - BELT), (BELT, D - BELT))
print("details", round(time.time() - t0, 1))

S.rally = S.rally
from checks import doors_check, stairs_check, light_check_and_fix
print("проверки:")
doors_check()
from checks import fix_double_doors, attach_fix; fix_double_doors(); attach_fix()
stairs_check()
light_check_and_fix(S.belt == 0)
print("palette", len(S.pal), "bes", len(S.bes), "spawns", len(S.spawns), "fires", len(S.fires))
import lootpass
lootpass.run()
validate()
print("after validate: bes", len(S.bes), "spawns", len(S.spawns))
np.save('/tmp/maidan_grid_core.npy', S.g)
# ---------- проверка камер для скриншотов: не в блоке, пол под ногами, 3 клетки обзора, без NPC вплотную ----------
import math
from interior import REPORT as _REP
from deco import _ENT_CELLS as _EC
_sp = [(sx, sy, sz) for (sx, sy, sz, _r) in S.spawns]
def _view_ok(x, y, z, yaw, look=3):
    xi, zi, yi = int(math.floor(x)), int(math.floor(z)), int(y)
    if not (S.is_air(xi, yi, zi) and S.is_air(xi, yi + 1, zi)) or not S.solid(xi, yi - 1, zi): return False
    dx, dz = -math.sin(math.radians(yaw)), math.cos(math.radians(yaw))
    for k in range(1, look + 1):
        cx, cz = int(math.floor(x + dx * k)), int(math.floor(z + dz * k))
        if not S.is_air(cx, yi + 1, cz) or (cx, yi + 1, cz) in _EC: return False
    for (sx, sy, sz) in _sp:
        if abs(sy - yi) <= 1 and (sx + 0.5 - x) ** 2 + (sz + 0.5 - z) ** 2 < 6.5: return False
    return True
def _fix_view(v, tent=False):
    x, y, z, yaw, pitch = v
    look = 2 if tent else 3
    if _view_ok(x, y, z, yaw, look): return v
    dx, dz = -math.sin(math.radians(yaw)), math.cos(math.radians(yaw))
    for back in ((0, -1) if tent else (1, 0, -1, 2)):     # палатку не покидаем: только вбок/вперёд
        for side in (0, 1, -1):
            nx, nz = x - dx * back + dz * side, z - dz * back - dx * side
            nx, nz = math.floor(nx) + 0.5, math.floor(nz) + 0.5
            if _view_ok(nx, y, nz, yaw, look): return (nx, y, nz, yaw, pitch)
    return None
_bad = 0
GOOD_VIEWS = set()
for i, r in enumerate(_REP):
    vs = [_fix_view(v, r[0].startswith("P")) for v in r[-1]]
    if r[-1] and all(v is not None for v in vs):
        GOOD_VIEWS.add(i); _REP[i] = r[:-1] + (vs,)
    else: _bad += 1
print("камеры: комнат без хорошего вида", _bad)
PAD = 12
pad_belt(PAD)
export(sys.argv[1] if len(sys.argv) > 1 else '/tmp/maidan5.bin')
np.save('/tmp/maidan_grid.npy', S.g)
json.dump(S.pal, open('/tmp/maidan_pal.json', 'w'))
print("done", round(time.time() - t0, 1))
from deco import STATS
from interior import REPORT
# ---------- виды для скриншотов из клиента ----------
from arch import CORR
def CORR_VIEW(i):
    x1, x2, zc, cw, y, b = CORR[min(i, len(CORR) - 1)]
    return (x1 + 1, y, zc + cw // 2, -90, 8)
seen = {}
lines = []
for r in [r for i, r in enumerate(REPORT) if i in GOOD_VIEWS] + [r for i, r in enumerate(REPORT) if i not in GOOD_VIEWS]:
    tid, var = r[0], r[1]
    k = (tid, var) if tid.startswith("P") else tid
    if k in seen or not r[-1]: continue
    seen[k] = 1
    for i, (x, y, z, yaw, pitch) in enumerate(r[-1]):
        lines.append(f"{tid}{var}_{i} {x + PAD:.1f} {y} {z + PAD:.1f} {yaw} {pitch} 0")
night = [l for l in lines if l.split()[0][:3] in ("T06", "T10", "T14", "T20", "T22", "T30", "T38", "T42", "T28", "T34") and l.split()[0].endswith("_0")]
lines += [l.replace("_0 ", "_night ").rsplit(" ", 1)[0] + " 1" for l in night]
for name, (x, y, z, yaw, pitch) in {"over_maidan": (160, 95, 300, 180, 30), "over_khreshchatyk_w": (-20, 70, 110, -90, 20),
                                     "over_khreshchatyk_e": (350, 70, 110, 90, 20), "street_level": (60, 33, 105, -90, 5),
                                     "monument": (150, 38, 140, 0, 10), "hotel_steps": (190, 37, 186, 0, 5), "camp": (90, 34, 112, -60, 15),
                                     "globus_mall": (100, 26, 155, -90, 5),
                                     "facade_A_front": (139, G + 4, 52, 180, -22), "facade_C_front": (197, G + 4, 50, 180, -22),
                                     "facade_side_po": (108, G + 1, 66, 90, -28), "facade_B_corner": (60, G + 2, 98, 160, -18),
                                     "metro_nave": (34, 8, 100, -90, 5), "metro_train": (45, 8, 106, 0, 8), "metro_car_in": (40, 7, 110, -90, 5),
                                     "mall_north": (110, 27, 155, 180, 8), "mall_south": (80, 27, 156, 0, 8), "puzata": (70, 21, 154, -90, 8),
                                     "atrium_stairs": (81, 28, 152, 180, 35), "infill_post": (54, G + 2, 94, 180, -28), "lamp_close": (34, G + 2, 96, 135, -12),
                                     "globe_dome": (114, G + 7, 162, 180, -8), "metro_tunnel": (36, 8, 106, 90, 4), "shop_inside": (96, 27, 149, 180, 12),
                                     "corridor_1": CORR_VIEW(0), "corridor_2": CORR_VIEW(7), "corridor_3": CORR_VIEW(15), "yolka_near": (178, G + 6, 88, 180, -22), "belt_edge_n": (160, 60, -25, 0, 25), "over_night": (160, 95, 300, 180, 30)}.items():
    lines.append(f"{name} {x + PAD} {y} {z + PAD} {yaw} {pitch} {1 if 'night' in name else 0}")
vp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../src/gametest/resources/bpla_views.txt")
if len(sys.argv) > 1 and sys.argv[1].endswith("src/main/resources/bpla_threat/maidan.bin"):
    open(vp, "w").write("\n".join(lines) + "\n")      # виды — только вместе с настоящим шаблоном мода
print("views", len(lines))
import collections
print("STATS", dict(STATS))
tp = collections.Counter(r[0] for r in REPORT)
print("templates used", len(tp), sorted(tp.items()))
low = [r for r in REPORT if r[4] < 0.5]
print("rooms", len(REPORT), "free<0.5:", len(low), low[:15])
json.dump(REPORT, open('/tmp/maidan_rooms.json', 'w'))
