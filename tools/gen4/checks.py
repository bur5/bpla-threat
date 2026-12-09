"""Автоматические проверки генератора (ТЗ №2, разделы 7.1, 21): освещение (блочный свет в проходимых клетках),
двери «в никуда», лестницы в стену и без просвета над головой. Проверки сами исправляют найденное и пишут отчёт."""
from core import *
from deco import STATS
import numpy as np, re

NONOPAQUE = ("air", "stairs", "_slab", "glass", "pane", "fence", "_wall[", "_door", "trapdoor", "carpet", "_bed", "chest", "cauldron",
             "lantern", "candle", "_rod", "chain", "sign", "banner", "leaves", "campfire", "button", "pressure", "lectern", "brewing",
             "bell", "anvil", "grindstone", "pot", "snow[", "cake", "hopper", "ladder", "torch", "light[", "bars", "composter",
             "scaffolding", "_head", "skull", "flower", "sapling", "fern", "short_grass", "rail", "lever", "tripwire", "iron_chain",
             "dripstone", "amethyst_cluster", "conduit", "ice", "slime", "honey_block", "beacon", "sea_pickle", "kelp", "vine", "web",
             "mushroom[", "azalea", "dead_bush", "bush", "potted_", "end_rod", "lily", "big_dripleaf", "tall_grass", "spore", "decorated_pot")
PASSABLE = ("air", "carpet", "snow[layers=1]", "snow[layers=2]", "sign", "banner", "light[", "short_grass", "fern", "flower", "sapling",
            "button", "pressure_plate", "rail", "lever", "torch", "tripwire", "dead_bush", "tall_grass")
EMIT = [("sea_lantern", 15), ("glowstone", 15), ("froglight", 15), ("shroomlight", 15), ("soul_lantern", 10), ("lantern", 15),
        ("end_rod", 14), ("soul_campfire[", 10), ("campfire[", 15), ("soul_torch", 10), ("torch", 14), ("jack_o_lantern", 15),
        ("beacon", 15), ("lava", 15), ("fire", 15), ("crying_obsidian", 10), ("glow_lichen", 7), ("magma", 3)]


def emission(st):
    if st.startswith("#"): return 0
    m = re.search(r"light\[level=(\d+)", st)
    if m: return int(m.group(1))
    if ("furnace" in st or "smoker" in st) and "lit=true" in st: return 13
    if "candle" in st and "lit=true" in st:
        n = re.search(r"candles=(\d)", st)
        return 3 * int(n.group(1)) if n else 3
    if "campfire" in st and "lit=false" in st: return 0
    if "redstone_lamp" in st: return 15 if "lit=true" in st else 0
    if "copper_bulb" in st:
        if "lit=false" in st: return 0
        return 15 if "exposed" not in st and "weathered" not in st and "oxidized" not in st else 12
    for k, v in EMIT:
        if k in st: return v
    return 0


def opaque(st):
    if st in ("#air",): return False
    if st == "#keep": return False
    if st.startswith("#"): return True
    if "light[" in st: return False
    return not any(k in st for k in NONOPAQUE)


def passable(st):
    if st in ("#air",): return True
    if st.startswith("#"): return False
    return any(k in st for k in PASSABLE) and "snow_block" not in st


def floor_ok(st):
    """Можно ли мобу появиться на этом блоке (сверху)."""
    if st.startswith("#"): return st in ("#fill_dirt", "#fill_stone")
    if "_slab" in st: return "type=top" in st or "type=double" in st
    if "stairs" in st: return "half=top" in st
    if "glass" in st or "ice" in st or "leaves" in st or "barrier" in st or "beacon" in st: return False
    return opaque(st)


def tables():
    n = len(S.pal)
    E = np.zeros(n, np.int16); O = np.zeros(n, bool); P = np.zeros(n, bool); Fl = np.zeros(n, bool)
    for i, st in enumerate(S.pal):
        E[i] = emission(st); O[i] = opaque(st); P[i] = passable(st); Fl[i] = floor_ok(st)
    return E, O, P, Fl


