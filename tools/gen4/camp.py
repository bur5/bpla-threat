"""Палаточный городок (ТЗ 16): 10 типов укрытий, разные размеры, цвета, входы, интерьеры; баррикады, места обогрева, снег."""
from core import *
from furniture import *

CLOTH = {
    "khaki": ["green_terracotta", "green_wool", "brown_terracotta"],
    "olive": ["green_wool", "green_terracotta", "moss_block"],
    "faded": ["light_gray_wool", "gray_wool", "green_terracotta"],
    "blue": ["light_blue_terracotta", "blue_terracotta", "light_gray_wool"],
    "gray": ["gray_wool", "light_gray_wool", "green_terracotta"],
    "orange": ["orange_terracotta", "orange_wool"],
    "white": ["white_wool", "light_gray_wool"],
    "dark": ["gray_wool", "green_terracotta", "brown_terracotta"],
}


def cloth(pal, x, y, z):
    c = CLOTH[pal]
    return B(c[0] if noise2(x * 3, z * 3 + y, 17) > 0.35 else c[min(len(c) - 1, 1 + (x + z) % (len(c) - 1 or 1))])


def floor_pallets(x1, z1, x2, z2, y):
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            S.set(x, y - 1, z, B("spruce_planks"))


class Tent:
    """Палатка в локальных координатах: длина L по оси «вглубь» (от входа), ширина Wd.
    face — куда смотрит вход. (x,z) — левый передний угол, если смотреть на вход снаружи."""

    def __init__(t, x, z, y, face, L, Wd):
        t.x, t.z, t.y, t.face, t.L, t.Wd = x, z, y, face, L, Wd
        t.inn = OPP[face]

    def w(t, a, b):
        """a — поперёк (0..Wd-1, слева направо снаружи), b — вглубь (0 — вход, L-1 — задняя стенка)."""
        f = t.face
        if f == 'south': return t.x + (t.Wd - 1 - a), t.z + (t.L - 1 - b)
        if f == 'north': return t.x + a, t.z + b
        if f == 'east': return t.x + (t.L - 1 - b), t.z + a
        return t.x + b, t.z + (t.Wd - 1 - a)

    def set(t, a, dy, b, st):
        x, z = t.w(a, b)
        S.set(x, t.y + dy, z, st)

    def get(t, a, dy, b):
        x, z = t.w(a, b)
        return S.get(x, t.y + dy, z)

    def clear(t, h):
        for a in range(-1, t.Wd + 1):
            for b in range(-1, t.L + 1):
                for dy in range(0, h + 1):
                    t.set(a, dy, b, "#air")


def gable_tent(T, pal, wall_h=2, total_h=4, open_front=False, snow=0.5):
    """Двускатная тканевая палатка: боковые стенки wall_h, крыша ступенями к коньку; складки — ступенчатым силуэтом."""
    Wd, L = T.Wd, T.L
    T.clear(total_h + 1)
    for a in range(Wd):
        for b in range(L):
            x, z = T.w(a, b)
            S.set(x, T.y - 1, z, B("spruce_planks") if (a + b) % 5 else B("dark_oak_planks"))
    mid = (Wd - 1) / 2
    for b in range(L):
        for a in range(Wd):
            dist = abs(a - mid)
            roof_y = wall_h + int(round((mid - dist) * (total_h - wall_h) / max(mid, 1)))
            x, z = T.w(a, b)
            if a in (0, Wd - 1):
                for dy in range(0, wall_h): S.set(x, T.y + dy, z, cloth(pal, x, dy, z))
            S.set(x, T.y + roof_y, z, cloth(pal, x, roof_y, z))
            # торцевые стенки
            if b in (0, L - 1):
                for dy in range(0, roof_y): S.set(x, T.y + dy, z, cloth(pal, x, dy, z))
            if random.random() < snow and noise2(x, z, 31) > 0.4 and S.is_air(x, T.y + roof_y + 1, z):
                S.set(x, T.y + roof_y + 1, z, snow_st(1))
    # вход
    ca = Wd // 2
    for a in (ca - 1, ca) if Wd >= 6 else (ca,):
        for dy in range(0, 2 if not open_front else wall_h + 1):
            T.set(a, dy, 0, "#air")
    if open_front:
        for a in range(1, Wd - 1):
            for dy in range(0, wall_h): T.set(a, dy, 0, "#air")
    # полиэтилен на коньке
    for b in range(0, L, 2):
        if random.random() < 0.5:
            x, z = T.w(int(mid), b)
            yy = T.y + total_h + 1
            if S.is_air(x, yy, z): S.set(x, yy, z, B("white_carpet"))


