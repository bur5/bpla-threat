"""Интерьеры v5 по ТЗ №2: библиотека модулей M01–M72, светильники L01–L12, шаблоны комнат T01–T51 с вариантами A/B/C.
Комната описывается в локальных координатах: u — вдоль задней стены (0 — запад), v — вглубь от задней стены (0 — у задней стены,
D-1 — у стены с дверью). Стены: N — задняя (обычно наружная, с окнами), S — с дверью, W/E — перегородки.
Модули ставятся во «фреймах» стен: a — вдоль стены, d — от стены в комнату."""
from core import *
from furniture import put, chair, sofa, bed, bookcase, shelf, coat_rack, drying_line, firewood, stove_burzhuika, generator, screen
from deco import *
from deco import _ENT_CELLS
import numpy as np

LV = {'n': (0, -1), 's': (0, 1), 'e': (1, 0), 'w': (-1, 0)}
LOPP = {'n': 's', 's': 'n', 'e': 'w', 'w': 'e'}
REPORT = []            # строки отчёта по комнатам
HIST = {}              # шаблон → последние варианты (защита от повторов)
VAR_SHARE = {"tu": (15, 50, 35), "post": (55, 35, 10), "hotel": (45, 45, 10), "flat": (30, 55, 15), "shop": (45, 45, 10),
             "camp": (15, 50, 35), None: (35, 45, 20)}
FOODS_TABLE = ["bread", "apple", "baked_potato", "cooked_beef", "cooked_chicken", "beetroot_soup", "mushroom_stew", "cookie",
               "carrot", "cooked_porkchop", "pumpkin_pie", "melon_slice", "cooked_cod", "cooked_mutton"]
FOODS_RAW = ["potato", "carrot", "beetroot", "apple", "bread", "beef", "chicken", "porkchop", "cod", "mutton"]
DISHES = ["bowl", "glass_bottle", "bowl", "glass_bottle"]
WOODS = ["spruce", "dark_oak", "oak", "birch"]
SOFT = ["red", "brown", "green", "gray", "blue", "orange", "light_gray"]
RUGS = [("red", "brown"), ("brown", "red"), ("green", "brown"), ("red", "black"), ("gray", "brown"), ("blue", "gray"), ("brown", "black")]


def pick_var(tid):
    share = VAR_SHARE["shop"] if "T42" <= tid <= "T50" else VAR_SHARE.get(S.bld, VAR_SHARE[None])
    v = random.choices("ABC", weights=share)[0]
    h = HIST.setdefault(tid, [])
    if len(h) >= 2 and h[-1] == h[-2] == v:
        v = random.choice([x for x in "ABC" if x != v])
    h.append(v)
    return v