def propagate(E, O):
    g = S.g
    em = E[g].astype(np.int16)
    op = O[g]
    Lt = em.copy()
    for _ in range(15):
        nb = np.zeros_like(Lt)
        nb[1:] = np.maximum(nb[1:], Lt[:-1]); nb[:-1] = np.maximum(nb[:-1], Lt[1:])
        nb[:, 1:] = np.maximum(nb[:, 1:], Lt[:, :-1]); nb[:, :-1] = np.maximum(nb[:, :-1], Lt[:, 1:])
        nb[:, :, 1:] = np.maximum(nb[:, :, 1:], Lt[:, :, :-1]); nb[:, :, :-1] = np.maximum(nb[:, :, :-1], Lt[:, :, 1:])
        new = np.where(op, em, np.maximum(em, nb - 1))
        if np.array_equal(new, Lt): break
        Lt = new
    return Lt


def spawn_cells(O, P, Fl, core_mask):
    g = S.g
    pas = P[g]
    fl = Fl[g]
    sp = np.zeros(g.shape, bool)
    sp[:, 1:-1, :] = fl[:, :-2, :] & pas[:, 1:-1, :] & pas[:, 2:, :]
    sp &= core_mask[:, None, :]
    # под открытым небом?
    op = O[g]
    above = np.flip(np.cumsum(np.flip(op, axis=1), axis=1), axis=1)       # сколько непрозрачных блоков выше и в клетке
    covered = np.zeros(g.shape, bool)
    covered[:, :-1, :] = above[:, 1:, :] > 0
    return sp, covered


