"""Комнаты учебки (шаблоны C01–C14) на машинерии interior.py: модули вдоль стен, острова, отделка, свет.
Регистрируются в interior.FUN / interior.MAP — их вызывает furnish(r) по виду комнаты."""
import random
from core import *
import interior as I
from interior import (Fr, wall, wall_len, need, run_wall, run_center, floor, finish, M01_desk, M08_bench, M09_folding,
                      M11_wardrobe, M14_archive, M15_rack, M18_books, M20_stack, M32_wash, M36_tea, M37_crate, M43_medcab,
                      M48_tv, M51_board, M59_boxes, M68_toilets, M72_clock, crate_loot, plant, bag, desk_lamp)

CAMP_TIDS = {}


def reg(kind, tid):
    def deco(fn):
        I.FUN[tid] = fn
        I.MAP[kind] = tid
        CAMP_TIDS[tid] = kind
        I.NOFOOD.add(tid) if kind not in ("canteen", "kitchen_c", "class", "info") else None
        return fn
    return deco


# ------------------------------------------------------------------ модули
def MC_bunk(F, a, var, color=None):
    """Двухъярусная койка изголовьем к стене: нижняя и верхняя кровать, у ножек — стойка-цепь, рядом табурет."""
    if not F.rect_ok(a, 1, 0, 2) or F.L.h < 4: return 0
    c = color or random.choice(["gray", "gray", "blue", "light_gray", "green"])
    for dy in (0, 1):
        x, y, z = F.xyz(a, 0, dy); x2, _, z2 = F.xyz(a, 1, dy)
        S.set(x, y, z, B(f"{c}_bed", facing=F.face('out'), part="head", occupied="false"))
        S.set(x2, y, z2, B(f"{c}_bed", facing=F.face('out'), part="foot", occupied="false"))
    F.mark(a, 0); F.mark(a, 1)
    if F.ok(a, 2) and random.random() < 0.8: F.set(a, 2, 0, B("spruce_slab", type="bottom", waterlogged="false"), occ=1)   # табурет у ножек
    BEDS.append(F.xyz(a, 0, 0))
    return 1


def MC_stand(F, a, var):
    """Тумбочка между койками: бочка, на ней — кружка/книга/фото."""
    if not need(F, a, 1): return 0
    F.set(a, 0, 0, B("barrel", facing="up", open="false"))
    F.top(a, 0, 1, random.choice(["book", "glass_bottle", "paper", "apple", "bowl"]))
    return 1


def MC_lockers(F, a, var, n=4):
    """Ряд металлических шкафчиков: железные двери на блоке-корпусе (два яруса), номера рамками."""
    if not need(F, a, n) or F.L.h < 4: return 0
    for i in range(n):
        F.set(a + i, 0, 0, B("light_gray_concrete"))
        F.set(a + i, 0, 1, B("light_gray_concrete"))
        F.set(a + i, 0, 2, slab_st("smooth_stone"))
        if F.ok(a + i, 1):
            # дверцы: открытые железные люки, прижатые к корпусу (решётка вентиляции, ручка), два яруса
            for dy in (0, 1):
                F.set(a + i, 1, dy, B("iron_trapdoor", facing=F.face('in'), half="bottom", open="true", powered="false", waterlogged="false"), occ=1)
        else:
            F.front(a + i, 0, 1, "paper") if i % 2 == 0 else None
    return n


def MC_rifle_rack(F, a, var, n=3):
    """Пирамида для оружия: решётки на стене, в рамках — арбалеты/мечи, внизу ящики."""
    if not need(F, a, n) or F.L.h < 4: return 0
    for i in range(n):
        F.set(a + i, 0, 0, B("spruce_planks"))
        F.set(a + i, 0, 1, B("iron_bars", east="true", west="true", north="true", south="true", waterlogged="false"), occ=0)
        F.wallframe(a + i, 2, random.choice(["crossbow", "bow", "iron_sword", "crossbow"]))
        F.top(a + i, 0, 1, random.choice(["arrow", "crossbow", "iron_sword"])) if random.random() < 0.3 else None
    return n


