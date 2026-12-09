"""Интерьеры палаток по ТЗ №2 (P01–P10): по три варианта A/B/C на тип, модули мебели из interior.py."""
from core import *
from interior import *
from interior import _ENT_CELLS
import interior as I


class TentRoom(Room5):
    """Внутренность палатки как «комната»: задняя стенка — N, вход — S, боковые стенки — W/E."""

    def __init__(L, T, h):
        L.T = T
        L.y, L.h = T.y, h
        L.W, L.D = T.Wd - 2, T.L - 2
        L.occ = np.zeros((L.W, L.D), np.int8)
        L.du = min(max(T.Wd // 2 - 1, 0), L.W - 1)
        L.food0 = STATS['food_visible']; L.ents0 = STATS['frames'] + STATS['paintings']
        L.wood = random.choice(["spruce", "birch", "oak"]); L.table = "birch"
        L.soft = random.choice(SOFT); L.rug = random.choice(RUGS); L.lamps = []
        for v in range(L.D - 1, max(-1, L.D // 2 - 1), -1): L.occ[L.du, v] = 2
        x0, z0 = T.w(0, 0); x1, z1 = T.w(1, 0)
        L._e = {(1, 0): 'east', (-1, 0): 'west', (0, 1): 'south', (0, -1): 'north'}[(x1 - x0, z1 - z0)]

    def xz(L, u, v):
        return L.T.w(u + 1, L.T.L - 2 - v)

    def wf(L, f):
        return {'n': L.T.inn, 's': L.T.face, 'e': L._e, 'w': OPP[L._e], 'up': 'up', 'down': 'down'}[f]


def tent_light(L, n=1, garland=False):
    """L09 — фонарь под коньком (подвешен к ткани), L10 — гирлянда из нескольких фонарей и свечей."""
    T = L.T
    mid = T.Wd // 2
    for k in range(n):
        b = int((k + 1) * T.L / (n + 1))
        x, z = T.w(mid, b)
        for dy in range(6, 1, -1):
            if not S.is_air(x, T.y + dy, z) and S.is_air(x, T.y + dy - 1, z) and S.is_air(x, T.y + dy - 2, z):
                if dy - 1 >= 2:
                    S.set(x, T.y + dy - 1, z, lantern_st(True)); STATS['L10' if garland else 'L09'] += 1
                else:      # низкая палатка: фонарь не на уровне глаз — скрытый свет под тканью
                    S.set(x, T.y + dy - 1, z, B("light", level="13", waterlogged="false")); STATS['tent_hidden_light'] += 1
                break


def tent_flag(L):
    F = wall(L, 'N')
    from mdeco import flag
    kind = 'ua' if random.random() < 0.85 else 'eu'
    for side in ('N', 'W', 'E'):
        F = wall(L, side)
        n = L.W if side == 'N' else L.D
        for a in sorted(range(n), key=lambda a: abs(a - n // 2)):
            x, y, z = F.xyz(a, 0, 1)
            if S.solid(*F.xyz(a, -1, 1)) and flag(x, y, z, F.face('in'), kind): return


def lamp_on_furniture(L):
    """Настоящий фонарь на ящике/столе/бочке внутри палатки — видимый источник света."""
    cells = [(u, v) for u in range(L.W) for v in range(L.D)]
    random.shuffle(cells)
    for (u, v) in cells:
        x, z = L.xz(u, v)
        below = S.get(x, L.y, z) or ""
        if any(k in below for k in ("barrel", "_planks", "type=top", "crafting")) and S.is_air(x, L.y + 1, z) and (x, L.y + 1, z) not in _ENT_CELLS:
            S.set(x, L.y + 1, z, lantern_st(False)); STATS['tent_table_lamp'] += 1
            return


def walkway(L):
    """Проход от входа: дорожка из коврика по свободным клеткам центра."""
    c = random.choice(["brown", "gray", "green"])
    for v in range(L.D):
        x, z = L.xz(L.du, v)
        if S.is_air(x, L.y, z) and L.occ[L.du, v] in (0, 2) and S.solid(x, L.y - 1, z):
            S.set(x, L.y, z, B(f"{c}_carpet")); STATS['tent_walkway'] += 1


def tent_life(L, tid):
    """Следы жизни в палатке: сумки, дрова у печки, стол с едой, сушилка; в маленьких — бочка и перекус."""
    small = L.W * L.D <= 8
    if small:
        run_wall(L, 'S', [(M37_crate, {'item': random.choice(["bread", "apple", "cookie"])})], start=0)
        x, z = L.xz(0 if L.du > 0 else L.W - 1, 0)
        if S.is_air(x, L.y, z): frame(x, L.y, z, 'up', random.choice(["bread", "apple", "cookie"])) if support_ok(x, L.y - 1, z) else None
        return
    if tid in ("P08",): return
    mods = [(M37_crate, {'item': random.choice(["bread", "potato", "apple"])}), bag]
    if tid in ("P01", "P02", "P09"): mods.append((M65_firewood, {'n': 2}))
    if L.free_ratio() < 0.5: return
    run_wall(L, 'S', mods, start=0, gap=0)
    if tid in ("P01", "P02", "P09"):
        run_center(L, M09_folding, 2, 1, margin=(1, 1), maxn=1, min_free=0.3)
        run_wall(L, 'N', [(M64_dryer, {'n': 1})], start=0)


TENT_FOOD = {"P01": 6, "P02": 3, "P03": 1, "P04": 2, "P05": 12, "P06": 6, "P09": 4, "P10": 2}


def food_topup(L, tid):
    """Доводим видимую еду до нормы ТЗ (16.7): рамки на верх мебели в палатке."""
    need = TENT_FOOD.get(tid, 0) - (STATS['food_visible'] - L.food0)
    cells = [(u, v) for u in range(L.W) for v in range(L.D)]
    random.shuffle(cells)
    for (u, v) in cells:
        if need <= 0: return
        x, z = L.xz(u, v)
        below = S.get(x, L.y, z) or ""
        if any(k in below for k in ("barrel", "_planks", "type=top", "quartz", "white_concrete", "chest", "crafting")) and S.get(x, L.y + 1, z) == "#air":
            if frame(x, L.y + 1, z, 'up', random.choice(["bread", "apple", "cookie", "baked_potato", "cooked_beef", "carrot", "bowl"] if tid != "P06" else ["cookie", "bread", "honey_bottle", "apple", "glass_bottle"])):
                need -= 1
    # нет мебели — ставим ящик с продуктами у задней стены
    if L.free_ratio() < 0.5: return
    perim = [(u, v) for v in range(L.D) for u in range(L.W) if (u in (0, L.W - 1) or v == 0) and abs(u - L.du) > 0 or (v == 0)]
    for (u, v) in perim:
        if need <= 0: return
        x, z = L.xz(u, v)
        if S.get(x, L.y, z) == "#air" and L.occ[u, v] == 0 and S.get(x, L.y + 1, z) == "#air":
            S.set(x, L.y, z, B("barrel", facing="up", open="false")); L.occ[u, v] = 1
            if frame(x, L.y + 1, z, 'up', random.choice(["bread", "apple", "cookie", "carrot"])): need -= 1


def done(L, tid):
    import lootpass; lootpass.register(L, tid)
    tent_life(L, tid)
    food_topup(L, tid)
    if tid not in ("P03",): tent_light(L, max(2, L.D // 2))
    lamp_on_furniture(L)
    for u in range(L.W):                       # свечи на бочках и столах
        for v in range(L.D):
            x, z = L.xz(u, v)
            if "barrel" in (S.get(x, L.y, z) or "") and S.get(x, L.y + 1, z) == "#air" and (x, L.y + 1, z) not in _ENT_CELLS and random.random() < 0.35:
                candle(x, L.y + 1, z, random.choice([None, "white", "yellow"]), random.randint(1, 3))
    fr = L.free_ratio()
    STATS['tents'] += 1; STATS[f"tpl_{tid}"] += 1; STATS[f"tvar_{L.var}"] += 1
    food = STATS['food_visible'] - L.food0
    x, z = L.xz(L.du, L.D - 1)
    I.REPORT.append((tid, L.var, L.W, L.D, round(fr, 2), food, STATS['frames'] + STATS['paintings'] - L.ents0, "camp", I.views_for(L)))


def P01(T):          # большая армейская
    L = TentRoom(T, 3); L.var = pick_var("P01"); v = L.var
    beds = {'A': 6, 'B': 7, 'C': 8}[v]
    mods = []
    for i in range(beds):
        mods.append((M24_cot, {}) if (v == 'A' or i % 2 == 0) else (M23_sleeping_bag, {}))
    run_wall(L, 'W', mods[:beds // 2] + [bag], gap=0, start=0)
    run_wall(L, 'E', mods[beds // 2:] + [bag], gap=0, start=1)
    run_wall(L, 'N', [M66_stove, (M65_firewood, {'n': 2}), (M36_tea, {'n': 2})], start=0)
    run_center(L, M09_folding, 2, 1, margin=(2, 2), maxn=1 if v != 'C' else 2, min_free=0.3)
    if v != 'A':
        run_wall(L, 'S', [(M64_dryer, {'n': 1}), M61_suitcase], start=0)
    if v == 'C': run_wall(L, 'S', [(M37_crate, {'item': "bread"}), (M37_crate, {'item': "potato"})])
    # пост самообороны: манекен в каске у входа, щиты на стенке
    from mdeco import selfdefense_post
    for u in (L.du - 1, L.du + 1):
        if 0 <= u < L.W and L.occ[u, L.D - 1] == 0:
            x, z = L.xz(u, L.D - 1)
            if S.is_air(x, L.y, z) and S.is_air(x, L.y + 1, z) and selfdefense_post(x, L.y, z, L.wf('n')):
                L.occ[u, L.D - 1] = 1; break
    F = wall(L, 'S')
    for a in range(L.W):
        if abs(a - L.du) > 1 and random.random() < 0.5: F.wallframe(a, 1, "shield")
    tent_flag(L); tent_light(L, 3)
    done(L, "P01")


def P02(T):          # средняя армейская
    L = TentRoom(T, 2); L.var = pick_var("P02"); v = L.var
    left = [(M24_cot, {})] * 2 if v == 'A' else [(M24_cot, {}), (M23_sleeping_bag, {})]
    right = [(M24_cot, {})] * 2 if v == 'A' else [(M23_sleeping_bag, {})] * (2 if v == 'B' else 3)
    run_wall(L, 'W', left, gap=0, start=0)
    run_wall(L, 'E', right, gap=0, start=0)
    run_wall(L, 'N', [M66_stove, (M09_folding, {})], start=0)
    run_wall(L, 'S', [bag, bag] if v != 'A' else [bag], start=0)
    tent_light(L, 2); done(L, "P02")


def P03(T):          # купольная: спальник(и), сумка-бочка с перекусом, фонарь под куполом
    L = TentRoom(T, 2); L.var = pick_var("P03"); v = L.var
    side = 0 if L.du > 0 else L.W - 1
    other = L.W - 1 - side
    run_wall(L, 'W' if side == 0 else 'E', [(M23_sleeping_bag, {})], start=0)
    x, z = L.xz(other, 0)
    if S.is_air(x, L.y, z) and L.occ[other, 0] == 0:
        S.set(x, L.y, z, B("barrel", facing="up", open="false")); L.occ[other, 0] = 1
        S.set(x, L.y + 1, z, lantern_st(False)); STATS['L09'] += 1                     # фонарь на сумке
        xf, zf = L.xz(other, 1)
        if S.is_air(xf, L.y, zf): frame(xf, L.y, zf, 'up', random.choice(["bread", "apple", "cookie"])) if support_ok(xf, L.y - 1, zf) else None
    if v == 'B' and L.D > 2:
        run_wall(L, 'W' if side == 0 else 'E', [(M23_sleeping_bag, {})], start=2)
    if v == 'C':                                # туристическая: раскладушка вместо второго спальника, ящик-столик с книгой
        run_wall(L, 'N', [(M24_cot, {})], start=0)
        run_wall(L, 'W' if side != 0 else 'E', [(M37_crate, {'item': "book"})], start=1)
    walkway(L)
    if L.D >= 3: run_wall(L, 'N', [bag], start=0)
    tent_light(L, 1)
    done(L, "P03")


def P04(T):          # с тамбуром
    L = TentRoom(T, 2); L.var = pick_var("P04"); v = L.var
    run_wall(L, 'N', [(M23_sleeping_bag, {}), (M23_sleeping_bag, {})] if v == 'A' else [(M24_cot, {}), (M23_sleeping_bag, {})] if v == 'B' else [(M24_cot, {})], gap=0, start=0)
    if v == 'A': run_wall(L, 'E', [(M64_dryer, {'n': 1})], start=0)
    if v == 'C': run_wall(L, 'E', [(M65_firewood, {'n': 1}), M66_stove], start=0)
    run_wall(L, 'S', [bag, M38_breadbasket] + ([M61_suitcase] if v == 'C' else []), start=0)
    if v == 'B': run_wall(L, 'E', [(M09_folding, {})], start=0)
    walkway(L)
    if L.W >= 3: run_wall(L, 'W', [(M37_crate, {'item': random.choice(["bread", "apple"])})], start=1)
    tent_light(L, 1)
    done(L, "P04")


def P05(T):          # шатёр полевой кухни
    L = TentRoom(T, 3); L.var = pick_var("P05"); v = L.var
    run_wall(L, 'N', [M40_field_station, (M36_tea, {'n': 2}), M40_field_station], start=0)
    run_wall(L, 'W', [(M37_crate, {'item': k, 'loot': "maidan_kitchen" if k == "potato" else None}) for k in ["potato", "beetroot", "carrot", "bread", "apple"]], gap=0, start=0)
    run_wall(L, 'E', [(M32_wash, {'n': 3}), (M28_counter, {'n': 2})], start=0)
    run_center(L, M02_table, 3, 2, margin=(2, 2), maxn=1 if v != 'C' else 2, items=["bread", "potato", "carrot", "beetroot", "cooked_beef", "bowl"], min_free=0.3)
    tent_light(L, 3)
    done(L, "P05")


def P06(T):          # чайная
    L = TentRoom(T, 2); L.var = pick_var("P06"); v = L.var
    run_wall(L, 'N', [(M36_tea, {'n': 3})], start=0)
    run_wall(L, 'W', [(M37_crate, {'item': "glass_bottle"}), (M37_crate, {'item': "bread"})], gap=0, start=0)
    run_wall(L, 'E', [(M08_bench, {'n': 2})], start=0)
    if v != 'A': run_center(L, M09_folding, 2, 1, margin=(1, 1), maxn=1, min_free=0.3)
    tent_light(L, 2)
    done(L, "P06")


def P07(T):          # медицинская
    L = TentRoom(T, 2); L.var = pick_var("P07"); v = L.var
    run_wall(L, 'N', [(M25_med_bed, {'stand': False})] * (2 if v != 'C' else 3), gap=1, start=0)
    run_wall(L, 'E', [(M28_counter, {'n': 2, 'food': False}), (M44_trolley, {'d0': 0})], start=0)
    run_wall(L, 'W', [(M26_stretcher, {})] if v == 'C' else [(M45_dressing, {})], start=0)
    run_wall(L, 'S', [(M37_crate, {'item': "glass_bottle", 'loot': "maidan_medic"})], start=0)
    if v == 'B': run_center(L, I_medbay, 3, 2, margin=(1, 1), maxn=1, min_free=0.3)
    if v == 'A': run_wall(L, 'W', [(M_brew, {'n': 1})], start=2)
    tent_light(L, 2)
    done(L, "P07")


def P08(T):          # часовня
    L = TentRoom(T, 2); L.var = pick_var("P08"); v = L.var
    F = wall(L, 'N')
    a = L.W // 2
    if F.ok(a, 0):
        F.set(a, 0, 0, slab_st("birch", "top")); x, y, z = F.xyz(a, 0, 1); candle(x, y, z, None, 3)
    n = {'A': 1, 'B': 2, 'C': 3}[v]
    run_wall(L, 'W', [(M08_bench, {'n': 2})] * n, gap=0, start=1)
    run_wall(L, 'E', [(M08_bench, {'n': 2})] * n, gap=0, start=1)
    if v == 'A':                                 # иконостас: свечи вдоль задней стенки
        for a in range(L.W):
            x, y, z = F.xyz(a, 0, 0)
            if S.is_air(x, y, z) and F.ok(a, 0): S.set(x, y, z, B("white_candle", candles=str(random.randint(2, 4)), lit="true", waterlogged="false")); F.mark(a, 0)
    if v == 'C':
        x, y, z = F.xyz(a, 1, 0) if L.D > 3 else (None, None, None)
        if x is not None and F.ok(a, 1): F.set(a, 1, 0, B("lectern", facing=F.face('out'), has_book="true", powered="false"))
    for a2 in range(L.W):                         # иконы на задней стенке
        if abs(a2 - a) == 1 or (L.W <= 3 and a2 != a): F.wallframe(a2, 1, random.choice(["painting", "map"])) if False else None
    tent_light(L, 1)
    done(L, "P08")


def P09(T):          # региональная
    L = TentRoom(T, 2); L.var = pick_var("P09"); v = L.var
    run_wall(L, 'W', [(M23_sleeping_bag, {})] * 2, gap=0, start=0)
    run_wall(L, 'E', [(M09_folding, {}), (M37_crate, {'item': "bread"})], start=0)
    if v != 'A': run_wall(L, 'N', [(M36_tea, {'n': 2})], start=0)
    run_wall(L, 'N', [bag, (M37_crate, {'item': "apple"})], start=0)
    walkway(L)
    tent_flag(L); tent_light(L, 1)
    done(L, "P09")


def P10(T):          # деревянная будка: мастерская / склад
    L = TentRoom(T, 2); L.var = pick_var("P10"); v = L.var
    F = wall(L, 'N')
    first = B("crafting_table") if v != 'C' else B("barrel", facing="up", open="false")
    if F.ok(0, 0): F.set(0, 0, 0, first)
    if L.W > 2 and F.ok(L.W - 1, 0): F.set(L.W - 1, 0, 0, B("smithing_table") if v == 'A' else B("chest", facing=F.face('in'), type="single", waterlogged="false"))
    for a in range(L.W):                      # инструменты на стене
        F.wallframe(a, 1, random.choice(["iron_axe", "iron_shovel", "shears", "bucket", "iron_hoe"]))
    for side in ('W', 'E'):
        Fs = wall(L, side)
        for a in range(L.D): Fs.wallframe(a, 1, random.choice(["string", "lead", "iron_ingot", "paper"]))
    tent_light(L, 1)
    done(L, "P10")