def dome_tent(T, pal):
    """Туристическая купольная палатка 4×4: округлый ступенчатый силуэт."""
    T.clear(3)
    for a in range(T.Wd):
        for b in range(T.L):
            x, z = T.w(a, b)
            S.set(x, T.y - 1, z, B("spruce_planks"))
            edge = a in (0, T.Wd - 1) or b in (0, T.L - 1)
            corner = a in (0, T.Wd - 1) and b in (0, T.L - 1)
            if corner:
                S.set(x, T.y, z, stairs_st("cut_sandstone" if False else "spruce", 'north') if False else cloth(pal, x, 0, z))
            elif edge:
                S.set(x, T.y, z, cloth(pal, x, 0, z)); S.set(x, T.y + 1, z, cloth(pal, x, 1, z))
            else:
                S.set(x, T.y + 2, z, cloth(pal, x, 2, z))
                if noise2(x, z, 41) > 0.5: S.set(x, T.y + 3, z, snow_st(1))
    T.set(1, 0, 0, "#air"); T.set(2, 0, 0, "#air")
    T.set(1, 1, 0, "#air")


# ---------- 10 типов (ТЗ 16) ----------
def tent_army_big(T, label):           # Тип 1: большая армейская жилая палатка 12×7
    gable_tent(T, random.choice(["khaki", "olive"]), 2, 5)
    stove_burzhuika(*T.w(T.Wd - 2, 1), T.y, T.inn, 4) if False else None
    x, z = T.w(T.Wd - 2, 1); stove_burzhuika(x, T.y, z, T.inn if False else T.face, 0)
    for dy in range(1, 6): S.set(x, T.y + dy, z, wall_post("polished_blackstone"))       # труба через крышу
    for b in range(2, T.L - 1, 2):                                                       # 6–10 спальных мест вдоль стенок
        for a in (1, T.Wd - 2):
            if random.random() < 0.85:
                xx, zz = T.w(a, b); sleeping_bag(xx, T.y, zz, 'x' if T.face in ('north', 'south') else 'z') if False else S.set(xx, T.y, zz, B(f"{random.choice(['green','brown','gray','blue'])}_carpet"))
                xx, zz = T.w(a, b + 1); S.set(xx, T.y, zz, B(f"{random.choice(['green','brown','gray','blue'])}_carpet")) if b + 1 < T.L - 1 else None
    x, z = T.w(T.Wd // 2, T.L - 2); S.set(x, T.y, z, slab_st("spruce", "top"))           # стол
    x, z = T.w(1, T.L - 2); barrel(x, T.y, z, "maidan_tent")
    x, z = T.w(T.Wd - 2, T.L - 2); chest(x, T.y, z, T.face, "maidan_tent")
    x, z = T.w(T.Wd - 2, 2); firewood(x, T.y, z, 1, 'x')
    x, z = T.w(T.Wd // 2, 3); lantern(x, T.y + 3, z, True)
    x, z = T.w(T.Wd // 2, T.L // 2); spawn(x, T.y, z, random.choice(["regular", "selfdefense"]))
    plaque(T, label)


def tent_army_mid(T, label):           # Тип 2: средняя армейская 8×5
    gable_tent(T, random.choice(["dark", "faded"]), 2, 4)
    for b in range(2, T.L - 1, 2):
        for a in (1, T.Wd - 2):
            x, z = T.w(a, b); S.set(x, T.y, z, B(f"{random.choice(['green','brown','gray'])}_carpet"))
    x, z = T.w(T.Wd // 2, T.L - 2); barrel(x, T.y, z, "maidan_tent")
    x, z = T.w(1, T.L - 2); S.set(x, T.y, z, slab_st("spruce", "top"))
    x, z = T.w(T.Wd // 2, T.L - 1); banner_wall(x, T.y + 2, z, T.face, "blue") if False else None
    x, z = T.w(T.Wd // 2, 2); lantern(x, T.y + 2, z, True)
    plaque(T, label)


def tent_dome(T, label=None):          # Тип 3: маленькая купольная 4×4
    dome_tent(T, random.choice(["blue", "gray", "olive", "orange"]))
    x, z = T.w(1, 2); S.set(x, T.y, z, B(f"{random.choice(['red','blue','green'])}_carpet"))
    x, z = T.w(2, 2); clothes_bag(x, T.y, z)


def tent_vestibule(T, label=None):     # Тип 4: туристическая с тамбуром 6×4
    pal = random.choice(["gray", "blue", "olive"])
    gable_tent(T, pal, 1, 3)
    # укороченная задняя часть: последний ряд ниже
    for a in range(T.Wd):
        x, z = T.w(a, T.L - 1); S.set(x, T.y + 2, z, "#air"); S.set(x, T.y + 3, z, "#air")
        S.set(x, T.y + 1, z, cloth(pal, x, 1, z))
    x, z = T.w(1, T.L - 2); S.set(x, T.y, z, B("green_carpet")); x, z = T.w(2, T.L - 2); S.set(x, T.y, z, B("green_carpet"))
    x, z = T.w(1, 1); clothes_bag(x, T.y, z)


def tent_kitchen(T, label):            # Тип 5: шатёр полевой кухни 12×8, открытая сторона
    gable_tent(T, random.choice(["white", "faded"]), 3, 5, open_front=True, snow=0.3)
    for a in range(1, T.Wd - 1, 2):
        x, z = T.w(a, T.L - 2)
        big_pot(x, T.y, z) if a % 4 == 1 else S.set(x, T.y, z, B("smoker", facing=T.face, lit="true"))
    for a in range(2, T.Wd - 2):
        x, z = T.w(a, 2); S.set(x, T.y, z, slab_st("spruce", "top"))                 # стойка выдачи
        if a % 3 == 0: S.set(x, T.y + 1, z, B("cauldron"))
    x, z = T.w(1, 3); food_boxes(x, T.y, z, 2, 'x' if T.face in ('north', 'south') else 'z', "maidan_kitchen")
    x, z = T.w(T.Wd - 2, 3); firewood(x, T.y, z, 1, 'x', 2)
    for a in (2, T.Wd - 3):
        x, z = T.w(a, T.L - 3); spawn(x, T.y, z, "volunteer")
    # очередь у раздачи
    for i in range(3):
        x, z = T.w(T.Wd // 2, -2 - i * 1); spawn(x, T.y, z, "regular")
    plaque(T, label or ["ПОЛЬОВА", "КУХНЯ"])


def tent_tea(T, label):                # Тип 6: выдача питания и чая 7×5, навес над стойкой
    gable_tent(T, random.choice(["blue", "white"]), 2, 4, open_front=True)
    for a in range(1, T.Wd - 1):
        x, z = T.w(a, 1); S.set(x, T.y, z, stairs_st("spruce", T.inn, "top"))
        if a % 2: S.set(x, T.y + 1, z, B("cauldron") if a % 4 == 1 else B("decorated_pot", facing=T.face, cracked="false", waterlogged="false"))
    for a in range(T.Wd):
        x, z = T.w(a, -1); S.set(x, T.y + 2, z, slab_st("spruce", "top"))         # навес
    x, z = T.w(1, T.L - 2); food_boxes(x, T.y, z, 2, 'x', "maidan_kitchen")
    x, z = T.w(T.Wd // 2, T.L - 2); spawn(x, T.y, z, "volunteer")
    x, z = T.w(T.Wd - 1, -2); bench(x, T.y, z, 'x', 2) if False else None
    plaque(T, label or ["ЧАЙ", "Гарячі напої"])


def tent_medic(T, label):              # Тип 7: медицинская 9×6
    gable_tent(T, "white", 2, 4)
    for b in (2, 5):
        if b < T.L - 1:
            x, z = T.w(1, b); bed(x, T.y, z, T.inn if False else {'north': 'west', 'south': 'east', 'east': 'north', 'west': 'south'}[T.face], "white") if False else S.set(x, T.y, z, B("white_carpet"))
            x, z = T.w(T.Wd - 2, b); S.set(x, T.y, z, B("white_carpet"))
    x, z = T.w(T.Wd // 2, T.L - 2); med_cabinet(x, T.y, z, T.face)
    x, z = T.w(T.Wd - 2, T.L - 2); S.set(x, T.y, z, slab_st("birch", "top"))
    for a in range(1, T.Wd - 1):
        x, z = T.w(a, 4); S.set(x, T.y, z, pane("white", 'x' if T.face in ('north', 'south') else 'z')) if a not in (T.Wd // 2 - 1, T.Wd // 2) else None
    x, z = T.w(T.Wd // 2 - 1, T.L - 1); S.set(x, T.y + 2, z, B("red_wool"))
    x, z = T.w(T.Wd // 2, 2); spawn(x, T.y, z, "volunteer")
    plaque(T, ["МЕДПУНКТ"])


def tent_chapel(T, label):             # Тип 8: палатка-часовня 7×5, вертикальная композиция
    pal = "white"
    gable_tent(T, pal, 2, 5, snow=0.3)
    x, z = T.w(T.Wd // 2, T.L)
    S.set(x, T.y + 5, z, wall_post("spruce" if False else "cobblestone")) if False else None
    for dy in range(5, 8):
        x, z = T.w(T.Wd // 2, 0); S.set(x, T.y + dy, z, fence_st("dark_oak"))
    x, z = T.w(T.Wd // 2, 0); S.set(x, T.y + 7, z, fence_st("dark_oak", east=1, west=1) if False else B("gold_block"))
    x, z = T.w(T.Wd // 2, T.L - 2); S.set(x, T.y, z, slab_st("spruce", "top")); candle(x, T.y + 1, z, None, 3)
    x, z = T.w(T.Wd // 2, T.L - 1); banner_wall(x, T.y + 1, z, T.face, "yellow")
    for b in range(2, T.L - 2, 1):
        for a in (1, T.Wd - 2):
            x, z = T.w(a, b); candle(x, T.y, z, None, random.randint(1, 4)) if b == 2 else S.set(x, T.y, z, slab_st("spruce"))
    plaque(T, ["КАПЛИЦЯ"])


def tent_region(T, label):             # Тип 9: региональная информационная 6×5
    gable_tent(T, random.choice(["blue", "gray", "olive"]), 2, 4, open_front=True)
    x, z = T.w(T.Wd // 2, 2); S.set(x, T.y, z, slab_st("spruce", "top"))
    for a in (1, T.Wd - 2):
        x, z = T.w(a, 2); S.set(x, T.y, z, slab_st("spruce"))
    x, z = T.w(1, T.L - 2); food_boxes(x, T.y, z, 2, 'x', "maidan_tent")
    x, z = T.w(T.Wd - 1, -1); flag_pole(x, z, T.y, 5, 'ua')
    x, z = T.w(T.Wd // 2, 3); spawn(x, T.y, z, random.choice(["regular", "volunteer"]))
    plaque(T, label)


def hut_wood(T, label=None):           # Тип 10: деревянная хозяйственная будка 5×4
    T.clear(4)
    for a in range(T.Wd):
        for b in range(T.L):
            x, z = T.w(a, b)
            S.set(x, T.y - 1, z, B("spruce_planks"))
            if a in (0, T.Wd - 1) or b in (0, T.L - 1):
                for dy in range(3): S.set(x, T.y + dy, z, B(random.choice(["spruce_planks", "oak_planks", "stripped_spruce_wood", "dark_oak_planks"])) if not dy == 2 or True else None)
            S.set(x, T.y + 3, z, slab_st("spruce") if b < T.L // 2 else slab_st("spruce", "top"))    # односкатная
            if noise2(x, z, 51) > 0.35: S.set(x, T.y + 4, z, snow_st(1 + (b % 2)))
    T.set(T.Wd // 2, 0, 0, "#air"); T.set(T.Wd // 2, 1, 0, "#air")
    T.set(1, 1, 0, pane(None, 'x' if T.face in ('north', 'south') else 'z'))
    x, z = T.w(1, T.L - 2); firewood(x, T.y, z, 1, 'x', 2)
    x, z = T.w(T.Wd - 2, T.L - 2); S.set(x, T.y, z, B("crafting_table"))
    x, z = T.w(T.Wd - 2, 1); barrel(x, T.y, z, "maidan_storage")


def plaque(T, label):
    if not label: return
    x, z = T.w(T.Wd // 2 + 1 if T.Wd > 3 else 0, -1)
    if S.is_air(x, T.y, z): post_sign(x, T.y, z, {'south': 0, 'west': 4, 'north': 8, 'east': 12}[T.face], label)


TYPES = {
    "army_big": (tent_army_big, 12, 7), "army_mid": (tent_army_mid, 8, 5), "dome": (tent_dome, 4, 4), "vestibule": (tent_vestibule, 6, 4),
    "kitchen": (tent_kitchen, 12, 8), "tea": (tent_tea, 5, 7), "medic": (tent_medic, 9, 6), "chapel": (tent_chapel, 7, 5),
    "region": (tent_region, 5, 6), "hut": (hut_wood, 4, 5),
}
CITIES = ["Львів", "Тернопіль", "Івано-Франківськ", "Луцьк", "Чернівці", "Київ", "Рівне", "Житомир", "Полтава", "Вінниця", "Хмельницький", "Ужгород"]


def place_tent(kind, x, z, y, face, label=None, size=None):
    fn, L, Wd = TYPES[kind]
    if size: L, Wd = size
    T = Tent(x, z, y, face, L, Wd)
    fn(T, label)
    return T


def footprint(kind, face, size=None):
    _, L, Wd = TYPES[kind]
    if size: L, Wd = size
    return (Wd, L) if face in ('north', 'south') else (L, Wd)


def tent_row(x1, x2, z_edge, y, face, kinds_cycle, gap_range=(2, 4), depth_max=12):
    """Ряд палаток вдоль x, входом в face; без идеальной сетки: случайные зазоры и смещения, ≤2 одинаковых подряд."""
    x = x1
    last = []
    ci = 0
    placed = []
    while True:
        kind = kinds_cycle[ci % len(kinds_cycle)]; ci += 1
        if len(last) >= 2 and last[-1] == kind and last[-2] == kind: continue
        fw, fl = footprint(kind, face)
        if x + fw > x2: break
        jitter = random.randint(0, 2)
        if face == 'south': z = z_edge - fl - jitter
        else: z = z_edge + jitter
        label = None
        if kind in ("army_big", "army_mid", "region"): label = [random.choice(CITIES), "Сотня " + str(random.randint(1, 16))]
        place_tent(kind, x, z, y, face, label)
        placed.append((kind, x, z, fw, fl))
        last.append(kind)
        x += fw + random.randint(*gap_range)
    return placed


# ---------- баррикады (ТЗ 19: декоративно, по общим формам с фото) ----------
def barricade(x1, z1, x2, z2, y, h=4, variant=0, gate=None):
    mats = [
        [("white_wool", 30), ("snow_block", 18), ("light_gray_wool", 12), ("black_concrete", 14), ("spruce_planks", 8), ("brown_wool", 8), ("black_wool", 10)],
        [("dark_oak_planks", 25), ("spruce_planks", 20), ("white_wool", 20), ("snow_block", 15), ("black_concrete", 20)],
        [("black_concrete", 30), ("black_wool", 15), ("snow_block", 25), ("white_wool", 20), ("light_gray_wool", 10)],
    ][variant % 3]
    tot = sum(w for _, w in mats)
    def pick():
        r = random.uniform(0, tot)
        for m, w in mats:
            r -= w
            if r <= 0: return m
        return mats[0][0]
    for x in range(min(x1, x2), max(x1, x2) + 1):
        for z in range(min(z1, z2), max(z1, z2) + 1):
            hh = h - (1 if noise2(x, z, 61) < 0.3 else 0)
            for dy in range(hh):
                S.set(x, y + dy, z, B(pick()))
            if noise2(x * 2, z, 63) > 0.45: S.set(x, y + hh, z, snow_st(1 + int(noise2(x, z, 65) * 3)))
    # металлические листы и полотнища/вывески
    for x in range(min(x1, x2), max(x1, x2) + 1, 3):
        z = max(z1, z2) + 1
        if S.is_air(x, y + 1, z): S.set(x, y + 1, z, trap_st("iron", 'south', "bottom", True))
    for x in range(min(x1, x2) + 1, max(x1, x2), 7):
        banner_wall(x, y + h - 2, min(z1, z2) - 1, 'north', random.choice(["blue", "yellow", "white"])) if S.solid(x, y + h - 2, min(z1, z2)) else None
    if gate:
        gx1, gz1, gx2, gz2 = gate
        S.fill(gx1, y, gz1, gx2, y + h + 1, gz2, "#air")
        S.fill(gx1, y + h, gz1, gx2, y + h, gz2, B("spruce_planks"))


# ---------- снег (ТЗ 20): связные пятна по зонам ----------
SNOW_SHARE = {1: 0.25, 2: 0.45, 3: 0.2, 4: 0.75, 5: 0.8, 0: 0.5}


def snow_pass(HTOP, ZONE, x_range, z_range):
    for x in range(*x_range):
        for z in range(*z_range):
            zone = int(ZONE[x, z])
            share = SNOW_SHARE.get(zone, 0.5)
            if zone == 1:        # дорога: снег у бордюров, по центру мало
                from msite import ROAD1, ROAD2, INST
                edge = min(z - ROAD1, ROAD2 - z) if z <= ROAD2 + 2 else min(x - INST[0], INST[1] - x)
                share = 0.65 if edge <= 1 else 0.1
            if zone == 3:        # активная площадь: снег пятнами у краёв объектов, протоптанные дорожки
                share = 0.22
            # самый верхний открытый твёрдый блок на уровне поверхности
            y = int(HTOP[x, z])
            v = S.get(x, y + 1, z)
            if v not in ("#air", "#keep"): continue
            # только под открытым небом
            col = S.g[x, y + 1:, z]
            if np.any((col != S.pidx["#air"]) & (col != 0)): continue
            n = noise2(x, z, 71)
            if n < share * 0.95 + 0.05 * noise2(x * 3, z * 3, 73):
                layers = 1 + int(noise2(x, z, 75) * (3 if zone in (4, 5) else 1.6))
                S.set(x, y + 1, z, snow_st(layers))
            elif zone in (1, 3) and noise2(x, z, 77) > 0.8:
                S.set(x, y, z, B("packed_ice") if noise2(x, z, 79) > 0.92 else B("light_gray_concrete_powder") if False else S.get(x, y, z))


# ================= v5: оболочки палаток + интерьеры по ТЗ №2 (tents5.py) =================
def _v5(shell, interior, outside=None):
    def fn(T, label):
        shell(T)
        interior(T)
        if outside: outside(T)
        plaque(T, label)
        entrance_light(T)
    return fn


def entrance_light(T):
    """Фонарь на столбике у входа в палатку (свет у палаток вместо фонарных столбов)."""
    for a in (0, T.Wd - 1):
        x, z = T.w(a, -1)
        if S.is_air(x, T.y, z) and S.is_air(x, T.y + 1, z) and S.solid(x, T.y - 1, z) and random.random() < 0.6:
            S.set(x, T.y, z, fence_st("spruce")); S.set(x, T.y + 1, z, lantern_st(False))
            from deco import STATS; STATS['tent_entrance_lights'] += 1
            return


def tent_campfire(T):
    """Костёр у палатки с брёвнами-скамьями (снаружи, под открытым небом)."""
    x, z = T.w(T.Wd // 2, -3)
    for dx in (-1, 0, 1):
        for dz in (-1, 0, 1):
            if not S.is_air(x + dx, T.y, z + dz) or not S.solid(x + dx, T.y - 1, z + dz): return
    for k in range(1, 8):
        if not S.is_air(x, T.y + k, z): return
    S.set(x, T.y, z, B("campfire", lit="true", signal_fire="false", facing="north", waterlogged="false"))
    S.fires.append((x, T.y + 1, z))
    ax = 'x' if T.face in ('north', 'south') else 'z'
    lx, lz = (x + 0, z + 0)
    for (dx, dz) in ((1, 0), (-1, 0)) if ax == 'z' else ((0, 1), (0, -1)):
        if random.random() < 0.7: S.set(x + dx, T.y, z + dz, log("spruce", ax))
    from deco import STATS; STATS['tent_campfires'] += 1


def _shell_army_big(T): gable_tent(T, random.choice(["khaki", "olive"]), 2, 5)
def _shell_army_mid(T): gable_tent(T, random.choice(["dark", "faded"]), 2, 4)
def _shell_dome(T): dome_tent(T, random.choice(["gray", "olive", "olive", "khaki", "blue"]))


def _shell_vestibule(T):
    pal = random.choice(["gray", "olive", "khaki"])
    gable_tent(T, pal, 1, 3)
    for a in range(T.Wd):
        x, z = T.w(a, T.L - 1); S.set(x, T.y + 2, z, "#air"); S.set(x, T.y + 3, z, "#air")
        S.set(x, T.y + 1, z, cloth(pal, x, 1, z))


def _shell_kitchen(T): gable_tent(T, random.choice(["white", "faded"]), 3, 5, open_front=True, snow=0.3)
def _shell_tea(T): gable_tent(T, random.choice(["blue", "white"]), 2, 4, open_front=True)
def _shell_medic(T): gable_tent(T, "white", 2, 4)


def _shell_chapel(T):
    gable_tent(T, "white", 2, 5, snow=0.3)
    for dy in range(5, 8):
        x, z = T.w(T.Wd // 2, 0); S.set(x, T.y + dy, z, fence_st("dark_oak"))
    x, z = T.w(T.Wd // 2, 0); S.set(x, T.y + 8, z, B("gold_block"))


def _shell_region(T): gable_tent(T, random.choice(["khaki", "gray", "olive", "faded"]), 2, 4, open_front=True)


def _shell_hut(T):
    T.clear(4)
    for a in range(T.Wd):
        for b in range(T.L):
            x, z = T.w(a, b)
            S.set(x, T.y - 1, z, B("spruce_planks"))
            if a in (0, T.Wd - 1) or b in (0, T.L - 1):
                for dy in range(3): S.set(x, T.y + dy, z, B(random.choice(["spruce_planks", "oak_planks", "stripped_spruce_wood", "dark_oak_planks"])))
            S.set(x, T.y + 3, z, slab_st("spruce") if b < T.L // 2 else slab_st("spruce", "top"))
            if noise2(x, z, 51) > 0.35: S.set(x, T.y + 4, z, snow_st(1 + (b % 2)))
    T.set(T.Wd // 2, 0, 0, "#air"); T.set(T.Wd // 2, 1, 0, "#air")
    T.set(1, 1, 0, pane(None, 'x' if T.face in ('north', 'south') else 'z'))


def _out_kitchen(T):
    # очередь у раздачи и костёр с едой снаружи (под открытым небом — по ТЗ 16.3)
    for i in range(6):                         # очередь к раздаче
        x, z = T.w(T.Wd // 2 + (i % 2), -2 - i); spawn(x, T.y, z, random.choice(["regular", "regular", "selfdefense"]))
    x, z = T.w(1, -3)
    if S.is_air(x, T.y, z) and S.is_air(x, T.y + 1, z):
        from deco import campfire_food
        campfire_food(x, T.y, z, random.sample(["beef", "porkchop", "chicken", "mutton", "cod", "potato"], 3))
        S.fires.append((x, T.y + 1, z))
    for a in (2, T.Wd - 3):
        x, z = T.w(a, T.L - 3); spawn(x, T.y, z, "volunteer")


def _out_tea(T):
    for a in range(T.Wd):
        x, z = T.w(a, -1); S.set(x, T.y + 2, z, slab_st("spruce", "top"))
    x, z = T.w(T.Wd // 2, T.L - 2); spawn(x, T.y, z, "volunteer")


def _out_people(role):
    def f(T):
        x, z = T.w(T.Wd // 2, T.L // 2)
        if S.is_air(x, T.y, z): spawn(x, T.y, z, role)
        if role in ("selfdefense", "regular") and random.random() < 0.5: tent_campfire(T)
    return f


def _out_region(T):
    x, z = T.w(T.Wd - 1, -1); flag_pole(x, z, T.y, 5, 'ua')
    _out_people("volunteer")(T)


import tents5 as _P
TYPES.update({
    "army_big": (_v5(_shell_army_big, _P.P01, _out_people("selfdefense")), 12, 7),
    "army_mid": (_v5(_shell_army_mid, _P.P02, _out_people("regular")), 8, 5),
    "dome": (_v5(_shell_dome, _P.P03), 5, 5),
    "vestibule": (_v5(_shell_vestibule, _P.P04), 7, 5),
    "kitchen": (_v5(_shell_kitchen, _P.P05, _out_kitchen), 12, 8),
    "tea": (_v5(_shell_tea, _P.P06, _out_tea), 5, 7),
    "medic": (_v5(_shell_medic, _P.P07, _out_people("volunteer")), 9, 6),
    "chapel": (_v5(_shell_chapel, _P.P08), 7, 5),
    "region": (_v5(_shell_region, _P.P09, _out_region), 6, 7),
    "hut": (_v5(_shell_hut, _P.P10), 5, 6),
})