class Room5:
    def __init__(L, r):
        L.r = r
        L.x1, L.y, L.h = r.x1, r.y, r.h
        L.bz = r.back_z(); L.inw = r.inward(); L.idz = FACES[L.inw][1]
        L.W = r.x2 - r.x1 + 1
        L.D = abs(r.z2 - r.z1) + 1
        L.occ = np.zeros((L.W, L.D), np.int8)      # 0 свободно, 1 мебель, 2 проход (резерв), 4 спальник/мягкое на полу
        L.du = min(max(r.door_x - r.x1, 0), L.W - 1)
        L.food0 = STATS['food_visible']
        L.ents0 = STATS['frames'] + STATS['paintings']
        L.wood = random.choice(WOODS)
        L.table = random.choice(["birch", "oak"]) if L.wood in ("dark_oak", "spruce") else random.choice(["spruce", "dark_oak"])
        L.soft = random.choice(SOFT)
        L.rug = random.choice(RUGS)
        L.mirror = random.random() < 0.5            # половина комнат — зеркальная расстановка
        L.lamps = []
        # проход от двери вглубь комнаты
        for v in range(L.D - 1, max(-1, L.D // 2 - 1), -1):
            L.occ[L.du, v] = 2
        if L.D >= 3: L.occ[L.du, L.D - 2] = 2
        L.reserve_doors()

    def reserve_doors(L):
        """Любая дверь в стенах комнаты: две клетки перед ней остаются свободными."""
        for u in range(L.W):
            for v in range(L.D):
                if not (u in (0, L.W - 1) or v in (0, L.D - 1)): continue
                for du, dv in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    if L.inside(u + du, v + dv): continue
                    x, z = L.xz(u + du, v + dv)
                    if "_door" in (S.get(x, L.y, z) or ""):
                        L.occ[u, v] = 2
                        if L.inside(u - du, v - dv) and L.occ[u - du, v - dv] == 0: L.occ[u - du, v - dv] = 2

    def xz(L, u, v):
        return L.x1 + u, L.bz + L.idz * v

    def wf(L, f):
        """Локальное направление → мировое."""
        return {'n': OPP[L.inw], 's': L.inw, 'e': 'east', 'w': 'west', 'up': 'up', 'down': 'down'}[f]

    def inside(L, u, v):
        return 0 <= u < L.W and 0 <= v < L.D

    def free_ratio(L):
        return float(np.mean((L.occ == 0) | (L.occ == 2)))


class Fr:
    """Фрейм размещения: origin (u0,v0), направления 'pa' (вдоль) и 'in' (вглубь) в локальных буквах."""

    def __init__(F, L, u0, v0, pa, inn):
        F.L, F.u0, F.v0, F.pa, F.inn = L, u0, v0, pa, inn

    def uv(F, a, d):
        pu, pv = LV[F.pa]; iu, iv = LV[F.inn]
        return F.u0 + pu * a + iu * d, F.v0 + pv * a + iv * d

    def face(F, rel):
        return F.L.wf({'in': F.inn, 'out': LOPP[F.inn], 'pa': F.pa, 'na': LOPP[F.pa]}[rel])

    def xyz(F, a, d, dy):
        u, v = F.uv(a, d)
        x, z = F.L.xz(u, v)
        return x, F.L.y + dy, z

    def ok(F, a, d, allow_path=False):
        u, v = F.uv(a, d)
        if not F.L.inside(u, v): return False
        o = F.L.occ[u, v]
        if not (o == 0 or (allow_path and o == 2)): return False
        x, y, z = F.xyz(a, d, 0)
        return S.is_air(x, y, z)

    def rect_ok(F, a, w, d0, dd):
        return all(F.ok(a + i, d0 + j) for i in range(w) for j in range(dd))

    def mark(F, a, d, val=1):
        u, v = F.uv(a, d)
        if F.L.inside(u, v): F.L.occ[u, v] = max(F.L.occ[u, v], val) if val != 2 else F.L.occ[u, v]

    def set(F, a, d, dy, st, occ=1, force=True):
        x, y, z = F.xyz(a, d, dy)
        u, v = F.uv(a, d)
        if not F.L.inside(u, v): return False
        if not force and not S.is_air(x, y, z): return False
        if dy >= F.L.h: return False
        S.set(x, y, z, st)
        if dy == 0 and occ: F.mark(a, d, occ)
        return True

    def top(F, a, d, dy, item):
        """Рамка лёжа на блоке (a,d,dy-1); часть предметов — настоящими блоками (меньше «наклеек»)."""
        x, y, z = F.xyz(a, d, dy)
        if dy >= F.L.h - 1: return False
        real = REAL_TOP.get(item)
        if real and random.random() < 0.4 and S.is_air(x, y, z) and (x, y, z) not in _ENT_CELLS:
            S.set(x, y, z, real()); STATS['real_top'] += 1
            if item in FOODS: STATS['food_visible'] += 1
            return True
        return frame(x, y, z, 'up', item, rot=random.randint(0, 7))

    def front(F, a, d, dy, item, rel='in'):
        """Рамка на грани блока (a,d,dy), обращённой в rel."""
        iu, iv = LV[{'in': F.inn, 'out': LOPP[F.inn], 'pa': F.pa, 'na': LOPP[F.pa]}[rel]]
        u, v = F.uv(a, d)
        x, z = F.L.xz(u + iu, v + iv)
        if not F.L.inside(u + iu, v + iv): return False
        return frame(x, F.L.y + dy, z, F.face(rel), item)

    def wallframe(F, a, dy, item):
        """Рамка на самой стене (за d=0)."""
        x, y, z = F.xyz(a, 0, dy)
        return frame(x, y, z, F.face('in'), item)


FOODS = {"bread", "apple", "cookie", "baked_potato", "cooked_beef", "carrot", "beetroot_soup", "pumpkin_pie", "potato", "beetroot", "bowl", "mushroom_stew"}
REAL_TOP = {
    "pumpkin_pie": lambda: B("cake", bites="2"),
    "potato": lambda: B("decorated_pot", facing="north", cracked="false", waterlogged="false"),
    "carrot": lambda: B("decorated_pot", facing="north", cracked="false", waterlogged="false"),
    "flower_pot": lambda: B(random.choice(["potted_red_tulip", "potted_fern", "flower_pot", "potted_azure_bluet"])),
    "decorated_pot": lambda: B("decorated_pot", facing="north", cracked="false", waterlogged="false"),
    "glass_bottle": lambda: B("candle", candles=str(random.randint(1, 3)), lit="true", waterlogged="false"),
    "paper": lambda: B("white_carpet"), "book": lambda: B("candle", candles="1", lit="true", waterlogged="false"),
}


def wall(L, side):
    W, D = L.W, L.D
    if getattr(L, 'mirror', False) and side in 'WE': side = 'E' if side == 'W' else 'W'   # зеркальная планировка
    if side == 'N': return Fr(L, 0, 0, 'e', 's')
    if side == 'S': return Fr(L, 0, D - 1, 'e', 'n')
    if side == 'W': return Fr(L, 0, 0, 's', 'e')
    return Fr(L, W - 1, 0, 's', 'w')


def wall_len(L, side):
    return L.W if side in 'NS' else L.D


# ============================ МОДУЛИ (в координатах фрейма) ============================
# Каждый: f(F, a, var) → занятая ширина (0 — не поместилось). Глубина ≤ 2.
def need(F, a, w, dd=1):
    return F.rect_ok(a, w, 0, dd)


def M01_desk(F, a, var, journalist=False):
    if not (need(F, a, 2, 1) and F.ok(a, 1)): return 0
    L = F.L
    F.set(a, 0, 0, B(f"{L.wood}_planks")); F.set(a + 1, 0, 0, B("barrel", facing=F.face('in'), open="false"))
    F.set(a, 1, 0, stairs_st(L.wood, F.face('in')), occ=1)               # стул: сидящий смотрит на стол
    F.top(a + 1, 0, 1, random.choice(["paper", "book", "writable_book"]))
    if journalist or var != 'A':
        F.set(a, 0, 1, trap_st("dark_oak", F.face('out'), "bottom", True), occ=0, force=False)   # монитор
    elif random.random() < 0.6:
        desk_lamp(F, a)
    if journalist:
        F.wallframe(a + 1, 2, random.choice(["clock", "compass", "map"]))
    if var == 'C' or journalist: F.wallframe(a, 2, "paper")
    if var != 'A' and random.random() < 0.5: F.top(a + 1, 0, 1, "glass_bottle")
    return 2


def M02_table(F, a, var, w=3, items=None, top=None, d0=0):
    if not F.rect_ok(a, w, d0, 2): return 0
    t = top or F.L.table
    for i in range(w):
        for j in range(2):
            F.set(a + i, d0 + j, 0, slab_st(t, "top") if (i, j) not in ((0, 0), (w - 1, 1)) else B("barrel", facing="up", open="false"))
    n = {'A': 2, 'B': 3, 'C': 4}[var]
    its = list(items or ["paper", "book", "bread", "glass_bottle"])
    cells = [(i, j) for i in range(w) for j in range(2)]
    random.shuffle(cells)
    for (i, j) in cells[:n]:
        F.top(a + i, d0 + j, 1, random.choice(its))
    return w


def M03_dining(F, a, var, w=3, d0=0, chairs=True, cloth=None):
    """Обеденный стол w×1 (в центре: d0 — строка), стулья по обе стороны вдоль, еда в рамках."""
    if not F.rect_ok(a, w, d0, 1): return 0
    for i in range(w):
        F.set(a + i, d0, 0, slab_st(F.L.table, "top") if not cloth else B(f"{cloth}_wool"))
        if chairs:
            for (dd, rel) in ((-1, 'in'), (1, 'out')):
                if F.ok(a + i, d0 + dd, True) and random.random() < 0.92:
                    F.set(a + i, d0 + dd, 0, stairs_st(F.L.wood, F.face(rel if dd < 0 else 'in') if False else F.face('out' if dd < 0 else 'in')))
        k = {'A': 0.35, 'B': 0.8, 'C': 0.9}[var]
        if random.random() < k: F.top(a + i, d0, 1, random.choice(FOODS_TABLE + DISHES))
    return w


def M05_armchair(F, a, var):
    if not need(F, a, 1): return 0
    F.set(a, 0, 0, stairs_st("dark_oak", F.face('out')))
    return 1


def M06_sofa(F, a, var, n=3, d0=0):
    if not F.rect_ok(a - 1, n + 2, d0, 1): return 0
    for i in range(n): F.set(a + i, d0, 0, stairs_st("dark_oak" if F.L.wood != "birch" else "spruce", F.face('out')))
    F.set(a - 1, d0, 0, trap_st("dark_oak", F.face('na'), "bottom", True))
    F.set(a + n, d0, 0, trap_st("dark_oak", F.face('pa'), "bottom", True))
    return n + 2


def M07_coffee(F, a, var, d0=1):
    if not F.rect_ok(a, 2, d0, 1): return 0
    for i in range(2): F.set(a + i, d0, 0, slab_st("dark_oak", "top"))
    F.top(a + random.randint(0, 1), d0, 1, random.choice(["book", "cookie", "apple", "paper"]))
    return 2


def M08_bench(F, a, var, n=3):
    if not need(F, a, n): return 0
    for i in range(n): F.set(a, 0, 0, None) if False else F.set(a + i, 0, 0, slab_st(F.L.wood, "top"))
    return n


def M09_folding(F, a, var, d0=0):
    if not F.rect_ok(a, 2, d0, 1): return 0
    for i in range(2): F.set(a + i, d0, 0, slab_st("birch", "top"))
    for i in range(2):
        if random.random() < 0.7: F.top(a + i, d0, 1, random.choice(["bread", "apple", "glass_bottle", "cookie", "paper"]))
    return 2


def M10_reception(F, a, var, n=5, d0=1):
    """Стойка регистрации: корпус перевёрнутыми ступенями лицом к посетителю, на ней — книга, бумага, «телефон»."""
    if not F.rect_ok(a, n, d0, 1): return 0
    for i in range(n): F.set(a + i, d0, 0, stairs_st("dark_oak", F.face('out'), "top"))
    F.top(a + 1, d0, 1, "book"); F.top(a + n - 2, d0, 1, "paper")
    if var != 'A': F.top(a + n // 2, d0, 1, random.choice(["bread", "glass_bottle"]))
    F.set(a + n // 2, 0, 0, stairs_st(F.L.wood, F.face('out')), force=False)        # стул сотрудника
    return n


def M11_wardrobe(F, a, var):
    if not need(F, a, 2) or F.L.h < 4: return 0
    for i in range(2):
        for dy in range(2): F.set(a + i, 0, dy, B("barrel", facing=F.face('in'), open="false"))
        F.set(a + i, 0, 2, slab_st(F.L.wood))
    return 2


def M12_wallunit(F, a, var, n=4):
    if not need(F, a, n) or F.L.h < 4: return 0
    for i in range(n):
        F.set(a + i, 0, 0, B("barrel", facing=F.face('in'), open="false") if i % 2 == 0 else B(f"{F.L.wood}_planks"))
        mid = i == n // 2
        F.set(a + i, 0, 1, B("black_concrete") if (mid and var != 'C') else B("bookshelf") if i % 2 else
              B("chiseled_bookshelf", facing=F.face('in'), slot_0_occupied="true", slot_1_occupied="true", slot_2_occupied="false",
                slot_3_occupied="true", slot_4_occupied="false", slot_5_occupied="true"))
        F.set(a + i, 0, 2, trap_st(F.L.wood, F.face('in'), "top", False) if False else B(f"stripped_{F.L.wood if F.L.wood != 'dark_oak' else 'dark_oak'}_wood", axis="y"))
    return n


def M13_sideboard(F, a, var):
    if not need(F, a, 2) or F.L.h < 4: return 0
    for i in range(2):
        F.set(a + i, 0, 0, B(f"{F.L.wood}_planks"))
        F.set(a + i, 0, 1, B("glass"))
        F.set(a + i, 0, 2, slab_st(F.L.wood))
    F.top(a, 0, 1, "glass_bottle") if False else None
    return 2


def M14_archive(F, a, var, n=2):
    if not need(F, a, n) or F.L.h < 4: return 0
    for i in range(n):
        for dy in range(3): F.set(a + i, 0, dy, B("gray_concrete") if (i + dy) % 2 else B("dark_oak_planks"))
        F.front(a + i, 0, 1, random.choice(["paper", "book"])) if var != 'A' or i == 0 else None
    return n


def M15_rack(F, a, var, n=3, goods=None):
    """Металлический стеллаж: бочки внизу, полка-плита, товар/коробки сверху, рамки с маркировкой."""
    if not need(F, a, n) or F.L.h < 4: return 0
    goods = goods or ["barrel", "flower_pot", "decorated_pot"]
    for i in range(n):
        F.set(a + i, 0, 0, B("barrel", facing=F.face('in'), open="false"))
        F.set(a + i, 0, 1, slab_st("smooth_stone", "top"))
        g = random.choice(goods)
        st = B(g, facing="up", open="false") if g == "barrel" else B("decorated_pot", facing=F.face('in'), cracked="false", waterlogged="false") if g == "decorated_pot" else B(g, axis="y") if g in ("hay_block",) else B(g)
        if random.random() < {'A': 0.7, 'B': 0.85, 'C': 1}[var]: F.set(a + i, 0, 2, st)
        else: F.top(a + i, 0, 2, random.choice(["book", "paper", "bread"]))
    return n


def M16_wood_rack(F, a, var, n=3, decor="mixed", loot=None):
    if not need(F, a, n) or F.L.h < 4: return 0
    x, y, z = F.xyz(a, 0, 0)
    shelf(x, y, z, F.face('in') if False else F.face('in'), n, decor, F.L.wood, loot) if False else None
    for i in range(n):
        F.set(a + i, 0, 0, B("barrel", facing=F.face('in'), open="false") if i % 2 == 0 else B("chest", facing=F.face('in'), type="single", waterlogged="false"))
        if i % 2 == 1 and loot: S.bes.append(('chest',) + F.xyz(a + i, 0, 0) + (f"bpla_threat:chests/{loot}",))
        F.set(a + i, 0, 1, trap_st(F.L.wood, F.face('out'), "top"))
        if random.random() < 0.8:
            F.set(a + i, 0, 2, random.choice([B("barrel", facing="up", open="false"), B("hay_block", axis="y"), B("white_wool"), B("composter", level="0")]) if decor != "food" else random.choice([B("hay_block", axis="y"), B("barrel", facing="up", open="false"), B("melon"), B("pumpkin")]))
    return n


def M17_commode(F, a, var):
    if not need(F, a, 2): return 0
    for i in range(2): F.set(a + i, 0, 0, B(f"{F.L.wood}_planks"))
    F.top(a, 0, 1, "clock"); F.set(a + 1, 0, 1, B("potted_fern") if random.random() < 0.5 else B("flower_pot"), occ=0, force=False)
    return 2


def M18_books(F, a, var, n=2):
    if not need(F, a, n) or F.L.h < 4: return 0
    x, y, z = F.xyz(a, 0, 0)
    pa = F.face('pa')
    for i in range(n):
        for dy in range(2):
            F.set(a + i, 0, dy, B("bookshelf") if random.random() < 0.75 else B("chiseled_bookshelf", facing=F.face('in'), slot_0_occupied="true",
                  slot_1_occupied="false", slot_2_occupied="true", slot_3_occupied="true", slot_4_occupied="false", slot_5_occupied="true"))
        F.set(a + i, 0, 2, slab_st("dark_oak"))
    return n


def M19_cloakroom(F, a, var, n=3):
    if not need(F, a, n): return 0
    for i in range(n):
        c = random.choice(["black", "gray", "brown", "blue", "light_gray", "green"])
        F.set(a + i, 0, 0, B(f"{c}_wall_banner", facing=F.face('in')) if False else B(f"{c}_banner", rotation=str(0)))
    for i in range(n):
        F.wallframe(a + i, 2, random.choice(["leather_chestplate", "leather_helmet", "leather_boots"]))
    return n


def M20_stack(F, a, var, loot=None, labels=None):
    if not F.rect_ok(a, 2, 0, 2): return 0
    labels = labels or ["bread", "potato", "apple", "beetroot", "carrot", "cookie"]
    for i in range(2):
        for j in range(2):
            st = random.choice([B("barrel", facing=F.face('in'), open="false"), B("barrel", facing="up", open="false"), B("composter", level="0") if False else B("white_wool")])
            F.set(a + i, j, 0, st)
            if loot and i == j == 0: S.bes.append(('chest',) + F.xyz(a, 0, 0) + (f"bpla_threat:chests/{loot}",)) if "barrel" in st else None
            if random.random() < 0.5: F.set(a + i, j, 1, B("barrel", facing="up", open="false"), occ=0)
    for i in range(2):
        F.front(a + i, 1, 0, random.choice(labels))
    return 2


def M21_bed(F, a, var, color=None, stand=True):
    """Кровать изголовьем к стене + тумбочка с лампой/водой."""
    if not F.rect_ok(a, 1, 0, 2): return 0
    c = color or random.choice(["red", "blue", "light_gray", "brown", "green", "white"])
    x, y, z = F.xyz(a, 0, 0); x2, _, z2 = F.xyz(a, 1, 0)
    hf = F.face('out')            # изголовье к стене
    S.set(x, y, z, B(f"{c}_bed", facing=hf, part="head", occupied="false"))
    S.set(x2, y, z2, B(f"{c}_bed", facing=hf, part="foot", occupied="false"))
    F.mark(a, 0); F.mark(a, 1)
    w = 1
    if stand and F.ok(a + 1, 0):
        F.set(a + 1, 0, 0, B("barrel", facing="up", open="false"))
        r = random.random()
        if r < 0.5: desk_lamp(F, a + 1)
        else: F.top(a + 1, 0, 1, random.choice(["glass_bottle", "apple", "book", "cookie"]))
        w = 2
    return w


def M22_double_bed(F, a, var, color=None):
    if not F.rect_ok(a, 4, 0, 1) or not F.rect_ok(a + 1, 2, 1, 1): return 0
    c = color or random.choice(["red", "blue", "light_gray", "brown"])
    for i in (1, 2):
        x, y, z = F.xyz(a + i, 0, 0); x2, _, z2 = F.xyz(a + i, 1, 0)
        S.set(x, y, z, B(f"{c}_bed", facing=F.face('out'), part="head", occupied="false"))
        S.set(x2, y, z2, B(f"{c}_bed", facing=F.face('out'), part="foot", occupied="false"))
        F.mark(a + i, 0); F.mark(a + i, 1)
    for i in (0, 3):
        F.set(a + i, 0, 0, B("barrel", facing="up", open="false"))
        desk_lamp(F, a + i)
    return 4


def M23_sleeping_bag(F, a, var, d0=0, color=None):
    if not F.rect_ok(a, 1, d0, 2): return 0
    c = color or random.choice(["green", "blue", "gray", "brown", "cyan", "green", "blue"])
    head = random.choice(["white", "light_gray"])
    F.set(a, d0, 0, B(f"{head}_carpet"), occ=4); F.set(a, d0 + 1, 0, B(f"{c}_carpet"), occ=4)
    return 1


def M24_cot(F, a, var, d0=0):
    if not F.rect_ok(a, 1, d0, 2): return 0
    c = random.choice(["green", "gray", "brown", "light_gray"])
    x, y, z = F.xyz(a, d0, 0); x2, _, z2 = F.xyz(a, d0 + 1, 0)
    S.set(x, y, z, B(f"{c}_bed", facing=F.face('out'), part="head", occupied="false"))
    S.set(x2, y, z2, B(f"{c}_bed", facing=F.face('out'), part="foot", occupied="false"))
    F.mark(a, d0); F.mark(a, d0 + 1)
    return 1


def M25_med_bed(F, a, var, stand=True):
    if not F.rect_ok(a, 1, 0, 2): return 0
    c = random.choice(["white", "light_blue"])
    x, y, z = F.xyz(a, 0, 0); x2, _, z2 = F.xyz(a, 1, 0)
    S.set(x, y, z, B(f"{c}_bed", facing=F.face('out'), part="head", occupied="false"))
    S.set(x2, y, z2, B(f"{c}_bed", facing=F.face('out'), part="foot", occupied="false"))
    F.mark(a, 0); F.mark(a, 1)
    if stand and F.ok(a + 1, 0):
        F.set(a + 1, 0, 0, B("white_concrete"))
        F.top(a + 1, 0, 1, random.choice(["glass_bottle", "apple", "bread"]) if var != 'A' else "glass_bottle")
        return 2
    return 1


def M26_stretcher(F, a, var, d0=0):
    if not F.rect_ok(a, 1, d0, 2): return 0
    for j in range(2):
        F.set(a, d0 + j, 0, trap_st("spruce", F.face('in'), "top"))
    return 1


def M28_counter(F, a, var, n=3, food=True, mat="smooth_quartz"):
    if not need(F, a, n): return 0
    for i in range(n):
        F.set(a + i, 0, 0, B("white_concrete") if i % 2 else B("quartz_block"))
        if food and random.random() < {'A': 0.5, 'B': 0.8, 'C': 0.9}[var]:
            F.top(a + i, 0, 1, random.choice(["bread", "apple", "potato", "carrot", "beetroot", "bowl", "cooked_beef"]))
    return n


def M29_stove(F, a, var, n=3):
    """Промышленная плита: печи и коптильни с продуктами (часть горит), над ними вытяжка M30."""
    if not need(F, a, n) or F.L.h < 4: return 0
    for i in range(n):
        x, y, z = F.xyz(a + i, 0, 0)
        lit = var != 'A' and (i % 2 == 0 or var == 'C')
        kind = "smoker" if i % 2 == 0 else "furnace"
        raw = random.choice([("potato", 4), ("beef", 3), ("chicken", 2), ("porkchop", 3), ("cod", 3)])
        cooked = {"potato": "baked_potato", "beef": "cooked_beef", "chicken": "cooked_chicken", "porkchop": "cooked_porkchop", "cod": "cooked_cod"}[raw[0]]
        stove_food(x, y, z, F.face('in'), kind, raw if lit else None, (cooked, random.randint(2, 6)) if var != 'A' else None, lit)
        F.mark(a + i, 0)
        F.set(a + i, 0, 1, B("cauldron") if i % 3 == 1 else "#air", occ=0, force=False) if False else None
        F.set(a + i, 0, 2, stairs_st("stone_brick", F.face('out'), "top"), occ=0)              # вытяжка
        if F.L.h >= 4: F.set(a + i, 0, 3, B("iron_chain", axis="y", waterlogged="false") if i % 2 else B("stone_bricks"), occ=0, force=False)
    return n


def M31_sink(F, a, var):
    if not need(F, a, 1): return 0
    F.set(a, 0, 0, B("water_cauldron", level="3"))
    F.wallframe(a, 2, "bucket") if var == 'C' else None
    return 1


def M32_wash(F, a, var, n=5):
    if not need(F, a, n): return 0
    for i in range(n):
        if i % 2 == 0: F.set(a + i, 0, 0, B("water_cauldron", level="3"))
        else:
            F.set(a + i, 0, 0, B("quartz_block")); F.top(a + i, 0, 1, random.choice(["bowl", "glass_bottle", "bowl"]))
    for i in range(0, n, 2): F.wallframe(a + i, 2, random.choice(["bowl", "glass_bottle"]))
    return n


def M33_fridge(F, a, var):
    if not need(F, a, 1) or F.L.h < 4: return 0
    F.set(a, 0, 0, B("white_concrete")); F.set(a, 0, 1, B("white_concrete")); F.set(a, 0, 2, slab_st("smooth_quartz"))
    F.front(a, 0, 1, random.choice(["snowball", "milk_bucket", "egg"]) if False else "milk_bucket")
    F.front(a, 0, 0, random.choice(["cooked_beef", "carrot", "apple", "beetroot"]))
    return 1


def M34_freezer(F, a, var):
    if not need(F, a, 2): return 0
    for i in range(2):
        F.set(a + i, 0, 0, B("white_concrete"))
        F.top(a + i, 0, 1, random.choice(["cod", "beef", "chicken", "porkchop"]))
    return 2


def M36_tea(F, a, var, n=3):
    if not need(F, a, n): return 0
    F.set(a, 0, 0, B("water_cauldron", level="3"))
    for i in range(1, n):
        F.set(a + i, 0, 0, B(f"{F.L.wood}_planks"))
        F.top(a + i, 0, 1, random.choice(["glass_bottle", "cookie", "bread", "honey_bottle", "apple"]))
    F.wallframe(a + 1, 2, "glass_bottle")
    return n


def M37_crate(F, a, var, item=None, loot=None):
    if not need(F, a, 1): return 0
    F.set(a, 0, 0, B("barrel", facing=F.face('in'), open="false"))
    if loot: S.bes.append(('chest',) + F.xyz(a, 0, 0) + (f"bpla_threat:chests/{loot}",))
    F.front(a, 0, 0, item or random.choice(["bread", "potato", "beetroot", "apple", "carrot", "cookie", "cooked_beef"]))
    return 1


def M38_breadbasket(F, a, var):
    if not need(F, a, 1): return 0
    F.set(a, 0, 0, B("barrel", facing="up", open="false")); F.top(a, 0, 1, "bread")
    return 1


def M39_serving(F, a, var, n=6, d0=1, pots=True):
    """Раздаточная линия: стойка, котлы с «супом» (только в столовых), блюда. В ресторане и банкетном зале — фуршетный стол."""
    if not F.rect_ok(a, n, d0, 1): return 0
    for i in range(n):
        if i % 3 == 1 and pots: F.set(a + i, d0, 0, B("water_cauldron", level="3"))
        elif i % 3 == 1:
            F.set(a + i, d0, 0, stairs_st("dark_oak", F.face('out'), "top"))
            x, y, z = F.xyz(a + i, d0, 1)
            if S.is_air(x, y, z): S.set(x, y, z, random.choice([B("cake", bites="0"), B("decorated_pot", facing="north", cracked="false", waterlogged="false"),
                                                                  B("white_candle", candles="3", lit="true", waterlogged="false")]))
        else:
            F.set(a + i, d0, 0, stairs_st("dark_oak", F.face('out'), "top"))
            F.top(a + i, d0, 1, random.choice(["beetroot_soup", "mushroom_stew", "bread", "baked_potato", "cooked_beef", "cooked_chicken"]))
    return n


def M40_field_station(F, a, var):
    if not F.rect_ok(a, 3, 0, 2): return 0
    x, y, z = F.xyz(a, 0, 0)
    stove_food(x, y, z, F.face('in'), "smoker", ("potato", 4), ("baked_potato", 3), True); F.mark(a, 0)
    F.set(a + 1, 0, 0, B("water_cauldron", level="3"))
    x, y, z = F.xyz(a + 2, 0, 0)
    stove_food(x, y, z, F.face('in'), "furnace", ("beef", 2), ("cooked_beef", 2), var != 'A'); F.mark(a + 2, 0)
    for i in range(3):
        F.set(a + i, 1, 0, slab_st("spruce", "top"))
        F.top(a + i, 1, 1, random.choice(["bread", "potato", "carrot", "beetroot", "bowl"]))
    return 3


def M43_medcab(F, a, var, loot="maidan_medic"):
    if not need(F, a, 2) or F.L.h < 4: return 0
    F.set(a, 0, 0, B("chest", facing=F.face('in'), type="single", waterlogged="false"))
    S.bes.append(('chest',) + F.xyz(a, 0, 0) + (f"bpla_threat:chests/{loot}",))
    F.set(a + 1, 0, 0, B("white_concrete"))
    F.set(a, 0, 1, B("white_stained_glass")); F.set(a + 1, 0, 1, B("white_concrete"))
    F.set(a, 0, 2, slab_st("smooth_quartz")); F.set(a + 1, 0, 2, slab_st("smooth_quartz"))
    F.front(a + 1, 0, 1, random.choice(["glass_bottle", "paper"]))
    return 2


def M44_trolley(F, a, var, d0=1):
    if not F.ok(a, d0): return 0
    F.set(a, d0, 0, B("iron_block") if False else trap_st("iron", F.face('in'), "top"))
    return 1


def M45_dressing(F, a, var, d0=0):
    if not F.rect_ok(a, 2, d0, 1): return 0
    for i in range(2):
        F.set(a + i, d0, 0, B("smooth_quartz"))
        F.top(a + i, d0, 1, random.choice(["paper", "shears", "glass_bottle"]))
    return 2


def M46_washstand(F, a, var):
    if not need(F, a, 1): return 0
    F.set(a, 0, 0, B("water_cauldron", level="3"))
    ax = 'x' if F.face('in') in ('north', 'south') else 'z'
    F.set(a, 0, 1, pane("light_blue", ax), occ=0, force=False)      # зеркало над умывальником
    return 1


def M48_tv(F, a, var, old=False):
    if not need(F, a, 2): return 0
    for i in range(2): F.set(a + i, 0, 0, slab_st("dark_oak", "top"))
    if old: F.set(a, 0, 1, B("black_concrete"), occ=0)
    else:
        ax = 'x' if F.face('in') in ('north', 'south') else 'z'
        F.set(a, 0, 1, pane("black", ax), occ=0); F.set(a + 1, 0, 1, pane("black", ax), occ=0)
    return 2


def M49_printer(F, a, var):
    if not need(F, a, 1): return 0
    F.set(a, 0, 0, B("dropper", facing="up", triggered="false")); F.top(a, 0, 1, "paper")
    return 1


def M51_board(F, a, var, n=3):
    """Доска объявлений: рамки с бумагой и картой на стене, табличка."""
    placed = 0
    for i in range(n):
        if F.wallframe(a + i, 1 if F.L.h < 4 else 2, random.choice(["paper", "paper", "map", "book"] if var != 'A' else ["paper"])): placed += 1
    return 0


def M52_jdesk(F, a, var):
    return M01_desk(F, a, var, journalist=True)


def M55_showcase(F, a, var, n=3, goods=None):
    if not need(F, a, n): return 0
    for i in range(n):
        F.set(a + i, 0, 0, stairs_st("dark_oak", F.face('out'), "top"))
        F.top(a + i, 0, 1, random.choice(goods or ["glass_bottle", "book", "flower_pot"]))
    return n


def M56_shoes(F, a, var, n=3):
    if not need(F, a, n) or F.L.h < 4: return 0
    for i in range(n):
        F.set(a + i, 0, 0, trap_st(F.L.wood, F.face('out'), "top"))
        F.set(a + i, 0, 1, B(f"{F.L.wood}_planks"))
        F.front(a + i, 0, 1, "leather_boots"); F.top(a + i, 0, 1, None) if False else None
    return n


def M57_clothes(F, a, var, n=3):
    if not need(F, a, n): return 0
    for i in range(n):
        c = random.choice(["black", "gray", "brown", "blue", "red", "light_gray", "green", "white"])
        F.set(a + i, 0, 0, B(f"{c}_banner", rotation="0"))
    for i in range(n):
        F.wallframe(a + i, 2, random.choice(["leather_chestplate", "leather_leggings", "leather_helmet"]))
    return n


def M59_boxes(F, a, var, n=4):
    if not need(F, a, n) or F.L.h < 4: return 0
    for i in range(n):
        for dy in range(3):
            F.set(a + i, 0, dy, B("barrel", facing=F.face('in'), open="false") if (i + dy) % 2 else trap_st("spruce", F.face('out'), "bottom", False) if False else B("spruce_planks"))
        if i % 2 == 0: F.front(a + i, 0, 1, "paper")
    return n


def M60_sorting(F, a, var, d0=0):
    if not F.rect_ok(a, 4, d0, 2): return 0
    for i in range(4):
        for j in range(2):
            F.set(a + i, d0 + j, 0, slab_st("spruce", "top"))
            if random.random() < 0.5: F.top(a + i, d0 + j, 1, random.choice(["paper", "book", "map", "string"]))
    return 4


def M61_suitcase(F, a, var, d0=0):
    if not F.ok(a, d0): return 0
    F.set(a, d0, 0, B(random.choice(["brown_wool", "black_wool", "gray_wool"])))
    return 1


def M64_dryer(F, a, var, n=3):
    if not need(F, a, n + 2): return 0
    x, y, z = F.xyz(a, 0, 0)
    pa = F.face('pa')
    ax = 'x' if pa in ('east', 'west') else 'z'
    F.set(a, 0, 0, fence_st("spruce")); F.set(a, 0, 1, fence_st("spruce"), occ=0)
    F.set(a + n + 1, 0, 0, fence_st("spruce")); F.set(a + n + 1, 0, 1, fence_st("spruce"), occ=0)
    for i in range(1, n + 1):
        F.set(a + i, 0, 1, B("iron_chain", axis=ax, waterlogged="false"), occ=0)
        F.set(a + i, 0, 0, B(f"{random.choice(['blue','gray','green','brown','red','white'])}_banner", rotation="0"))
    return n + 2


def M65_firewood(F, a, var, n=2):
    if not need(F, a, n): return 0
    ax = 'x' if F.face('pa') in ('east', 'west') else 'z'
    for i in range(n): F.set(a + i, 0, 0, log(random.choice(["oak", "spruce", "birch"]), ax))
    return n


def M66_stove(F, a, var):
    if not need(F, a, 1) or F.L.h < 3: return 0
    x, y, z = F.xyz(a, 0, 0)
    stove_food(x, y, z, F.face('in'), "blast_furnace", None, None, True); F.mark(a, 0)
    for dy in range(1, F.L.h): F.set(a, 0, dy, wall_post("polished_blackstone"), occ=0)
    return 1


def M67_generator(F, a, var):
    if not need(F, a, 2): return 0
    F.set(a, 0, 0, B("smoker", facing=F.face('in'), lit="false")); F.set(a + 1, 0, 0, B("iron_block"))
    return 2


def M68_toilets(F, a, var, n=2):
    """Кабинки: перегородки из белого бетона, внутри — «унитаз» (котёл) и дверь."""
    w = n * 2 + 1
    deep = F.rect_ok(a, w, 0, 3) and F.L.D >= 6
    if not F.rect_ok(a, w, 0, 2) or F.L.h < 3: return 0
    for k in range(n + 1):
        for j in range(3 if deep else 2):
            for dy in range(2): F.set(a + k * 2, j, dy, B("smooth_quartz"))
    for k in range(n):
        if deep:                                  # дверца кабинки (в дверь-проверке — исключение)
            x, y, z = F.xyz(a + k * 2 + 1, 2, 0)
            from core import door as _door
            _door(x, y, z, F.face('out'), "birch")
            if k % 2 == 0:                        # часть дверец приоткрыта — видно «унитаз»
                for dy in (0, 1): S.set(x, y + dy, z, (S.get(x, y + dy, z) or "").replace("open=false", "open=true"))
            getattr(S, 'keep_doors', set()).add((x, y, z)); F.mark(a + k * 2 + 1, 2)
            F.mark(a + k * 2 + 1, 1)
        F.set(a + k * 2 + 1, 0, 0, stairs_st("quartz", F.face('out')))        # «унитаз»: белая ступень у стены
        F.set(a + k * 2 + 1, 0, 1, trap_st("birch", F.face('in'), "top", False), occ=0)   # бачок
        F.wallframe(a + k * 2 + 1, 2 if F.L.h >= 4 else 1, "paper")
        F.mark(a + k * 2 + 1, 1)
    return w


def M69_bath(F, a, var):
    if not need(F, a, 2): return 0
    for i in range(2): F.set(a + i, 0, 0, B("water_cauldron", level="3"))
    return 2


def M71_tech(F, a, var, n=3):
    if not need(F, a, n) or F.L.h < 3: return 0
    for i in range(n):
        F.set(a + i, 0, 0, random.choice([B("blast_furnace", facing=F.face('in'), lit="false"), B("iron_block"), B("dropper", facing=F.face('in'), triggered="false"),
                                          B("observer", facing=F.face('out'), powered="false")]))
        if F.L.h >= 4 and random.random() < 0.5: F.set(a + i, 0, 1, B("iron_block") if False else B("gray_concrete"), occ=0)
    return n


def M72_clock(F, a, var):
    F.wallframe(a, 2 if F.L.h >= 4 else 1, "clock")
    return 0


def plant(F, a, var):
    if not need(F, a, 1): return 0
    F.set(a, 0, 0, B(random.choice(["potted_fern", "potted_spruce_sapling", "potted_azalea_bush", "potted_birch_sapling"])))
    return 1


def bag(F, a, var):
    if not need(F, a, 1): return 0
    F.set(a, 0, 0, B(random.choice(["gray_wool", "brown_wool", "black_wool", "blue_wool", "green_wool"])))
    return 1


def crate_loot(loot):
    return lambda F, a, var: M37_crate(F, a, var, loot=loot)


# ============================ СВЕТ ============================
def light_count(L):
    area = L.W * L.D
    return 1 if area <= 30 else 2 if area <= 48 else 3 if area <= 70 else 4 if area <= 96 else 6 if area <= 160 else 8 if area <= 260 else 11


def place_lights(L, kind):
    """Основные светильники по сетке. kind: L01/L02/L03/L04/L08. Стиль светильника — один на всю комнату."""
    n = light_count(L)
    L.light_style = random.random()
    cols = max(1, int(round((n * L.W / max(L.D, 1)) ** 0.5)))
    rows = max(1, (n + cols - 1) // cols)
    yc = L.y + L.h          # потолок
    done = 0
    for i in range(cols):
        for j in range(rows):
            u = int((i + 0.5) * L.W / cols); v = int((j + 0.5) * L.D / rows)
            x, z = L.xz(u, v)
            if put_light(kind, x, yc, z, L.h, L.light_style): done += 1
    STATS[kind] += done
    return done


def put_light(kind, x, yc, z, h, style=None):
    """Светильник под потолком yc (yc — первый блок потолка). style — общий для комнаты выбор варианта."""
    if style is None: style = random.random()
    if not (S.is_air(x, yc - 1, z)): return False
    if kind == "L01" and h >= 5:
        S.set(x, yc - 1, z, B("iron_chain", axis="y", waterlogged="false"))
        S.set(x, yc - 2, z, lantern_st(True))
        return True
    if kind in ("L01", "L02") and h >= 4:
        r = style
        if r < 0.4:
            S.set(x, yc - 1, z, B("iron_chain", axis="y", waterlogged="false")); S.set(x, yc - 2, z, lantern_st(True))
        elif r < 0.75:      # медный фонарь на медной цепи
            S.set(x, yc - 1, z, B("waxed_copper_chain", axis="y", waterlogged="false"))
            S.set(x, yc - 2, z, B("waxed_copper_lantern", hanging="true", waterlogged="false"))
        else:               # плафон-«тарелка»: медная лампа под потолком с плитами по кругу
            S.set(x, yc - 1, z, B("waxed_copper_bulb", lit="true", powered="false"))
            for side in ('north', 'south', 'east', 'west'):
                dx, dz = FACES[side]
                if S.is_air(x + dx, yc - 1, z + dz): S.set(x + dx, yc - 1, z + dz, trap_st("birch", side, "top", False))
        return True
    if kind == "L04" or (kind in ("L01", "L02") and h < 4):
        ok = False
        for dx in (0, 1):     # «лампа дневного света»: стержни основанием к потолку
            if S.is_air(x + dx, yc - 1, z): S.set(x + dx, yc - 1, z, B("end_rod", facing="down")); ok = True
        return ok
    if kind in ("L03", "L08"):
        S.set(x, yc - 1, z, B("sea_lantern") if kind == "L08" or h >= 5 else
              [B("ochre_froglight", axis="y"), B("pearlescent_froglight", axis="y"), B("waxed_copper_bulb", lit="true", powered="false")][int(style * 3) % 3])
        for side in ('north', 'south', 'east', 'west'):
            dx, dz = FACES[side]
            if S.is_air(x + dx, yc - 1, z + dz): S.set(x + dx, yc - 1, z + dz, slab_st("smooth_quartz", "top"))
        return True
    return False


def sconces(L, n=2):
    """L05 — бра на боковых стенах на высоте 2."""
    if L.h < 3: return
    done = 0
    for side in ('W', 'E'):
        F = wall(L, side)
        for a in sorted(range(1, L.D - 1), key=lambda _: random.random()):
            if done >= n: return
            x, y, z = F.xyz(a, 0, 2)
            bx, _, bz = F.xyz(a, -1, 2)
            if S.is_air(x, y, z) and (x, y, z) not in _ENT_CELLS and support_ok(bx, y, bz) and S.is_air(x, y - 1, z):
                S.set(x, y, z, B("end_rod", facing=F.face('in')))
                done += 1; STATS['L05'] += 1
                break


def desk_lamp(F, a):
    """L06 — настольный фонарь; не больше одного на комнату."""
    L = F.L
    if getattr(L, 'desk_lamps', 0) >= 1: return False
    x, y, z = F.xyz(a, 0, 1)
    if not S.is_air(x, y, z) or (x, y, z) in _ENT_CELLS: return False
    F.set(a, 0, 1, lantern_st(False), occ=0, force=False)
    L.desk_lamps = getattr(L, 'desk_lamps', 0) + 1; STATS['L06'] += 1
    return True


def floor_lamp(F, a, var):
    """L07 — торшер (считается настольной лампой комнаты: не больше одной)."""
    if not need(F, a, 1) or F.L.h < 4 or getattr(F.L, 'desk_lamps', 0) >= 1: return 0
    F.L.desk_lamps = getattr(F.L, 'desk_lamps', 0) + 1
    F.set(a, 0, 0, fence_st("dark_oak")); F.set(a, 0, 1, fence_st("dark_oak"), occ=0); F.set(a, 0, 2, lantern_st(False), occ=0)
    STATS['L07'] += 1
    return 1


# ============================ КАРТИНЫ, КОВРЫ ============================
def hang_paintings(L, variants, n):
    if not variants or n <= 0: return
    from deco import BIG_LOW, BIG_HIGH
    # крупнее: большинство картин — 4×2, 2×2, а в высоких залах 3×3 и 3×4
    big = BIG_LOW + (BIG_HIGH if L.h >= 5 else [])
    variants = [random.choice(big) if random.random() < 0.75 else v for v in variants] + random.sample(big, 2)
    done = 0
    sides = ['W', 'E', 'S']
    random.shuffle(sides)
    for side in sides:
        F = wall(L, side)
        ln = wall_len(L, side)
        for var in random.sample(variants, len(variants)):
            if done >= n: return
            w, hh = PAINT[var]
            if hh + 1 > L.h - 1 and hh > 1: continue
            if w == 4 and ((hh >= 4 and L.h < 6) or ln < 7): continue
            if w == 3 and ln < 6: continue
            for _ in range(8):
                a = random.randint(1, max(1, ln - w - 1))
                y0 = 1 if hh >= 2 or L.h < 4 else 2
                # нижняя-левая клетка по CCW(facing): найти min по направлению CCW
                cells = [F.xyz(a + i, 0, y0) for i in range(w)]
                f = F.face('in')
                ccw = {'north': 'west', 'west': 'south', 'south': 'east', 'east': 'north'}[f]
                cdx, cdz = FACES[ccw]
                start = min(cells, key=lambda c: c[0] * cdx + c[2] * cdz)
                if side == 'S' and any(abs(F.uv(a + i, 0)[0] - L.du) <= 1 for i in range(w)): continue
                if painting(start[0], start[1], start[2], f, var):
                    done += 1
                    break


def rug(L, u1, v1, u2, v2):
    """Ковёр: центральная композиция и контрастная рамка (ТЗ 17.6)."""
    c_in, c_edge = L.rug
    for u in range(u1, u2 + 1):
        for v in range(v1, v2 + 1):
            if not L.inside(u, v) or L.occ[u, v] in (1, 4): continue
            x, z = L.xz(u, v)
            if not S.is_air(x, L.y, z): continue
            edge = u in (u1, u2) or v in (v1, v2)
            S.set(x, L.y, z, B(f"{c_edge if edge else c_in}_carpet"))


def curtains(L):
    """Шторы — баннеры по бокам окон задней стены (не закрывают окна)."""
    if L.h < 4: return
    F = wall(L, 'N')
    col = random.choice(["white", "light_gray", "brown", "red", "green", "yellow"]) if S.bld != "hotel" else random.choice(["white", "light_gray", "yellow"])
    for a in range(L.W):
        x, y, z = F.xyz(a, -1, 1)
        if "pane" in (S.get(x, y, z) or "") or "pane" in (S.get(x, y + 1, z) or ""):
            for na in (a - 1, a + 1):
                X, Y, Z = F.xyz(na, -1, 1)
                if 0 <= na < L.W and support_ok(X, Y + 1, Z) and "pane" not in (S.get(X, Y + 1, Z) or ""):
                    cx, cy, cz = F.xyz(na, 0, 2)
                    if S.is_air(cx, cy, cz) and (cx, cy, cz) not in _ENT_CELLS:
                        S.set(cx, cy, cz, B(f"{col}_wall_banner", facing=F.face('in')))


# ============================ РАСКЛАДКА ============================
def run_wall(L, side, mods, gap=1, start=1, end=1):
    """Ставит модули вдоль стены по очереди, пропуская занятые места и зону двери."""
    F = wall(L, side)
    ln = wall_len(L, side)
    a = start
    placed = 0
    for m in mods:
        if m is None: continue
        fn, kw = (m, {}) if callable(m) else (m[0], m[1])
        while a < ln - end:
            if side == 'S' and abs(a - L.du) <= 1:
                a += 1; continue
            w = fn(F, a, L.var, **kw)
            if w > 0:
                a += w + gap; placed += 1
                break
            a += 1
    return placed


def run_center(L, fn, cw, cd, gap=(1, 1), margin=(2, 2), maxn=12, min_free=0.5, **kw):
    """Сетка модулей в центре (frame N-ориентации), сохраняя ≥ min_free свободного пола и проход у двери."""
    n = 0
    mu, mv = margin
    takes_d0 = 'd0' in fn.__code__.co_varnames
    for v in range(mv, L.D - mv - cd + 1, cd + gap[1]):
        for u in range(mu, L.W - mu - cw + 1, cw + gap[0]):
            if n >= maxn: return n
            if any(L.occ[u + i, v + j] != 0 for i in range(-1 if u > 0 else 0, cw + (1 if u + cw < L.W else 0)) for j in range(cd)): continue
            projected = (np.sum((L.occ == 1) | (L.occ == 4)) + cw * cd * 1.6) / (L.W * L.D)
            if 1 - projected < min_free: return n
            F = Fr(L, 0, v, 'e', 's')
            if (fn(F, u, L.var, d0=0, **kw) if takes_d0 else fn(F, u, L.var, **kw)):
                n += 1
    return n


# ---------- островные модули для центра комнаты (фрейм N, d0 — строка) ----------
def I_desks(F, a, var, d0=0):
    """Два стола лицом друг к другу со стульями, бумаги и лампа — рабочий остров кабинета."""
    if not F.rect_ok(a, 2, d0, 4): return 0
    for i in range(2):
        F.set(a + i, d0, 0, stairs_st("dark_oak", F.face('out')))          # стул: смотрит вглубь острова
        F.set(a + i, d0 + 3, 0, stairs_st("dark_oak", F.face('in')))
        F.set(a + i, d0 + 1, 0, B(f"{F.L.wood}_planks") if i == 0 else B("barrel", facing="up", open="false"))
        F.set(a + i, d0 + 2, 0, B("barrel", facing="up", open="false") if i == 0 else B(f"{F.L.wood}_planks"))
    F.top(a, d0 + 1, 1, random.choice(["paper", "writable_book", "map"]))
    F.top(a + 1, d0 + 2, 1, random.choice(["paper", "book", "glass_bottle"]))
    F.set(a + 1, d0 + 1, 1, lantern_st(False), occ=0, force=False) if random.random() < 0.6 else F.top(a + 1, d0 + 1, 1, "clock")
    F.set(a, d0 + 2, 1, trap_st("dark_oak", F.face('in'), "bottom", True), occ=0, force=False)   # монитор
    return 2


def I_bookrow(F, a, var, d0=0, n=3):
    """Двусторонний ряд книжных шкафов высотой 2 (архив, книжный магазин)."""
    if not F.rect_ok(a, n, d0, 2) or F.L.h < 4: return 0
    for i in range(n):
        for j in range(2):
            for dy in range(2):
                F.set(a + i, d0 + j, dy, B("bookshelf") if (i + j + dy) % 3 else
                      B("chiseled_bookshelf", facing=F.face('out' if j == 0 else 'in'), slot_0_occupied="true", slot_1_occupied="true",
                        slot_2_occupied="false", slot_3_occupied="true", slot_4_occupied="true", slot_5_occupied="false"))
            F.set(a + i, d0 + j, 2, slab_st("dark_oak"), occ=0)
    return n


def I_rack(F, a, var, d0=0, n=3, goods=None):
    """Торговый стеллаж спина к спине: низ — бочки, полка — плита, товар в рамках с обеих сторон."""
    if not F.rect_ok(a, n, d0, 2) or F.L.h < 4: return 0
    goods = goods or ["bread", "apple", "carrot", "potato", "cookie"]
    for i in range(n):
        for j, rel in ((0, 'out'), (1, 'in')):
            F.set(a + i, d0 + j, 0, B("barrel", facing=F.face(rel), open="false"))
            F.set(a + i, d0 + j, 1, slab_st("spruce", "top"), occ=0)
            F.front(a + i, d0 + j, 0, random.choice(goods), rel)
            F.top(a + i, d0 + j, 2, random.choice(goods))
    return n


def I_mannequins(F, a, var, d0=0, n=3):
    """Манекены в одежде на подиуме (магазин одежды, сортировка одежды)."""
    if not F.rect_ok(a, n, d0, 1): return 0
    k = 0
    for i in range(n):
        x, y, z = F.xyz(a + i, d0, 0)
        if i % 2 == 0 and mannequin(x, y, z, F.face('in')): F.mark(a + i, d0); k += 1
        else: F.set(a + i, d0, 0, B("white_carpet"), occ=4)
    return n if k else 0


def I_medbay(F, a, var, d0=0):
    """Кушетка с ширмой и тумбой — медицинский «отсек»."""
    if not F.rect_ok(a, 3, d0, 2): return 0
    x, y, z = F.xyz(a + 1, d0, 0); x2, _, z2 = F.xyz(a + 1, d0 + 1, 0)
    S.set(x, y, z, B("white_bed", facing=F.face('out'), part="head", occupied="false"))
    S.set(x2, y, z2, B("white_bed", facing=F.face('out'), part="foot", occupied="false"))
    F.mark(a + 1, d0); F.mark(a + 1, d0 + 1)
    ax = 'x' if F.face('in') in ('north', 'south') else 'z'
    for j in range(2):
        F.set(a, d0 + j, 0, pane("white", 'z' if ax == 'x' else 'x'))
        F.set(a, d0 + j, 1, pane("white", 'z' if ax == 'x' else 'x'), occ=0)
    F.set(a + 2, d0, 0, B("white_concrete")); F.top(a + 2, d0, 1, random.choice(["glass_bottle", "paper"]))
    return 3


def I_lounge(F, a, var, d0=0):
    """Зона ожидания 3×3: столик в центре, четыре стула-ступени лицом к нему, коврик."""
    if not F.rect_ok(a, 3, d0, 3): return 0
    F.set(a + 1, d0 + 1, 0, slab_st(F.L.table, "top"))
    F.top(a + 1, d0 + 1, 1, random.choice(["paper", "book", "glass_bottle", "flower_pot"]))
    F.set(a + 1, d0, 0, stairs_st("dark_oak", F.face('out')))
    F.set(a + 1, d0 + 2, 0, stairs_st("dark_oak", F.face('in')))
    F.set(a, d0 + 1, 0, stairs_st("dark_oak", F.face('na')))
    F.set(a + 2, d0 + 1, 0, stairs_st("dark_oak", F.face('pa')))
    for (i, j) in ((0, 0), (2, 0), (0, 2), (2, 2)):
        F.set(a + i, d0 + j, 0, B(f"{F.L.rug[1]}_carpet"), occ=4)
    return 3


def I_table4(F, a, var, d0=0):
    """Ресторанный столик: ножка-забор под белой скатертью-ковром, четыре стула вокруг."""
    if not F.rect_ok(a, 3, d0, 3): return 0
    F.set(a + 1, d0 + 1, 0, fence_st("dark_oak")); F.set(a + 1, d0 + 1, 1, B("white_carpet"), occ=0)
    F.set(a + 1, d0, 0, stairs_st(F.L.wood, F.face('out')))
    F.set(a + 1, d0 + 2, 0, stairs_st(F.L.wood, F.face('in')))
    F.set(a, d0 + 1, 0, stairs_st(F.L.wood, F.face('na')))
    F.set(a + 2, d0 + 1, 0, stairs_st(F.L.wood, F.face('pa')))
    return 3


def I_cafe(F, a, var, d0=0):
    """Круглый столик кафе: ножка-забор и столешница-плита давления, два стула."""
    if not F.rect_ok(a, 3, d0, 1): return 0
    F.set(a + 1, d0, 0, fence_st("dark_oak")); F.set(a + 1, d0, 1, B("dark_oak_pressure_plate", powered="false"), occ=0)
    F.set(a, d0, 0, stairs_st(F.L.wood, F.face('na'))); F.set(a + 2, d0, 0, stairs_st(F.L.wood, F.face('pa')))
    return 3


def _shelf_food(F, a, var):
    return M16_wood_rack(F, a, var, 3, "food")


def _goods_center(F, a, var):
    return M55_showcase(F, a, var, 3, ["bread", "apple", "cookie", "carrot", "potato", "book", "paper"])


EXTRA_GROUPS = {
    "office": (["T02", "T11", "T12", "T13", "T14", "T15", "T16"], [M01_desk, (M18_books, {'n': 2}), (M14_archive, {'n': 2}), plant, M17_commode, M11_wardrobe, M49_printer], [M09_folding, M02_table], 0.62),
    "store": (["T03", "T04", "T05", "T09", "T21", "T27", "T29"], [(M16_wood_rack, {'n': 3}), (M15_rack, {'n': 3}), M37_crate, M20_stack], [M20_stack], 0.58),
    "kitchen": (["T06", "T07", "T08", "T40"], [(M28_counter, {'n': 3}), M37_crate, M38_breadbasket, M33_fridge], [M02_table], 0.6),
    "eat": (["T10", "T25", "T35", "T36", "T43"], [plant, (M08_bench, {'n': 2}), (M36_tea, {'n': 2}), M05_armchair], [M03_dining], 0.6),
    "med": (["T17", "T18", "T19", "T20"], [M25_med_bed, M43_medcab, (M08_bench, {'n': 2})], [M44_trolley], 0.62),
    "sleep": (["T22", "T23", "T24"], [(M24_cot, {}), (M23_sleeping_bag, {}), bag, M61_suitcase], [M09_folding], 0.55),
    "hotel": (["T30", "T31", "T32", "T33", "T38", "T39"], [M17_commode, plant, M05_armchair, M61_suitcase, floor_lamp, (M18_books, {'n': 1})], [M07_coffee], 0.62),
    "shop": (["T42", "T44", "T45", "T46", "T47", "T48", "T49", "T50"], [(M15_rack, {'n': 3}), (M55_showcase, {'n': 2}), M37_crate, _shelf_food], [_goods_center], 0.55),
    "flat_hall": (["T37"], [M19_cloakroom, (M08_bench, {'n': 2}), M17_commode, plant, M11_wardrobe], [M07_coffee], 0.66),
    "wc": (["T26", "T41"], [M46_washstand, M11_wardrobe, (M68_toilets, {'n': 1})], [M44_trolley], 0.68),
    "hall": (["T01", "T28", "T34", "T51"], [(M08_bench, {'n': 3}), plant, M05_armchair, floor_lamp], [M09_folding], 0.65),
}
EXTRA = {t: (w, c, tgt) for (ts, w, c, tgt) in EXTRA_GROUPS.values() for t in ts}


ISLANDS = {
    "T02": (I_desks, 2, 4, {}), "T12": (I_desks, 2, 4, {}), "T14": (I_desks, 2, 4, {}), "T16": (I_desks, 2, 4, {}),
    "T15": (I_bookrow, 3, 2, {}), "T45": (I_bookrow, 3, 2, {}),
    "T42": (I_rack, 3, 2, {'goods': ["bread", "apple", "carrot", "potato", "cookie", "beetroot", "pumpkin_pie", "melon_slice"]}),
    "T09": (I_rack, 3, 2, {'goods': ["bread", "potato", "beetroot", "carrot", "apple"]}),
    "T44": (I_rack, 3, 2, {'goods': ["glass_bottle", "potion", "paper", "honey_bottle"]}),
    "T47": (I_rack, 3, 2, {'goods': ["leather_boots"]}), "T48": (I_rack, 3, 2, {'goods': ["shears", "bucket", "iron_shovel", "lead", "brush"]}),
    "T49": (I_rack, 3, 2, {'goods': ["flower_pot", "book", "paper", "bowl"]}), "T50": (I_rack, 3, 2, {}),
    "T46": (I_mannequins, 3, 1, {}), "T49": (I_rack, 3, 2, {'goods': ["flower_pot", "book", "paper", "bowl"]}), "T04": (I_mannequins, 3, 1, {}),
    "T17": (I_lounge, 3, 3, {}), "T18": (I_medbay, 3, 2, {}), "T19": (M45_dressing, 2, 1, {}), "T20": (I_medbay, 3, 2, {}),
    "T43": (I_cafe, 3, 1, {}), "T25": (I_cafe, 3, 1, {}), "T05": (M20_stack, 2, 2, {}), "T27": (M20_stack, 2, 2, {}),
    "T21": (I_rack, 3, 2, {'goods': ["glass_bottle", "paper"]}), "T03": (M20_stack, 2, 2, {}),
    "T01": (I_lounge, 3, 3, {}), "T28": (I_lounge, 3, 3, {}), "T34": (I_lounge, 3, 3, {}), "T51": (I_lounge, 3, 3, {}),
    "T29": (M60_sorting, 4, 2, {}), "T35": (I_table4, 3, 3, {}),
}


def fill_extra(L, tid):
    """Дозаполнение до нормы свободного пола (ТЗ 21.2: свободно 50–65%): сначала островная мебель в центре,
    потом тематическая мебель у стен."""
    if tid not in EXTRA: return
    walls_m, center_m, target = EXTRA[tid]
    if tid in NOFOOD: walls_m = [m for m in walls_m if m is not _shelf_food]
    if tid in ISLANDS and L.free_ratio() > target:
        fn, cw, cd, kw = ISLANDS[tid]
        run_center(L, fn, cw, cd, gap=(2, 2), margin=(2, 2), maxn=6, min_free=target, **kw)
        if L.free_ratio() > target + 0.05 and min(L.W, L.D) <= 7:
            run_center(L, fn, cw, cd, gap=(1, 2), margin=(1, 1), maxn=4, min_free=target, **kw)
    tries = 0
    while L.free_ratio() > target + 0.03 and tries < 14:
        tries += 1
        before = L.free_ratio()
        side = random.choice(['W', 'E', 'N', 'S'])
        m = random.choice(walls_m)
        fn, kw = (m, {}) if callable(m) else m
        if side == 'N' and fn in (M11_wardrobe, M14_archive, M18_books): side = random.choice(['W', 'E'])
        run_wall(L, side, [(fn, kw)], start=1)
        if L.free_ratio() > target + 0.03 and tries % 2 == 0:
            run_center(L, random.choice(center_m), 3 if center_m[0] in (M02_table, M03_dining, _goods_center) else 2,
                       2 if center_m[0] in (M02_table, M20_stack) else 1, gap=(2, 2), maxn=1, min_free=target)
        if L.free_ratio() == before and tries > 8: break


WALL_ITEMS = {
    "T42": ["bread", "apple", "carrot", "potato", "beetroot", "cookie", "pumpkin_pie", "melon_slice", "cooked_chicken", "milk_bucket"],
    "T43": ["cookie", "pumpkin_pie", "bread", "honey_bottle", "glass_bottle", "cake"],
    "T44": ["glass_bottle", "potion", "paper", "honey_bottle", "glistering_melon_slice"],
    "T45": ["book", "writable_book", "map", "paper", "enchanted_book" if False else "book"],
    "T46": ["leather_chestplate", "leather_leggings", "leather_helmet", "leather_boots"],
    "T47": ["leather_boots", "leather_boots", "chainmail_boots" if False else "leather_boots"],
    "T48": ["shears", "bucket", "brush", "iron_shovel", "iron_axe", "flint_and_steel", "iron_hoe", "lead"],
    "T49": ["flower_pot", "book", "paper", "bowl", "painting", "map"],
    "T50": ["paper", "bread", "apple", "cookie", "glass_bottle"],
    "office": ["paper", "map", "book", "clock", "paper", "compass"],
    "kitchen": ["bowl", "bread", "potato", "carrot", "beetroot", "glass_bottle", "bucket"],
    "med": ["paper", "glass_bottle", "shears", "paper"],
    "store": ["paper", "bread", "potato", "apple", "string"],
}


def wall_decor(L, tid):
    """Настенные рамки: товар в магазинах — плотной сеткой, в остальных помещениях — 2–4 рамки по назначению."""
    grp = next((g for g, (ts, *_r) in EXTRA_GROUPS.items() if tid in ts), None)
    items = WALL_ITEMS.get(tid) or WALL_ITEMS.get({"eat": "kitchen", "hall": "office", "sleep": None, "hotel": None}.get(grp, grp) or "", None)
    if not items: return
    shop = tid in WALL_ITEMS
    want = 18 if shop else random.randint(1, 3)
    done = 0
    sides = ['W', 'E', 'N', 'S'] if shop else ['W', 'E', 'S']
    for side in sides:
        F = wall(L, side)
        for a in range(wall_len(L, side)):
            if side == 'S' and abs(a - L.du) <= 1: continue
            for dy in ((1, 2) if shop and L.h >= 4 else (2,) if L.h >= 4 else (1,)):
                if done >= want: return
                if not shop and random.random() < 0.7: continue
                if F.wallframe(a, dy, random.choice(items)): done += 1


FOOD_NORM = {'T06': 8, 'T07': 4, 'T09': 6, 'T10': 11, 'T25': 3, 'T22': 2, 'T23': 2, 'T35': 7, 'T36': 7, 'T42': 11, 'T43': 4, 'T40': 2, 'T30': 1, 'T31': 1, 'T32': 1, 'T33': 1, 'T38': 1, 'T12': 2, 'T02': 1, 'T13': 1, 'T50': 2, 'T24': 1}      # видимая еда умеренно: остальное — в сундуках и бочках
NONFOOD_NORM = {"T11": ["glass_bottle"] * 4, "T39": ["glass_bottle"], "T20": ["glass_bottle"] * 2, "T17": ["glass_bottle"]}


def food_norm(L, tid):
    """Видимая еда до нормы ТЗ 16.7: рамки на столешницах, стойках, тумбах этой комнаты."""
    want = FOOD_NORM.get(tid, 0) - (STATS['food_visible'] - L.food0)
    extra = list(NONFOOD_NORM.get(tid, []))
    if want <= 0 and not extra: return
    cells = [(u, v) for u in range(L.W) for v in range(L.D)]
    random.shuffle(cells)
    for (u, v) in cells:
        if want <= 0 and not extra: return
        x, z = L.xz(u, v)
        below = S.get(x, L.y, z) or ""
        if any(k in below for k in ("type=top", "barrel", "_planks", "quartz", "white_concrete", "half=top")) and S.get(x, L.y + 1, z) == "#air" and L.h >= 3:
            if not extra and random.random() < 0.45:     # не только рамки: горшок-«кастрюля», свеча, торт, котелок
                S.set(x, L.y + 1, z, random.choice([B("decorated_pot", facing="north", cracked="false", waterlogged="false"),
                                                     B("candle", candles="2", lit="true", waterlogged="false"), B("flower_pot"),
                                                     B("potted_fern"), B("white_candle", candles="1", lit="true", waterlogged="false")]))
                want -= 1; STATS['real_food_blocks'] += 1
                continue
            item = extra.pop() if extra else random.choice(["bread", "apple", "cookie", "baked_potato", "cooked_beef", "carrot", "beetroot_soup", "pumpkin_pie"])
            if frame(x, L.y + 1, z, 'up', item) and item not in ("glass_bottle",): want -= 1


def finish(L, tid, paint=None, npaint=1, light="L03", sconce=0, rug_=False, curt=False, clock=False):
    import wallfin
    if tid not in ("T26", "T41", "T51"):
        wallfin.wall_finish(L, tid, wall, wall_len)
        if tid in wallfin.OFFICE + wallfin.HOTEL + ("T10",): wallfin.ceiling_cornice(L, wall, wall_len, "dark_oak" if L.var == 'C' else "smooth_quartz")
        if tid in ("T13", "T14", "T01", "T32", "T34") and L.W >= 6 and L.D >= 6: rug_ = True
    fill_extra(L, tid)
    wall_decor(L, tid)
    food_norm(L, tid)
    if clock:
        for side in ('S', 'W', 'E'):
            F = wall(L, side)
            a = random.randint(1, max(1, wall_len(L, side) - 2))
            if side == 'S' and abs(a - L.du) <= 1: continue
            if F.wallframe(a, 2 if L.h >= 4 else 1, "clock"): break
    hang_paintings(L, paint, npaint)
    from mdeco import room_marks
    room_marks(L, tid, wall)
    if rug_ and L.W >= 5 and L.D >= 5:
        rw, rd = min(L.W - 2, 5), min(L.D - 2, 6)
        u1 = (L.W - rw) // 2; v1 = max(1, (L.D - rd) // 2)
        rug(L, u1, v1, u1 + rw - 1, v1 + rd - 1)
    if curt: curtains(L)
    place_lights(L, light)
    if sconce and L.W * L.D >= 60: sconces(L, min(sconce, 2))
    import lootpass; lootpass.register(L, tid)
    fr = L.free_ratio()
    food = STATS['food_visible'] - L.food0
    ents = STATS['frames'] + STATS['paintings'] - L.ents0
    STATS['rooms'] += 1
    STATS[f"tpl_{tid}"] += 1
    STATS[f"var_{L.var}"] += 1
    REPORT.append((tid, L.var, L.W, L.D, round(fr, 2), food, ents, S.bld, views_for(L)))


def views_for(L):
    """Камеры для скриншотов: от входа вглубь и из дальнего угла на вход (координаты шаблона, ноги наблюдателя).
    Камера ставится только в свободную клетку (ноги и голова — воздух), иначе снимок «из стены»."""
    import math
    def yaw_of(dx, dz):
        return round(math.degrees(math.atan2(-dx, dz)), 1)
    def free(u, v):
        if not L.inside(u, v): return False
        x, z = L.xz(u, v)
        return S.get(x, L.y, z) in ("#air",) and S.get(x, L.y + 1, z) in ("#air",) and (x, L.y, z) not in _ENT_CELLS
    cells = [(u, v) for u in range(L.W) for v in range(L.D) if free(u, v)]
    if not cells: return []
    out = []
    door = min(cells, key=lambda c: (c[0] - L.du) ** 2 + (c[1] - (L.D - 2 if L.D > 4 else L.D - 1)) ** 2)
    x, z = L.xz(*door)
    bx, bz = L.xz(L.W // 2, 0)
    out.append((x + 0.5, L.y, z + 0.5, yaw_of(bx - x, bz - z), 15.0))
    cu = 0 if L.du > L.W // 2 else L.W - 1
    cs = set(cells)
    def open_score(c):
        su = 1 if c[0] < L.W / 2 else -1
        ahead = sum(1 for k in (1, 2) if (c[0] + su * k, c[1] + k) in cs)
        return (c[0] - cu) ** 2 + c[1] ** 2 + (2 - ahead) * 6
    corner = min(cells, key=open_score)
    x2, z2 = L.xz(*corner)
    fx, fz = L.xz(L.W - 1 - cu, L.D - 1)
    out.append((x2 + 0.5, L.y, z2 + 0.5, yaw_of(fx - x2, fz - z2), 15.0))
    return out


def floor(L, kind):
    from arch import parquet
    r = L.r
    parquet(r.x1, min(r.z1, r.z2), r.x2, max(r.z1, r.z2), L.y - 1, kind)


# ============================ ШАБЛОНЫ T01–T51 ============================
def T01_lobby(L):        # Общественный вестибюль
    v = L.var; floor(L, "granite")
    run_wall(L, 'N', [(M10_reception, {'n': min(5, L.W - 4), 'd0': 1}), M72_clock] if L.D >= 5 else [M72_clock])
    run_wall(L, 'W', [(M08_bench, {'n': 3}), M19_cloakroom] + ([bag, bag] if v == 'B' else []))
    run_wall(L, 'E', [(M06_sofa, {'n': 3}), M05_armchair, M05_armchair, plant])
    if v != 'A': run_center(L, M09_folding, 2, 1, maxn=1 if v == 'B' else 2, min_free=0.55)
    if v == 'C': run_wall(L, 'S', [M20_stack, crate_loot("maidan_hq")])
    M51_board(wall(L, 'N'), 1, v, 3)
    finish(L, "T01", ["courbet", "wanderer"], 2, "L01" if L.h >= 5 else "L03", 3, rug_=False, clock=False)


def T02_info(L):
    v = L.var; floor(L, "linoleum")
    run_wall(L, 'N', [M01_desk] + ([M01_desk] if v != 'A' else []))
    M51_board(wall(L, 'N'), 0, v, 4 if v == 'C' else 2)
    run_wall(L, 'W', [M11_wardrobe, (M18_books, {'n': 1})])
    run_wall(L, 'E', [(M08_bench, {'n': 2})])
    run_center(L, M09_folding, 2, 1, maxn=1, min_free=0.55)
    if v == 'C': run_wall(L, 'S', [M37_crate, M37_crate])
    finish(L, "T02", None, 0, "L03", 0, clock=True)


def T03_aid(L):
    v = L.var; floor(L, "polished_andesite")
    if v == 'B':          # приём помощи: длинный стол приёма, мешки и поддоны с пожертвованиями
        run_wall(L, 'E', [(M10_reception, {'n': 4, 'd0': 0})])
        run_center(L, I_pallet, 2, 2, gap=(2, 2), maxn=3, min_free=0.45)
        run_wall(L, 'N', [(M_sacks, {'n': 4})])
        run_wall(L, 'W', [(M57_clothes, {'n': 3})])
        M51_board(wall(L, 'E'), 3, v, 2)
        finish(L, "T03", None, 0, "L04"); return
    run_wall(L, 'N', [(M16_wood_rack, {'n': 3, 'loot': "maidan_storage"}), (M16_wood_rack, {'n': 3})])
    run_wall(L, 'W', [(M20_stack, {'labels': ["bread", "potato", "apple", "carrot"]}), M20_stack])
    run_wall(L, 'E', [(M10_reception, {'n': 3, 'd0': 0})])
    run_center(L, M02_table, 3, 2, maxn=2 if v != 'C' else 3, items=["leather_chestplate", "bread", "paper", "apple", "leather_boots"])
    if v != 'A': run_wall(L, 'S', [M37_crate, M37_crate, M37_crate])
    M51_board(wall(L, 'E'), 3, v, 2)
    finish(L, "T03", None, 0, "L04")


def T04_clothes(L):
    v = L.var; floor(L, "polished_andesite")
    run_wall(L, 'N', [(M16_wood_rack, {'n': 3}), (M16_wood_rack, {'n': 3})])
    run_wall(L, 'W', [(M57_clothes, {'n': 3}), (M57_clothes, {'n': 2})])
    run_wall(L, 'E', [M20_stack] + ([bag, bag, bag] if v == 'C' else [bag]))
    run_center(L, I_piles, 2, 1, maxn=2, min_free=0.45)
    run_center(L, I_mannequins, 3, 1, maxn=1, min_free=0.4)
    run_wall(L, 'S', [(M01_desk, {})])
    finish(L, "T04", None, 0, "L04")


def I_pallet(F, a, var, d0=0, goods=None):
    """Поддон 2×2: деревянный настил, мешки/тюки/коробки в 1–2 яруса — складская «площадка»."""
    if not F.rect_ok(a, 2, d0, 2): return 0
    goods = goods or ["white_wool", "light_gray_wool", "brown_wool", "hay_block", "barrel"]
    for i in range(2):
        for j in range(2):
            g = random.choice(goods)
            st = B(g, axis="y") if g == "hay_block" else B("barrel", facing="up", open="false") if g == "barrel" else B(g)
            F.set(a + i, d0 + j, 0, st)
            if F.L.h >= 4 and random.random() < 0.55: F.set(a + i, d0 + j, 1, st, occ=0)
    STATS['pallets'] += 1
    return 2


def M_tallshelf(F, a, var, n=3, goods=None):
    """Высокий стеллаж на строительных лесах: три яруса коробок/бочек до потолка."""
    if not need(F, a, n) or F.L.h < 4: return 0
    goods = goods or ["barrel", "white_wool", "brown_wool", "chest"]
    for i in range(n):
        for dy in range(min(3, F.L.h - 1)):
            if dy % 2 == 0:
                g = random.choice(goods)
                st = B("barrel", facing=F.face('in'), open="false") if g == "barrel" else B("chest", facing=F.face('in'), type="single", waterlogged="false") if g == "chest" else B(g)
                F.set(a + i, 0, dy, st, occ=1 if dy == 0 else 0)
            else:
                F.set(a + i, 0, dy, B("scaffolding", distance="0", bottom="false", waterlogged="false"), occ=0)
    return n


def M_sacks(F, a, var, n=3, top=None):
    """Мешки у стены горкой: шерсть/сено, верхний ряд реже."""
    if not need(F, a, n): return 0
    for i in range(n):
        c = top or random.choice(["white_wool", "light_gray_wool", "brown_wool", "hay_block"])
        F.set(a + i, 0, 0, B(c, axis="y") if c == "hay_block" else B(c))
        if i % 2 == 0 and F.L.h >= 3: F.set(a + i, 0, 1, B(random.choice(["white_wool", "light_gray_wool"])), occ=0)
    return n


def T05_store(L):
    """Склад: A — стеллажные проходы, B — поддоны с мешками, C — высокие стеллажи на лесах и стол учёта."""
    v = L.var; floor(L, "polished_andesite" if v != 'B' else "smooth_stone")
    if v == 'A':
        run_wall(L, 'N', [(M15_rack, {'n': 3}), (M15_rack, {'n': 3})], gap=1)
        run_center(L, I_rack, 3, 2, gap=(2, 2), maxn=3, min_free=0.45, goods=["paper", "book", "bread", "apple"])
        run_wall(L, 'W', [(M16_wood_rack, {'n': 3, 'loot': "maidan_storage"})])
        run_wall(L, 'S', [(M01_desk, {})])
    elif v == 'B':
        run_center(L, I_pallet, 2, 2, gap=(2, 2), maxn=4, min_free=0.45)
        run_wall(L, 'N', [(M_sacks, {'n': 4}), (M_sacks, {'n': 3})], gap=1)
        run_wall(L, 'W', [(M16_wood_rack, {'n': 3, 'loot': "maidan_storage"})])
        run_wall(L, 'E', [M20_stack])
    else:
        run_wall(L, 'N', [(M_tallshelf, {'n': 3}), (M_tallshelf, {'n': 3})], gap=0)
        run_wall(L, 'E', [(M_tallshelf, {'n': 3})])
        run_wall(L, 'W', [(M16_wood_rack, {'n': 3, 'loot': "maidan_storage"})])
        run_center(L, M02_table, 3, 2, maxn=1, items=["paper", "writable_book", "paper"])
        run_wall(L, 'S', [M37_crate, M37_crate])
    finish(L, "T05", None, 0, "L04")


def T06_kitchen(L):
    v = L.var; floor(L, "kitchen")
    run_wall(L, 'N', [(M29_stove, {'n': 4}), M31_sink, (M29_stove, {'n': 3})], gap=0)
    run_wall(L, 'W', [M33_fridge, M33_fridge, (M37_crate, {'item': "potato", 'loot': "maidan_kitchen"}), (M37_crate, {'item': "beetroot"}),
                      (M37_crate, {'item': "carrot"}), (M37_crate, {'item': "bread"})], gap=0)
    run_wall(L, 'E', [(M32_wash, {'n': 5}), M43_medcab if False else M38_breadbasket])
    run_center(L, M02_table, 3, 2, maxn=3 if v != 'A' else 2, items=["bread", "potato", "beetroot", "carrot", "cooked_beef", "bowl", "apple"])
    run_wall(L, 'S', [(M39_serving, {'n': min(6, L.W // 2 - 2), 'd0': 1})])
    finish(L, "T06", ["kebab", "graham"], 1, "L04", 0, clock=True)


def T07_hot(L):
    v = L.var; floor(L, "kitchen")
    run_wall(L, 'N', [(M29_stove, {'n': 5})], gap=0)
    run_wall(L, 'W', [M31_sink, (M28_counter, {'n': 3})])
    run_wall(L, 'E', [M33_fridge, (M16_wood_rack, {'n': 2, 'decor': "food"})])
    run_center(L, M02_table, 3, 2, maxn=2, items=["baked_potato", "cooked_beef", "beetroot_soup", "bowl", "bread"])
    run_wall(L, 'S', [(M39_serving, {'n': 4, 'd0': 1})])
    finish(L, "T07", None, 0, "L04")


def T08_wash(L):
    v = L.var; floor(L, "kitchen")
    run_wall(L, 'N', [(M32_wash, {'n': min(5, L.W - 2)})])
    run_wall(L, 'W', [(M15_rack, {'n': 2, 'goods': ["decorated_pot", "flower_pot"]})])
    run_wall(L, 'E', [(M28_counter, {'n': 2, 'food': False})])
    run_wall(L, 'S', [M11_wardrobe])
    finish(L, "T08", None, 0, "L04")


def T09_food_store(L):
    v = L.var; floor(L, "polished_andesite")
    if v == 'B':          # овощной склад: мешки с картошкой на поддонах, ящики, тыквы и дыни горкой
        run_center(L, I_pallet, 2, 2, gap=(2, 2), maxn=4, min_free=0.45, goods=["brown_wool", "hay_block", "brown_wool", "white_wool"])
        run_wall(L, 'N', [(M_sacks, {'n': 4, 'top': "brown_wool"}), (M15_rack, {'n': 3, 'goods': ["pumpkin", "melon", "hay_block"]})])
        run_wall(L, 'W', [(M37_crate, {'item': k}) for k in ["potato", "beetroot", "carrot", "apple"]], gap=0)
        run_wall(L, 'E', [M33_fridge, M34_freezer])
        finish(L, "T09", None, 0, "L04"); return
    if v == 'C':          # холодный склад: холодильники вдоль обеих стен, стеллажи в центре
        run_wall(L, 'E', [M33_fridge, M34_freezer, M33_fridge, M34_freezer], gap=0)
        run_wall(L, 'W', [M33_fridge, M33_fridge, M34_freezer], gap=0)
        run_center(L, I_rack, 3, 2, gap=(2, 2), maxn=2, min_free=0.45)
        run_wall(L, 'N', [(M_sacks, {'n': 3})])
        finish(L, "T09", None, 0, "L03"); return
    run_wall(L, 'N', [(M16_wood_rack, {'n': 3, 'decor': "food", 'loot': "maidan_kitchen"}), (M15_rack, {'n': 3, 'goods': ["hay_block", "barrel", "melon"]})])
    run_wall(L, 'W', [(M37_crate, {'item': k}) for k in ["bread", "potato", "beetroot", "apple", "carrot", "cookie"]], gap=0)
    run_wall(L, 'E', [M33_fridge, M34_freezer, M33_fridge], gap=0)
    run_center(L, M20_stack, 2, 2, maxn=1 if v != 'C' else 2, labels=["bread", "potato", "apple", "carrot", "cooked_beef"])
    run_wall(L, 'S', [(M01_desk, {})])
    finish(L, "T09", None, 0, "L04")


def T10_dining(L):
    v = L.var; floor(L, "dark")
    run_wall(L, 'N', [(M39_serving, {'n': min(8, L.W - 6), 'd0': 1})])
    run_wall(L, 'E', [(M36_tea, {'n': 3})])
    n = run_center(L, M03_dining, 3, 1, gap=(2, 2), margin=(2, 4), maxn=10 if v == 'C' else 8, min_free=0.5)
    finish(L, "T10", ["kebab", "graham", "baroque"], 2, "L04" if L.h < 5 else "L01", 2)


def T11_press(L):
    v = L.var; floor(L, "dark")
    F = wall(L, 'N')
    a0 = max(1, L.W // 2 - 4)
    # стол президиума: столешница, микрофоны, таблички, стулья спикеров за столом
    for i in range(min(8, L.W - 2)):
        if F.ok(a0 + i, 1):
            F.set(a0 + i, 1, 0, slab_st("dark_oak", "top"))
            x, y, z = F.xyz(a0 + i, 1, 1)
            if i % 2 == 1 and S.is_air(x, y, z): S.set(x, y, z, B("lightning_rod", facing="up", powered="false", waterlogged="false"))
            elif i % 4 == 0: F.top(a0 + i, 1, 1, "glass_bottle")
            if i % 2 == 1 and F.ok(a0 + i, 0): F.set(a0 + i, 0, 0, stairs_st("dark_oak", F.face('in')))
    # трибуна сбоку от президиума
    if F.ok(a0 - 1, 2) if a0 >= 2 else False:
        F.set(a0 - 1, 2, 0, B("lectern", facing=F.face('in'), has_book="false", powered="false"))
    # телекамеры на штативах в конце зала
    Fs = wall(L, 'S')
    for a in (1, wall_len(L, 'S') - 2):
        if abs(a - L.du) > 1 and Fs.ok(a, 1) and L.h >= 3:
            Fs.set(a, 1, 0, fence_st("spruce")); Fs.set(a, 1, 1, B("observer", facing=Fs.face('in'), powered="false"), occ=0)
    if L.W >= 9:
        flag_ua(*F.xyz(1, -1, 1)[0:1], 0, 0) if False else None
    # ряды стульев с продольным проходом
    for v_ in range(4, L.D - 2, 2):
        for u in range(1, L.W - 1):
            if abs(u - L.W // 2) <= 0 or abs(u - L.du) == 0 or u % 2 == 0: continue
            if L.occ[u, v_] == 0:
                x, z = L.xz(u, v_)
                if S.is_air(x, L.y, z): S.set(x, L.y, z, stairs_st("dark_oak", L.wf('s'))); L.occ[u, v_] = 1
    run_wall(L, 'E', [(M52_jdesk, {})] + ([(M52_jdesk, {})] if v != 'A' else []))
    M51_board(wall(L, 'W'), 2, v, 3)
    if v == 'C': run_wall(L, 'S', [bag, bag, M61_suitcase])
    finish(L, "T11", None, 0, "L04", 2, clock=True)


def T12_journalists(L):
    v = L.var; floor(L, "oak")
    run_wall(L, 'N', [M52_jdesk, M52_jdesk] + ([M52_jdesk] if v != 'A' else []))
    run_wall(L, 'W', [M11_wardrobe, (M18_books, {'n': 2})])
    run_wall(L, 'E', [(M06_sofa, {'n': 2}), (M36_tea, {'n': 2})])
    run_wall(L, 'S', [M49_printer] + ([bag, M61_suitcase] if v == 'C' else []))
    run_center(L, M02_table, 3, 2, maxn=1, items=["paper", "book", "bread", "apple", "cookie", "glass_bottle"])
    finish(L, "T12", None, 0, "L04", 1, clock=True)


def T13_meeting(L):
    v = L.var; floor(L, "dark")
    M51_board(wall(L, 'N'), max(1, L.W // 2 - 1), v, 3)
    run_wall(L, 'W', [M11_wardrobe])
    run_wall(L, 'E', [M13_sideboard, (M36_tea, {'n': 2})])
    F = Fr(L, 0, 0, 'e', 's')
    cu = max(2, L.W // 2 - 2); cv = max(2, L.D // 2 - 1)
    tw = min(4, L.W - 4)
    for i in range(tw):
        for j in range(2):
            if F.ok(cu + i, cv + j, True):
                F.set(cu + i, cv + j, 0, slab_st("dark_oak", "top"))
                if random.random() < (0.3 if v == 'A' else 0.7): F.top(cu + i, cv + j, 1, random.choice(["paper", "glass_bottle", "cookie", "apple", "book"]))
        for (dv, rel) in ((-1, 'n'), (2, 's')):
            if F.ok(cu + i, cv + dv): F.set(cu + i, cv + dv, 0, stairs_st("dark_oak", L.wf(rel)))
    finish(L, "T13", ["bust", "courbet"], 1, "L02", 2)


def T14_admin(L):
    v = L.var; floor(L, "oak")
    run_wall(L, 'N', [M01_desk] + ([M01_desk] if v == 'C' else []))
    run_wall(L, 'W', [(M18_books, {'n': 2}), M17_commode if v != 'A' else None])
    run_wall(L, 'E', [M05_armchair, M05_armchair, M17_commode])
    run_wall(L, 'S', [M19_cloakroom if L.W >= 7 else plant])
    if v == 'C': run_center(L, M09_folding, 2, 1, maxn=1, min_free=0.55)
    finish(L, "T14", ["plant", "wanderer", "bust"], 2 if v != 'A' else 1, "L02", 1, rug_=v != 'C', curt=True)


def T15_archive(L):
    v = L.var; floor(L, "linoleum")
    run_wall(L, 'N', [(M14_archive, {'n': 2}), (M14_archive, {'n': 2})], gap=1)
    run_wall(L, 'W', [(M14_archive, {'n': 2}), (M18_books, {'n': 2})])
    run_wall(L, 'E', [(M18_books, {'n': 2}), (M14_archive, {'n': 2})])
    run_center(L, M02_table if False else M09_folding, 2, 1, maxn=1, min_free=0.5)
    run_wall(L, 'S', [(M01_desk, {})] + ([M20_stack] if v == 'C' else []))
    finish(L, "T15", None, 0, "L04")


def T16_comms(L):
    v = L.var; floor(L, "linoleum")
    run_wall(L, 'N', [M01_desk, M52_jdesk])
    run_wall(L, 'W', [(M71_tech, {'n': 3})])
    run_wall(L, 'E', [(M02_table, {'w': 2, 'items': ["shears", "iron_ingot", "redstone", "paper"]}) if False else (M28_counter, {'n': 2, 'food': False}), (M15_rack, {'n': 2})])
    run_wall(L, 'S', [M20_stack] if v != 'A' else [M37_crate])
    run_center(L, M09_folding, 2, 1, maxn=1 if v != 'C' else 2)
    finish(L, "T16", None, 0, "L04", 0, clock=True)


def T17_med_rec(L):
    v = L.var; floor(L, "kitchen")
    run_wall(L, 'N', [(M10_reception, {'n': min(4, L.W - 2), 'd0': 1})])
    run_wall(L, 'W', [(M08_bench, {'n': 3})] + ([(M08_bench, {'n': 2})] if v != 'A' else []))
    run_wall(L, 'E', [M43_medcab, M11_wardrobe])
    finish(L, "T17", None, 0, "L04", 0, clock=True)


def T18_exam(L):
    v = L.var; floor(L, "linoleum")
    run_wall(L, 'N', [M25_med_bed])
    run_wall(L, 'W', [(lambda F, a, var: (screen(*F.xyz(a, 0, 0), 'x' if F.face('pa') in ('east', 'west') else 'z', 2, "white") or 2) if need(F, a, 2) else 0)])
    run_wall(L, 'E', [M01_desk, M43_medcab, floor_lamp])
    run_wall(L, 'S', [M46_washstand])
    if v == 'C': run_wall(L, 'W', [(M15_rack, {'n': 2, 'goods': ["flower_pot"]})])
    finish(L, "T18", None, 0, "L04")


def T19_dressing(L):
    v = L.var; floor(L, "smooth_stone")
    run_wall(L, 'N', [M25_med_bed] + ([M25_med_bed] if v == 'C' else []))
    run_wall(L, 'W', [M43_medcab, M43_medcab])
    run_wall(L, 'E', [M46_washstand, (M28_counter, {'n': 2, 'food': False})])
    run_center(L, M45_dressing, 2, 1, maxn=1)
    run_center(L, M44_trolley, 1, 1, maxn=1)
    finish(L, "T19", None, 0, "L04")


def T20_ward(L):
    v = L.var; floor(L, "kitchen")
    run_wall(L, 'N', [M25_med_bed] * 5, gap=1)
    run_wall(L, 'E', [M25_med_bed] * 3, gap=1)
    run_wall(L, 'W', [M43_medcab, (M44_trolley, {'d0': 0})])
    run_wall(L, 'S', [(M01_desk, {})] + ([(M26_stretcher, {})] if v == 'C' else []))
    finish(L, "T20", None, 0, "L04", 2)


def T21_med_store(L):
    v = L.var; floor(L, "kitchen")
    run_wall(L, 'N', [M43_medcab, M43_medcab, M43_medcab])
    run_wall(L, 'W', [(M_glasscab, {'n': 3}), (M_glasscab, {'n': 2})])
    run_wall(L, 'E', [(M_brew, {'n': 2}), (M28_counter, {'n': 2, 'food': False})])
    if v == 'C': run_center(L, M20_stack, 2, 2, maxn=1)
    finish(L, "T21", None, 0, "L04")


def T22_dorm(L):
    v = L.var; floor(L, "linoleum")
    run_wall(L, 'N', [M21_bed] * 4, gap=1)
    run_wall(L, 'W', [M11_wardrobe, M61_suitcase, bag])
    run_wall(L, 'E', [(M24_cot, {})] * 4, gap=1)
    run_wall(L, 'S', [(M36_tea, {'n': 2}), M19_cloakroom if L.W > 9 else None])
    run_center(L, M09_folding, 2, 1, maxn=1, min_free=0.45)
    if v == 'C': run_wall(L, 'E', [(M23_sleeping_bag, {})] * 2)
    finish(L, "T22", None, 0, "L03", 2)


def T23_floor_sleep(L):
    v = L.var; floor(L, "linoleum")
    n = {'A': 6, 'B': 8, 'C': 10}[v]
    run_wall(L, 'N', [(M23_sleeping_bag, {})] * (n // 2), gap=0)
    run_wall(L, 'E', [(M23_sleeping_bag, {})] * (n - n // 2), gap=0)
    run_wall(L, 'W', [bag, bag, (M64_dryer, {'n': 2})] if v != 'A' else [bag, (M64_dryer, {'n': 2})])
    run_wall(L, 'S', [(M09_folding, {}), M38_breadbasket])
    finish(L, "T23", None, 0, "L03", 2)


def T24_small_bed(L):
    v = L.var; floor(L, "oak")
    run_wall(L, 'N', [M21_bed, M21_bed], gap=1)
    run_wall(L, 'W', [M11_wardrobe])
    run_wall(L, 'E', [M01_desk])
    run_wall(L, 'S', [M61_suitcase, bag] if v != 'A' else [M61_suitcase])
    if v == 'C': run_wall(L, 'E', [(M23_sleeping_bag, {})])
    finish(L, "T24", ["plant", "sunset"], 1, "L02", 1, rug_=True, curt=True)


def T25_rest(L):
    v = L.var; floor(L, "oak")
    run_wall(L, 'N', [(M06_sofa, {'n': 3}), floor_lamp])
    run_wall(L, 'W', [M05_armchair, M05_armchair, (M18_books, {'n': 2})])
    run_wall(L, 'E', [(M36_tea, {'n': 3})])
    run_wall(L, 'S', [M19_cloakroom if L.W > 8 else None, M37_crate])
    run_center(L, M03_dining, 2, 1, gap=(2, 2), maxn=2 if v != 'C' else 3, min_free=0.5)
    finish(L, "T25", ["humble", "sea", "plant"], 2, "L02", 2, curt=True)


def T26_wc(L):
    v = L.var; floor(L, "kitchen")
    run_wall(L, 'N', [(M68_toilets, {'n': 2 if L.W < 9 else 3})])
    run_wall(L, 'W', [M46_washstand, M46_washstand], gap=1)
    run_wall(L, 'E', [M11_wardrobe if v != 'A' else None])
    tile_walls(L)
    finish(L, "T26", None, 0, "L04")


def _exterior(x, y, z):
    """Клетка снаружи здания: над ней открытое небо."""
    for k in range(1, 12):
        if not S.is_air(x, y + k, z): return False
    return True


def tile_walls(L):
    """Санузлы: стены облицованы плиткой (белый бетон, полоса голубой глазури на уровне 1) — только изнутри здания."""
    for side in 'NSWE':
        F = wall(L, side)
        for a in range(-1, wall_len(L, side) + 1):
            for dy in range(min(L.h, 3)):
                bx, by, bz = F.xyz(a, -1, dy)
                st = S.get(bx, by, bz) or ""
                if not st or st in ("#air", "#keep") or "door" in st or "pane" in st or "glass" in st or not S.solid(bx, by, bz): continue
                ox, oy, oz = F.xyz(a, -2, dy)
                if S.is_air(ox, oy, oz) and _exterior(ox, oy, oz): continue
                S.set(bx, by, bz, B("light_blue_glazed_terracotta", facing=F.face('in')) if dy == 1 else B("white_concrete"))
    STATS['tiled_rooms'] += 1


def shower_curtain(L):
    """Шторка у ванны: белая стеклянная панель на два блока рядом с ванной."""
    F = wall(L, 'N')
    for a in range(L.W):
        x, y, z = F.xyz(a, 0, 0)
        if "water_cauldron" in (S.get(x, y, z) or ""):
            ax = 'x' if F.face('in') in ('north', 'south') else 'z'
            for dy in (1, 2):
                if dy < L.h and S.is_air(*F.xyz(a, 1, dy)): F.set(a, 1, dy, pane("white", ax), occ=0)
            STATS['shower_curtains'] += 1
            return


def M_parcels(F, a, var, n=3):
    """Почтовые ячейки: стенка 3×n из бочек-ячеек с бирками-табличками у пола."""
    if not need(F, a, n) or F.L.h < 4: return 0
    for i in range(n):
        for dy in range(3):
            F.set(a + i, 0, dy, B("barrel", facing=F.face('in'), open="false") if (i + dy) % 2 == 0 else B("chiseled_bookshelf", facing=F.face('in'),
                  slot_0_occupied="true", slot_1_occupied="false", slot_2_occupied="true", slot_3_occupied="true", slot_4_occupied="false", slot_5_occupied="true"))
    return n


def M_brew(F, a, var, n=2):
    """Аптечный стол: белые тумбы с варочными стойками (склянки) сверху."""
    if not need(F, a, n): return 0
    for i in range(n):
        F.set(a + i, 0, 0, B("white_concrete"))
        if F.L.h >= 3: F.set(a + i, 0, 1, B("brewing_stand", has_bottle_0="true", has_bottle_1=random.choice(["true", "false"]), has_bottle_2="true"), occ=0)
    return n


def M_glasscab(F, a, var, n=2):
    """Белый шкаф со стеклом: тумба, над ней стекло и плита."""
    if not need(F, a, n) or F.L.h < 4: return 0
    for i in range(n):
        F.set(a + i, 0, 0, B("white_concrete"))
        F.set(a + i, 0, 1, B("white_stained_glass"), occ=0)
        F.set(a + i, 0, 2, slab_st("smooth_quartz"), occ=0)
    return n


def I_piles(F, a, var, d0=0, n=2):
    """Кучи рассортированной одежды: цветная шерсть с ковриком-«свёртком» сверху."""
    if not F.rect_ok(a, n, d0, 1): return 0
    for i in range(n):
        c = random.choice(["black", "gray", "brown", "blue", "red", "light_gray", "green"])
        F.set(a + i, d0, 0, B(f"{c}_wool"))
        if F.L.h >= 3: F.set(a + i, d0, 1, B(f"{random.choice(['white', 'gray', 'blue', 'brown'])}_carpet"), occ=0)
    return n


def I_showcase(F, a, var, d0=0, n=2):
    """Островная витрина: стеклянный верх на дубовом основании, сувениры-горшки и свечи сверху."""
    if not F.rect_ok(a, n, d0, 1) or F.L.h < 3: return 0
    for i in range(n):
        F.set(a + i, d0, 0, B("dark_oak_planks"))
        F.set(a + i, d0, 1, B("glass"), occ=0)
    return n


def wall_banners(L, side, n=3):
    """Ряд цветных/национальных полотнищ на стене магазина."""
    from mdeco import flag
    F = wall(L, side)
    k = 0
    for a in range(1, wall_len(L, side) - 1, 2):
        if k >= n: break
        x, y, z = F.xyz(a, 0, 2 if L.h >= 4 else 1)
        if S.is_air(x, y, z) and support_ok(*F.xyz(a, -1, 2 if L.h >= 4 else 1)):
            if k % 2 == 0: flag(x, y, z, F.face('in'), 'ua')
            else: S.set(x, y, z, B(random.choice(["red", "blue", "green", "white", "orange"]) + "_wall_banner", facing=F.face('in')))
            k += 1


def T27_tech(L):
    v = L.var; floor(L, "smooth_stone")
    if v == 'A':          # мастерская: верстаки, наковальня, инструменты на стене
        F = wall(L, 'N')
        for i, b in enumerate([B("crafting_table"), B("smithing_table"), B("anvil", facing=F.face('pa')), B("grindstone", face="floor", facing=F.face('in'))]):
            if F.ok(1 + i, 0): F.set(1 + i, 0, 0, b)
        for i in range(min(5, L.W - 2)): F.wallframe(1 + i, 2 if L.h >= 4 else 1, random.choice(["iron_axe", "iron_shovel", "shears", "iron_pickaxe"]))
        run_wall(L, 'W', [(M_tallshelf, {'n': 3, 'goods': ["barrel", "chest", "iron_block" if False else "barrel"]})])
        run_wall(L, 'E', [M67_generator, (M_sacks, {'n': 2})])
        finish(L, "T27", None, 0, "L04"); return
    run_wall(L, 'N', [(M71_tech, {'n': 3}), M67_generator])
    run_wall(L, 'W', [(M15_rack, {'n': 3, 'goods': ["barrel", "lightning_rod" if False else "flower_pot"]})])
    run_wall(L, 'E', [(M28_counter, {'n': 2, 'food': False})])
    if v == 'C': run_wall(L, 'S', [M37_crate, M37_crate])
    finish(L, "T27", None, 0, "L04" if v != 'B' else "L03")


def T28_post_hall(L):
    v = L.var; floor(L, "marble")
    F = wall(L, 'N')
    for a in range(1, L.W - 1):
        if F.ok(a, 1):
            F.set(a, 1, 0, stairs_st("dark_oak", F.face('out'), "top"))
            if a % 3 == 0: F.top(a, 1, 1, random.choice(["paper", "book", "paper"]))
            if a % 3 == 1: F.set(a, 0, 0, stairs_st("spruce", F.face('in')))
            if L.h >= 4: F.set(a, 1, 2, pane(None, 'x' if F.face('pa') in ('east', 'west') else 'z') if a % 3 else B("dark_oak_planks"), occ=0)
    run_wall(L, 'W', [(M59_boxes, {'n': 4}), (M59_boxes, {'n': 3})])
    run_wall(L, 'E', [(M55_showcase, {'n': 3, 'goods': ["paper", "book", "map"]}), (M55_showcase, {'n': 3, 'goods': ["paper", "writable_book"]})])
    run_center(L, M08_bench if False else M09_folding, 2, 1, gap=(3, 3), margin=(4, 5), maxn=4 if v != 'C' else 6, min_free=0.6)
    if v != 'A': run_wall(L, 'S', [M20_stack, M37_crate])
    finish(L, "T28", ["courbet", "wanderer", "sea"], 3, "L01" if L.h >= 5 else "L03", 4, clock=True)


def T29_parcels(L):
    v = L.var; floor(L, "polished_andesite")
    run_wall(L, 'N', [(M16_wood_rack, {'n': 3, 'loot': "maidan_post"}), (M16_wood_rack, {'n': 3})])
    run_wall(L, 'W', [M20_stack, M20_stack] if v != 'A' else [M20_stack])
    run_wall(L, 'E', [(M_parcels, {'n': 3}), (M_parcels, {'n': 2})])
    run_center(L, M60_sorting, 4, 2, maxn=2, min_free=0.45)
    run_wall(L, 'S', [M01_desk])
    finish(L, "T29", None, 0, "L04")


def hotel_wc(L):
    """Санузел номера 2×3 у входа (как раньше), дверь внутрь."""
    from furniture import door
    r = L.r
    bx = r.x2 - 1
    fz = r.front_z(); idz = L.idz
    for z in range(min(fz, fz - idz * 2), max(fz, fz - idz * 2) + 1):
        for dy in range(min(3, L.h)):
            S.set(bx - 1, L.y + dy, z, B("white_terracotta"))
    door(bx - 1, L.y, fz - idz, 'west', "birch")
    S.set(bx, L.y, fz - idz * 2, B("water_cauldron", level="3"))
    for v_ in range(L.D - 3, L.D):
        for u in range(L.W - 3, L.W):
            if L.inside(u, v_): L.occ[u, v_] = 1
    L.occ[L.W - 2, L.D - 2] = 2


def T30_single(L):
    v = L.var; floor(L, "oak"); hotel_wc(L)
    run_wall(L, 'N', [(M21_bed, {'color': "light_gray"}), M01_desk if L.W >= 6 else None])
    run_wall(L, 'W', [M11_wardrobe])
    run_wall(L, 'E', [(M48_tv, {}), M17_commode])
    run_wall(L, 'S', [M61_suitcase])
    if v != 'A': run_wall(L, 'W', [M61_suitcase])
    if v == 'C': run_wall(L, 'W', [bag])
    run_center(L, M05_armchair, 1, 1, maxn=1, min_free=0.5)
    finish(L, "T30", ["sea", "plant"], 1, "L02", 1, rug_=True, curt=True)


def T31_double(L):
    v = L.var; floor(L, "oak"); hotel_wc(L)
    run_wall(L, 'N', [(M21_bed, {'color': "white"}), (M21_bed, {'color': "white"})], gap=0)
    run_wall(L, 'W', [M11_wardrobe, M61_suitcase])
    run_wall(L, 'E', [M01_desk])
    run_wall(L, 'S', [(M48_tv, {})])
    if v != 'A': run_wall(L, 'W', [bag])
    finish(L, "T31", ["sunset", "courbet"], 1, "L02", 2, rug_=True, curt=True)


def T32_suite(L):
    v = L.var; floor(L, "oak"); hotel_wc(L)
    run_wall(L, 'N', [(M22_double_bed, {'color': "red"})])
    run_wall(L, 'W', [M11_wardrobe, M17_commode])
    run_wall(L, 'E', [(M06_sofa, {'n': 2}), floor_lamp])
    run_center(L, M07_coffee, 2, 1, maxn=1)
    run_wall(L, 'S', [(M48_tv, {}), M01_desk if v == 'C' else None])
    if v != 'A': run_wall(L, 'W', [M61_suitcase])
    finish(L, "T32", ["wanderer", "sea", "baroque"], 2, "L02", 2, rug_=True, curt=True)


def T33_journalist_room(L):
    v = L.var; floor(L, "oak"); hotel_wc(L)
    run_wall(L, 'N', [M21_bed])
    run_wall(L, 'W', [M11_wardrobe, M61_suitcase, bag])
    run_wall(L, 'E', [M52_jdesk] + ([M52_jdesk] if v != 'A' else []))
    run_wall(L, 'S', [M49_printer, M67_generator if v == 'C' else None])
    run_center(L, M09_folding, 2, 1, maxn=1)
    finish(L, "T33", ["plant", "sea"], 1, "L02", 1, curt=True)


def T34_hotel_lobby(L):
    v = L.var; floor(L, "granite")
    run_wall(L, 'N', [(M10_reception, {'n': 6, 'd0': 1}), M72_clock])
    run_wall(L, 'W', [(M06_sofa, {'n': 3}), M05_armchair, (M06_sofa, {'n': 3}), floor_lamp])
    run_wall(L, 'E', [M61_suitcase, M61_suitcase, (M55_showcase, {'n': 3, 'goods': ["apple", "glass_bottle", "paper"]}), plant])
    run_center(L, M07_coffee, 2, 1, gap=(5, 3), maxn=3, min_free=0.6)
    if v == 'C': run_center(L, M09_folding, 2, 1, gap=(4, 4), maxn=2, min_free=0.55)
    finish(L, "T34", ["wanderer", "bust", "orb"], 3, "L01", 4)


def T35_restaurant(L):
    v = L.var; floor(L, "dark")
    run_wall(L, 'N', [(M39_serving, {'n': min(7, L.W - 6), 'd0': 1, 'pots': False})])
    run_wall(L, 'W', [M19_cloakroom, plant])
    run_wall(L, 'E', [(M36_tea, {'n': 3}), M13_sideboard])
    run_center(L, I_table4, 3, 3, gap=(1, 1), margin=(2, 3), maxn={'A': 6, 'B': 8, 'C': 10}[v], min_free=0.5)
    finish(L, "T35", ["baroque", "graham", "sunset"], 3, "L01" if L.h >= 5 else "L02", 3, curt=True)


def T36_banquet(L):
    v = L.var; floor(L, "dark")
    run_wall(L, 'N', [(M39_serving, {'n': min(8, L.W - 4), 'd0': 1, 'pots': False})])
    run_wall(L, 'W', [(M28_counter, {'n': 3}), M13_sideboard])
    run_wall(L, 'E', [(M28_counter, {'n': 3}), M13_sideboard])
    n = run_center(L, M03_dining, 5, 1, gap=(2, 2), margin=(3, 4), maxn=5, min_free=0.5, cloth="white")
    # торт — праздничный элемент
    cakes = 0
    for _ in range(30):
        if cakes >= (1 if v == 'A' else 2): break
        u, v_ = random.randrange(L.W), random.randrange(L.D)
        x, z = L.xz(u, v_)
        if "white_wool" in (S.get(x, L.y, z) or "") and S.is_air(x, L.y + 1, z) and (x, L.y + 1, z) not in _ENT_CELLS:
            S.set(x, L.y + 1, z, B("cake", bites="0")); cakes += 1; STATS['cakes'] += 1; STATS['food_visible'] += 1
    finish(L, "T36", ["baroque", "bust", "orb"], 3, "L01", 4)


# ----- квартиры: квартира делится на прихожую, гостиную, спальню, кухню и ванную -----
def T37_hall(L):
    v = L.var
    run_wall(L, 'N', [M19_cloakroom])
    run_wall(L, 'W', [M11_wardrobe])
    run_wall(L, 'E', [(M08_bench, {'n': 2}), M61_suitcase if v == 'C' else None])
    finish(L, "T37", None, 0, "L03", 1)


def T38_living(L):
    v = L.var; floor(L, "oak")
    run_wall(L, 'N', [(M12_wallunit, {'n': min(5, L.W - 2)})])
    run_wall(L, 'W', [(M06_sofa, {'n': 3}), floor_lamp])
    run_wall(L, 'E', [M13_sideboard, M05_armchair, M05_armchair])
    run_wall(L, 'S', [(M48_tv, {'old': v == 'A'})])
    run_center(L, M07_coffee, 2, 1, maxn=1)
    F = Fr(L, 0, 0, 'e', 's')
    for u in range(L.W):
        for v_ in range(L.D):
            x, z = L.xz(u, v_)
            if "dark_oak_slab" in (S.get(x, L.y, z) or "") and "type=bottom" in (S.get(x, L.y, z) or ""):
                pass
    finish(L, "T38", ["wanderer", "sunset", "humble"], 2, "L02", 1, rug_=True, curt=True)


def T39_bedroom(L):
    v = L.var; floor(L, "oak")
    run_wall(L, 'N', [M22_double_bed])
    run_wall(L, 'W', [M11_wardrobe])
    run_wall(L, 'E', [M17_commode, (M18_books, {'n': 1}) if v == 'C' else None])
    run_wall(L, 'S', [M05_armchair if v != 'C' else bag])
    finish(L, "T39", ["meditative", "plant", "sea"], 1, "L02", 0, rug_=True, curt=True)


def T40_home_kitchen(L):
    v = L.var; floor(L, "kitchen")
    run_wall(L, 'N', [(M29_stove, {'n': 1}), M31_sink, (M28_counter, {'n': max(1, L.W - 3)})], gap=0, start=0)
    run_wall(L, 'W', [M33_fridge], start=1)
    run_wall(L, 'E', [(M09_folding, {})], start=1)
    run_center(L, M03_dining, 2, 1, margin=(1, 1), maxn=1, min_free=0.35)
    finish(L, "T40", ["kebab", "graham"], 1, "L03", 0, curt=True)


def T41_bath(L):
    v = L.var; floor(L, "smooth_quartz")
    run_wall(L, 'N', [M69_bath, (lambda F, a, var: (F.set(a, 0, 0, stairs_st("quartz", F.face('pa'))) and 1) if need(F, a, 1) else 0)], gap=0, start=0)
    run_wall(L, 'W', [M46_washstand], start=1)
    tile_walls(L)
    shower_curtain(L)
    Fw = wall(L, 'E')
    for a in range(L.D):          # полотенце — белое полотнище на стене, ведро в рамке
        x, y, z = Fw.xyz(a, 0, 2 if L.h >= 4 else 1)
        if S.is_air(x, y, z) and support_ok(*Fw.xyz(a, -1, 2 if L.h >= 4 else 1)):
            S.set(x, y, z, B("white_wall_banner", facing=Fw.face('in'))); break
    wall(L, 'S').wallframe(0, 1, "bucket")
    run_wall(L, 'E', [M11_wardrobe if v != 'A' else None, (M64_dryer, {'n': 1}) if v == 'C' else None])
    finish(L, "T41", None, 0, "L03")


# ----- торговля -----
def counter_cash(L, n=3):
    """Касса у стены с дверью: прилавок + «кассовый аппарат» (рамка) + продавец."""
    F = wall(L, 'S')
    a = 1 if L.du > L.W // 2 else L.W - n - 1
    for i in range(n):
        if F.ok(a + i, 1):
            F.set(a + i, 1, 0, stairs_st("dark_oak", F.face('in'), "top"))
    F.top(a, 1, 1, "clock") if False else F.top(a, 1, 1, "paper")
    F.top(a + n - 1, 1, 1, "emerald")
    x, y, z = F.xyz(a + 1, 0, 0)
    spawn(x, y, z, "trader") if S.is_air(x, y, z) else None


def T42_grocery(L):
    v = L.var; floor(L, "tile")
    run_wall(L, 'N', [M33_fridge, M33_fridge, M34_freezer, M33_fridge], gap=0)
    run_wall(L, 'W', [(M16_wood_rack, {'n': 3, 'decor': "food", 'loot': "maidan_shop"}), M38_breadbasket, M38_breadbasket])
    run_wall(L, 'E', [(M37_crate, {'item': k}) for k in ["apple", "carrot", "potato", "beetroot", "melon_slice"]], gap=0)
    run_center(L, lambda F, a, var: M55_showcase(F, a, var, 3, ["bread", "cookie", "apple", "pumpkin_pie", "carrot", "potato", "cooked_chicken"]),
               3, 1, gap=(2, 2), maxn=3, min_free=0.5)
    counter_cash(L)
    finish(L, "T42", None, 0, "L08")


def T43_cafe(L):
    v = L.var; floor(L, "dark")
    F = wall(L, 'N')
    run_wall(L, 'N', [(M55_showcase, {'n': min(5, L.W - 4), 'goods': ["pumpkin_pie", "cookie", "bread", "glass_bottle", "cake" if False else "honey_bottle"]})])
    run_wall(L, 'E', [(M06_sofa, {'n': 2}), M05_armchair])
    run_center(L, M03_dining, 2, 1, gap=(2, 2), margin=(1, 3), maxn=5 if v == 'C' else 4, min_free=0.5)
    if random.random() < 0.6:
        for _ in range(20):
            u, v_ = random.randrange(L.W), random.randrange(L.D)
            x, z = L.xz(u, v_)
            if f"{L.wood}_slab" in (S.get(x, L.y, z) or "") and "top" in (S.get(x, L.y, z) or "") and S.is_air(x, L.y + 1, z) and (x, L.y + 1, z) not in _ENT_CELLS:
                S.set(x, L.y + 1, z, B("cake", bites="0")); STATS['cakes'] += 1; STATS['food_visible'] += 1; break
    finish(L, "T43", ["kebab", "baroque", "sunset"], 2, "L02", 2)


def T44_pharmacy(L):
    v = L.var; floor(L, "tile")
    run_wall(L, 'N', [M43_medcab, M43_medcab])
    run_wall(L, 'W', [(M15_rack, {'n': 3, 'goods': ["flower_pot", "decorated_pot"]})])
    run_wall(L, 'E', [(M55_showcase, {'n': 3, 'goods': ["glass_bottle", "paper", "honey_bottle"]})])
    counter_cash(L)
    finish(L, "T44", None, 0, "L08")


def T45_books(L):
    v = L.var; floor(L, "oak")
    run_wall(L, 'N', [(M18_books, {'n': 3}), (M18_books, {'n': 2})], gap=0)
    run_wall(L, 'W', [(M18_books, {'n': 3})])
    run_wall(L, 'E', [(M18_books, {'n': 3})])
    run_center(L, M02_table, 3, 2, maxn=1, items=["book", "writable_book", "paper", "map"])
    counter_cash(L)
    finish(L, "T45", ["wanderer", "plant"], 1, "L08", 0)


def T46_clothes(L):
    v = L.var; floor(L, "tile")
    run_wall(L, 'N', [(lambda F, a, var: (screen(*F.xyz(a, 0, 0), 'x' if F.face('pa') in ('east', 'west') else 'z', 1, "light_blue") or F.mark(a, 0) or 2) if need(F, a, 2) else 0)])
    run_wall(L, 'W', [(M57_clothes, {'n': 3}), (M57_clothes, {'n': 2})])
    run_wall(L, 'E', [(M57_clothes, {'n': 3})])
    run_center(L, M02_table, 3, 2, maxn=1, items=["leather_chestplate", "leather_leggings", "leather_helmet"])
    counter_cash(L)
    finish(L, "T46", None, 0, "L08", 0)


def T47_shoes(L):
    v = L.var; floor(L, "tile")
    run_wall(L, 'N', [(M56_shoes, {'n': 3}), (M56_shoes, {'n': 2})])
    run_wall(L, 'W', [(M15_rack, {'n': 2, 'goods': ["barrel"]})])
    run_wall(L, 'E', [(M08_bench, {'n': 2})])
    counter_cash(L, 2)
    finish(L, "T47", None, 0, "L08")


def T48_hardware(L):
    v = L.var; floor(L, "tile")
    run_wall(L, 'N', [(M15_rack, {'n': 3, 'goods': ["anvil" if False else "barrel", "flower_pot", "composter"]})])
    run_wall(L, 'W', [(M55_showcase, {'n': 3, 'goods': ["shears", "bucket", "brush", "iron_shovel", "flint_and_steel"]})])
    run_wall(L, 'E', [(M15_rack, {'n': 3, 'goods': ["barrel", "cauldron"]})])
    counter_cash(L)
    finish(L, "T48", None, 0, "L08")


def T49_souvenir(L):
    v = L.var; floor(L, "tile")
    run_wall(L, 'N', [(M55_showcase, {'n': 3, 'goods': ["book", "flower_pot", "paper"]})])
    run_wall(L, 'W', [(M15_rack, {'n': 2, 'goods': ["decorated_pot", "flower_pot"]})])
    run_wall(L, 'E', [(M57_clothes, {'n': 2})])
    counter_cash(L, 2)
    run_center(L, I_showcase, 2, 1, margin=(2, 2), maxn=2, min_free=0.45)
    wall_banners(L, 'W', 3)
    finish(L, "T49", ["plant", "wanderer"], 1, "L08")


def T50_kiosk(L):
    v = L.var; floor(L, "tile")
    run_wall(L, 'N', [(M15_rack, {'n': min(3, L.W - 2), 'goods': ["barrel", "flower_pot"]})])
    run_wall(L, 'W', [M38_breadbasket, (M37_crate, {'item': "apple"})])
    counter_cash(L, 2)
    finish(L, "T50", None, 0, "L08")


def T51_metro(L):
    v = L.var
    floor(L, "granite")
    # кассовые окна: стойка, над ней стекло в деревянной раме, таблички «КАСА»
    F = wall(L, 'N')
    for a in range(1, L.W - 1):
        if F.ok(a, 1):
            F.set(a, 1, 0, stairs_st("dark_oak", F.face('out'), "top"))
            F.set(a, 1, 1, pane(None, 'x' if F.face('pa') in ('east', 'west') else 'z') if a % 3 else B("dark_oak_planks"), occ=0)
            if L.h >= 4: F.set(a, 1, 2, B("dark_oak_planks"), occ=0)
            if a % 3 == 1: F.set(a, 0, 0, stairs_st("dark_oak", F.face('in')))
            if a % 3 == 2: F.top(a, 1, 1, "paper") if False else None
    # турникеты: ряд открытых железных люков поперёк зала с проходами
    vt = max(3, L.D // 2)
    for u in range(L.W):
        if u % 2 == 0 and L.occ[u, vt] == 0:
            x, z = L.xz(u, vt); S.set(x, L.y, z, trap_st("iron", L.wf('s'), "bottom", True)); L.occ[u, vt] = 1
    M51_board(wall(L, 'W'), 1, v, 4)
    run_wall(L, 'E', [(M08_bench, {'n': 3})])
    finish(L, "T51", None, 0, "L03", 2, clock=True)


# ============================ СООТВЕТСТВИЕ видов комнат генплана ============================
OFFICE_MIX = [("T14", 4), ("T12", 2), ("T16", 1), ("T02", 1), ("T13", 1)]
MAP = {
    "admin": "T14", "archive": "T15", "comms": "T16", "journalists": "T12", "staff": "T25", "meeting": "T13", "press_hall": "T11",
    "reception": "T01", "info": "T02", "aid_intake": "T03", "clothes_sorting": "T04", "supplies": "T05", "storage": "T05",
    "volunteers": "T25", "wc": "T26", "kitchen_cold": "T08", "food_store": "T09", "dining": "T10", "med_reception": "T17",
    "med_exam": "T18", "med_dressing": "T19", "med_ward": "T20", "med_store": "T21", "dorm_crowded": "T23", "tech": "T27",
    "vent": "T27", "post_hall": "T28", "parcel": "T29", "hotel_std": "T30", "hotel_double": "T31", "hotel_suite": "T32",
    "hotel_journalist": "T33", "hotel_lobby": "T34", "restaurant": "T35", "banquet": "T36", "shop_food": "T42", "shop_cafe": "T43",
    "shop_pharm": "T44", "shop_books": "T45", "shop_clothes": "T46", "shop_shoes": "T47", "shop_hardware": "T48",
    "shop_souvenir": "T49", "shop_kiosk": "T50", "metro": "T51", "med_staff": "T25", "post_office": "T14",
}
FUN = {k[:3]: v for k, v in globals().items() if k.startswith("T") and k[1:3].isdigit() and callable(v)}


def template_for(r):
    k = r.kind
    W = r.x2 - r.x1 + 1; D = abs(r.z2 - r.z1) + 1
    if k == "office": return random.choices([t for t, _ in OFFICE_MIX], weights=[w for _, w in OFFICE_MIX])[0]
    if k == "kitchen": return "T06" if W * D >= 140 else "T07"
    if k == "dorm_neat": return "T22" if W * D >= 70 else "T24"
    if k == "storage": return random.choices(["T05", "T09", "T27", "T15", "T21"], weights=[45, 20, 15, 12, 8])[0]
    return MAP.get(k)


NOFOOD = {"T08", "T15", "T16", "T18", "T19", "T21", "T26", "T27", "T29", "T41", "T44", "T45", "T46", "T47", "T48", "T49", "T51", "T05"}


def furnish5(r):
    """Новый интерьер по шаблону ТЗ №2. Возвращает False, если вид комнаты не покрыт (тогда работает старый код)."""
    if r.kind == "apartment":
        apartment5(r); return True
    tid = template_for(r)
    if not tid or tid not in FUN: return False
    L = Room5(r)
    L.var = pick_var(tid)
    import deco
    deco.NOFOOD = tid in NOFOOD
    FUN[tid](L)
    deco.NOFOOD = False
    people(L, tid)
    return True


def people(L, tid):
    role = {"T06": "volunteer", "T07": "volunteer", "T09": "volunteer", "T10": "regular", "T03": "volunteer", "T04": "volunteer",
            "T17": "volunteer", "T18": "volunteer", "T20": "volunteer", "T42": "trader", "T43": "trader"}.get(tid, "regular")
    n = 1 if L.W * L.D < 60 else 2 if L.W * L.D < 150 else 3
    for _ in range(n):
        for _t in range(12):
            u, v = random.randrange(L.W), random.randrange(L.D)
            if L.occ[u, v] in (0, 2):
                x, z = L.xz(u, v)
                if S.is_air(x, L.y, z) and S.is_air(x, L.y + 1, z):
                    spawn(x, L.y, z, role); break


def apartment5(r):
    """Квартира: прихожая (T37), гостиная (T38), спальня (T39), кухня (T40), ванная (T41) — перегородками."""
    from arch import Room, parquet
    from furniture import door
    x1, z1, x2, z2, y, h = r.x1, r.z1, r.x2, r.z2, r.y, r.h
    bz, fz = r.back_z(), r.front_z(); inw = r.inward(); idz = FACES[inw][1]
    W_ = x2 - x1 + 1; D_ = abs(z2 - z1) + 1
    parquet(x1, min(z1, z2), x2, max(z1, z2), y - 1, "oak")
    wallb = B("white_terracotta")
    if D_ < 8 or W_ < 9:
        r2 = Room("x", x1, z1, x2, z2, y, h, r.door_side, r.door_x)
        L = Room5(r2); L.var = pick_var("T38"); T38_living(L); return
    hz = fz - idz * 3                          # перегородка прихожей
    mx = x1 + W_ // 2                          # спальня | гостиная
    for x in range(x1, x2 + 1):
        if x != r.door_x:
            for yy in range(y, y + h): S.set(x, yy, hz, wallb)
    za, zb = (min(bz, hz) + 1, max(bz, hz) - 1)
    for z in range(za, zb + 1):
        for yy in range(y, y + h): S.set(mx, yy, z, wallb)
    bxw = x1 + 2
    kxe = x2 - 3
    # двери из прихожей в спальню и в гостиную (в пределах прихожей, мимо перегородок)
    bdx = bxw + 2 if bxw + 2 <= mx - 1 else mx - 1
    ldx = kxe - 2 if kxe - 2 >= mx + 1 else mx + 1
    door(bdx, y, hz, OPP[inw], "spruce")
    door(ldx, y, hz, OPP[inw], "spruce")
    # кухня/ванная в зоне прихожей по краям
    fa, fb = (min(hz, fz) + 1, max(hz, fz)) if True else None
    zA, zB = min(hz, fz) + (1 if hz < fz else 0), max(hz, fz) - (0 if hz < fz else 1)
    zr = (min(hz, fz) + 1, max(hz, fz)) if hz < fz else (min(hz, fz), max(hz, fz) - 1)
    # ванная — 3 у запада прихожей, кухня — 4 у востока
    for z in range(zr[0], zr[1] + 1):
        for yy in range(y, y + h): S.set(bxw + 1, yy, z, wallb)
    door(bxw + 1, y, (zr[0] + zr[1]) // 2, 'west', "birch")
    for z in range(zr[0], zr[1] + 1):
        for yy in range(y, y + h): S.set(kxe - 1, yy, z, wallb)
    door(kxe - 1, y, (zr[0] + zr[1]) // 2, 'east', "spruce")
    door_side = r.door_side
    # комнаты
    sub = [("T39", x1, mx - 1, za, zb, bdx), ("T38", mx + 1, x2, za, zb, ldx)]
    for tid, ax1, ax2, az1, az2, ddx in sub:
        rr = Room(tid, ax1, az1, ax2, az2, y, h, door_side, min(max(ddx, ax1), ax2))
        L = Room5(rr); L.var = pick_var(tid); FUN[tid](L)
    # ванная
    rr = Room("T41", x1, zr[0], bxw, zr[1], y, h, 'east' if False else door_side, x1 + 1)
    if bxw - x1 >= 1:
        L = Room5(rr); L.var = pick_var("T41"); FUN["T41"](L)
    rr = Room("T40", kxe, zr[0], x2, zr[1], y, h, door_side, kxe + 1)
    if x2 - kxe >= 2:
        L = Room5(rr); L.var = pick_var("T40"); FUN["T40"](L)
    # прихожая (центр)
    rr = Room("T37", bxw + 2, zr[0], kxe - 2, zr[1], y, h, door_side, r.door_x)
    if kxe - 2 - (bxw + 2) >= 2:
        L = Room5(rr); L.var = pick_var("T37"); T37_hall(L)
    spawn((mx + x2) // 2, y, (za + zb) // 2, "regular")
