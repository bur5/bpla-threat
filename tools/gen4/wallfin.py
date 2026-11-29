"""Отделка стен, пола и потолка комнат: панели, крашеная нижняя часть стен (советский «маслянный» низ),
плитка во влажных зонах, деревянная обшивка кабинетов, потолочный карниз, ковровые дорожки."""
from core import *
from deco import STATS, _ENT_CELLS

PLAIN = ("terracotta", "concrete", "sandstone", "_planks", "quartz_block", "smooth_quartz", "stone_bricks", "bricks", "andesite", "diorite",
         "calcite", "smooth_stone", "mud_bricks")
BAD = ("glass", "pane", "door", "stairs", "slab", "trapdoor", "banner", "sign", "bookshelf", "barrel", "chest", "glazed", "lamp", "light",
       "lantern", "wool", "carpet", "wall[", "fence", "bars", "chain", "log", "wood")

# стиль отделки по шаблону: (низ, высота низа, верх, полоса-разделитель или None, карниз под потолком)
OFFICE = ("T01", "T02", "T12", "T13", "T14", "T15", "T16", "T28")
MED = ("T17", "T18", "T19", "T20", "T21")
KITCH = ("T06", "T07", "T08", "T10")
DORM = ("T22", "T23", "T24", "T25")
SHOP = ("T42", "T43", "T44", "T45", "T46", "T47", "T48", "T49", "T50")
HOTEL = ("T30", "T31", "T32", "T33", "T34", "T35", "T36")


def style_for(tid, var):
    r = random.random()
    if tid in OFFICE:
        if var == 'A': return dict(low="dark_oak_planks", lh=2, up="white_terracotta", band="stripped_dark_oak_wood", top="smooth_quartz")
        if var == 'B': return dict(low=random.choice(["green_terracotta", "cyan_terracotta", "light_blue_terracotta"]), lh=2,
                                   up="white_terracotta", band="smooth_quartz", top=None)
        return dict(low="spruce_planks", lh=9, up="spruce_planks", band=None, top="stripped_spruce_wood", posts="stripped_dark_oak_wood")
    if tid in ("T37", "T38", "T39"):          # квартиры: обои (тёплые тона терракоты), иногда деревянная панель снизу
        wp = random.choice(["white_terracotta", "pink_terracotta", "yellow_terracotta" if r < 0.3 else "light_gray_terracotta",
                            "orange_terracotta" if r < 0.2 else "white_terracotta", "light_blue_terracotta"])
        return dict(low="spruce_planks" if r < 0.35 else wp, lh=1, up=wp, band=None, top=None)
    if tid == "T40": return dict(low="white_concrete", lh=2, up=random.choice(["white_terracotta", "yellow_terracotta"]), band=None, top=None, check=True)
    if tid in MED: return dict(low="white_concrete", lh=2, up="white_terracotta", band="light_blue_concrete", top=None)
    if tid in KITCH: return dict(low="white_concrete", lh=2, up="white_terracotta", band="light_gray_concrete", top=None, check=True)
    if tid in DORM: return dict(low=random.choice(["green_terracotta", "brown_terracotta", "cyan_terracotta"]), lh=1 if r < 0.5 else 2,
                                up="white_terracotta", band=None, top=None)
    if tid in SHOP: return dict(low="polished_andesite" if r < 0.5 else "dark_oak_planks", lh=1, up=random.choice(["white_terracotta", "smooth_sandstone"]),
                                band=None, top="smooth_quartz")
    if tid in HOTEL: return dict(low="stripped_dark_oak_wood", lh=1, up=random.choice(["smooth_sandstone", "white_terracotta", "pink_terracotta"]),
                                 band=None, top="smooth_quartz", posts=None)
    if tid in ("T05", "T09", "T03", "T04", "T27", "T29"): return dict(low="gray_terracotta" if r < 0.5 else "light_gray_terracotta", lh=2,
                                                                    up="white_terracotta", band=None, top=None)
    return None


def _plain(st):
    if not st or st in ("#air", "#keep"): return False
    return any(k in st for k in PLAIN) and not any(k in st for k in BAD)


def _exterior(x, y, z):
    for k in range(1, 10):
        if not S.is_air(x, y + k, z): return False
    return True


def wall_finish(L, tid, wall_fn, wall_len):
    st = style_for(tid, getattr(L, 'var', 'A'))
    if not st or L.h < 3: return
    n = 0
    for side in 'NSWE':
        F = wall_fn(L, side)
        ln = wall_len(L, side)
        for a in range(-1, ln + 1):
            for dy in range(L.h):
                x, y, z = F.xyz(a, -1, dy)
                cur = S.get(x, y, z)
                if not _plain(cur): continue
                ox, oy, oz = F.xyz(a, -2, dy)
                if S.is_air(ox, oy, oz) and _exterior(ox, oy, oz): continue
                if dy < st['lh']: b = st['low']
                elif st.get('band') and dy == st['lh'] and L.h >= 4: b = st['band']
                elif st.get('top') and dy == L.h - 1: b = st['top']
                else: b = st['up']
                if st.get('posts') and a % 3 == 0 and 0 <= a < ln and dy < L.h - 1: b = st['posts']
                if st.get('check') and dy < st['lh'] and (a + dy) % 2: b = "light_gray_concrete"
                if "wood" in b: S.set(x, y, z, B(b, axis="y"))
                else: S.set(x, y, z, B(b))
                n += 1
    if n: STATS['wall_finish'] += 1; STATS['wall_finish_blocks'] += n


def ceiling_cornice(L, wall_fn, wall_len, mat="smooth_quartz"):
    """Потолочный карниз: перевёрнутые ступени по периметру под потолком (не мешают проходу, h ≥ 4)."""
    if L.h < 4: return
    for side in 'NSWE':
        F = wall_fn(L, side)
        for a in range(wall_len(L, side)):
            x, y, z = F.xyz(a, 0, L.h - 1)
            if S.is_air(x, y, z) and (x, y, z) not in _ENT_CELLS and not S.is_air(*F.xyz(a, -1, L.h - 1)) and not S.is_air(x, y + 1, z):
                S.set(x, y, z, stairs_st(mat, F.face('out'), "top"))
    STATS['ceiling_cornice'] += 1