def light_check_and_fix(core_mask, rounds=8, report=True):
    added = {"L01": 0, "L04": 0, "lamp": 0, "L12": 0}
    for rnd in range(rounds):
        E, O, P, Fl = tables()
        Lt = propagate(E, O)
        sp, covered = spawn_cells(O, P, Fl, core_mask)
        dark = sp & (Lt < 1)
        low = sp & covered & (Lt < 4)
        nd, nl = int(dark.sum()), int(low.sum())
        if report: print(f"  свет, проход {rnd}: проходимых клеток {int(sp.sum())}, тёмных (0) {nd}, под крышей ниже 4: {nl}")
        if rnd == 0: STATS['light_dark_before'] = nd; STATS['light_low_before'] = nl
        target = dark if nd else (low if rnd < rounds - 2 else None)
        if target is None or not target.any(): break
        xs, ys, zs = np.nonzero(target)
        taken = set()
        order = np.random.RandomState(rnd).permutation(len(xs))
        placed = 0
        for k in order:
            x, y, z = int(xs[k]), int(ys[k]), int(zs[k])
            key = (x // 6, y // 4, z // 6) if covered[x, y, z] else (x // 18, y // 6, z // 18, 'o')
            if key in taken: continue
            taken.add(key)
            kind = add_light(x, y, z, covered[x, y, z], allow_hidden=nd > 0)
            if kind: added[kind] += 1; placed += 1
        if placed == 0: break
    E, O, P, Fl = tables()
    Lt = propagate(E, O)
    sp, covered = spawn_cells(O, P, Fl, core_mask)
    STATS['light_cells'] = int(sp.sum())
    STATS['light_dark_after'] = int((sp & (Lt < 1)).sum())
    STATS['light_low_after'] = int((sp & covered & (Lt < 4)).sum())
    STATS['light_min_covered'] = int(Lt[sp & covered].min()) if (sp & covered).any() else 0
    for k, v in added.items(): STATS[f'light_added_{k}'] = v
    print("  свет итог:", {k: STATS[k] for k in ('light_cells', 'light_dark_after', 'light_low_after')}, added)


def add_light(x, y, z, cov, allow_hidden=True):
    if cov:
        # в помещениях свет добирается только невидимым блоком света: видимые светильники ставит сама комната
        for k in (2, 1, 3):
            if S.get(x, y + k, z) == "#air":
                S.set(x, y + k, z, B("light", level="13", waterlogged="false")); return "L12"
        return None
        yc = y + 1
        while yc < H and S.get(x, yc, z) in ("#air",): yc += 1
        if yc - y > 7 and yc < H:
            # высокий зал: люстра на цепи, опущенная до высоты ~4 над полом
            for yy in range(y + 5, yc): S.set(x, yy, z, B("iron_chain", axis="y", waterlogged="false"))
            S.set(x, y + 4, z, lantern_st(True))
            for side in ('north', 'south', 'east', 'west'):
                dx, dz = FACES[side]
                if S.get(x + dx, y + 4, z + dz) == "#air": S.set(x + dx, y + 4, z + dz, B("end_rod", facing=side))
            return "L01"
        if yc - y >= 3 and S.get(x, yc - 1, z) == "#air":
            S.set(x, yc - 1, z, B("end_rod", facing="east"))
            if S.get(x + 1, yc - 1, z) == "#air": S.set(x + 1, yc - 1, z, B("end_rod", facing="west"))
            return "L04"
        if allow_hidden and S.get(x, y + 1, z) == "#air":
            S.set(x, y + 1, z, B("light", level="12", waterlogged="false")); return "L12"
        return None
    # под открытым небом: фонарь на столбике у ближайшего препятствия, иначе скрытый свет над головой
    on_steps = "stairs" in (S.get(x, y - 1, z) or "") or any("stairs" in (S.get(x + dx, y - 1, z + dz) or "") for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)))
    if on_steps and allow_hidden and S.get(x, y + 2, z) == "#air":
        S.set(x, y + 2, z, B("light", level="15", waterlogged="false")); return "L12"
    ground = any(k in (S.get(x, y - 1, z) or "") for k in ("grass_block", "dirt", "path", "stone_bricks", "andesite", "granite", "cobble", "brick", "snow", "smooth_stone", "tuff"))
    if not ground:    # не на крышах, куполах и скульптурах: только скрытый свет
        if allow_hidden and S.get(x, y + 2, z) == "#air":
            S.set(x, y + 2, z, B("light", level="15", waterlogged="false")); return "L12"
        return None
    if all(S.get(x, y + k, z) == "#air" for k in range(7)) and all(S.get(x + dx, y + 4, z + dz) == "#air" for dx, dz in ((1, 0), (-1, 0))):
        from msite import lamp_historic
        lamp_historic(x, z, y)
        return "lamp"
    if S.get(x, y, z) == "#air" and S.get(x, y + 1, z) == "#air" and S.get(x, y + 2, z) == "#air":
        S.set(x, y, z, fence_st("dark_oak")); S.set(x, y + 1, z, fence_st("dark_oak")); S.set(x, y + 2, z, lantern_st(False))
        return "lamp"
    if allow_hidden and S.get(x, y + 2, z) == "#air":
        S.set(x, y + 2, z, B("light", level="15", waterlogged="false")); return "L12"
    return None


# ---------------- двери и лестницы ----------------
def _pass(x, y, z):
    v = S.get(x, y, z)
    if v is None: return False
    if v == "#air": return True
    return passable(v) or "_door" in v or "pressure" in v


def _walk(x, y, z):
    """Можно ли стоять: ноги и голова свободны, под ногами опора."""
    below = S.get(x, y - 1, z) or "#air"
    return _pass(x, y, z) and _pass(x, y + 1, z) and (S.solid(x, y - 1, z) or "stairs" in below or "_slab" in below)


