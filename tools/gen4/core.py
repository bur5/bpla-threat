"""Ядро генератора Майдана v4: сетка, палитра, блоки, экспорт MDN2, проверки, превью.
Оси: x — восток (вдоль Крещатика), z — юг, y — вверх. G — уровень, на котором стоят на Крещатике (верх мостовой = G-1).
Индексы палитры: 0 = не трогать, 1 = воздух, 2 = подсыпка землёй, 3 = подсыпка камнем."""
import numpy as np, struct, math, random, json

import os as _os
SCENE = _os.environ.get("BPLA_SCENE", "maidan")
if SCENE == "ucheb":            # учебный центр ТЦК (своё измерение, плоская земля)
    W, H, D = 300, 56, 248
    G = 10
else:
    W, H, D = 320, 120, 256
    G = 32
BELT = 16                       # переходный пояс к окружающему рельефу
random.seed(2014)
FACES = {'north': (0, -1), 'south': (0, 1), 'east': (1, 0), 'west': (-1, 0)}
OPP = {'north': 'south', 'south': 'north', 'east': 'west', 'west': 'east'}
CW = {'north': 'east', 'east': 'south', 'south': 'west', 'west': 'north'}
CCW = {v: k for k, v in CW.items()}


class Scene:
    def __init__(s):
        s.g = np.zeros((W, H, D), dtype=np.uint16)
        s.pal = ["#keep", "#air", "#fill_dirt", "#fill_stone"]
        s.pidx = {k: i for i, k in enumerate(s.pal)}
        s.bes = []
        s.spawns = []
        s.fires = []
        s.keep_doors = set()
        s.rally = (160, G, 120)
        s.belt = np.zeros((W, D), dtype=np.uint8)
        s.ents = []        # ('painting', x,y,z, facing, variant) | ('frame', x,y,z, facing, item, glow, rot)
        s.gbes = []        # (x,y,z, snbt) — данные блока (костры, печи, горшки)
        s.trees = []       # (x,y,z, kind) — ванильные деревья, выращиваются модом
        s.bld = None       # текущее здание (для пропорций вариантов A/B/C)

    def idx(s, st):
        i = s.pidx.get(st)
        if i is None:
            i = s.pidx[st] = len(s.pal)
            s.pal.append(st)
        return i

    def inb(s, x, y, z):
        return 0 <= x < W and 0 <= y < H and 0 <= z < D

    def set(s, x, y, z, st):
        if 0 <= x < W and 0 <= y < H and 0 <= z < D: s.g[x, y, z] = s.idx(st)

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
        v = s.get(x, y, z)
        return v in ("#air", "#keep")

    def solid(s, x, y, z):
        v = s.get(x, y, z) or "#air"
        if v.startswith("#"): return v in ("#fill_dirt", "#fill_stone")
        for w in ("_sign", "lantern", "_door", "pressure_plate", "end_rod", "campfire", "torch", "_bed", "carpet", "snow[",
                  "_pane", "iron_chain", "candle", "_button", "flower_pot", "potted_", "_banner", "lever", "air"):
            if w in v: return False
        return True


S = Scene()


def B(n, **p):
    return "minecraft:" + n + ("[" + ",".join(f"{k}={v}" for k, v in p.items()) + "]" if p else "")


# ---------- частые состояния ----------
def stairs_st(mat, facing, half="bottom", shape="straight"):
    return B(f"{mat}_stairs", facing=facing, half=half, shape=shape, waterlogged="false")


def slab_st(mat, t="bottom"):
    return B(f"{mat}_slab", type=t, waterlogged="false")


def wall_post(mat):
    return B(f"{mat}_wall", east="none", north="none", south="none", west="none", up="true", waterlogged="false")


def wall_run(mat, axis='x', up=False):
    if axis == 'x':
        return B(f"{mat}_wall", east="low", west="low", north="none", south="none", up=str(up).lower(), waterlogged="false")
    return B(f"{mat}_wall", east="none", west="none", north="low", south="low", up=str(up).lower(), waterlogged="false")


