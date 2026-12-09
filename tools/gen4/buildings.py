"""Здания ансамбля (ТЗ 8–11): Главпочтамт, Дом профсоюзов, гостиница «Украина», сталинские дома трёх типов, Октябрьский дворец."""
from core import *
from furniture import *
from arch import *

GH, FH = 7, 5          # сталинский 1 этаж и типовой (от пола до пола)


def y_levels(yg, gh, floors, fh):
    return [yg - 1, yg - 1 + gh] + [yg - 1 + gh + k * fh for k in range(1, floors + 1)]


def building_shell(x1, z1, x2, z2, yg, top):
    S.fill(x1, yg - 1, z1, x2, top + 6, z2, "#air")
    S.fill(x1, yg - 8, z1, x2, yg - 2, z2, "#fill_stone")


# ======================= Главпочтамт (послевоенный неоклассицизм) =======================
def post_office(x1, z1, x2, z2, yg=G):
    """Фасад на юг (к площади и Крещатику). Тяжёлый цоколь с рустовкой, колоссальный ордер на 2–4 этажах,
    угловая ротонда-портик со стороны площади, операционный зал двусветный."""
    S.bld = 'post'
    floors = 5
    yl = y_levels(yg, GH, floors, FH)
    top = yl[-1]
    building_shell(x1, z1, x2, z2, yg, top)
    F = Facade('south', z2, x1, x2)
    stalin_facade(F, yg, GH, floors, FH, PAL_PO, kind="A", shops=[None, ["ПОШТА"], None, ["ТЕЛЕГРАФ"], None, ["ПОСИЛКИ"]],
                  door_bays=(4,), balcony_floors=())
    # колоссальный ордер: полуколонны в 3 этажа поверх пилястр на центральной части
    cx = (x1 + x2) // 2
    yb = yg - 1 + GH
    for u in range(cx - 14, cx + 15, 5):
        for y in range(yb + 1, yb + 3 * FH):
            F.set(u, y, 2, B("quartz_pillar", axis="y"))
        F.set(u, yb + 3 * FH, 2, B("chiseled_quartz_block"))
        F.set(u, yb, 2, B("chiseled_quartz_block"))
    for u in range(cx - 15, cx + 16):
        F.stair(u, yb + 3 * FH + 1, 2, "quartz", 'in', 'top')
    for face, plane, a, b in (('west', x1, z1, z2), ('east', x2, z1, z2), ('north', z1, x1, x2)):
        side_facade(Facade(face, plane, a, b), yg, GH, floors, FH, PAL_PO)
    roof(x1, z1, x2, z2, top + 1, PAL_PO, 3)
    # интерьеры
    ix1, iz1, ix2, iz2 = x1 + 3, z1 + 3, x2 - 3, z2 - 3
    zc = iz1 + (iz2 - iz1) // 2 - 2
    sx = ix2 - 8
    W_ = sx - 2 - ix1
    hall_w = min(28, W_ - 10)
    res = {'s': [(ix1, ix1 + hall_w - 1)]}
    plan_floor(ix1, iz1, ix2, iz2, yl[0], yl[1], zc, 5, [("parcel", 10), ("office", 7), ("storage", 7), ("staff", W_ - 26)],
               [("post_hall", hall_w), ("office", W_ - hall_w - 1)], sx, wall="white_terracotta", corridor_floor="marble", double_doors=True,
               labels={"post_hall": ["ОПЕРАЦІЙНИЙ", "ЗАЛ"], "parcel": ["СОРТУВАННЯ", "ПОСИЛОК"]})
    # двусветный зал: снимаем перекрытие над ним
    hz1, hz2 = zc + 6, iz2
    S.fill(ix1, yl[1], hz1, ix1 + hall_w - 1, yl[1], hz2, "#air")
    S.fill(ix1, yl[1] + 1, hz1, ix1 + hall_w - 1, yl[2] - 1, hz2, "#air")
    for x in range(ix1 + 3, ix1 + hall_w - 3, 6):
        for z in range(hz1 + 2, hz2 - 1, 5): ceiling_light(x, yl[2], z)
        chandelier(x, yl[2], (hz1 + hz2) // 2, True)
    S.set(ix1 + hall_w // 2, yl[1] - 1, hz1, B("lectern", facing="south", has_book="false", powered="false")) if False else None
    plans = [
        ([("office", 8), ("office", 8), ("admin", 9), ("archive", W_ - 27)], [("office", W_)]),
        ([("archive", 9), ("archive", 9), ("office", 8), ("staff", W_ - 28)], [("office", 9), ("office", 9), ("admin", 9), ("office", W_ - 29)]),
        ([("office", 10), ("comms", 7), ("office", 9), ("staff", W_ - 28)], [("archive", 10), ("office", 9), ("office", 9), ("tech", W_ - 30)]),
        ([("dorm_neat", 10), ("dorm_neat", 10), ("office", W_ - 21)], [("office", 10), ("volunteers", 10), ("office", W_ - 21)]),
        ([("tech", 8), ("storage", 10), ("archive", W_ - 20)], [("tech", 10), ("storage", W_ - 11)]),
    ]
    for i, (n, s_) in enumerate(plans, start=1):
        plan_floor(ix1, iz1, ix2, iz2, yl[i], yl[i + 1], zc, 5, n, s_, sx, reserved=res if i == 1 else None,
                   corridor_floor="tile", labels={"comms": ["ВУЗОЛ", "ЗВ'ЯЗКУ"]})
    stair_core(sx, zc, yl)
    # угловая ротонда-портик со стороны площади (восточный угол)
    rx, rz = x2 + 3, z2 - 4
    for a in range(0, 360, 30):
        px = rx + int(round(5 * math.cos(math.radians(a)))); pz = rz + int(round(5 * math.sin(math.radians(a))))
        if px <= x2: continue
        S.fill(px, yg, pz, px, yg + 11, pz, B("quartz_pillar", axis="y"))
        S.set(px, yg - 1, pz, B("chiseled_quartz_block")); S.set(px, yg + 12, pz, B("chiseled_quartz_block"))
    for x in range(rx - 6, rx + 7):
        for z in range(rz - 6, rz + 7):
            d = math.hypot(x - rx, z - rz)
            if x <= x2: continue
            if d <= 6.4: S.set(x, yg + 13, z, B("smooth_quartz")); S.set(x, yg - 1, z, B("polished_diorite") if (x + z) % 2 else B("smooth_quartz"))
            if 5.4 <= d <= 6.4: S.set(x, yg + 14, z, wall_post("diorite") if (x + z) % 2 else slab_st("smooth_quartz"))
    for r_, yy in ((4.5, yg + 14), (3.2, yg + 15), (1.8, yg + 16)):
        for x in range(rx - 5, rx + 6):
            for z in range(rz - 5, rz + 6):
                if x > x2 and math.hypot(x - rx, z - rz) <= r_: S.set(x, yy, z, B("smooth_quartz") if r_ > 2 else B("gold_block"))
    sign(cx, yg + GH - 2, z2 + 1, 'south', ["ГОЛОВПОШТАМТ"], "dark_oak") if S.is_air(cx, yg + GH - 2, z2 + 1) else None
    # знак «нулевого километра» у входа
    S.fill(rx + 6, yg, rz - 8, rx + 6, yg + 4, rz - 8, B("polished_granite"))
    S.set(rx + 6, yg + 5, rz - 8, B("gold_block"))
    radiators_under_windows(F, yl)
    spawn(cx, yg, z2 - 6, "regular"); spawn(cx - 10, yg, z2 - 6, "regular")


# ======================= Сталинские дома (ТЗ 11) =======================
def stalin_A(x1, z1, x2, z2, face='south', yg=G, floors=6, shops=None, partial=False, label=None):
    """Тип A — парадный жилой дом: пилястры, балконы, магазины внизу."""
    S.bld = 'flat'
    yl = y_levels(yg, GH, floors, FH)
    top = yl[-1]
    building_shell(x1, z1, x2, z2, yg, top)
    plane = z2 if face == 'south' else z1
    F = Facade(face, plane, x1, x2)
    stalin_facade(F, yg, GH, floors, FH, PAL_A, kind="A", shops=shops or [["ГАСТРОНОМ"], ["КАВ'ЯРНЯ"], ["АПТЕКА"], ["КНИГИ"]],
                  door_bays=(2,), balcony_floors=(2, 4))
    back = 'north' if face == 'south' else 'south'
    for f2, plane2, a, b in (('west', x1, z1, z2), ('east', x2, z1, z2), (back, z1 if back == 'north' else z2, x1, x2)):
        side_facade(Facade(f2, plane2, a, b), yg, GH, floors, FH, PAL_A, every=5)
    roof(x1, z1, x2, z2, top + 1, PAL_A, 3)
    ix1, iz1, ix2, iz2 = x1 + 3, z1 + 3, x2 - 3, z2 - 3
    zc = iz1 + (iz2 - iz1) // 2 - 1
    sx = ix2 - 8
    W_ = sx - 2 - ix1
    front_side_is_south = face == 'south'
    shops_k = ["shop_food", "shop_cafe", "shop_pharm", "shop_books", "shop_hardware", "shop_kiosk"]
    random.shuffle(shops_k)
    nshop = max(1, W_ // 9)
    shoplist = [(shops_k[i % len(shops_k)], W_ // nshop - 1) for i in range(nshop)]
    backlist = [("storage", W_ // 2 - 1), ("staff", W_ // 2 - 1)]
    g_n, g_s = (backlist, shoplist) if front_side_is_south else (shoplist, backlist)
    plan_floor(ix1, iz1, ix2, iz2, yl[0], yl[1], zc, 3, g_n, g_s, sx, runner="gray")
    for i in range(1, floors + 1):
        nap = max(1, W_ // 12)
        lst = [("apartment", W_ // nap - 1) for _ in range(nap)]
        lst2 = [("apartment", W_ // nap - 1) for _ in range(nap)]
        plan_floor(ix1, iz1, ix2, iz2, yl[i], yl[i + 1], zc, 3, lst, lst2, sx, runner="red")
    stair_core(sx, zc, yl, lane_w=1)
    radiators_under_windows(F, yl)
    if label:
        x, y, z = F.xyz((x1 + x2) // 2, yg + GH - 2, 1)
        sign(x, y, z, F.out, label, "dark_oak") if S.is_air(x, y, z) else None
    return top


def stalin_B(x1, z1, x2, z2, face='south', yg=G, floors=6, tower_end='east'):
    """Тип B — угловой дом с башней: угловой объём выше на 10–18 блоков, лоджии, бельведер с колоннами и
    небольшим завершением (не средневековый шпиль)."""
    S.bld = 'flat'
    top = stalin_A(x1, z1, x2, z2, face, yg, floors, shops=[["ТКАНИНИ"], ["ГОДИННИКИ"], ["ГАСТРОНОМ"], ["АПТЕКА"]])
    plane = z2 if face == 'south' else z1
    tw = 12
    tx1, tx2 = (x2 - tw + 1, x2) if tower_end == 'east' else (x1, x1 + tw - 1)
    tz1, tz2 = (plane - tw + 1, plane) if face == 'south' else (plane, plane + tw - 1)
    # угловой объём: ещё 2 этажа над карнизом основного
    ext = 2
    for y in range(top + 1, top + 1 + ext * FH):
        for x in range(tx1, tx2 + 1):
            for z in range(tz1, tz2 + 1):
                edge = x in (tx1, tx2) or z in (tz1, tz2)
                if not edge:
                    S.set(x, y, z, "#air"); continue
                k = (y - top - 1) % FH
                win = k in (1, 2, 3) and ((x - tx1) % 3 == 1 or (z - tz1) % 3 == 1) and not (x in (tx1, tx2) and z in (tz1, tz2))
                S.set(x, y, z, pane(None, 'x' if z in (tz1, tz2) else 'z') if win else B("smooth_sandstone") if k else B("smooth_quartz"))
    yt = top + 1 + ext * FH
    S.fill(tx1 - 1, yt, tz1 - 1, tx2 + 1, yt, tz2 + 1, B("smooth_quartz"))
    for x in range(tx1 - 1, tx2 + 2):
        for z in (tz1 - 1, tz2 + 1):
            S.set(x, yt - 1, z, stairs_st("smooth_quartz", 'south' if z == tz1 - 1 else 'north', 'top'))
    # бельведер: колоннада 8×8, барабан, купол, навершие
    bx, bz = (tx1 + tx2) // 2, (tz1 + tz2) // 2
    for x in range(bx - 4, bx + 5):
        for z in range(bz - 4, bz + 5):
            if (x in (bx - 4, bx + 4) or z in (bz - 4, bz + 4)) and (x + z) % 2 == 0:
                S.fill(x, yt + 1, z, x, yt + 5, z, B("quartz_pillar", axis="y"))
    S.fill(bx - 4, yt + 6, bz - 4, bx + 4, yt + 6, bz + 4, B("smooth_quartz"))
    S.fill(bx - 2, yt + 7, bz - 2, bx + 2, yt + 9, bz + 2, B("smooth_sandstone"))
    for x in range(bx - 2, bx + 3):
        for z in range(bz - 2, bz + 3):
            if (x + z) % 2 == 0 and (x in (bx - 2, bx + 2) or z in (bz - 2, bz + 2)): S.set(x, yt + 8, z, pane(None, 'x' if z in (bz - 2, bz + 2) else 'z'))
    S.fill(bx - 1, yt + 10, bz - 1, bx + 1, yt + 10, bz + 1, B("cut_sandstone"))
    S.set(bx, yt + 11, bz, B("chiseled_sandstone")); S.set(bx, yt + 12, bz, wall_post("sandstone")); S.set(bx, yt + 13, bz, B("gold_block"))
    for x, z in ((bx, bz),):
        S.set(x, yt + 1, z, B("lantern", hanging="false", waterlogged="false"))
    return top


def stalin_C(x1, z1, x2, z2, face='south', yg=G, floors=5, end_wall=None):
    """Тип C — торговый и административный корпус: крупные витрины, частые окна, пояса на каждом этаже."""
    S.bld = 'flat'
    yl = y_levels(yg, GH, floors, FH)
    top = yl[-1]
    building_shell(x1, z1, x2, z2, yg, top)
    plane = z2 if face == 'south' else z1
    F = Facade(face, plane, x1, x2)
    stalin_facade(F, yg, GH, floors, FH, PAL_C, kind="C", shops=[["ГОСПТОВАРИ"], ["ВЗУТТЯ"], ["ОДЯГ"], ["КАВ'ЯРНЯ"]], door_bays=(1,))
    back = 'north' if face == 'south' else 'south'
    for f2, plane2, a, b in (('west', x1, z1, z2), ('east', x2, z1, z2), (back, z1 if back == 'north' else z2, x1, x2)):
        side_facade(Facade(f2, plane2, a, b), yg, GH, floors, FH, PAL_C, every=4)
    S.fill(x1, top + 1, z1, x2, top + 1, z2, B("smooth_stone"))
    for x in range(x1, x2 + 1):
        S.set(x, top + 2, z1, wall_run("sandstone", 'x')); S.set(x, top + 2, z2, wall_run("sandstone", 'x'))
    ix1, iz1, ix2, iz2 = x1 + 3, z1 + 3, x2 - 3, z2 - 3
    zc = iz1 + (iz2 - iz1) // 2 - 1
    sx = ix2 - 8
    W_ = sx - 2 - ix1
    sh = [("shop_shoes", W_ // 2 - 1), ("shop_clothes", W_ // 2 - 1)]
    bk = [("storage", W_)]
    plan_floor(ix1, iz1, ix2, iz2, yl[0], yl[1], zc, 3, bk if face == 'south' else sh, sh if face == 'south' else bk, sx, runner="gray")
    for i in range(1, floors + 1):
        lst = [("office", W_ // 2 - 1), ("admin", W_ // 2 - 1)] if i < 3 else [("apartment", W_)]
        plan_floor(ix1, iz1, ix2, iz2, yl[i], yl[i + 1], zc, 3, lst, lst, sx, runner="green")
    stair_core(sx, zc, yl, lane_w=1)
    radiators_under_windows(F, yl)
    return top


# ======================= Дом профсоюзов (позднесоветский модернизм) =======================
def trade_unions(x1, z1, x2, z2, yg=G):
    """Регулярная сетка окон (модуль 3–4), вертикальные простенки и тонкие пояса, утопленный вход с козырьком,
    плоская кровля, угловая часть с часами/экраном. Этажи по ТЗ 8.3–8.8 (реконструкция категории C)."""
    S.bld = 'tu'
    floors = 8
    fh = 5
    yl = [yg - 1 + k * fh for k in range(floors + 1)]
    top = yl[-1]
    building_shell(x1, z1, x2, z2, yg, top)
    for face, plane, a, b in (('south', z2, x1, x2), ('north', z1, x1, x2), ('west', x1, z1, z2), ('east', x2, z1, z2)):
        F = Facade(face, plane, a, b)
        for u in range(a, b + 1):
            fin = (u - a) % 4 == 0
            for y in range(yg - 1, top + 1):
                yy = (y - (yg - 1)) % fh
                ground = y < yg + 4
                if ground and face == 'south':
                    F.set(u, y, 0, "#air"); F.set(u, y, -1, "#air")
                    if y == yg - 1: F.set(u, y, -2, B("polished_andesite"))
                    else: F.set(u, y, -2, B("light_gray_concrete") if fin else F.pane("light_gray"))
                    if fin and (u - a) % 8 == 0: F.set(u, y, 0, B("light_gray_concrete"))           # колонны первого этажа
                    continue
                if fin:
                    F.set(u, y, 0, B("light_gray_concrete")); F.set(u, y, 1, B("light_gray_concrete") if (u - a) % 8 == 0 else B("smooth_stone"))
                    F.set(u, y, -1, B("light_gray_concrete"))
                else:
                    if yy == 0:
                        F.set(u, y, 0, B("smooth_stone")); F.set(u, y, 1, slab_st("smooth_stone", "top"))
                    elif yy in (1, 2, 3):
                        F.set(u, y, 0, "#air"); F.set(u, y, -1, F.pane("gray"))
                    else:
                        F.set(u, y, 0, B("gray_terracotta"))
                    F.set(u, y, -1, F.pane("gray") if yy in (1, 2, 3) else B("light_gray_concrete"))
            F.set(u, top + 1, 0, B("light_gray_concrete")); F.set(u, top + 2, 0, slab_st("smooth_stone"))
        if face == 'south':
            for u in range(a + 18, a + 34):
                for d in range(-1, 5): F.set(u, yg + 4, d, slab_st("smooth_stone", "top"))
            for u in range(a + 20, a + 32, 3):
                x, y, z = F.xyz(u, yg, -2)
                double_door(x, y, z, 'south', "dark_oak", 'x')
                for k in range(2, 4): S.set(x, y + k, z, pane("light_gray", 'x')); S.set(x + 1, y + k, z, pane("light_gray", 'x'))
            for u in range(a, b + 1):
                F.set(u, yg - 1, 0, B("polished_andesite")); F.set(u, yg - 1, -1, B("polished_andesite"))
    S.fill(x1 + 1, top + 1, z1 + 1, x2 - 1, top + 1, z2 - 1, B("gray_concrete"))
    # кровля: вентшахты, парапет, снег
    for vx in range(x1 + 6, x2 - 4, 12):
        S.fill(vx, top + 2, z1 + 6, vx + 2, top + 4, z1 + 8, B("light_gray_concrete"))
        S.fill(vx, top + 5, z1 + 6, vx + 2, top + 5, z1 + 8, slab_st("smooth_stone"))
    for x in range(x1 + 1, x2):
        for z in range(z1 + 1, z2):
            if noise2(x, z, 7) > 0.45 and S.is_air(x, top + 2, z): S.set(x, top + 2, z, snow_st(1 + int(noise2(x, z, 9) * 4)))
    # угловая часть с часами и большим экраном (над юго-восточным углом, лицом к площади)
    ex1, ex2 = x2 - 14, x2
    S.fill(ex1, top + 1, z2 - 3, ex2, top + 10, z2 - 1, B("light_gray_concrete"))
    S.fill(ex1 + 1, top + 2, z2, ex2 - 1, top + 9, z2, B("black_concrete"))
    S.fill(ex1 + 2, top + 3, z2, ex2 - 2, top + 8, z2, B("cyan_stained_glass"))
    S.fill(ex1 + 5, top + 4, z2, ex2 - 5, top + 7, z2, B("light_blue_stained_glass"))
    S.fill(x2 - 1, top + 11, z2 - 8, x2 - 1, top + 15, z2 - 4, B("white_concrete"))        # циферблат на торце
    S.set(x2 - 1, top + 13, z2 - 6, B("black_concrete")); S.fill(x2 - 1, top + 13, z2 - 5, x2 - 1, top + 13, z2 - 4, B("black_concrete"))
    S.fill(x2 - 1, top + 14, z2 - 6, x2 - 1, top + 15, z2 - 6, B("black_concrete"))
    S.fill(x2 - 6, top + 11, z2 - 9, x2, top + 16, z2 - 3, B("light_gray_concrete")) if False else None
    flag_ua(x1 + 10, yg + 12, z2 + 2, 12, 8)
    flag_pole(x1 + 4, z2 - 4, top + 2, 8, 'ua')
    # интерьеры по этажам
    ix1, iz1, ix2, iz2 = x1 + 2, z1 + 2, x2 - 2, z2 - 3
    zc = iz1 + (iz2 - iz1) // 2 - 2
    sx = ix2 - 6
    W_ = sx - 2 - ix1
    plans = [
        # 1: приём и распределение помощи
        ([("aid_intake", 10), ("clothes_sorting", 11), ("supplies", 9), ("wc", W_ - 33)],
         [("reception", 14), ("info", 7), ("volunteers", 8), ("storage", W_ - 32)]),
        # 2: кухня и столовая
        ([("kitchen", 16), ("kitchen_cold", 8), ("food_store", 8), ("wc", W_ - 35)],
         [("dining", 19), ("staff", 7), ("food_store", W_ - 29)]),
        # 3: пресс-центр и координация
        ([("press_hall", 15), ("journalists", 10), ("comms", W_ - 28)],
         [("meeting", 9), ("admin", 9), ("archive", 7), ("office", W_ - 28)]),
        # 4: медицинский пункт
        ([("med_reception", 8), ("med_exam", 7), ("med_dressing", 9), ("med_store", W_ - 27)],
         [("med_ward", 13), ("med_staff", 7), ("med_ward", W_ - 23)]),
        # 5–6: ночлег (разные комнаты)
        ([("dorm_crowded", 8), ("dorm_neat", 10), ("dorm_crowded", 13), ("dorm_neat", W_ - 34)],
         [("dorm_neat", 7), ("dorm_crowded", 12), ("dorm_crowded", 9), ("dorm_neat", W_ - 31)]),
        ([("dorm_neat", 12), ("dorm_crowded", 9), ("dorm_crowded", W_ - 23)],
         [("dorm_crowded", 10), ("dorm_neat", 8), ("dorm_crowded", W_ - 21)]),
        # 7: администрация
        ([("admin", 9), ("office", 9), ("archive", W_ - 20)], [("office", 9), ("staff", 8), ("admin", W_ - 19)]),
        # 8: техника
        ([("tech", 12), ("vent", W_ - 13)], [("storage", 12), ("tech", W_ - 13)]),
    ]
    labels = {"reception": ["ВЕСТИБЮЛЬ", "Інформація"], "aid_intake": ["ГУМАНІТАРНА", "ДОПОМОГА"], "clothes_sorting": ["ТЕПЛИЙ", "ОДЯГ"],
              "kitchen": ["КУХНЯ"], "dining": ["ЇДАЛЬНЯ", "Чай"], "press_hall": ["ПРЕСЦЕНТР"], "meeting": ["ПЕРЕГОВОРНА"],
              "med_reception": ["МЕДПУНКТ"], "dorm_crowded": ["НОЧІВЛЯ"], "dorm_neat": ["НОЧІВЛЯ"], "volunteers": ["ВОЛОНТЕРИ"],
              "comms": ["ЗВ'ЯЗОК"], "info": ["ІНФОЦЕНТР"]}
    for i, (n, s_) in enumerate(plans):
        plan_floor(ix1, iz1, ix2, iz2, yl[i], yl[i + 1], zc, 5, n, s_, sx, wall="white_concrete", corridor_floor="linoleum" if i else "granite",
                   runner="gray" if i else "red", double_doors=i in (0, 1, 2, 3), labels=labels, ceiling_cornice=False)
    stair_core(sx, zc, yl, lane_w=2)
    # вход: тамбур от витража до вестибюля
    radiators_under_windows(Facade('north', z1, x1, x2), yl, -2)
    sign(x1 + 26, yg + 3, z2 + 1, 'south', ["БУДИНОК", "ПРОФСПІЛОК"], "dark_oak") if not S.is_air(x1 + 26, yg + 3, z2) else None
    for i in range(4): spawn(x1 + 22 + i * 3, yg, z2 + 3, random.choice(["regular", "volunteer"]))
    return top


# ======================= Гостиница «Украина» =======================
def hotel(x1, z1, x2, z2, yg):
    """Симметричный фасад на север (к площади), массивный низ, центральный высотный объём выше крыльев,
    ступенчатые переходы высот, вертикальный ритм окон. Без высокого шпиля."""
    S.bld = 'hotel'
    wing_floors, mid_floors = 7, 11
    fh = 5
    yl_w = y_levels(yg, GH, wing_floors, fh)
    yl_m = y_levels(yg, GH, mid_floors, fh)
    top_w, top_m = yl_w[-1], yl_m[-1]
    building_shell(x1, z1, x2, z2, yg, top_m)
    cx = (x1 + x2) // 2
    mw = 11                          # полуширина центральной части
    mx1, mx2 = cx - mw, cx + mw
    # крылья и центр — отдельными фасадами
    for (a, b, fl, top) in ((x1, mx1 - 1, wing_floors, top_w), (mx2 + 1, x2, wing_floors, top_w), (mx1, mx2, mid_floors, top_m)):
        F = Facade('north', z1, a, b)
        stalin_facade(F, yg, GH, fl, fh, PAL_HOTEL, kind="A", shops=[None, None, ["ГОТЕЛЬ", "«УКРАЇНА»"], None] if a == mx1 else None,
                      door_bays=(1, 2) if a == mx1 else (), balcony_floors=(2,) if a != mx1 else (2, 6))
        side_facade(Facade('south', z2, a, b), yg, GH, fl, fh, PAL_HOTEL, every=4, top=top)
    side_facade(Facade('west', x1, z1, z2), yg, GH, wing_floors, fh, PAL_HOTEL)
    side_facade(Facade('east', x2, z1, z2), yg, GH, wing_floors, fh, PAL_HOTEL)
    # боковые стены центральной части над крыльями
    for x in (mx1, mx2):
        F = Facade('west' if x == mx1 else 'east', x, z1, z2)
        for u in range(z1, z2 + 1):
            for y in range(top_w + 1, top_m + 1):
                F.set(u, y, 0, B("smooth_sandstone")); F.set(u, y, -1, B("smooth_sandstone"))
        for f in range(wing_floors + 1, mid_floors + 1):
            yF = yg - 1 + GH + (f - 1) * fh
            for u in range(z1 + 3, z2 - 2, 4):
                for k in (1, 2, 3):
                    F.set(u, yF + k, 0, "#air"); F.set(u, yF + k, -1, F.pane())
                F.set(u, yF, 1, slab_st("smooth_quartz", "top"))
    S.fill(x1, top_w + 1, z1, mx1 - 1, top_w + 1, z2, B("smooth_stone"))
    S.fill(mx2 + 1, top_w + 1, z1, x2, top_w + 1, z2, B("smooth_stone"))
    S.fill(mx1, top_m + 1, z1, mx2, top_m + 1, z2, B("smooth_stone"))
    # ступенчатое завершение центра: два уступа и аттик с флагштоком (без шпиля)
    for k, (dw, dh) in enumerate(((3, 5), (6, 4))):
        yb = top_m + 2 + sum(h for _, h in ((3, 5), (6, 4))[:k])
        for y in range(yb, yb + dh):
            for x in range(mx1 + dw, mx2 - dw + 1):
                for z in range(z1 + 2 + dw, z1 + 14 - dw):
                    if x in (mx1 + dw, mx2 - dw) or z in (z1 + 2 + dw, z1 + 13 - dw):
                        win = (y - yb) in (1, 2) and (x + z) % 3 == 0
                        S.set(x, y, z, pane(None, 'x') if win else B("smooth_sandstone"))
        for x in range(mx1 + dw - 1, mx2 - dw + 2):
            S.set(x, yb + dh, z1 + 1 + dw, stairs_st("smooth_quartz", 'south', 'top'))
        S.fill(mx1 + dw, yb + dh, z1 + 2 + dw, mx2 - dw, yb + dh, z1 + 13 - dw, B("smooth_quartz"))
    flag_pole(cx, z1 + 8, top_m + 12, 6, 'ua')
    snow_roof = [(x1, z1, mx1 - 1, z2, top_w + 2), (mx2 + 1, z1, x2, z2, top_w + 2), (mx1, z1, mx2, z2, top_m + 2)]
    for (a, b_, c, d, yy) in snow_roof:
        for x in range(a + 1, c):
            for z in range(b_ + 1, d):
                if noise2(x, z, 11) > 0.4 and S.is_air(x, yy, z): S.set(x, yy, z, snow_st(1 + int(noise2(x, z, 2) * 3)))
    # интерьеры: коридор 3, номера 4 видов; 1 этаж — вестибюль; 2 — ресторан, банкет, кухня, переговорная, медпомощь, пресс-зона
    ix1, iz1, ix2, iz2 = x1 + 3, z1 + 3, x2 - 3, z2 - 3
    zc = iz1 + (iz2 - iz1) // 2 - 1
    sx = mx2 - 2
    W_ = sx - 2 - ix1
    plan_floor(ix1, iz1, ix2, iz2, yl_w[0], yl_w[1], zc, 3,
               [("hotel_lobby", 22), ("office", 8), ("wc", W_ - 32)], [("restaurant", 16), ("kitchen", 10), ("storage", W_ - 28)], sx,
               corridor_floor="granite", double_doors=True, labels={"hotel_lobby": ["РЕЦЕПЦІЯ"], "restaurant": ["РЕСТОРАН"]})
    plan_floor(ix1, iz1, ix2, iz2, yl_w[1], yl_w[2], zc, 3,
               [("banquet", 19), ("meeting", 8), ("journalists", W_ - 29)], [("med_exam", 8), ("med_ward", 10), ("restaurant", W_ - 20)], sx,
               corridor_floor="tile", double_doors=True, labels={"journalists": ["ПРЕСА"], "med_exam": ["ПЕРША", "ДОПОМОГА"], "banquet": ["БАНКЕТНА", "ЗАЛА"]})
    kinds = ["hotel_std", "hotel_double", "hotel_suite", "hotel_journalist", "hotel_std", "hotel_double"]
    widths = {"hotel_std": 6, "hotel_double": 7, "hotel_suite": 9, "hotel_journalist": 7}
    for i in range(2, mid_floors + 1):
        def row(seed):
            random.seed(seed)
            lst, used = [], 0
            while used < W_ - 6:
                k = random.choice(kinds if random.random() < 0.85 else ["hotel_std"])
                if k == "hotel_journalist" and random.random() < 0.6: k = "hotel_std"
                w = widths[k]
                if used + w + 1 > W_: break
                lst.append((k, w)); used += w + 1
            return lst
        n, s_ = row(1000 + i), row(2000 + i)
        if i > wing_floors:
            # выше крыльев — только центральная часть
            plan_floor(mx1 + 3, iz1, mx2 - 3, iz2, yl_m[i], yl_m[i + 1], zc, 3, [("hotel_std", 6), ("hotel_double", 7)],
                       [("hotel_suite", 9), ("hotel_std", 6)], sx - 0 if sx < mx2 - 3 else mx2 - 9, runner="red")
        else:
            plan_floor(ix1, iz1, ix2, iz2, yl_w[i], yl_w[i + 1], zc, 3, n, s_, sx, runner="red")
    random.seed(77)
    stair_core(sx, zc, yl_m, lane_w=1)
    return top_m


# ======================= Октябрьский дворец (частичный объём на склоне) =======================
def october_palace(x1, z1, x2, z2, yg):
    """Классицистический дворец на возвышенности: колоннада, широкая лестница; построен частичным объёмом."""
    S.bld = None
    h = 16
    S.fill(x1, yg - 1, z1, x2, yg + h + 4, z2, "#air")
    S.fill(x1, yg - 6, z1, x2, yg - 2, z2, "#fill_stone")
    S.fill(x1, yg - 1, z1, x2, yg - 1, z2, B("polished_andesite"))
    for x in range(x1, x2 + 1):
        for z in range(z1 + 4, z2 + 1):
            for y in range(yg, yg + h):
                if x in (x1, x2) or z in (z1 + 4, z2):
                    S.set(x, y, z, B("white_concrete") if (y - yg) % 5 else B("smooth_quartz"))
    for x in range(x1 + 2, x2 - 1, 3):                      # колоннада по фасаду (на север)
        S.fill(x, yg, z1 + 1, x, yg + h - 2, z1 + 1, B("quartz_pillar", axis="y"))
        S.set(x, yg + h - 1, z1 + 1, B("chiseled_quartz_block"))
        for y in range(yg + 2, yg + h - 2):
            if (y - yg) % 4 in (1, 2): S.set(x + 1, y, z1 + 4, pane(None, 'x'))
    S.fill(x1, yg + h, z1, x2, yg + h, z2, B("smooth_quartz"))
    for x in range(x1, x2 + 1):
        S.set(x, yg + h, z1 - 1, stairs_st("smooth_quartz", 'south', 'top'))
        S.set(x, yg + h + 1, z1, wall_run("diorite", 'x') if x % 3 else wall_post("diorite"))
    S.fill(x1 + 6, yg + h + 1, z1 + 8, x2 - 6, yg + h + 3, z2 - 4, B("white_concrete"))
    double_door((x1 + x2) // 2, yg, z1 + 4, 'north', "dark_oak", 'x')
    for k in range(4):
        S.fill(x1 + 4, yg - 1 - k, z1 - 1 - k, x2 - 4, yg - 1 - k, z1 - 1 - k, stairs_st("polished_andesite", 'south'))
    # внутри — фойе
    S.fill(x1 + 1, yg, z1 + 5, x2 - 1, yg + h - 1, z2 - 1, "#air")
    parquet(x1 + 1, z1 + 5, x2 - 1, z2 - 1, yg - 1, "marble")
    for x in range(x1 + 4, x2 - 3, 6):
        chandelier(x, yg + h, (z1 + z2) // 2 + 2, True)
        S.fill(x, yg, z1 + 7, x, yg + h - 1, z1 + 7, B("quartz_pillar", axis="y"))
    coat_rack(x1 + 3, yg, z2 - 2, 'x', 6)
    bench(x1 + 2, yg, z1 + 10, 'x', 4)
    # Жовтневий палац у дні протесту: ночліг у фойє (ряди ліжок уздовж стін), роздача їжі, склад речей
    for z in range(z1 + 12, z2 - 3, 2):
        for (hx, f) in ((x1 + 2, 'west'), (x2 - 2, 'east')):
            if S.is_air(hx, yg, z) and S.is_air(hx + (1 if f == 'west' else -1), yg, z):
                bed(hx, yg, z, f, random.choice(["gray", "blue", "green", "brown", "light_gray"]))
                if random.random() < 0.35: spawn(hx + (2 if f == 'west' else -2), yg, z, "regular")
    mx = (x1 + x2) // 2
    dining_table(mx - 3, yg, z2 - 6, 6, 'x')
    for k in range(4): spawn(mx - 2 + k, yg, z2 - 8, random.choice(["regular", "volunteer"]))
    for x in range(mx - 6, mx + 7, 3):
        if S.is_air(x, yg, z1 + 10): barrel(x, yg, z1 + 10)
    sign(mx, yg + 2, z1 + 5, 'south', ["ЖОВТНЕВИЙ", "ПАЛАЦ", "ночліг", "для всіх"])


def gap_infill(xa, xb, z1, z2, yg, street='south'):
    """Вставка между соседними домами (xa..xb): сплошной фронт улицы вместо щели. Высота — по более низкому соседу,
    окна по этажам, карниз; на первом этаже — арка-подворотня во двор."""
    def top_at(x, z):
        for y in range(H - 1, yg, -1):
            if S.solid(x, y, z): return y
        return yg
    zm = (z1 + z2) // 2
    top = min(top_at(xa - 1, zm), top_at(xb + 1, zm)) - 2
    zf = z2 if street == 'south' else z1           # плоскость уличного фасада
    zb = z1 if street == 'south' else z2
    out = 1 if street == 'south' else -1
    wall_b = S.get(xa - 1, yg + 6, zf) or "minecraft:smooth_sandstone"
    if not S.solid(xa - 1, yg + 6, zf): wall_b = B("smooth_sandstone")
    base_b = B("polished_granite")
    for x in range(xa, xb + 1):
        for z in range(z1, z2 + 1):
            for y in range(yg - 1, top + 1):
                S.set(x, y, z, base_b if y < yg + 4 and z in (zf, zb) else wall_b if z in (zf, zb) or x in (xa, xb) else B("stone_bricks"))
            S.set(x, top + 1, z, slab_st("smooth_stone"))
    # подворотня: арка 3×4 насквозь
    xm = (xa + xb) // 2
    aw = [x for x in (xm - 1, xm, xm + 1) if xa <= x <= xb]
    for x in aw:
        for z in range(z1, z2 + 1):
            for y in range(yg, yg + 4): S.set(x, y, z, "#air")
            S.set(x, yg - 1, z, B("cobblestone") if (x + z) % 3 else B("andesite"))
    for z in (zf, zb):
        for x in aw: S.set(x, yg + 4, z, stairs_st("polished_granite", "south" if z == zf and street == 'north' else "north" if z == zf else "south", "top"))
    for z in range(z1 + 2, z2 - 1, 6):
        S.set(xm, yg + 3, z, lantern_st(True))
    for z in (zf, zb):                               # кованая решётка-ворота на въезде (открытая створка сбоку)
        x0 = aw[0]
        S.set(x0, yg, z, B("iron_bars", east="true", west="true", north="false", south="false", waterlogged="false"))
        S.set(x0, yg + 1, z, B("iron_bars", east="true", west="true", north="false", south="false", waterlogged="false"))
    # окна по этажам на фасадах
    for z in (zf, zb):
        d = out if z == zf else -out
        for y in range(yg + 6, top - 1, 4):
            for x in range(xa + (1 if xb - xa >= 3 else 0), xb + (0 if xb - xa >= 3 else 1)):
                if xb - xa >= 3 and x in (xa, xb): continue
                S.set(x, y, z, B("glass_pane", east="true", west="true", north="false", south="false", waterlogged="false"))
                S.set(x, y + 1, z, B("glass_pane", east="true", west="true", north="false", south="false", waterlogged="false"))
                if S.is_air(x, y - 1, z + d): S.set(x, y - 1, z + d, slab_st("smooth_quartz", "top"))
        for x in range(xa - 1, xb + 2):              # карниз
            if S.is_air(x, top, z + d): S.set(x, top, z + d, stairs_st("smooth_quartz", "south" if d < 0 else "north", "top"))
    STATS_B['infills'] = STATS_B.get('infills', 0) + 1


STATS_B = {}