def region_size(x, y, z, limit=60):
    seen = {(x, y, z)}
    st = [(x, y, z)]
    while st and len(seen) < limit:
        cx, cy, cz = st.pop()
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            for dy in (0, 1, -1):
                n = (cx + dx, cy + dy, cz + dz)
                if n in seen or not S.inb(*n): continue
                if _walk(*n) and "_door" not in (S.get(*n) or ""):
                    seen.add(n); st.append(n); break
    return len(seen)


DEBUG_DOORS = []


def doors_check():
    fixed, ok = 0, 0
    pidx = [i for i, st in enumerate(S.pal) if "_door[" in st and "half=lower" in st]
    if not pidx: return
    mask = np.isin(S.g, pidx)
    for x, y, z in zip(*np.nonzero(mask)):
        x, y, z = int(x), int(y), int(z)
        if (x, y, z) in S.keep_doors: ok += 1; continue
        st = S.get(x, y, z) or ""
        if "facing=" not in st: continue
        f = st.split("facing=")[1].split(",")[0].split("]")[0]
        dx, dz = FACES[f]
        sides = [(x + dx, y, z + dz), (x - dx, y, z - dz)]
        good = all(_walk(*c) and region_size(*c) >= 3 for c in sides)
        if good:
            ok += 1; continue
        if DEBUG_DOORS is not None:
            DEBUG_DOORS.append(((x, y, z), st.split('[')[0], [(c, S.get(*c), S.get(c[0], c[1] - 1, c[2]), _walk(*c)) for c in sides]))
        # дверь в никуда: заменяем стеной по соседству (перпендикулярно проходу)
        px, pz = (dz, dx)
        wall = None
        for c in ((x + px, y, z + pz), (x - px, y, z - pz)):
            v = S.get(*c) or ""
            if S.solid(*c) and "_door" not in v: wall = v; break
        wall = wall or B("white_terracotta")
        S.set(x, y, z, wall)
        up = S.get(x, y + 1, z) or ""
        if "_door" in up:
            w2 = S.get(x + px, y + 1, z + pz) or wall
            S.set(x, y + 1, z, w2 if S.solid(x + px, y + 1, z + pz) else wall)
        fixed += 1
    STATS['doors_ok'] = ok; STATS['doors_removed'] = fixed
    print(f"  двери: проходимых {ok}, «в никуда» убрано {fixed}")


CUTS = []
STAIR_MATS = ("stone_brick", "polished_andesite", "polished_granite", "andesite", "smooth_quartz", "quartz", "polished_blackstone",
              "stone", "granite", "cobblestone", "polished_diorite", "red_nether_brick", "brick", "sandstone")