def pane(color=None, axis='x'):
    name = f"{color}_stained_glass_pane" if color else "glass_pane"
    if axis == 'x':
        return B(name, east="true", west="true", north="false", south="false", waterlogged="false")
    return B(name, east="false", west="false", north="true", south="true", waterlogged="false")


def fence_st(mat="spruce", **conn):
    d = dict(east="false", north="false", south="false", west="false", waterlogged="false")
    d.update({k: "true" for k in conn})
    return B(f"{mat}_fence", **d)


def log(mat, axis="y"):
    return B(f"{mat}_log", axis=axis)


def trap_st(mat, facing, half="bottom", open_=False):
    return B(f"{mat}_trapdoor", facing=facing, half=half, open=str(open_).lower(), powered="false", waterlogged="false")


def lantern_st(hanging=True, soul=False):
    return B("soul_lantern" if soul else "lantern", hanging=str(hanging).lower(), waterlogged="false")


def snow_st(layers=1):
    return B("snow", layers=str(max(1, min(8, layers))))


# ---------- предметы ----------
def stairs(x, y, z, facing, mat="spruce", half="bottom"):
    S.set(x, y, z, stairs_st(mat, facing, half))


def slab(x, y, z, mat="spruce", t="bottom"):
    S.set(x, y, z, slab_st(mat, t))


def trapdoor(x, y, z, facing, mat="spruce", half="bottom", open_=False):
    S.set(x, y, z, trap_st(mat, facing, half, open_))


def lantern(x, y, z, hanging=True, soul=False):
    S.set(x, y, z, lantern_st(hanging, soul))


def carpet(x, y, z, color):
    S.set(x, y, z, B(f"{color}_carpet"))


def candle(x, y, z, color=None, n=1, lit=True):
    S.set(x, y, z, B(f"{color}_candle" if color else "candle", candles=str(n), lit=str(lit).lower(), waterlogged="false"))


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
    S.set(x, y, z, fence_st(wood))
    S.set(x, y + 1, z, B(f"{wood}_sign", rotation=str(rot), waterlogged="false"))
    S.bes.append(('sign', x, y + 1, z, (list(lines) + ["", "", "", ""])[:4]))


def bed(x, y, z, facing, color="white"):
    """Изголовье в стороне facing."""
    dx, dz = FACES[facing]
    S.set(x, y, z, B(f"{color}_bed", facing=facing, part="foot", occupied="false"))
    S.set(x + dx, y, z + dz, B(f"{color}_bed", facing=facing, part="head", occupied="false"))


def door(x, y, z, facing, wood="spruce", hinge="left"):
    S.set(x, y, z, B(f"{wood}_door", facing=facing, half="lower", hinge=hinge, open="false", powered="false"))
    S.set(x, y + 1, z, B(f"{wood}_door", facing=facing, half="upper", hinge=hinge, open="false", powered="false"))


def double_door(x, y, z, facing, wood="spruce", axis='x'):
    """Двустворчатая дверь: (x,z) и соседняя по оси axis."""
    dx, dz = (1, 0) if axis == 'x' else (0, 1)
    door(x, y, z, facing, wood, "left")
    door(x + dx, y, z + dz, facing, wood, "right")


def banner_wall(x, y, z, facing, color):
    S.set(x, y, z, B(f"{color}_wall_banner", facing=facing))


def spawn(x, y, z, role="regular"):
    S.spawns.append((x, y, z, role))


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
    S.set(x, y + h + 1, z, B("gold_block") if h > 6 else slab_st("polished_blackstone"))
    (flag_ua if kind == 'ua' else flag_eu)(x + 1 if axis == 'x' else x, y + h - 3, z if axis == 'x' else z + 1, 5, 3, axis)