def MC_flag(F, a, var):
    if not need(F, a, 1): return 0
    x, y, z = F.xyz(a, 0, 0)
    S.set(x, y, z, B("blue_banner", rotation="0")) if False else S.set(x, y, z, B("spruce_fence", east="false", north="false", south="false", west="false", waterlogged="false"))
    F.mark(a, 0)
    xx, yy, zz = F.xyz(a, 0, 1)
    S.set(xx, yy, zz, B("yellow_banner", rotation=str({'north': 8, 'south': 0, 'east': 12, 'west': 4}[F.face('in')]))) if F.L.h >= 4 else None
    return 1


def MC_board(F, a, var, lines_list=None):
    """Стенд: табличка с текстом (распорядок дня, обов'язки дневального)."""
    x, y, z = F.xyz(a, 0, 1 if F.L.h < 4 else 2)
    if not S.solid(*F.xyz(a, -1, 1 if F.L.h < 4 else 2)) if False else False: return 0
    lines = random.choice(lines_list or BOARDS)
    S.set(x, y, z, B("dark_oak_wall_sign", facing=F.face('in'), waterlogged="false"))
    S.bes.append(('sign', x, y, z, (list(lines) + ["", "", "", ""])[:4]))
    return 0


BOARDS = [["РОЗПОРЯДОК", "6:00 підйом", "7:00 сніданок", "22:00 відбій"],
          ["ОБОВ'ЯЗКИ", "ДНЕВАЛЬНОГО", "по роті", ""],
          ["ЗАХИСНИКИ", "УКРАЇНИ", "пам'ятаємо", ""],
          ["ПРАВИЛА", "техніки безпеки", "при поводженні", "зі зброєю"],
          ["НАКАЗ", "командира", "в/ч А-0000", "№ 117"],
          ["ГРАФІК", "нарядів", "на тиждень", ""]]


def MC_stool_row(F, a, var, n=3):
    if not need(F, a, n): return 0
    for i in range(n): F.set(a + i, 0, 0, B("spruce_slab", type="bottom", waterlogged="false"))
    return n


def MC_school_desk(F, a, var, d0=0):
    """Парта на двоих: столешница-плита, два табурета, на парте тетради."""
    if not F.rect_ok(a, 2, d0, 2): return 0
    for i in range(2):
        F.set(a + i, d0, 0, slab_st("birch", "top"))
        F.set(a + i, d0 + 1, 0, stairs_st("spruce", F.face('out')))          # сидят лицом к доске (на север)
        if random.random() < 0.6: F.top(a + i, d0, 1, random.choice(["book", "paper", "writable_book", "map"]))
    return 2