def stairs_check():
    headroom, blocked, ok = 0, 0, 0
    pidx = [i for i, st in enumerate(S.pal) if "_stairs[" in st and "half=bottom" in st and any(m + "_stairs" in st for m in STAIR_MATS)]
    if not pidx: return
    mask = np.isin(S.g, pidx)
    for x, y, z in zip(*np.nonzero(mask)):
        x, y, z = int(x), int(y), int(z)
        st = S.get(x, y, z) or ""
        if "facing=" not in st: continue
        f = st.split("facing=")[1].split(",")[0].split("]")[0]
        dx, dz = FACES[f]
        nxt = S.get(x + dx, y + 1, z + dz) or ""
        prv = S.get(x - dx, y - 1, z - dz) or ""
        run = ("_stairs" in nxt and f"facing={f}" in nxt) or ("_stairs" in prv and f"facing={f}" in prv)
        if not run: continue
        # просвет над ступенью: две клетки
        for k in (1, 2):
            v = S.get(x, y + k, z)
            if v and not _pass(x, y + k, z) and "_stairs" not in v:
                CUTS.append(((x, y + k, z), v))
                S.set(x, y + k, z, "#air"); headroom += 1
                if any(t in v for t in ("_wall[", "fence", "polished_blackstone", "chain", "lantern")):
                    # столбик/фонарь на ступенях — убираем целиком, чтобы не висел
                    for yy in range(y + k + 1, y + k + 8):
                        w = S.get(x, yy, z) or "#air"
                        if w == "#air": break
                        S.set(x, yy, z, "#air")
        # верхняя ступень: куда выходим
        if "_stairs" in nxt: ok += 1; continue
        lx, ly, lz = x + dx, y + 1, z + dz
        if not _walk(lx, ly, lz) and _walk(lx, ly + 1, lz) and S.solid(lx, ly, lz):
            # выход на этаж на блок выше верха ступени — пришлось бы прыгать: добавляем ступень в перекрытие
            S.set(lx, ly, lz, stairs_st(st.split("[")[0].replace("minecraft:", "").replace("_stairs", ""), f))
            STATS['stairs_extended'] += 1; ok += 1; continue
        if _walk(lx, ly, lz) or _walk(lx, ly - 1, lz):
            ok += 1; continue
        # на выходе стоит мебель — убираем её (проход важнее)
        furn = ("barrel", "_slab", "chest", "carpet", "trapdoor", "banner", "lantern", "pot", "candle", "composter", "stairs[")
        if all(any(f in (S.get(lx, ly + k, lz) or "") for f in furn) or S.get(lx, ly + k, lz) == "#air" for k in (0, 1)) \
                and S.solid(lx, ly - 1, lz):
            S.set(lx, ly, lz, "#air"); S.set(lx, ly + 1, lz, "#air")
            if _walk(lx, ly, lz): ok += 1; continue
        # лестница упирается в стену: если за стеной (толщиной 1–2) есть проход — прорезаем проём 1×2
        done = False
        for depth in (1, 2):
            bx, bz = x + dx * (depth + 1), z + dz * (depth + 1)
            if _walk(bx, ly, bz):
                for d in range(1, depth + 1):
                    cx, cz = x + dx * d, z + dz * d
                    S.set(cx, ly, cz, "#air"); S.set(cx, ly + 1, cz, "#air")
                    if not S.solid(cx, ly - 1, cz): S.set(cx, ly - 1, cz, B("stone_bricks"))
                done = True; break
        if not done:
            # некуда выйти: площадка из плиты перед ступенью
            if S.get(lx, ly - 1, lz) == "#air" and S.get(lx, ly, lz) == "#air":
                S.set(lx, ly - 1, lz, B("stone_bricks"))
            else:
                blocked += 1
                if blocked <= 15: print("   WARN лестница в стену", (x, y, z), f)
    STATS['stairs_ok'] = ok; STATS['stairs_headroom_fixed'] = headroom; STATS['stairs_blocked'] = blocked
    print(f"  лестницы: верхних ступеней в порядке {ok}, вырезан просвет {headroom}, тупиков {blocked}")


# ---------------- двустворчатые двери: петли по внешним краям, проход посередине ----------------
_LEFT = {'north': (-1, 0), 'south': (1, 0), 'east': (0, -1), 'west': (0, 1)}


def fix_double_doors():
    import re
    ids = [i for i, n in enumerate(S.pal) if "_door[" in n and "half=lower" in n and "trapdoor" not in n]
    if not ids: return
    xs, ys, zs = np.nonzero(np.isin(S.g, ids))
    fixed = 0
    for x, y, z in zip(xs.tolist(), ys.tolist(), zs.tolist()):
        st = S.get(x, y, z)
        f = re.search(r"facing=(\w+)", st).group(1)
        lx, lz = _LEFT[f]
        hinge = None
        for sgn, h in ((1, "right"), (-1, "left")):     # напарник слева → эта створка правая (петля справа)
            n = S.get(x + lx * sgn, y, z + lz * sgn) or ""
            if "_door[" in n and "half=lower" in n and f"facing={f}" in n and "trapdoor" not in n:
                hinge = h
        if hinge is None: continue
        for dy in (0, 1):
            cur = S.get(x, y + dy, z) or ""
            if "_door[" not in cur: continue
            new = re.sub(r"hinge=\w+", f"hinge={hinge}", cur)
            if new != cur: S.set(x, y + dy, z, new); fixed += 1
    STATS['double_doors_fixed'] = fixed