def noise2(x, z, seed=0):
    """Гладкий детерминированный шум 0..1 для пятен снега/грязи."""
    v = (math.sin(x * 0.173 + seed) + math.sin(z * 0.131 - seed * 1.7) + 0.7 * math.sin((x + z) * 0.29 + seed * 0.5)
         + 0.5 * math.sin((x - 2 * z) * 0.083 + seed * 2.3))
    return (v + 3.2) / 6.4


# ======================= Экспорт =======================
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


DIR3 = {'down': 0, 'up': 1, 'north': 2, 'south': 3, 'west': 4, 'east': 5}
TREE_KINDS = ["oak", "spruce", "birch", "fancy_oak"]
ROLES = {"regular": 0, "selfdefense": 1, "volunteer": 2, "trader": 3, "musician": 4,
         # учебка: новобранцы, охрана, офицеры, повар, врач ВЛК, черговий КПП, водитель, вартовий на вышке
         "recruit": 20, "guard": 21, "officer": 22, "cook": 23, "doctor": 24, "duty": 25, "driver": 26, "tower": 27}


def export(path):
    assert len(S.pal) < 65536
    out = bytearray(b"MDN3")
    W_, H_, D_ = S.g.shape
    out += struct.pack('>HHHH', W_, H_, D_, G)
    out += struct.pack('>H', len(S.pal))
    for p in S.pal: wstr(out, p)
    for x in range(W_):
        col_xz = S.g[x]
        for z in range(D_):
            col = col_xz[:, z]
            # RLE
            change = np.flatnonzero(np.diff(col)) + 1
            starts = np.concatenate(([0], change))
            ends = np.concatenate((change, [len(col)]))
            wvar(out, len(starts))
            for a, b in zip(starts, ends):
                wvar(out, int(b - a)); wvar(out, int(col[a]))
    out += struct.pack('>H', len(S.bes))
    for b in S.bes:
        if b[0] == 'chest':
            out += struct.pack('>BHHH', 1, b[1], b[2], b[3]); wstr(out, b[4])
        else:
            out += struct.pack('>BHHH', 2, b[1], b[2], b[3])
            for l in b[4]: wstr(out, l)
    out += struct.pack('>HHH', *S.rally)
    out += struct.pack('>H', len(S.fires))
    for f in S.fires: out += struct.pack('>HHH', *f)
    out += struct.pack('>H', len(S.spawns))
    for (x, y, z, role) in S.spawns:
        out += struct.pack('>HHHBH', x, y, z, ROLES[role], nearest_fire(x, z))
    out += struct.pack('>H', getattr(S, 'beltw', BELT))
    out += S.belt.astype(np.uint8).tobytes(order='C')   # [x][z]
    # MDN3: данные блоков, сущности (картины и рамки), деревья
    out += struct.pack('>H', len(S.gbes))
    for (x, y, z, snbt) in S.gbes:
        out += struct.pack('>HHH', x, y, z); wstr(out, snbt)
    out += struct.pack('>H', len(S.ents))
    for e in S.ents:
        if e[0] == 'stand':
            _, x, y, z, f, rgb, mask = e
            out += struct.pack('>BHHHB', 4, x, y, z, DIR3[f]); wstr(out, rgb); out += struct.pack('>B', mask)
        elif e[0] == 'painting':
            _, x, y, z, f, var = e
            out += struct.pack('>BHHHB', 1, x, y, z, DIR3[f]); wstr(out, var); out += struct.pack('>B', 0)
        else:
            _, x, y, z, f, item, glow, rot = e
            out += struct.pack('>BHHHB', 3 if glow else 2, x, y, z, DIR3[f]); wstr(out, item); out += struct.pack('>B', rot)
    out += struct.pack('>H', len(S.trees))
    for (x, y, z, k) in S.trees:
        out += struct.pack('>HHHB', x, y, z, TREE_KINDS.index(k))
    open(path, 'wb').write(out)
    print("exported", path, len(out), "bytes")