def MC_blackboard(F, a, var, n=5):
    if F.L.h < 4: return 0
    for i in range(n):
        x, y, z = F.xyz(a + i, 0, 1)
        if not S.is_air(x, y, z): return 0
    for i in range(n):
        for dy in (1, 2):
            x, y, z = F.xyz(a + i, 0, dy)
            S.set(x, y, z, B("black_concrete") if False else trap_st("dark_oak", F.face('in'), "bottom", True))
    x, y, z = F.xyz(a + n // 2, 1, 0)
    F.set(a + n // 2 - 1, 1, 0, B("dark_oak_planks"))                 # кафедра
    F.set(a + n // 2, 1, 0, B("lectern", facing=F.face('out'), has_book="false", powered="false"))
    return 0


def MC_weights(F, a, var):
    """Скамья для жима со штангой (наковальня на цепях) — 2 клетки."""
    if not F.rect_ok(a, 2, 0, 1): return 0
    F.set(a, 0, 0, B("smooth_stone_slab", type="bottom", waterlogged="false"))
    F.set(a + 1, 0, 0, B("smooth_stone_slab", type="bottom", waterlogged="false"))
    x, y, z = F.xyz(a, 0, 1)
    S.set(x, y, z, B("iron_chain", axis="x" if F.face('in') in ('north', 'south') else "z", waterlogged="false"))
    return 2


def MC_bag(F, a, var):
    """Боксёрская груша: тюк сена на цепи."""
    if not F.ok(a, 1) or F.L.h < 4: return 0
    x, y, z = F.xyz(a, 1, 0)
    S.set(x, y, z, B("hay_block", axis="y")); S.set(x, y + 1, z, B("hay_block", axis="y")) if F.L.h >= 5 else None
    for yy in range(y + (2 if F.L.h >= 5 else 1), y + F.L.h): S.set(x, yy, z, B("iron_chain", axis="y", waterlogged="false"))
    F.mark(a, 1)
    return 1


def MC_cell_bench(F, a, var, n=3):
    if not need(F, a, n): return 0
    for i in range(n): F.set(a + i, 0, 0, B("stone_brick_slab", type="top", waterlogged="false"))
    return n


def MC_eye_chart(F, a, var):
    x, y, z = F.xyz(a, 0, 1)
    S.set(x, y, z, B("birch_wall_sign", facing=F.face('in'), waterlogged="false"))
    S.bes.append(('sign', x, y, z, ["Ш   Б", "М  Н  К", "Ы  М  Б  Ш", "Б Ы Н К М Ш"]))
    return 0


# ------------------------------------------------------------------ шаблоны
BEDS = []


@reg("barrack", "C01")
def C01_barrack(L):
    """Спальне приміщення: двоярусні койки вздовж обох довгих стін, тумбочки, шафки, стенд, прохід посередині."""
    floor(L, "linoleum")
    long_ = ('N', 'S') if L.W >= L.D else ('W', 'E')
    for side in long_:
        mods = []
        for k in range(30):
            mods.append(MC_bunk)
            if k % 2 == 1: mods.append(MC_stand)
        run_wall(L, side, mods, gap=0, start=1, end=1)
    short = ('W', 'E') if long_ == ('N', 'S') else ('N', 'S')
    run_wall(L, short[0], [(MC_lockers, {'n': 4}), (MC_lockers, {'n': 3})])
    run_wall(L, short[1], [(MC_lockers, {'n': 3}), M37_crate])
    MC_board(wall(L, short[0]), 1, L.var)
    finish(L, "C01", None, 0, "L03", 0)


@reg("orderly", "C02")
def C02_orderly(L):
    floor(L, "linoleum")
    run_wall(L, 'N', [M01_desk, (MC_flag, {}), M14_archive])
    run_wall(L, 'W', [(M08_bench, {'n': 3})])
    run_wall(L, 'E', [M11_wardrobe, (M36_tea, {'n': 2})])
    MC_board(wall(L, 'N'), 0, L.var, [BOARDS[1], BOARDS[5]])
    M51_board(wall(L, 'E'), 1, L.var, 2)
    finish(L, "C02", None, 0, "L02", 1, clock=True)


@reg("kapterka", "C03")
def C03_kapterka(L):
    floor(L, "linoleum")
    run_wall(L, 'N', [(M15_rack, {'n': 3, 'goods': ["white_wool", "green_wool", "brown_wool", "barrel"]}), (M15_rack, {'n': 3})])
    run_wall(L, 'W', [(M59_boxes, {'n': 3}), crate_loot("camp_kapterka")])
    run_wall(L, 'E', [M11_wardrobe, M11_wardrobe])
    run_center(L, M09_folding, 2, 1, maxn=1, min_free=0.5)
    finish(L, "C03", None, 0, "L03", 0)


@reg("wash", "C04")
def C04_wash(L):
    floor(L, "tile")
    run_wall(L, 'N', [(M32_wash, {'n': min(7, L.W - 2)})])
    run_wall(L, 'E', [(M68_toilets, {'n': 2})])
    run_wall(L, 'W', [(M08_bench, {'n': 2}), (MC_stool_row, {'n': 1})])
    finish(L, "C04", None, 0, "L03", 0)


@reg("class", "C05")
def C05_class(L):
    floor(L, "linoleum")
    MC_blackboard(wall(L, 'N'), max(1, L.W // 2 - 2), L.var, 5)
    run_center(L, MC_school_desk, 2, 2, gap=(1, 1), margin=(1, 4), maxn=10, min_free=0.35)
    run_wall(L, 'W', [(M18_books, {'n': 2}), plant])
    M51_board(wall(L, 'E'), 2, L.var, 3)
    MC_board(wall(L, 'S'), 1, L.var, [BOARDS[3], BOARDS[2]])
    finish(L, "C05", ["kebab", "aztec"], 1, "L03", 0, clock=True)


@reg("info", "C06")
def C06_info(L):
    floor(L, "linoleum")
    run_wall(L, 'N', [(M48_tv, {}), (MC_flag, {}), plant])
    run_center(L, lambda F, a, var, d0=0: (F.rect_ok(a, 4, d0, 1) and [F.set(a + i, d0, 0, stairs_st("spruce", F.face('out'))) for i in range(4)] and 4) or 0,
               4, 1, gap=(1, 1), margin=(2, 3), maxn=6, min_free=0.4)
    MC_board(wall(L, 'W'), 1, L.var, [BOARDS[2], BOARDS[4]])
    finish(L, "C06", ["wanderer", "sea"], 2, "L02", 1)


@reg("lockers", "C07")
def C07_lockers(L):
    """Камера схову: стелажі з шафками новобранців (тут видають речі), стійка прапорщика."""
    floor(L, "tile")
    for side in ('N', 'W', 'E'):
        run_wall(L, side, [(MC_lockers, {'n': 4})] * 6, gap=0)
    F = wall(L, 'S')
    run_center(L, lambda F, a, var, d0=0: (F.rect_ok(a, 4, d0, 1) and [F.set(a + i, d0, 0, stairs_st("dark_oak", F.face('out'), "top")) for i in range(4)] and 4) or 0,
               4, 1, margin=(2, max(2, L.D - 3)), maxn=1, min_free=0.3)
    finish(L, "C07", None, 0, "L03", 0)
    LOCKER_ROOMS.append(L)


LOCKER_ROOMS = []


@reg("armory", "C08")
def C08_armory(L):
    floor(L, "granite")
    run_wall(L, 'N', [(MC_rifle_rack, {'n': 4}), (MC_rifle_rack, {'n': 4})], gap=1)
    run_wall(L, 'W', [(MC_rifle_rack, {'n': 3}), crate_loot("camp_armory")])
    run_wall(L, 'E', [crate_loot("camp_armory"), (M59_boxes, {'n': 2}), crate_loot("camp_armory")])
    run_center(L, M09_folding, 2, 1, maxn=1, min_free=0.5)
    finish(L, "C08", None, 0, "L03", 0)


@reg("cell", "C09")
def C09_cell(L):
    floor(L, "smooth_stone")
    run_wall(L, 'N', [(MC_cell_bench, {'n': min(3, L.W - 2)})])
    F = wall(L, 'E')
    if F.ok(1, 0): F.set(1, 0, 0, B("cauldron"))
    finish(L, "C09", None, 0, "L03", 0)


@reg("gym", "C10")
def C10_gym(L):
    floor(L, "oak")
    run_wall(L, 'N', [MC_weights, MC_weights, MC_bag, MC_bag], gap=1)
    run_wall(L, 'S', [MC_bag, MC_weights, MC_bag], gap=2)
    run_wall(L, 'W', [(M08_bench, {'n': 4})])
    run_wall(L, 'E', [(MC_lockers, {'n': 4})])
    # маты в центре
    for u in range(3, L.W - 3):
        for v in range(3, L.D - 3):
            x, z = L.xz(u, v)
            if S.is_air(x, L.y, z) and L.occ[u, v] == 0 and (u // 3 + v // 3) % 2 == 0: S.set(x, L.y, z, B("blue_carpet"))
    finish(L, "C10", None, 0, "L03", 0)


@reg("vlk", "C11")
def C11_vlk(L):
    """Кабінет ВЛК: стіл лікаря, кушетка, ширма, ваги, таблиця для зору."""
    floor(L, "tile")
    run_wall(L, 'N', [M01_desk, M43_medcab])
    I.run_wall(L, 'W', [I.M25_med_bed if hasattr(I, 'M25_med_bed') else M08_bench])
    run_wall(L, 'E', [(M14_archive, {'n': 2})])
    MC_eye_chart(wall(L, 'E'), max(1, L.D // 2), L.var)
    finish(L, "C11", None, 0, "L03", 0)


@reg("duty", "C12")
def C12_duty(L):
    """Черговий КПП: стіл з журналом, телефон, монітор камер, шафа з ключами."""
    floor(L, "linoleum")
    run_wall(L, 'S', [M01_desk, M48_tv])
    run_wall(L, 'N', [M11_wardrobe, (M36_tea, {'n': 2})])
    M51_board(wall(L, 'W'), 1, L.var, 3)
    finish(L, "C12", None, 0, "L02", 1, clock=True)


@reg("commander", "C13")
def C13_commander(L):
    floor(L, "oak")
    run_wall(L, 'N', [(MC_flag, {}), M01_desk, (MC_flag, {})])
    run_wall(L, 'W', [(M18_books, {'n': 3}), M11_wardrobe])
    run_wall(L, 'E', [(M14_archive, {'n': 3})])
    run_center(L, I.M03_dining, 2, 1, gap=(2, 2), maxn=1, min_free=0.5) if hasattr(I, 'M03_dining') else None
    finish(L, "C13", ["kebab", "wanderer"], 1, "L02", 2, rug_=True, curt=True, clock=True)


@reg("camp_store", "C14")
def C14_store(L):
    floor(L, "smooth_stone")
    run_wall(L, 'N', [(M15_rack, {'n': 3}), (M15_rack, {'n': 3}), (M59_boxes, {'n': 3})])
    run_wall(L, 'W', [M20_stack, crate_loot("camp_store")])
    run_wall(L, 'E', [M20_stack, (M59_boxes, {'n': 2})])
    finish(L, "C14", None, 0, "L03", 0)


# ------------------------------------------------------------------ люди
CAMP_ROLE = {"C01": "recruit", "C02": "recruit", "C03": "officer", "C05": "recruit", "C06": "recruit", "C07": "officer",
             "C08": "guard", "C11": "doctor", "C12": "duty", "C13": "officer", "C14": "officer", "C10": "recruit",
             "T10": "recruit", "T06": "cook", "T07": "cook", "T14": "officer", "T13": "officer"}

_orig_people = I.people


LIMIT = {"recruit": 26, "officer": 12, "cook": 3, "doctor": 5, "duty": 2, "guard": 3}
COUNT = {}


def camp_people(L, tid):
    role = CAMP_ROLE.get(tid)
    if role is None or tid in ("C09", "C04"): return
    if COUNT.get(role, 0) >= LIMIT.get(role, 99): return
    n = 1 if L.W * L.D < 60 or role in ("doctor", "duty", "officer") else 2
    COUNT[role] = COUNT.get(role, 0) + n
    for _ in range(n):
        for _t in range(16):
            u, v = random.randrange(L.W), random.randrange(L.D)
            if L.occ[u, v] in (0, 2):
                x, z = L.xz(u, v)
                if S.is_air(x, L.y, z) and S.is_air(x, L.y + 1, z):
                    spawn(x, L.y, z, role); break


I.people = camp_people
