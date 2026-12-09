"""Подземный Майдан: станция метро «Майдан Незалежності» с вагонами, плотно заставленные магазины ТЦ «Глобус»,
кафе «Пузата хата», уличные музыканты, лестница из галереи в атриум."""
import math
from core import *
from furniture import *
from deco import STATS, frame, mannequin, painting, _ENT_CELLS

COLORS = ["white", "light_gray", "gray", "black", "brown", "red", "orange", "yellow", "lime", "green", "cyan", "light_blue", "blue",
          "purple", "magenta", "pink"]


# ============================ станция метро ============================
def metro_station(mx1, mx2, mz1, mz2, yf):
    """Колонная станция мелкого заложения: две путевые стены с облицовкой, тоннельные порталы, боковые платформы,
    центральный неф со сводом, колонны с капителями и арками, люстры, скамьи, вагоны у южной платформы."""
    H = 7
    # коробка: облицовка стен — гранитный цоколь, мраморные панели, полоса
    S.fill(mx1 - 1, yf - 2, mz1 - 1, mx2 + 1, yf + H + 1, mz2 + 1, B("smooth_stone"))
    S.fill(mx1, yf + 1, mz1, mx2, yf + H, mz2, "#air")
    tn, ts = (mz1, mz1 + 3), (mz2 - 3, mz2)            # пути
    pn, ps = (mz1 + 4, mz1 + 7), (mz2 - 7, mz2 - 4)     # платформы
    cn, cs = mz1 + 8, mz2 - 8                           # ряды колонн
    for x in range(mx1, mx2 + 1):
        for z in range(mz1, mz2 + 1):
            if tn[0] <= z <= tn[1] or ts[0] <= z <= ts[1]:
                S.set(x, yf - 1, z, B("gravel")); S.set(x, yf, z, "#air")
                S.set(x, yf - 2, z, B("stone"))
            else:
                S.set(x, yf, z, B("polished_granite") if (x + z) % 4 == 0 else B("polished_diorite") if cn < z < cs else B("polished_andesite"))
        for z in (tn[0] + 2, ts[0] + 1):
            S.set(x, yf, z, B("rail", shape="east_west", waterlogged="false"))
        # шпалы
        if x % 2 == 0:
            for z in (tn[0] + 2, ts[0] + 1): S.set(x, yf - 1, z, B("spruce_planks"))
        # край платформ: жёлтая линия
        S.set(x, yf, pn[0], B("yellow_concrete")); S.set(x, yf, ps[1], B("yellow_concrete"))
    # путевые стены: гранит, мрамор, синяя полоса, название станции
    for z, face in ((mz1 - 1, 'south'), (mz2 + 1, 'north')):
        for x in range(mx1, mx2 + 1):
            for y in range(yf - 1, yf + H):
                k = y - yf
                st = B("polished_blackstone") if k <= 0 else B("polished_granite") if k == 1 else B("blue_terracotta") if k == 4 else \
                    B("smooth_quartz") if k < 6 else B("white_concrete")
                S.set(x, y, z, st)
        for x in range(mx1 + 4, mx2 - 3, 12):
            for dx in range(4): S.set(x + dx, yf + 3, z, B("black_concrete"))
            sign(x + 1, yf + 3, z + (1 if face == 'south' else -1), face, ["МАЙДАН", "НЕЗАЛЕЖНОСТІ"])
            sign(x + 2, yf + 3, z + (1 if face == 'south' else -1), face, ["MAIDAN", "NEZALEZHNOSTI"])
    # тоннельные порталы в торцах и светофоры
    for x0, d in ((mx1 - 1, -1), (mx2 + 1, 1)):
        for (za, zb) in (tn, ts):
            for k in range(0, 7):
                x = x0 + d * k
                S.fill(x, yf - 2, za - 1, x, yf + 5, zb + 1, B("black_concrete"))
                S.fill(x, yf, za, x, yf + 4, zb, "#air")
                S.fill(x, yf - 1, za, x, yf - 1, zb, B("gravel"))
                S.set(x, yf, za + (2 if za == tn[0] else 1), B("rail", shape="east_west", waterlogged="false"))
            S.set(x0, yf + 3, za - 1 if za == tn[0] else zb + 1, B("red_concrete"))
            for z in range(za, zb + 1):              # арка портала
                S.set(x0, yf + 4, z, B("polished_granite"))
        # торцевая стена между тоннелями — облицовка, часы
        for z in range(pn[0], ps[1] + 1):
            for y in range(yf + 1, yf + H):
                S.set(x0, y, z, B("smooth_quartz") if (y - yf) % 4 else B("polished_granite"))
    # свод центрального нефа и потолки боковых
    for x in range(mx1, mx2 + 1):
        for z in range(mz1, mz2 + 1):
            S.set(x, yf + H, z, B("white_concrete"))
            if not (cn < z < cs): S.set(x, yf + H - 1, z, B("smooth_quartz"))
        S.set(x, yf + H - 1, cn + 1, stairs_st("smooth_quartz", 'north', 'top'))
        S.set(x, yf + H - 1, cs - 1, stairs_st("smooth_quartz", 'south', 'top'))
    # колонны с капителями и арки между ними
    for x in range(mx1 + 2, mx2 - 1, 5):
        for z in (cn, cs):
            S.set(x, yf + 1, z, B("polished_granite"))
            S.fill(x, yf + 2, z, x, yf + H - 3, z, B("quartz_pillar", axis="y"))
            S.set(x, yf + H - 2, z, B("chiseled_quartz_block"))
            for dx in (1, -1):
                if mx1 <= x + dx <= mx2: S.set(x + dx, yf + H - 2, z, stairs_st("smooth_quartz", 'west' if dx > 0 else 'east', 'top'))
            for dx in (2, 3):
                if x + dx <= mx2: S.set(x + dx, yf + H - 2, z, slab_st("smooth_quartz", "top")) if dx == 2 else None
    # освещение: люстры в нефе, светильники над платформами
    for x in range(mx1 + 4, mx2 - 2, 8):
        S.set(x, yf + H - 1, (cn + cs) // 2, B("iron_chain", axis="y", waterlogged="false"))
        S.set(x, yf + H - 2, (cn + cs) // 2, B("iron_chain", axis="y", waterlogged="false"))
        S.set(x, yf + H - 3, (cn + cs) // 2, lantern_st(True))
    for x in range(mx1 + 3, mx2 - 1, 6):
        for z in ((pn[0] + pn[1]) // 2, (ps[0] + ps[1]) // 2):
            S.set(x, yf + H - 1, z, B("sea_lantern"))
    # скамьи и урны в нефе, будка дежурной
    for x in range(mx1 + 4, mx2 - 3, 10):
        for z in (cn + 1, cs - 1):
            S.set(x, yf + 1, z, stairs_st("dark_oak", 'north' if z == cn + 1 else 'south'))
            S.set(x + 1, yf + 1, z, stairs_st("dark_oak", 'north' if z == cn + 1 else 'south'))
    bx = mx1 + 1
    S.fill(bx, yf + 1, cn + 2, bx + 2, yf + 3, cn + 4, B("white_concrete"))
    S.fill(bx, yf + 2, cn + 2, bx + 2, yf + 2, cn + 4, B("glass"))
    S.set(bx + 1, yf + 4, cn + 3, B("red_concrete"))
    sign(bx + 3, yf + 3, cn + 3, 'east', ["ЧЕРГОВА", "ПО СТАНЦІЇ"]) if S.is_air(bx + 3, yf + 3, cn + 3) else None
    # вагоны «Київського метро» у южной платформы
    train(mx1 + 5, ts[0], yf, cars=2)
    for i in range(5): spawn(mx1 + 6 + i * 8, yf + 1, pn[1] - 1, random.choice(["regular", "regular", "volunteer"]))
    for i in range(3): spawn(mx1 + 10 + i * 10, yf + 1, (cn + cs) // 2, "regular")
    return (cn + cs) // 2


def train(x0, zt, yf, cars=2, L=19):
    """Вагоны 81-717/714 в киевской окраске: синий низ, светлый верх, ленточное остекление, двери (со стороны
    платформы открыты), скруглённая крыша, кабина с лобовым стеклом, фарами и маршрутным табло; внутри — сиденья,
    поручни, плафоны. zt — северный край пути (вагон занимает zt..zt+3)."""
    zp, zw = zt, zt + 3          # стенка к платформе (север), стенка к путевой стене
    for c in range(cars):
        xa = x0 + c * (L + 1)
        xb = xa + L - 1
        doors = [xa + 3, xa + 8, xa + 13]
        for x in range(xa, xb + 1):
            cab = (c == 0 and x == xa) or (c == cars - 1 and x == xb)
            end = x in (xa, xb)
            # тележки и рама
            for z in range(zt, zt + 4):
                S.set(x, yf, z, B("polished_blackstone") if z in (zp, zw) else B("brown_terracotta"))
                S.set(x, yf + 4, z, B("light_gray_concrete") if z in (zt + 1, zt + 2) else stairs_st("smooth_stone", 'north' if z == zp else 'south', 'bottom'))
            for z in (zp, zw):
                indoor = z == zp
                d_open = any(dx <= x <= dx + 1 for dx in doors)
                if indoor and d_open and not end:
                    S.set(x, yf + 1, z, "#air"); S.set(x, yf + 2, z, "#air")
                    S.set(x, yf + 3, z, B("light_gray_concrete"))
                    continue
                if not indoor and d_open and not end:
                    S.set(x, yf + 1, z, B("light_gray_concrete")); S.set(x, yf + 2, z, B("glass_pane", east="true", west="true", north="false", south="false", waterlogged="false"))
                    S.set(x, yf + 3, z, B("light_gray_concrete"))
                    continue
                S.set(x, yf + 1, z, B("blue_concrete"))
                S.set(x, yf + 2, z, B("glass_pane", east="true", west="true", north="false", south="false", waterlogged="false") if not end else B("blue_concrete"))
                S.set(x, yf + 3, z, B("light_blue_concrete") if (x - xa) % 4 else B("white_concrete"))
            # салон
            if not end:
                for z in (zt + 1, zt + 2):
                    for y in (yf + 1, yf + 2, yf + 3): S.set(x, y, z, "#air")
                    S.set(x, yf, z, B("brown_terracotta"))
                if not any(dx - 1 <= x <= dx + 2 for dx in doors):
                    S.set(x, yf + 1, zt + 1, stairs_st("blue_terracotta" if False else "dark_oak", 'north'))   # сиденья вдоль бортов
                    S.set(x, yf + 1, zt + 2, stairs_st("dark_oak", 'south'))
                if (x - xa) % 4 == 2: S.set(x, yf + 3, zt + 1, B("end_rod", facing="down"))
                if (x - xa) % 5 == 0: S.set(x, yf + 3, zt + 2, B("light", level="10", waterlogged="false"))
            # торцы: кабина машиниста или межвагонный переход
            if end:
                for z in (zt + 1, zt + 2):
                    S.set(x, yf + 1, z, B("blue_concrete"))
                    S.set(x, yf + 2, z, B("glass_pane", north="true", south="true", east="false", west="false", waterlogged="false") if cab else B("gray_concrete"))
                    S.set(x, yf + 3, z, B("white_concrete"))
                if cab:
                    out = -1 if x == xa else 1
                    for z in (zp, zw): S.set(x + out, yf + 1, z, B("pearlescent_froglight", axis="y"))      # фары
                    for z in (zt + 1, zt + 2): S.set(x + out, yf, z, B("polished_blackstone"))             # сцепка/ограждение
                    S.set(x + out, yf + 3, zt + 1, B("black_concrete")); S.set(x + out, yf + 3, zt + 2, B("black_concrete"))
                    sign(x + out * 2, yf + 3, zt + 1, 'west' if out < 0 else 'east', ["ГЕРОЇВ", "ДНІПРА"]) if S.is_air(x + out * 2, yf + 3, zt + 1) else None
        # поручни в салоне
        for x in range(xa + 2, xb - 1, 3):
            if S.is_air(x, yf + 2, zt + 2) and S.is_air(x, yf + 1, zt + 2) and "stairs" not in (S.get(x, yf + 1, zt + 2) or ""):
                S.set(x, yf + 2, zt + 2, B("iron_chain", axis="y", waterlogged="false")); S.set(x, yf + 3, zt + 2, B("iron_chain", axis="y", waterlogged="false"))
        # номер вагона на борту
        sign(xa + 6, yf + 3, zp - 1, 'north', ["", "Вагон", f"№ {2045 + c}", ""]) if S.is_air(xa + 6, yf + 3, zp - 1) else None
        spawn(xa + 6, yf + 1, zt + 1, "regular") if random.random() < 0.6 else None
    STATS['metro_cars'] = cars


# ============================ магазины галереи ============================
SHOP_KINDS2 = ["shop_clothes", "shop_shoes", "shop_souvenir", "shop_food", "shop_phones", "shop_flowers", "shop_cafe", "shop_jewelry",
               "shop_books", "shop_toys", "shop_hardware", "shop_music", "shop_clothes", "shop_pharm", "shop_sweets", "shop_bags"]
LABEL2 = {"shop_clothes": ["ОДЯГ"], "shop_shoes": ["ВЗУТТЯ"], "shop_souvenir": ["СУВЕНІРИ"], "shop_food": ["ПРОДУКТИ"],
          "shop_phones": ["ТЕЛЕФОНИ"], "shop_flowers": ["КВІТИ"], "shop_cafe": ["КАВ'ЯРНЯ"], "shop_jewelry": ["ЮВЕЛІРНІ", "ПРИКРАСИ"],
          "shop_books": ["КНИГАРНЯ"], "shop_toys": ["ІГРАШКИ"], "shop_hardware": ["ГОСПТОВАРИ"], "shop_music": ["МУЗИКА"],
          "shop_pharm": ["АПТЕКА"], "shop_sweets": ["СОЛОДОЩІ"], "shop_bags": ["СУМКИ"]}


def _free(x, y, z, h=2):
    return all(S.is_air(x, y + k, z) for k in range(h)) and (x, y, z) not in _ENT_CELLS


def shop_goods(kind, pal):
    """Генератор «единицы товара» в клетке: возвращает список блоков снизу вверх (стойка + товар)."""
    c = random.choice(pal)
    if kind == "shop_clothes":
        return [B("spruce_planks"), B(f"{c}_wool"), B(f"{random.choice(pal)}_carpet")]
    if kind == "shop_shoes":
        return [B("dark_oak_planks"), stairs_st(random.choice(["mud_brick", "brick", "polished_blackstone", "dark_oak", "spruce"]), random.choice(["north", "south", "east", "west"]))]
    if kind == "shop_bags":
        return [B("birch_planks"), B(random.choice(["barrel", "chiseled_bookshelf" if False else "barrel"]), facing="up", open="false") if random.random() < 0.3 else B(f"{c}_terracotta")]
    if kind == "shop_souvenir":
        return [B("dark_oak_planks"), random.choice([B("decorated_pot", facing="north", cracked="false", waterlogged="false"), B(f"{c}_candle", candles="3", lit="false", waterlogged="false"),
                                                    B("flower_pot"), B("potted_azure_bluet"), B(f"{c}_glazed_terracotta", facing="north")])]
    if kind == "shop_food":
        return [B("spruce_planks"), random.choice([B("melon"), B("pumpkin"), B("hay_block", axis="y"), B("cake", bites="0"), B("barrel", facing="up", open="false"),
                                                   B("honey_block"), B("dried_kelp_block"), B("brown_mushroom_block", north="true", south="true", east="true", west="true", up="true", down="true")])]
    if kind == "shop_sweets":
        return [B("birch_planks"), random.choice([B("cake", bites="0"), B(f"{c}_concrete_powder"), B("honey_block"), B(f"{random.choice(['pink', 'magenta', 'white', 'yellow'])}_glazed_terracotta", facing="east")])]
    if kind == "shop_phones":
        return [B("black_concrete"), random.choice([B("tinted_glass"), B("daylight_detector", inverted="false", power="0"), B("observer", facing="north", powered="false"),
                                                    B("comparator", facing="north", mode="compare", powered="false"), B("calibrated_sculk_sensor" if False else "black_stained_glass")])]
    if kind == "shop_flowers":
        return [B("moss_block"), random.choice([B("flowering_azalea"), B("azalea"), B("poppy"), B("blue_orchid"), B("allium"), B("oxeye_daisy"), B("cornflower"),
                                                B("lily_of_the_valley"), B("red_tulip"), B("orange_tulip"), B("pink_tulip"), B("sweet_berry_bush", age="3"), B("fern")])]
    if kind == "shop_jewelry":
        return [B("polished_blackstone"), random.choice([B("amethyst_cluster", facing="up", waterlogged="false"), B("small_amethyst_bud", facing="up", waterlogged="false"),
                                                         B("lightning_rod", facing="up", powered="false", waterlogged="false"), B("gold_block") if random.random() < 0.1 else B("light_weighted_pressure_plate", power="0")])]
    if kind == "shop_books":
        return [B("bookshelf"), B("bookshelf"), B("chiseled_bookshelf", facing="north", slot_0_occupied="true", slot_1_occupied="true", slot_2_occupied="false",
                                                   slot_3_occupied="true", slot_4_occupied="true", slot_5_occupied="true")]
    if kind == "shop_toys":
        return [B(f"{c}_wool"), random.choice([B("note_block", instrument="harp", note=str(random.randint(0, 24)), powered="false"), B("target", power="0"),
                                               B("slime_block"), B(f"{random.choice(pal)}_wool"), B("jack_o_lantern", facing="north")])]
    if kind == "shop_music":
        return [B("dark_oak_planks"), random.choice([B("jukebox", has_record="false"), B("note_block", instrument=random.choice(["guitar", "flute", "bell", "banjo", "harp"]),
                                                                                                         note="0", powered="false"), B("bell", attachment="floor", facing="north", powered="false")])]
    if kind == "shop_hardware":
        return [B("spruce_planks"), random.choice([B("anvil", facing="north"), B("grindstone", face="floor", facing="north"), B("iron_chain", axis="y", waterlogged="false"),
                                                   B("lantern", hanging="false", waterlogged="false"), B("cauldron"), B("iron_bars", east="false", west="false", north="false", south="false", waterlogged="false"),
                                                   B("barrel", facing="up", open="false"), B("scaffolding", distance="0", bottom="false", waterlogged="false")])]
    if kind == "shop_pharm":
        return [B("white_concrete"), random.choice([B("brewing_stand", has_bottle_0="true", has_bottle_1="true", has_bottle_2="false"), B("white_stained_glass"), B("flower_pot")])]
    if kind == "shop_cafe":
        return [B("dark_oak_fence", north="false", south="false", east="false", west="false", waterlogged="false"), B("dark_oak_pressure_plate", powered="false")]
    return [B("spruce_planks")]


def mall_shop(x, x2, za, zb, wz, side, kind):
    """Магазин галереи: витрина, вход, вывеска; плотная выкладка — стеллажи вдоль стен и островные стойки с проходами,
    прилавок с продавцом у входа, 1–2 покупателя."""
    y = UG1F
    z1, z2 = min(za, zb), max(za, zb)
    inw = 'south' if side == 'n' else 'north'
    back_z = z1 if side == 'n' else z2
    front_z = z2 if side == 'n' else z1
    idz = 1 if side == 'n' else -1           # от задней стены к витрине
    pal = random.sample(COLORS, 5)
    dx_ = (x + x2) // 2
    # пол магазина своим материалом
    floor_m = random.choice(["oak_planks", "birch_planks", "dark_oak_planks", "polished_andesite", "smooth_quartz", "polished_diorite", "spruce_planks"])
    for xx in range(x + 1, x2):
        for zz in range(z1, z2 + 1): S.set(xx, y - 1, zz, B(floor_m))
    # стеллажи у задней и боковых стен (высота 3), кроме проёма
    for xx in range(x + 1, x2):
        st = shop_goods(kind, pal)
        for k, b in enumerate(st + st[1:]):
            if k < 3 and S.is_air(xx, y + k, back_z): S.set(xx, y + k, back_z, b)
    for zz in range(z1 + 1, z2):
        if abs(zz - front_z) <= 2: continue
        for xx in (x + 1, x2 - 1):
            st = shop_goods(kind, pal)
            for k, b in enumerate(st):
                if k < 3 and S.is_air(xx, y + k, zz): S.set(xx, y + k, zz, b)
    # островные стойки: ряды вдоль глубины через проход в 1 клетку
    if kind == "shop_cafe":
        for zz in range(z1 + 2, z2 - 2, 3):
            for xx in range(x + 3, x2 - 2, 3):
                t = shop_goods(kind, pal)
                if _free(xx, y, zz): S.set(xx, y, zz, t[0]); S.set(xx, y + 1, zz, t[1])
                for (cx, cz, f) in ((xx - 1, zz, 'east'), (xx + 1, zz, 'west')):
                    if _free(cx, y, cz): S.set(cx, y, cz, stairs_st("spruce", OPP[f]))
    else:
        # центральная двусторонняя горка во всю глубину; по бокам — проходы в 1 клетку до настенных стеллажей
        free_w = (x2 - 2) - (x + 2) + 1
        cols = [x + 3, x + 4] if free_w >= 4 else [x + 3] if free_w >= 3 else []
        for xx in cols:
            for zz in range(z1 + 1, z2):
                if abs(zz - front_z) <= 2 or (zz - z1) % 6 == 5: continue      # поперечный проход через каждые 5
                st = shop_goods(kind, pal)
                if _free(xx, y, zz):
                    for k, b in enumerate(st[:3] if kind == "shop_books" else st[:2]): S.set(xx, y + k, zz, b)
    # одежда — манекены у витрины
    if kind in ("shop_clothes", "shop_bags") and z2 - z1 >= 6:
        for xx in (x + 2, x2 - 2):
            zz = front_z - idz * 2
            mannequin(xx, y, zz, 'south' if side == 's' else 'north', random.choice(["2f4f6f", "8a3030", "303030", "c8b890", "506030"]))
    # прилавок с кассой у входа и продавец
    cz = front_z - idz * 2
    for xx in (x2 - 3, x2 - 2):
        if _free(xx, y, cz): S.set(xx, y, cz, B("dark_oak_planks")); S.set(xx, y + 1, cz, B("dark_oak_trapdoor", facing=inw, half="top", open="false", powered="false", waterlogged="false"))
    spawn(x2 - 2, y, cz - idz, "trader")
    if random.random() < 0.8: spawn(dx_, y, front_z - idz * 3, random.choice(["regular", "regular", "volunteer"]))
    if random.random() < 0.4: spawn(dx_ + 1, y, (z1 + z2) // 2, "regular")
    # вывеска над витриной (со стороны галереи)
    lab = LABEL2.get(kind)
    if lab:
        sx = dx_ + 2 if dx_ + 2 < x2 else dx_ - 1
        gz = wz - idz
        if S.is_air(sx, y + 3, gz): sign(sx, y + 3, gz, 'south' if side == 'n' else 'north', lab)
    STATS['mall_shops'] += 1


UG1F = 0   # задаётся из msite (пол галереи + 1)


# ============================ кафе «Пузата хата» ============================
def puzata_khata(x1, z1, x2, z2, y, entry_z):
    """Кафе в украинском стиле: побелённые стены с деревянными балками, рушники (вышитые полосы), глиняный посуд,
    подсолнухи, раздача-самообслуживание с подносами, длинные столы с лавами, вывеска."""
    S.fill(x1 - 1, y - 1, z1 - 1, x2 + 1, y + 4, z2 + 1, B("white_terracotta"))
    S.fill(x1, y, z1, x2, y + 3, z2, "#air")
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            S.set(x, y - 1, z, B("oak_planks") if (x + z) % 5 else B("stripped_oak_log", axis="x"))
            S.set(x, y + 4, z, B("stripped_oak_log", axis="z") if (x - x1) % 4 == 0 else B("white_terracotta"))
    # деревянные стойки-балки на стенах
    for x in range(x1, x2 + 1, 4):
        for z in (z1 - 1, z2 + 1): S.fill(x, y, z, x, y + 3, z, B("stripped_oak_log", axis="y"))
    # рушники: белые полотнища с красно-чёрным орнаментом на стенах (между балками)
    from deco import gbe
    RUSH = '{patterns:[{pattern:"minecraft:triangles_bottom",color:"red"},{pattern:"minecraft:triangles_top",color:"red"},' \
           '{pattern:"minecraft:rhombus",color:"black"},{pattern:"minecraft:border",color:"red"}]}'
    for z, f in ((z2, 'north'), (z1, 'south')):
        for x in range(x1 + 2, x2 - 1, 4):
            if S.is_air(x, y + 3, z) and S.is_air(x, y + 2, z) and not (z == z1 and x < x1 + 10):
                S.set(x, y + 3, z, B("white_wall_banner", facing=f)); gbe(x, y + 3, z, RUSH)
    for zz in range(z1 + 5, z2, 4):
        for x, f in ((x1, 'east'), (x2, 'west')):
            if S.is_air(x, y + 3, zz) and S.is_air(x, y + 2, zz):
                S.set(x, y + 3, zz, B("white_wall_banner", facing=f)); gbe(x, y + 3, zz, RUSH)
    # тын-«плетень» у входа: забор с соломой, горшки на кольях
    for x in range(x1 + 1, x1 + 10):
        if S.is_air(x, y, z2 - 1): S.set(x, y, z2 - 1, B("spruce_fence", north="false", south="false", east="true", west="true", waterlogged="false"))
        if x % 2 and S.is_air(x, y + 1, z2 - 1): S.set(x, y + 1, z2 - 1, random.choice([B("flower_pot"), B("potted_dandelion"), B("potted_poppy")]))
    # раздача
    for x in range(x1 + 1, x1 + 9):
        S.set(x, y, z1 + 1, B("smoker", facing="south", lit="true") if x % 3 == 0 else B("oak_planks"))
        S.set(x, y + 1, z1 + 1, B("oak_slab", type="bottom", waterlogged="false") if x % 3 else B("air") if False else B("decorated_pot", facing="south", cracked="false", waterlogged="false"))
        S.set(x, y, z1 + 3, B("spruce_trapdoor", facing="north", half="top", open="false", powered="false", waterlogged="false")) if x % 2 else None
        S.set(x, y + 3, z1 + 1, B("hay_block", axis="x")); S.set(x, y + 3, z1 + 2, B("hay_block", axis="x"))      # соломенный навес над раздачей
    spawn(x1 + 4, y, z1 + 2, "trader"); spawn(x1 + 7, y, z1 + 2, "volunteer")
    for k in range(3): spawn(x1 + 2 + k * 2, y, z1 + 4, "regular")
    # длинные столы с лавками
    for z in range(z1 + 6, z2 - 1, 4):
        for x in range(x1 + 3, x2 - 2):
            S.set(x, y, z, B("spruce_planks")); S.set(x, y, z - 1, stairs_st("oak", 'south')); S.set(x, y, z + 1, stairs_st("oak", 'north'))
            if (x - x1) % 3 == 0: S.set(x, y + 1, z, random.choice([B("flower_pot"), B("decorated_pot", facing="north", cracked="false", waterlogged="false"),
                                                                  B("candle", candles="2", lit="true", waterlogged="false"), B("potted_dandelion")]))
        if random.random() < 0.7: spawn(x1 + 4 + random.randint(0, 6), y, z - 1, "regular")
    # подсолнухи в кадках по углам, люстры-колёса
    for (x, z) in ((x2 - 1, z1 + 1), (x2 - 1, z2 - 1), (x1 + 1, z2 - 1)):
        S.set(x, y, z, B("rooted_dirt")); S.set(x, y + 1, z, B("sunflower", half="lower")); S.set(x, y + 2, z, B("sunflower", half="upper"))
    for x in range(x1 + 4, x2 - 2, 8):
        z = (z1 + z2) // 2
        S.set(x, y + 3, z, B("iron_chain", axis="y", waterlogged="false")); S.set(x, y + 2, z, lantern_st(True))
    # вход и вывеска
    ex = (x1 + x2) // 2
    S.fill(ex - 1, y, entry_z, ex + 1, y + 2, entry_z, "#air")
    gz = entry_z + (1 if entry_z == z2 + 1 else -1)
    sign(ex - 2, y + 2, gz, 'south' if gz > entry_z else 'north', ["ПУЗАТА", "ХАТА"])
    sign(ex + 2, y + 2, gz, 'south' if gz > entry_z else 'north', ["Смачно", "як вдома"])
    STATS['puzata'] = 1


# ============================ музыканты ============================
def musician(x, y, z, instrument="guitar", facing='south'):
    """Уличный музыкант: житель-музыкант, рядом нотный блок и футляр-«шляпа» для монет."""
    S.set(x, y - 1, z, B("note_block", instrument=instrument, note="12", powered="false")) if False else None
    if S.is_air(x + 1, y, z): S.set(x + 1, y, z, B("note_block", instrument=instrument, note="12", powered="false"))
    if S.is_air(x - 1, y, z): S.set(x - 1, y, z, B("brown_carpet"))
    spawn(x, y, z, "musician")
    STATS['musicians'] += 1