def pad_belt(extra):
    """Расширяет переходный пояс на extra блоков с каждой стороны: колонки края копируются, всё смещается."""
    g = np.pad(S.g, ((extra, extra), (0, 0), (extra, extra)), mode='edge')
    W_, H_, D_ = g.shape
    b = np.zeros((W_, D_), dtype=np.int32)
    ox = np.arange(W_) - extra; oz = np.arange(D_) - extra
    cx = np.clip(ox, 0, S.g.shape[0] - 1); cz = np.clip(oz, 0, S.g.shape[2] - 1)
    base = S.belt.astype(np.int32)[cx][:, cz]
    dx = np.maximum(0, np.maximum(-ox, ox - (S.g.shape[0] - 1)))
    dz = np.maximum(0, np.maximum(-oz, oz - (S.g.shape[2] - 1)))
    b = base + np.maximum(dx[:, None], dz[None, :])
    S.g = g
    S.belt = np.minimum(b, 255).astype(np.uint8)
    S.beltw = BELT + extra
    sh = lambda t: (t[0] + extra, t[1], t[2] + extra)
    S.bes = [(b_[0], b_[1] + extra, b_[2], b_[3] + extra, b_[4]) for b_ in S.bes]
    S.spawns = [(x + extra, y, z + extra, r) for (x, y, z, r) in S.spawns]
    S.fires = [sh(f) for f in S.fires]
    S.rally = sh(S.rally)
    S.gbes = [(x + extra, y, z + extra, n) for (x, y, z, n) in S.gbes]
    S.ents = [(e[0], e[1] + extra, e[2], e[3] + extra) + tuple(e[4:]) for e in S.ents]
    S.trees = [(x + extra, y, z + extra, k) for (x, y, z, k) in S.trees]


def validate():
    keep = []
    for b in S.bes:
        st = S.get(b[1], b[2], b[3]) or ""
        if b[0] == 'chest' and ("chest" in st or "barrel" in st): keep.append(b)
        elif b[0] == 'sign' and "_sign" in st:
            if "wall_sign" in st:
                f = st.split("facing=")[1].split(",")[0].split("]")[0]
                dx, dz = {'north': (0, 1), 'south': (0, -1), 'east': (-1, 0), 'west': (1, 0)}[f]
                if not S.solid(b[1] + dx, b[2], b[3] + dz):
                    print("WARN sign without support", b[1:4], b[4][0]); continue
            keep.append(b)
        else:
            print("WARN lost block entity", b[0], b[1:4], st)
    S.bes[:] = keep
    ok = []
    for (x, y, z, role) in S.spawns:
        found = None
        for r in range(0, 4):
            for dx in range(-r, r + 1):
                for dz in range(-r, r + 1):
                    for dy in (0, 1, -1):
                        X, Y, Z = x + dx, y + dy, z + dz
                        if not S.inb(X, Y, Z): continue
                        below = S.get(X, Y - 1, Z) or ""
                        furn = any(k in below for k in ("_slab", "stairs", "barrel", "trapdoor", "crafting", "smoker", "furnace", "chest",
                                                        "_bed", "fence", "cauldron", "anvil", "lectern", "bookshelf", "composter", "loom"))
                        feet = S.get(X, Y, Z) or ""
                        if not S.solid(X, Y, Z) and not S.solid(X, Y + 1, Z) and S.solid(X, Y - 1, Z) and not furn \
                                and "door" not in feet and "bed" not in feet and "carpet" not in feet or \
                                (not S.solid(X, Y, Z) and not S.solid(X, Y + 1, Z) and "carpet" in feet and not furn and S.solid(X, Y - 1, Z)):
                            found = (X, Y, Z); break
                    if found: break
                if found: break
            if found: break
        if found: ok.append((*found, role))
        else: print("WARN spawn dropped", x, y, z)
    S.spawns[:] = ok