# ---------------- крепления: фонари, свечи, стержни не должны «висеть в воздухе» ----------------
def _support_down(st):
    """Держит ли блок над висячим фонарём (нижняя грань с опорой по центру)."""
    if not st or st in ("#air",) or st == "#keep": return st == "#keep"
    n = st.replace("minecraft:", "")
    if "slab" in n: return "type=bottom" in n or "type=double" in n
    if "stairs" in n: return "half=bottom" in n
    if any(k in n for k in ("_wall[", "fence[", "chain[", "iron_bars", "_pane", "glass_pane")): return "chain" in n and "axis=y" in n or "_wall[" in n or "fence[" in n
    if any(k in n for k in ("lantern", "carpet", "trapdoor", "_door", "torch", "rod", "candle", "button", "sign", "banner", "flower", "sapling",
                            "leaves", "pot", "bed[", "rail", "lever", "head", "skull", "snow[")): return False
    return True


def _support_up(st):
    """Держит ли блок под стоячим фонарём/свечой (верхняя грань с опорой по центру)."""
    if not st or st == "#air": return False
    if st == "#keep": return True
    n = st.replace("minecraft:", "")
    if "slab" in n: return "type=top" in n or "type=double" in n
    if "stairs" in n: return "half=top" in n
    if any(k in n for k in ("_wall[", "fence[", "chain[")): return "_wall[" in n or "fence[" in n or "axis=y" in n
    if any(k in n for k in ("lantern", "carpet", "trapdoor[", "_door", "torch", "rod", "candle", "button", "sign", "banner", "flower", "sapling",
                            "pane", "iron_bars", "rail", "lever", "head", "skull", "snow[", "bed[", "pressure_plate", "cake", "pot[")):
        return "trapdoor" in n and "half=top" in n and "open=false" in n
    return True


REMOVED_LOG = []


def attach_fix():
    ids = [i for i, n in enumerate(S.pal) if n.startswith("minecraft:lantern[") or n.startswith("minecraft:soul_lantern[")
           or n.startswith("minecraft:waxed_copper_lantern[") or "candle[" in n]
    if not ids: return
    xs, ys, zs = np.nonzero(np.isin(S.g, ids))
    fixed = removed = 0
    for x, y, z in zip(xs.tolist(), ys.tolist(), zs.tolist()):
        st = S.get(x, y, z)
        if "lantern" in st and "hanging=true" in st:
            if _support_down(S.get(x, y + 1, z)): continue
            # цепь до ближайшего потолка (до 4 блоков)
            for k in range(1, 5):
                above = S.get(x, y + k, z)
                if above != "#air":
                    if _support_down(above):
                        for j in range(1, k): S.set(x, y + j, z, B("iron_chain", axis="y", waterlogged="false"))
                        fixed += 1
                        break
                    above = None; break
            else:
                above = None
            if above is not None and above != "#air": continue
            if _support_up(S.get(x, y - 1, z)):
                S.set(x, y, z, st.replace("hanging=true", "hanging=false")); fixed += 1
            else:
                S.set(x, y, z, "#air"); removed += 1
        else:      # стоячий фонарь или свеча
            if _support_up(S.get(x, y - 1, z)): continue
            if "lantern" in st and _support_down(S.get(x, y + 1, z)):
                S.set(x, y, z, st.replace("hanging=false", "hanging=true")); fixed += 1
            else:
                REMOVED_LOG.append((st[:30], (S.get(x, y - 1, z) or "")[:40], (S.get(x, y + 1, z) or "")[:30]))
                S.set(x, y, z, "#air"); removed += 1
    STATS['attach_fixed'] = fixed; STATS['attach_removed'] = removed
