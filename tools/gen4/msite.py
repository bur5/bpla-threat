"""Генплан, рельеф, улицы, площадь, памятники, «Глобус», подземные пространства, благоустройство (ТЗ 5, 6, 12–14, 17–21)."""
from core import *
from furniture import *
from arch import *

# ---------- генплан (x — вдоль Крещатика, z — поперёк) ----------
CORE = (BELT, BELT, W - 1 - BELT, D - 1 - BELT)            # x1, z1, x2, z2
SW_N1, ROAD1, ROAD2, SW_S2 = 84, 92, 117, 125              # тротуар север | проезжая часть | тротуар юг
HTOP = np.full((W, D), G - 1, dtype=np.int32)              # верх твёрдой поверхности (по нему ходят на +1)
ZONE = np.zeros((W, D), dtype=np.uint8)                    # 0 — прочее, 1 — дорога, 2 — тротуар, 3 — активная площадь, 4 — малолюдное, 5 — склон/газон

TERR_N = (110, 226, 16, 40)                                # терраса за северо-западной частью площади (G+3)
PLAT = (66, 230, 156, 200)                                 # приподнятая площадка монумента (G+4)
HILL_Z = 206                                               # откуда начинается верх холма (гостиница)
HOTEL_Y = G + 14
HOTEL = (160, 206, 219, 237)
HOTEL_CX = (HOTEL[0] + HOTEL[2]) // 2
INST = (232, 247)                                          # Институтская по x


def lerp(a, b, t):
    return a + (b - a) * t


def terrain_height(x, z):
    """Проектная высота верха поверхности (как в ТЗ 5.4: подъём к монументу и гостинице, Институтская вверх)."""
    if z <= SW_S2: return G - 1 if ROAD1 > z or z > ROAD2 else G - 2      # дорога на 1 ниже тротуаров
    # южная половина
    if INST[0] <= x <= INST[1]:
        t = (z - SW_S2) / (CORE[3] - SW_S2)
        return int(round(lerp(G - 1, HOTEL_Y - 1, min(1, max(0, t)) ** 0.9)))
    if x > INST[1]:
        t = min(1, max(0, (z - 132) / 55))
        return int(round(lerp(G - 1, G + 12, t * t * (3 - 2 * t))))
    if x < PLAT[0]:
        t = min(1, max(0, (z - 160) / 60))
        return int(round(lerp(G - 1, G + 8, t)))
    if z < 150: return G - 1
    if z < 156: return G - 1 + (z - 150)                  # парадные ступени: 6 ступеней до G+4
    # подъём к гостинице: две террасы с подпорными стенками и парадная лестница по оси (без земляных обрывов)
    band = HOTEL_CX - 13 <= x <= HOTEL_CX + 13
    if band:
        if z < 195: return G + 4
        if z < 199: return G + 4 + (z - 194)          # первый марш: 4 ступени
        if z < 200: return G + 8                       # площадка
        if z < 205: return G + 8 + (z - 199)          # второй марш: 5 ступеней
        return HOTEL_Y - 1                             # площадка перед гостиницей
    if z < 200: return G + 4
    if z < HILL_Z: return G + 8
    return HOTEL_Y - 1


def terrace_north(x, z):
    return TERR_N[0] <= x <= TERR_N[1] and z <= TERR_N[3]


def build_terrain():
    x1, z1, x2, z2 = CORE
    for x in range(W):
        for z in range(D):
            core = x1 <= x <= x2 and z1 <= z <= z2
            if not core:
                dx = max(x1 - x, 0, x - x2); dz = max(z1 - z, 0, z - z2)
                S.belt[x, z] = min(255, max(dx, dz))
                continue
            h = terrain_height(x, z)
            if terrace_north(x, z): h = G + 2 if z > TERR_N[3] - 4 else G + 2
            HTOP[x, z] = h
            S.g[x, 0:max(0, h - 4), z] = S.idx("#fill_stone")
            S.g[x, max(0, h - 4):h, z] = S.idx("#fill_dirt")
            S.g[x, h + 1:H, z] = S.idx("#air")
            # зоны для снега
            if ROAD1 <= z <= ROAD2: ZONE[x, z] = 1
            elif SW_N1 <= z <= SW_S2: ZONE[x, z] = 2
            elif INST[0] <= x <= INST[1] and z > SW_S2: ZONE[x, z] = 1
            elif 104 <= x <= 228 and 40 <= z < SW_N1: ZONE[x, z] = 3                       # северо-западная часть площади
            elif PLAT[0] <= x <= PLAT[1] and SW_S2 < z < 200: ZONE[x, z] = 3               # нижняя площадь и площадка монумента
            elif x > INST[1] or (x < PLAT[0] and z > 160) or (200 <= z < HILL_Z): ZONE[x, z] = 5
            else: ZONE[x, z] = 4
    # поверхность ядра
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            h = HTOP[x, z]
            S.set(x, h, z, paving(x, z, h))
    # ступени террасы севера и склоны — ступенями и подпорными стенками
    for x in range(TERR_N[0], TERR_N[1] + 1):
        for k in range(3):
            zz = TERR_N[3] + 1 + k
            if zz <= SW_N1 - 1:
                HTOP[x, zz] = G + (2 - k)
                S.set(x, HTOP[x, zz], zz, stairs_st("polished_andesite", 'north') if k == 2 or True else B("polished_andesite"))
                S.set(x, HTOP[x, zz] - 1, zz, B("polished_andesite"))
    for z in range(z1, TERR_N[3] + 4):
        for x in (TERR_N[0] - 1, TERR_N[1] + 1):
            pass
    # подпорные стенки вдоль Институтской (каменная часть, карниз, ограждение)
    for z in range(SW_S2 + 1, z2 + 1):
        for x in (INST[0] - 1, INST[1] + 1):
            hi = HTOP[x, z]
            hin = HTOP[INST[0], z]
            for y in range(min(hi, hin), max(hi, hin) + 1):
                S.set(x, y, z, B("stone_bricks") if (y + z) % 5 else B("mossy_stone_bricks"))
            top_ = max(hi, hin)
            S.set(x, top_ + 1, z, wall_run("stone_brick", 'z') if z % 6 else wall_post("stone_brick"))
            HTOP[x, z] = top_
    # пояс: поверхность пояса — продолжение края (уровень ближайшей колонки ядра), улица продолжается и угасает
    for x in range(W):
        for z in range(D):
            b = S.belt[x, z]
            if b == 0: continue
            cx = min(max(x, x1), x2); cz = min(max(z, z1), z2)
            h = HTOP[cx, cz]
            on_road = ROAD1 - 2 <= z <= ROAD2 + 2 and (x < x1 or x > x2)
            if on_road:
                k = b / BELT
                r = random.random()
                if k < 0.35 or r > k: st = B("gray_concrete") if r < 0.7 else B("andesite")
                elif r > k * 0.7: st = B("coarse_dirt")
                else: st = B("dirt_path")
            elif SW_N1 <= z <= SW_S2 and (x < x1 or x > x2) and b < 6:
                st = B("polished_andesite") if random.random() < 0.6 else B("coarse_dirt")
            else:
                st = B("grass_block", snowy="false") if random.random() < 0.9 else B("coarse_dirt")
            S.set(x, h, z, st)


def retaining_walls():
    """Перепады рельефа в ядре: вместо земляного откоса — подпорная стенка из каменного кирпича и ограждение сверху."""
    x1, z1, x2, z2 = CORE
    n = 0
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            h = HTOP[x, z]
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, nz = x + dx, z + dz
                if not (x1 <= nx <= x2 and z1 <= nz <= z2): continue
                hn = HTOP[nx, nz]
                if h - hn < 2: continue
                for y in range(hn + 1, h + 1):
                    v = S.get(x, y, z)
                    if v in ("#fill_dirt", "#fill_stone") or "grass_block" in (v or "") or "dirt" in (v or ""):
                        S.set(x, y, z, B("stone_bricks") if (y + x + z) % 6 else B("mossy_stone_bricks")); n += 1
                top = S.get(x, h, z) or ""
                if "stairs" not in top and S.get(x, h + 1, z) == "#air":
                    S.set(x, h + 1, z, wall_post("stone_brick"))
    print("подпорные стенки:", n)


def paving(x, z, h):
    """Покрытие: несколько типов мощения, без сплошной шахматки (ТЗ 6.1, 17.1–17.2)."""
    if ROAD1 <= z <= ROAD2 and h == G - 2:
        # проезжая часть: тёмно-серый асфальт с заплатами, разметка, края полос
        n = noise2(x, z, 1)
        if z in (ROAD1, ROAD2): return B("andesite")
        if (z - ROAD1) in (6, 12, 13, 19) and x % 8 < 4: return B("white_concrete")              # пунктир полос
        if 40 <= x % 70 <= 46 and (x // 2) % 2 == 0: return B("white_concrete")                  # зебра
        if n > 0.78: return B("gray_terracotta")
        if n < 0.2: return B("andesite")
        return B("gray_concrete")
    if SW_N1 <= z <= SW_S2:
        # тротуар: светло-серая плитка, декоративная полоса, бордюр
        if z in (ROAD1 - 1, ROAD2 + 1): return B("smooth_stone")
        if z in (SW_N1, SW_S2): return B("polished_andesite")
        return B("light_gray_concrete") if (x // 3 + z // 2) % 3 else B("polished_andesite")
    if terrace_north(x, z):
        return B("smooth_stone") if (x // 6 + z // 6) % 2 else B("polished_andesite")
    if z > SW_S2:
        if INST[0] <= x <= INST[1]: return B("gray_concrete") if (x - INST[0]) not in (0, 15) else B("smooth_stone")
        if x > INST[1] or (x < PLAT[0] and z > 160): return B("grass_block", snowy="false")
        if 150 <= z < 156 and PLAT[0] <= x <= PLAT[1]: return B("polished_granite")
        if z >= HILL_Z: return B("polished_andesite") if (x + z) % 7 else B("smooth_stone")
        # крупные светлые прямоугольники, тёмные полосы, гранитные рамки
        if (x - 60) % 24 in (0, 1) or (z - 126) % 18 in (0, 1): return B("polished_andesite")
        if (x - 60) % 24 == 12 and (z // 2) % 2 == 0: return B("polished_granite")
        return B("smooth_stone") if noise2(x, z, 4) > 0.25 else B("light_gray_concrete")
    # северо-западная часть площади
    if (x - 110) % 20 in (0, 1) or (z - 40) % 15 == 0: return B("polished_andesite")
    return B("smooth_stone") if noise2(x, z, 6) > 0.3 else B("light_gray_concrete")


def grand_steps():
    """Парадные ступени к площадке монумента: гранитное обрамление, промежуточные площадки."""
    for x in range(PLAT[0], PLAT[1] + 1):
        for z in range(150, 156):
            h = HTOP[x, z]
            S.set(x, h, z, stairs_st("polished_andesite", 'south') if (x - PLAT[0]) % 30 not in (0, 1, 2) else B("polished_granite"))
            S.set(x, h - 1, z, B("polished_andesite"))
    for x in range(PLAT[0], PLAT[1] + 1, 30):
        for z in range(150, 157):
            for xx in (x, x + 2):
                if xx <= PLAT[1]: S.set(xx, HTOP[xx, z] + 1, z, wall_post("granite") if z % 2 else wall_run("granite", 'z'))
    # подъём к холму гостиницы — парадная лестница в два марша с площадкой, по сторонам террасы с подпорными стенками
    sx1, sx2 = HOTEL_CX - 13, HOTEL_CX + 13
    for z in list(range(195, 199)) + list(range(200, 205)):
        for x in range(sx1, sx2 + 1):
            h = HTOP[x, z]
            S.set(x, h, z, stairs_st("polished_andesite", 'south') if (x - sx1) % 9 not in (0,) else B("polished_granite"))
            S.set(x, h - 1, z, B("polished_andesite"))
        for x in (sx1 - 1, sx2 + 1):
            S.set(x, HTOP[x, z] + 1, z, "#air")
    for x in range(sx1, sx2 + 1):
        for z in (199, 205):
            S.set(x, HTOP[x, z], z, B("polished_granite") if x % 4 == 0 else B("polished_andesite"))
    # террасы между подпорными стенками: газон, лавки, фонари
    for x in range(PLAT[0], PLAT[1] + 1):
        if sx1 <= x <= sx2: continue
        for z in range(200, HILL_Z):
            S.set(x, HTOP[x, z], z, B("grass_block", snowy="false") if (x + z) % 11 else B("coarse_dirt"))
    for x in range(PLAT[0] + 4, PLAT[1] - 3, 14):
        if sx1 - 2 <= x <= sx2 + 2: continue
        street_bench(x, 203, HTOP[x, 203] + 1, 'x') if False else None
# ======================= Монумент Независимости (ТЗ 6.2) =======================
def independence_monument(mx, mz):
    y0 = HTOP[mx, mz] + 1
    # пьедестал 12×12, ступенчато, высота 7, пилястры, карниз
    for t, (r, mat) in enumerate(((7, "polished_granite"), (6, "quartz_bricks"), (5, "smooth_quartz"))):
        S.fill(mx - r, y0 + t, mz - r, mx + r, y0 + t, mz + r, B(mat))
        for k in range(-r, r + 1):
            for (x, z, f) in ((mx + k, mz - r - 1, 'south'), (mx + k, mz + r + 1, 'north'), (mx - r - 1, mz + k, 'east'), (mx + r + 1, mz + k, 'west')):
                if S.is_air(x, y0 + t, z): S.set(x, y0 + t, z, stairs_st("polished_granite" if t == 0 else "quartz" if t == 1 else "smooth_quartz", f))
    yb = y0 + 3
    S.fill(mx - 4, yb, mz - 4, mx + 4, yb + 4, mz + 4, B("quartz_block"))
    for (dx, dz) in ((-4, -4), (4, -4), (-4, 4), (4, 4), (0, -4), (0, 4), (-4, 0), (4, 0)):
        S.fill(mx + dx, yb, mz + dz, mx + dx, yb + 4, mz + dz, B("quartz_pillar", axis="y"))
    for x in range(mx - 5, mx + 6):
        for z in (mz - 5, mz + 5):
            S.set(x, yb + 5, z, stairs_st("quartz", 'south' if z < mz else 'north', 'top'))
    for z in range(mz - 5, mz + 6):
        for x in (mx - 5, mx + 5):
            S.set(x, yb + 5, z, stairs_st("quartz", 'east' if x < mx else 'west', 'top'))
    S.fill(mx - 4, yb + 5, mz - 4, mx + 4, yb + 5, mz + 4, B("smooth_quartz"))
    # колонна: диаметр 5, высота 38, расширение у основания, каннелюры
    ycol0 = yb + 6
    ycol1 = ycol0 + 38
    for y in range(ycol0, ycol1):
        rr = 2.6 if y > ycol0 + 2 else 3.4
        for dx in range(-3, 4):
            for dz in range(-3, 4):
                d = dx * dx + dz * dz
                if d <= rr * rr:
                    edge = d >= (rr - 1) ** 2
                    fl = edge and (dx + dz) % 2 == 0
                    S.set(mx + dx, y, mz + dz, B("quartz_pillar", axis="y") if not fl else B("calcite"))
    # капитель 4 блока: расширяющиеся пояса, золотые акценты
    for k, r in enumerate((3, 4, 4, 3)):
        y = ycol1 + k
        for dx in range(-r, r + 1):
            for dz in range(-r, r + 1):
                if dx * dx + dz * dz <= r * r + 1:
                    S.set(mx + dx, y, mz + dz, B("chiseled_quartz_block") if k in (1, 2) else B("smooth_quartz"))
        if k == 2:
            for (dx, dz) in ((-4, 0), (4, 0), (0, -4), (0, 4), (-3, -3), (3, 3), (-3, 3), (3, -3)):
                S.set(mx + dx, y, mz + dz, B("gold_block"))
    # Берегиня: тёмная медь и золото, 8 блоков; руки подняты, ветвь калины в правой руке
    by = ycol1 + 4
    for y in range(0, 4):                                        # широкое платье
        r = 2 if y < 2 else 1
        for dx in range(-r, r + 1):
            for dz in range(-r, r + 1):
                if abs(dx) + abs(dz) <= r + (1 if y == 0 else 0):
                    S.set(mx + dx, by + y, mz + dz, B("oxidized_cut_copper") if (dx + y) % 3 else B("weathered_cut_copper"))
    S.set(mx + 2, by + 1, mz, stairs_st("oxidized_cut_copper", 'west')); S.set(mx - 2, by + 2, mz + 1, stairs_st("weathered_cut_copper", 'east'))
    S.fill(mx, by + 4, mz, mx, by + 5, mz, B("oxidized_cut_copper"))
    S.set(mx, by + 6, mz, B("dark_prismarine"))                   # голова
    for k in range(1, 4):                                         # поднятые руки
        S.set(mx - k, by + 4 + k, mz, B("oxidized_cut_copper") if k < 3 else B("gold_block"))
        S.set(mx + k, by + 4 + k, mz, B("oxidized_cut_copper"))
    for (x, y) in ((mx + 4, by + 8), (mx + 4, by + 9), (mx + 5, by + 9), (mx + 3, by + 9)):
        S.set(x, y, mz, B("gold_block"))
    for (x, y) in ((mx + 5, by + 10), (mx + 3, by + 10), (mx + 4, by + 10)):
        S.set(x, y, mz, B("red_concrete"))                        # гроздь калины
    sign(mx, y0 + 4, mz - 5, 'north', ["МОНУМЕНТ", "НЕЗАЛЕЖНОСТІ"]) if S.solid(mx, y0 + 4, mz - 4) else None


# ======================= «Глобус»: надземные остеклённые конструкции (ТЗ 6.3, 14) =======================
def glass_vault(x1, z1, x2, z2, y0, hmax=8):
    """Остеклённый свод: сечение меняется плавно (эллипс), рёбра — по геометрии стекла (белое стекло и кварцевые стенки)."""
    cz = (z1 + z2) / 2
    rz = (z2 - z1) / 2
    S.fill(x1, y0, z1, x2, y0 + 1, z2, B("smooth_stone"))                      # каменный цоколь
    S.fill(x1 + 1, y0, z1 + 1, x2 - 1, y0 + 1, z2 - 1, "#air")
    for x in range(x1, x2 + 1):
        end = x in (x1, x2)
        rib = (x - x1) % 5 == 0
        for z in range(z1, z2 + 1):
            t = (z - cz) / (rz + 0.5)
            hz = int(round(hmax * math.sqrt(max(0, 1 - t * t))))
            for y in range(y0 + 2, y0 + 2 + hz + 1):
                inside = y < y0 + 2 + hz and not end and z not in (z1, z2)
                if inside:
                    S.set(x, y, z, "#air")
                else:
                    S.set(x, y, z, B("white_stained_glass") if rib else (B("light_blue_stained_glass") if (y + x) % 7 == 0 else B("glass")))
            if hz <= 0: S.set(x, y0 + 2, z, B("smooth_stone_slab", type="bottom", waterlogged="false"))
    # торцы — стекло с рамой
    for x in (x1, x2):
        for z in range(z1, z2 + 1):
            t = (z - cz) / (rz + 0.5)
            hz = int(round(hmax * math.sqrt(max(0, 1 - t * t))))
            for y in range(y0 + 2, y0 + 2 + hz + 1):
                S.set(x, y, z, B("white_stained_glass") if (z - z1) % 4 == 0 else B("glass"))


def round_dome(cx, cz, r, y0, globe=False):
    S.fill(cx - r, y0, cz - r, cx + r, y0, cz + r, "#air")
    for x in range(cx - r - 1, cx + r + 2):
        for z in range(cz - r - 1, cz + r + 2):
            d0 = math.hypot(x - cx, z - cz)
            if r - 0.5 <= d0 <= r + 0.7: S.set(x, y0, z, B("smooth_stone"))
            for y in range(0, r + 1):
                d = math.sqrt((x - cx) ** 2 + (z - cz) ** 2 + (y * 1.2) ** 2)
                if r - 0.9 <= d <= r + 0.1:
                    rib = abs(x - cx) == 0 or abs(z - cz) == 0
                    S.set(x, y0 + 1 + y, z, B("white_stained_glass") if rib else B("glass"))
                elif d < r - 0.9:
                    S.set(x, y0 + 1 + y, z, "#air")
    if globe:
        # «Глобус»: постамент-кольцо на вершине купола, шар R≈3.4 с материками, меридиан-обруч
        top = y0 + 1 + int(r / 1.2)
        S.fill(cx - 1, top + 1, cz - 1, cx + 1, top + 1, cz + 1, B("smooth_quartz"))
        S.set(cx, top + 2, cz, B("quartz_pillar", axis="y"))
        gy = top + 6
        for x in range(cx - 4, cx + 5):
            for y in range(gy - 4, gy + 5):
                for z in range(cz - 4, cz + 5):
                    d2 = (x - cx) ** 2 + (y - gy) ** 2 + (z - cz) ** 2
                    if d2 <= 11.6:
                        land = noise2(x * 3 + z, y * 2 - z, 71) > 0.62
                        S.set(x, y, z, B("lime_concrete") if land else B("light_blue_concrete") if (x + y + z) % 4 else B("blue_concrete"))
                    elif d2 <= 16.5 and x == cx and abs(y - gy) <= 4:
                        S.set(x, y, z, B("gold_block") if (y - gy) % 2 == 0 else B("cut_copper"))


# ======================= Сцена (ТЗ 6.6) =======================
def main_stage(x1, z1, y, face='north'):
    """Сцена 24×14 на подиуме 2 блока, навес на фермах ~10, колонки, свет, микрофоны, пульт, служебные комнаты."""
    x2, z2 = x1 + 23, z1 + 13
    S.fill(x1, y, z1, x2, y + 1, z2, B("dark_oak_planks"))
    for x in range(x1, x2 + 1):
        S.set(x, y + 1, z1, B("black_concrete")); trapdoor(x, y + 1, z1 - 1, 'north', "dark_oak", "top", True) if False else None
        S.set(x, y, z1 - 1, stairs_st("blackstone", 'south')) if False else None
    for k in range(2):                                     # боковые лестницы
        stairs(x1 - 2 + k, y + k, z1 + 6, 'east', "blackstone"); stairs(x1 - 2 + k, y + k, z1 + 7, 'east', "blackstone")
    # фермы: 4 опоры + балки по периметру, крыша
    for (x, z) in ((x1, z1), (x2, z1), (x1, z2), (x2, z2), (x1, (z1 + z2) // 2), (x2, (z1 + z2) // 2)):
        S.fill(x, y + 2, z, x, y + 11, z, wall_post("polished_blackstone"))
    for x in range(x1, x2 + 1):
        S.set(x, y + 11, z1, wall_run("polished_blackstone", 'x')); S.set(x, y + 11, z2, wall_run("polished_blackstone", 'x'))
        if (x - x1) % 4 == 0: S.set(x, y + 10, z1, B("iron_chain", axis="y", waterlogged="false")); S.set(x, y + 9, z1, lantern_st(True))
    S.fill(x1, y + 12, z1, x2, y + 12, z2, B("black_concrete"))
    # задник-экран
    S.fill(x1 + 1, y + 2, z2, x2 - 1, y + 10, z2, B("black_concrete"))
    S.fill(x1 + 4, y + 4, z2 - 1, x2 - 4, y + 9, z2 - 1, B("light_blue_stained_glass"))
    flag_ua(x1 + 1, y + 6, z2 - 1, 3, 4); flag_ua(x2 - 3, y + 6, z2 - 1, 3, 4)
    S.fill(x1 + 8, y + 10, z2 - 1, x2 - 8, y + 10, z2 - 1, B("yellow_wool"))
    # колонки по бокам (стеки чёрной шерсти и нотных блоков)
    for x in (x1 + 1, x1 + 2, x2 - 2, x2 - 1):
        for k in range(5): S.set(x, y + 2 + k, z1 + 1, B("black_wool") if k % 2 else B("note_block", instrument="bass", note="0", powered="false"))
    # микрофонные стойки: тонкая цепь + тёмное навершие
    for x in (x1 + 9, x1 + 12, x1 + 15):
        S.set(x, y + 2, z1 + 2, B("iron_chain", axis="y", waterlogged="false")); S.set(x, y + 3, z1 + 2, B("black_candle", candles="1", lit="false", waterlogged="false"))
    # служебные помещения сбоку и ящики с оборудованием
    S.fill(x2 + 1, y, z1 + 4, x2 + 5, y + 4, z2, B("black_wool"))
    S.fill(x2 + 2, y, z1 + 5, x2 + 4, y + 3, z2 - 1, "#air")
    S.fill(x2 + 2, y - 1, z1 + 5, x2 + 4, y - 1, z2 - 1, B("dark_oak_planks"))
    door(x2 + 1, y, z1 + 6, 'west', "dark_oak")
    for z in range(z1 + 6, z2 - 1, 2): barrel(x2 + 4, y, z, None)
    chest(x2 + 2, y, z2 - 1, 'east', "maidan_hq")
    # пульт звукорежиссёра перед сценой
    px, pz = (x1 + x2) // 2, z1 - 14
    y = int(HTOP[px, pz]) + 1
    S.fill(px - 2, y, pz - 1, px + 2, y, pz, B("dark_oak_planks"))
    for x in range(px - 2, px + 3):
        S.set(x, y + 1, pz, B("lever", face="floor", facing="north", powered="false") if x % 2 else trap_st("iron", 'north', "bottom", True))
    S.fill(px - 3, y + 3, pz - 2, px + 3, y + 3, pz + 1, B("black_wool"))
    for (x, z) in ((px - 3, pz - 2), (px + 3, pz - 2), (px - 3, pz + 1), (px + 3, pz + 1)):
        S.fill(x, y, z, x, y + 2, z, wall_post("polished_blackstone"))
    for x in range(x1 + 3, x2 - 2, 5):
        S.set(x, y + 2, z2 - 2, B("barrel", facing="up", open="false"))
    S.rally = ((x1 + x2) // 2, int(HTOP[(x1 + x2) // 2, z1 - 20]) + 1, z1 - 20)
    sign((x1 + x2) // 2, y + 1, z1 - 1, 'north', ["ЄВРОМАЙДАН"]) if False else None
    for k in range(4): spawn(x1 + 6 + k * 4, y + 2, z1 + 4, "regular") if k < 2 else None


# ======================= Каркас ёлки (ТЗ 6.5) =======================
def yolka(cx, cz, y0, hgt=28):
    """Металлический конический каркас: кольца, вертикальные и ступенчатые диагональные рёбра; полотнища несимметрично."""
    rb = 6.5
    rib = wall_post("polished_deepslate")
    for y in range(0, hgt):
        r = rb * (1 - y / hgt) + 0.6
        ring = y % 4 == 0
        for a in range(0, 360, 3):
            x = cx + int(round(r * math.cos(math.radians(a)))); z = cz + int(round(r * math.sin(math.radians(a))))
            # каркас почти целиком завешан: флаги полосами, плакаты, транспаранты; металл виден лишь местами
            vert = a % 90 == 0 and random.random() < 0.35
            ring_vis = y % 8 == 0 and random.random() < 0.15
            if y < 2 or vert or ring_vis or y >= hgt - 2:
                S.set(x, y0 + y, z, rib)
            elif random.random() < 0.94:
                band = (a // 24 + y // 6) % 7            # «полотнище» — участок одного флага/плаката
                n = noise2(a // 12, y // 3, 29)
                if band in (0, 1, 2, 3):                  # жёлто-синие флаги: верх синий, низ жёлтый
                    blk = B("blue_wool") if (y // 3) % 2 else B("yellow_wool")
                elif band == 4:                           # флаг ЕС
                    blk = B("blue_wool") if n < 0.85 else B("yellow_wool")
                elif band == 5:                           # плакаты и транспаранты
                    blk = random.choice([B("white_wool"), B("white_concrete"), B("black_wool"), B("red_wool")])
                else:
                    blk = random.choice([B("blue_wool"), B("yellow_wool"), B("light_gray_wool"), B("white_wool")])
                S.set(x, y0 + y, z, blk)
    S.fill(cx, y0 + hgt, cz, cx, y0 + hgt + 3, cz, rib)
    flag_ua(cx + 1, y0 + hgt + 1, cz, 4, 3)
    for k, ang in enumerate((20, 140, 260)):
        x = cx + int(round((rb + 1.5) * math.cos(math.radians(ang)))); z = cz + int(round((rb + 1.5) * math.sin(math.radians(ang))))
        post_sign(x, y0, z, (k * 5) % 16, [["Разом нас", "багато!"], ["Україна —", "це Європа!"], ["Слава", "Україні!"]][k])


# ======================= Лядские ворота (ТЗ 12) =======================
def liadski_gate(cx, cz, y0):
    """Арка 11×7, высота 10: опоры, карниз, постамент и архангел Михаил с крыльями (золото, медь)."""
    for x in range(cx - 5, cx + 6):
        for z in range(cz - 3, cz + 4):
            for y in range(y0, y0 + 9):
                S.set(x, y, z, B("smooth_sandstone") if (y - y0) % 3 else B("cut_sandstone"))
    S.fill(cx - 2, y0, cz - 3, cx + 2, y0 + 5, cz + 3, "#air")
    for z in range(cz - 3, cz + 4):                                   # арка
        S.set(cx - 2, y0 + 6, z, stairs_st("smooth_sandstone", 'west', 'top')); S.set(cx + 2, y0 + 6, z, stairs_st("smooth_sandstone", 'east', 'top'))
        S.set(cx - 1, y0 + 6, z, "#air"); S.set(cx, y0 + 6, z, "#air"); S.set(cx + 1, y0 + 6, z, "#air")
        S.set(cx - 1, y0 + 7, z, stairs_st("smooth_sandstone", 'west', 'top')); S.set(cx + 1, y0 + 7, z, stairs_st("smooth_sandstone", 'east', 'top'))
    for x in range(cx - 6, cx + 7):
        for z in (cz - 4, cz + 4):
            S.set(x, y0 + 9, z, stairs_st("quartz", 'south' if z < cz else 'north', 'top'))
    S.fill(cx - 5, y0 + 9, cz - 3, cx + 5, y0 + 9, cz + 3, B("smooth_quartz"))
    for x in (cx - 5, cx + 5):
        for z in (cz - 3, cz + 3):
            S.set(x, y0 + 10, z, B("chiseled_sandstone"))
    S.fill(cx - 1, y0 + 10, cz - 1, cx + 1, y0 + 11, cz + 1, B("cut_sandstone"))
    yb = y0 + 12
    S.fill(cx, yb, cz, cx, yb + 3, cz, B("gold_block"))                    # фигура
    S.set(cx, yb + 4, cz, B("raw_gold_block"))
    for k, (dx, dy) in enumerate(((-1, 3), (1, 3), (-2, 4), (2, 4), (-3, 5), (3, 5), (-3, 4), (3, 4), (-4, 6), (4, 6))):   # крылья
        S.set(cx + dx, yb + dy, cz + (1 if k > 5 else 0), B("gold_block") if k < 8 else stairs_st("cut_copper" if False else "smooth_quartz", 'south') if False else B("gold_block"))
    S.fill(cx + 1, yb + 4, cz, cx + 1, yb + 7, cz, B("end_rod", facing="up"))   # копьё
    S.set(cx - 1, yb + 2, cz, B("gold_block"))                                 # щит


# ======================= Памятник основателям Киева (ТЗ 13) =======================
def founders_monument(cx, cz, y0):
    """Ладья с фигурами на постаменте в чаше фонтана (зимой — сухой, со льдом)."""
    S.fill(cx - 7, y0 - 1, cz - 5, cx + 7, y0 - 1, cz + 5, B("polished_granite"))
    for x in range(cx - 7, cx + 8):
        for z in (cz - 5, cz + 5):
            S.set(x, y0, z, slab_st("polished_granite"))
    for z in range(cz - 5, cz + 6):
        S.set(cx - 7, y0, z, slab_st("polished_granite")); S.set(cx + 7, y0, z, slab_st("polished_granite"))
    for x in range(cx - 6, cx + 7):
        for z in range(cz - 4, cz + 5):
            if random.random() < 0.45: S.set(x, y0 - 1, z, B("ice"))
            if random.random() < 0.3: S.set(x, y0, z, snow_st(1))
    # ладья
    S.fill(cx - 4, y0, cz - 1, cx + 4, y0 + 1, cz + 1, B("weathered_cut_copper"))
    S.set(cx - 5, y0 + 1, cz, B("weathered_cut_copper")); S.set(cx - 5, y0 + 2, cz, stairs_st("weathered_cut_copper", 'east'))
    S.set(cx + 5, y0 + 1, cz, B("weathered_cut_copper")); S.fill(cx + 5, y0 + 2, cz, cx + 5, y0 + 3, cz, B("oxidized_cut_copper"))
    # фигуры: разная высота, разный поворот (три брата и Лыбидь с поднятыми руками на носу)
    figs = [(cx - 2, 4, 'west'), (cx, 4, 'south'), (cx + 2, 3, 'east')]
    for (x, hh, f) in figs:
        S.fill(x, y0 + 2, cz, x, y0 + 1 + hh, cz, B("oxidized_cut_copper"))
        S.set(x, y0 + 2 + hh, cz, B("dark_prismarine"))
        S.set(x, y0 + hh, cz + (1 if f == 'south' else 0) - (0), stairs_st("oxidized_cut_copper", f))
    S.fill(cx + 4, y0 + 2, cz, cx + 4, y0 + 5, cz, B("weathered_cut_copper"))
    S.set(cx + 4, y0 + 6, cz, B("dark_prismarine"))
    S.set(cx + 5, y0 + 6, cz, B("weathered_cut_copper")); S.set(cx + 5, y0 + 7, cz, B("weathered_cut_copper"))   # поднятые руки Лыбеди
    S.set(cx + 3, y0 + 6, cz, B("weathered_cut_copper"))


def fountain(cx, cz, y0, rx=5, rz=4):
    """Зимний фонтан: каменное обрамление, обледеневшая/сухая чаша, снег по краям, металлическая чаша в центре."""
    for x in range(cx - rx, cx + rx + 1):
        for z in range(cz - rz, cz + rz + 1):
            edge = x in (cx - rx, cx + rx) or z in (cz - rz, cz + rz)
            S.set(x, y0 - 1, z, B("polished_granite") if edge else (B("ice") if noise2(x, z, 21) > 0.45 else B("stone_bricks")))
            if edge:
                S.set(x, y0, z, slab_st("smooth_stone"))
                if random.random() < 0.5: S.set(x, y0 + 1, z, snow_st(1)) if False else None
    S.fill(cx, y0, cz, cx, y0 + 1, cz, wall_post("polished_blackstone"))
    S.set(cx, y0 + 2, cz, B("cauldron"))


# ======================= Деревья (ТЗ 18) =======================
def _branch(x, y, z, dx, dz, length, rise):
    cx, cy, cz = x, y, z
    pts = []
    for i in range(length):
        cx += dx; cz += dz
        if i % 2 == 1 and rise > 0:
            cy += 1; rise -= 1
            S.set(cx, cy, cz, log(*BR, "y")) if False else None
        pts.append((cx, cy, cz))
    return pts


def _line(p0, p1):
    x0, y0, z0 = p0; x1, y1, z1 = p1
    n = int(max(abs(x1 - x0), abs(y1 - y0), abs(z1 - z0))) or 1
    pts = []
    for i in range(1, n + 1):
        t = i / n
        pts.append((int(round(x0 + (x1 - x0) * t)), int(round(y0 + (y1 - y0) * t)), int(round(z0 + (z1 - z0) * t))))
    return pts


def _axis(a, b):
    dx, dy, dz = abs(b[0] - a[0]), abs(b[1] - a[1]), abs(b[2] - a[2])
    return "y" if dy >= max(dx, dz) else ("x" if dx >= dz else "z")


def winter_tree(x, z, y0, kind="chestnut", seed=0):
    """Зимнее дерево из брёвен (ТЗ 18): ствол 3–5, основные ветви 3–5 с естественным подъёмом, вторичные 1–3,
    асимметрия; высота 8–12, крона 5–9; без заборов; тонкий снег на горизонтальных ветвях, редкая бурая листва."""
    rng = random.Random(seed * 7919 + x * 31 + z)
    wood = "dark_oak" if kind == "chestnut" else "spruce"
    trunk_h = rng.randint(3, 4) if kind == "chestnut" else rng.randint(4, 5)
    S.fill(x, y0, z, x, y0 + trunk_h - 1, z, log(wood, "y"))
    if kind == "chestnut" and rng.random() < 0.6:
        S.set(x + rng.choice((-1, 1)), y0, z, B(f"{wood}_wood", axis="y"))
    top = (x, y0 + trunk_h - 1, z)
    # лидер (продолжение ствола)
    lead_h = rng.randint(3, 5) if kind == "chestnut" else rng.randint(5, 7)
    lead_end = (x + rng.choice((-1, 0, 0, 1)), top[1] + lead_h, z + rng.choice((-1, 0, 0, 1)))
    for p in _line(top, lead_end): S.set(*p, log(wood, "y"))
    nb = rng.randint(4, 6) if kind == "chestnut" else rng.randint(5, 7)
    base_a = rng.uniform(0, 2 * math.pi)
    for i in range(nb):
        a = base_a + i * 2 * math.pi / nb + rng.uniform(-0.4, 0.4)
        start_y = top[1] - rng.randint(0, 1) + (i * lead_h // (nb + 1) if kind != "chestnut" else rng.randint(0, 2))
        start = (x, start_y, z)
        L = rng.uniform(3, 5) if kind == "chestnut" else rng.uniform(2, 3.5)
        rise = rng.uniform(1.5, 3) if kind == "chestnut" else rng.uniform(2.5, 4.5)
        end = (int(round(x + math.cos(a) * L)), int(round(start_y + rise)), int(round(z + math.sin(a) * L)))
        prev = start
        for p in _line(start, end):
            S.set(*p, log(wood, _axis(prev, p)))
            if _axis(prev, p) != "y" and rng.random() < 0.35 and S.is_air(p[0], p[1] + 1, p[2]): S.set(p[0], p[1] + 1, p[2], snow_st(1))
            prev = p
        # вторичные ветви (развилка)
        for j in range(rng.randint(1, 2)):
            a2 = a + rng.uniform(-0.9, 0.9)
            L2 = rng.uniform(1, 3)
            end2 = (int(round(end[0] + math.cos(a2) * L2)), end[1] + rng.randint(1, 3), int(round(end[2] + math.sin(a2) * L2)))
            prev = end
            for p in _line(end, end2):
                S.set(*p, log(wood, _axis(prev, p))); prev = p
            if rng.random() < 0.12 and S.is_air(end2[0], end2[1] + 1, end2[2]):
                S.set(end2[0], end2[1] + 1, end2[2], B("dark_oak_leaves", distance="1", persistent="true", waterlogged="false"))   # бурые остатки листвы
    # приствольная решётка
    for dx, dz, f in ((-1, 0, 'west'), (1, 0, 'east'), (0, -1, 'north'), (0, 1, 'south')):
        if S.is_air(x + dx, y0, z + dz):
            S.set(x + dx, y0, z + dz, trap_st("iron", f, "bottom"))
    S.set(x, y0 - 1, z, B("coarse_dirt"))


# ======================= Фонари (ТЗ 17.3) =======================
def _wseg(mat, along, post=False):
    """Стенка-«перекладина» вдоль оси along (x/z), без столбика — выглядит как горизонтальная балка."""
    kw = dict(east="none", west="none", north="none", south="none", up="true" if post else "false", waterlogged="false")
    if along == 'x': kw.update(east="low", west="low")
    else: kw.update(north="low", south="low")
    return B(f"{mat}_wall", **kw)


def lamp_tall(x, z, y0, arm='z', arm_dir=1):
    """Высокий дорожный фонарь: столб, сплошное плечо-балка, светильник на цепи под концом плеча."""
    S.fill(x, y0, z, x, y0 + 6, z, wall_post("polished_blackstone"))
    dx, dz = (0, arm_dir) if arm == 'z' else (arm_dir, 0)
    S.set(x, y0 + 7, z, B("polished_blackstone_wall", up="true", waterlogged="false",
                          **{k: ("low" if (k in ("north", "south")) == (arm == 'z') else "none") for k in ("east", "west", "north", "south")}))
    S.set(x + dx, y0 + 7, z + dz, _wseg("polished_blackstone", arm))
    S.set(x + 2 * dx, y0 + 7, z + 2 * dz, _wseg("polished_blackstone", arm, post=True))
    S.set(x + 2 * dx, y0 + 6, z + 2 * dz, B("iron_chain", axis="y", waterlogged="false"))
    S.set(x + 2 * dx, y0 + 5, z + 2 * dz, lantern_st(True))


def lamp_historic(x, z, y0):
    """Исторический киевский фонарь 5: основание, два плафона, завершение."""
    # чугунный столб с перекладиной: два фонаря подвешены под концами перекладины, третий стоит на навершии
    S.set(x, y0, z, B("polished_blackstone"))
    S.fill(x, y0 + 1, z, x, y0 + 3, z, wall_post("polished_blackstone"))
    S.set(x, y0 + 4, z, B("polished_blackstone_wall", up="true", east="low", west="low", north="none", south="none", waterlogged="false"))
    for dx in (-1, 1):
        S.set(x + dx, y0 + 4, z, _wseg("polished_blackstone", 'x'))
        S.set(x + dx, y0 + 3, z, lantern_st(True))
    S.set(x, y0 + 5, z, lantern_st(False))


# ======================= Малые формы (ТЗ 17.4–17.5) =======================
def street_bench(x, z, y0, axis='x'):
    bench(x, y0, z, axis, 3, "spruce")
    dx, dz = (1, 0) if axis == 'x' else (0, 1)
    S.set(x - dx, y0, z - dz, B("polished_blackstone_wall", east="none", west="none", north="none", south="none", up="true", waterlogged="false")) if S.is_air(x - dx, y0, z - dz) else None
    S.set(x + 3 * dx, y0, z + 3 * dz, B("cauldron")) if S.is_air(x + 3 * dx, y0, z + 3 * dz) else None    # урна


def kiosk(x, z, y0, label, facing='south'):
    """Киоск 3×3: стенки, витрина, навес, вывеска, торговец."""
    S.fill(x, y0, z, x + 2, y0 + 2, z + 2, B("white_concrete"))
    S.fill(x + 1, y0, z + 1, x + 1, y0 + 1, z + 1, "#air")
    S.fill(x, y0 + 3, z - 1 if facing == 'north' else z, x + 2, y0 + 3, z + 3 if facing == 'south' else z + 2, B("blue_concrete"))
    fz = z + 2 if facing == 'south' else z
    S.set(x + 1, y0 + 1, fz, pane(None, 'x')); S.set(x, y0 + 1, fz, pane(None, 'x')); S.set(x + 2, y0 + 1, fz, pane(None, 'x'))
    S.set(x + 1, y0, fz, stairs_st("dark_oak", OPP[facing], "top"))
    sign(x + 1, y0 + 2, fz + (1 if facing == 'south' else -1), facing, label)
    spawn(x + 1, y0, fz + (2 if facing == 'south' else -2), "trader")


def metro_entrance(x1, z1, y_top, y_bot, length, axis='z', direction=1, w=4, label=("МЕТРО", "«Майдан", "Незалежності»")):
    """Вход в переход/метро: гранитные боковые стенки, лестница вниз, ограждения, светильники, указатель «М»."""
    n = y_top - y_bot + 1          # первая ступень — на уровне мостовой, последняя — на полу перехода
    for k in range(n):
        for i in range(w):
            if axis == 'z':
                x, z = x1 + i, z1 + direction * k
            else:
                x, z = x1 + direction * k, z1 + i
            yy = y_top - k
            S.set(x, yy, z, stairs_st("polished_andesite", ('north' if direction > 0 else 'south') if axis == 'z' else ('west' if direction > 0 else 'east')))
            S.fill(x, yy + 1, z, x, yy + 5, z, "#air")
            S.set(x, yy - 1, z, B("polished_andesite"))
        # гранитные стенки
        for side in (-1, w):
            if axis == 'z':
                x, z = x1 + side, z1 + direction * k
            else:
                x, z = x1 + direction * k, z1 + side
            for yy in range(y_top - 1 - k - 1, y_top):
                S.set(x, yy, z, B("polished_granite"))
            S.set(x, y_top, z, wall_run("polished_blackstone", 'z' if axis == 'z' else 'x'))
            if k % 4 == 0: S.set(x, y_top - 1 - k + 2, z + (0 if axis == 'z' else 0), lantern_st(False)) if False else None
    # потолок над спуском (чтобы не было открытого среза) — от уровня улицы вниз
    for k in range(n, length):
        for i in range(-1, w + 1):
            if axis == 'z': x, z = x1 + i, z1 + direction * k
            else: x, z = x1 + direction * k, z1 + i
            S.fill(x, y_bot, z, x, y_bot + 3, z, "#air" if 0 <= i < w else B("polished_granite"))
    # указатели «М»
    for side in (-1, w):
        if axis == 'z': x, z = x1 + side, z1 - direction
        else: x, z = x1 - direction, z1 + side
        S.fill(x, y_top, z, x, y_top + 2, z, B("polished_granite"))
        S.set(x, y_top + 3, z, B("red_concrete"))
        S.set(x, y_top + 4, z, lantern_st(False))
    lx, lz = (x1 + w // 2, z1 - direction) if axis == 'z' else (x1 - direction, z1 + w // 2)
    if S.is_air(lx, y_top + 1, lz + (-direction if axis == 'z' else 0)):
        pass


# ======================= Подземные пространства (ТЗ 14) =======================
UG1 = G - 7       # верх перекрытия пола верхнего торгового уровня (ходят на UG1+1)
UG2 = G - 13      # нижний уровень
METRO = 6         # пол станции (ходят на 7)


def carve_room(x1, z1, x2, z2, yf, h, floor="polished_andesite", wall="smooth_quartz", ceil="smooth_stone"):
    """Подземное помещение: перекрытие сверху, стены, пол — без открытых срезов."""
    S.fill(x1 - 1, yf, z1 - 1, x2 + 1, yf + h + 1, z2 + 1, B(wall))
    S.fill(x1, yf + 1, z1, x2, yf + h, z2, "#air")
    S.fill(x1, yf, z1, x2, yf, z2, B(floor))
    S.fill(x1, yf + h + 1, z1, x2, yf + h + 1, z2, B(ceil))


def underground():
    # --- подземный переход под Крещатиком (x 98..103), с нишами-киосками и колоннами ---
    px1, px2 = 104, 109
    carve_room(px1, 76, px2, 134, UG1, 4, "polished_andesite", "polished_granite")
    for z in range(78, 133, 6):
        S.set(px1 + 2, UG1 + 4, z, B("sea_lantern")); S.set(px1 + 3, UG1 + 4, z, B("sea_lantern"))
    for z in range(82, 130, 8):                      # боковые торговые ниши 3×4
        for side in (px1 - 4, px2 + 1):
            S.fill(side, UG1 + 1, z, side + 2, UG1 + 3, z + 3, "#air")
            S.fill(side, UG1, z, side + 2, UG1, z + 3, B("polished_diorite"))
            S.fill(side, UG1 + 4, z, side + 2, UG1 + 4, z + 3, B("smooth_stone"))
            for zz in (z - 1, z + 4):
                for xx in range(side, side + 3): S.fill(xx, UG1, zz, xx, UG1 + 4, zz, B("polished_granite"))
            xx = side if side < px1 else side + 2
            for zz in range(z, z + 4): S.fill(xx, UG1, zz, xx, UG1 + 4, zz, B("polished_granite"))
            inner = side + 2 if side < px1 else side
            shelf(inner if side < px1 else inner, UG1 + 1, z, 'east' if side < px1 else 'west', 3, random.choice(["food", "mixed", "clothes"])) if False else None
            barrel(side + 1, UG1 + 1, z + 1, "maidan_shop" if random.random() < 0.4 else None)
            S.set(side + 1, UG1 + 1, z + 2, stairs_st("dark_oak", 'east' if side > px1 else 'west', 'top'))
            spawn(side + 1, UG1 + 1, z + 2, "trader") if random.random() < 0.5 else None
    for z in range(80, 132, 5):
        S.set(px1 + 1 if z % 10 else px2 - 1, UG1 + 1, z, B("cauldron")) if False else None
    # грязный пол у входов
    for z in (77, 78, 79, 131, 132, 133):
        for x in range(px1, px2 + 1):
            if random.random() < 0.4: S.set(x, UG1, z, B("packed_mud") if random.random() < 0.5 else B("mud_bricks"))
    # входы с улицы: север (с тротуара) и юг (с площади)
    metro_entrance(px1, 82, G - 1, UG1 + 1, 12, 'z', -1, 6)
    metro_entrance(px1, 127, G - 1, UG1 + 1, 6, 'z', 1, 6)
    sign(px1 - 1, G + 1, 83, 'north', ["ПЕРЕХІД", "Метро", "ТЦ «Глобус»"]) if False else None
    # --- ТЦ «Глобус», верхний уровень: галерея 6 шириной, магазины по сторонам, атриум под стеклом ---
    gx1, gx2, gz1, gz2 = 66, 134, 134, 176
    carve_room(gx1, gz1, gx2, gz2, UG1, 4, "smooth_quartz", "white_concrete", "white_concrete")
    for x in range(gx1, gx2 + 1):
        for z in range(gz1, gz2 + 1):
            S.set(x, UG1, z, B("smooth_quartz") if (x // 2 + z // 2) % 2 else B("polished_diorite"))
    for x in range(gx1 + 2, gx2 - 1, 5):
        for z in range(gz1 + 3, gz2 - 2, 5): S.set(x, UG1 + 5, z, B("sea_lantern"))
    mallz = (gz1 + gz2) // 2
    kinds = ["shop_clothes", "shop_shoes", "shop_souvenir", "shop_food", "shop_cafe", "shop_hardware", "shop_clothes", "shop_cafe",
             "shop_souvenir", "shop_food", "shop_books", "shop_shoes"]
    ki = 0
    for side, (za, zb, dside) in (('n', (gz1, mallz - 4, 'south')), ('s', (mallz + 4, gz2, 'north'))):
        x = gx1
        while x + 7 <= gx2:
            w = random.choice([7, 8])
            if side == 'n' and 70 <= x <= 92: x += 1; continue                  # атриум
            x2_ = min(gx2, x + w - 1)
            wz = mallz - 3 if side == 'n' else mallz + 3
            # витрина в глубину: стекло, рама, вход
            for xx in range(x, x2_ + 1):
                S.fill(xx, UG1 + 1, wz, xx, UG1 + 3, wz, pane(None, 'x') if xx not in (x, x2_) else B("white_concrete"))
                S.set(xx, UG1 + 4, wz, B(random.choice(["red_concrete", "blue_concrete", "yellow_concrete", "green_concrete", "black_concrete"])) if xx not in (x, x2_) else B("white_concrete"))
            for zz in range(min(za, zb), max(za, zb) + 1):
                S.fill(x2_ + 1, UG1 + 1, zz, x2_ + 1, UG1 + 4, zz, B("white_concrete")) if x2_ + 1 <= gx2 else None
            dx_ = (x + x2_) // 2
            S.fill(dx_, UG1 + 1, wz, dx_ + 1, UG1 + 2, wz, "#air")
            r = Room(kinds[ki % len(kinds)], x + 1, min(za, zb), x2_ - 1, max(za, zb), UG1 + 1, 4, 'south' if side == 'n' else 'north', dx_)
            ki += 1
            furnish(r)
            label = SHOP_LABEL.get(r.kind)
            if label: sign(dx_ + 2 if dx_ + 2 < x2_ else dx_ - 1, UG1 + 3, wz + (1 if side == 'n' else -1), 'south' if side == 'n' else 'north', label) if False else None
            x = x2_ + 2
    # ограждения и лавки в галерее, указатели
    for x in range(gx1 + 4, gx2 - 3, 9):
        bench(x, UG1 + 1, mallz, 'x', 2)
        S.set(x + 3, UG1 + 1, mallz, B("potted_fern"))
    # атриум под главной стеклянной конструкцией: двусветный до нижнего уровня и до стекла
    ax1, ax2, az1, az2 = 72, 92, 136, 146
    S.fill(ax1, UG1, az1, ax2, G + 1, az2, "#air")
    for x in range(ax1, ax2 + 1):
        for z in (az1 - 1, az2 + 1):
            S.set(x, UG1 + 1, z, wall_run("polished_blackstone", 'x')) if S.is_air(x, UG1 + 1, z) else None
    # --- нижний уровень: кафе, подсобные, санузлы, вестибюль метро ---
    lx1, lx2, lz1, lz2 = 66, 120, 134, 160
    carve_room(lx1, lz1, lx2, lz2, UG2, 4, "polished_andesite", "white_concrete", "white_concrete")
    for x in range(lx1, lx2 + 1):
        for z in range(lz1, lz2 + 1):
            S.set(x, UG2, z, B("polished_andesite") if (x + z) % 3 else B("smooth_stone"))
    S.fill(ax1, UG2, az1, ax2, UG2, az2, B("smooth_quartz"))
    for x in range(lx1 + 3, lx2 - 2, 6):
        for z in range(lz1 + 3, lz2 - 2, 6): S.set(x, UG2 + 5, z, B("sea_lantern"))
    for (x, z, k) in ((96, 136, "shop_cafe"), (104, 136, "shop_food"), (112, 136, "shop_pharm"), (96, 150, "storage"), (106, 150, "wc"), (112, 150, "staff")):
        S.fill(x, UG2 + 1, z, x + 6, UG2 + 4, z + 8, B("white_concrete"))
        S.fill(x + 1, UG2 + 1, z + 1, x + 5, UG2 + 4, z + 7, "#air")
        dz = z + 8 if z < 150 else z
        door(x + 3, UG2 + 1, dz, 'south' if z < 150 else 'north', "birch")
        furnish(Room(k, x + 1, z + 1, x + 5, z + 7, UG2 + 1, 4, 'south' if z < 150 else 'north', x + 3))
    # эскалаторные лестницы между уровнями (рядом с атриумом)
    for k in range(6):
        for i in range(3):
            S.set(94 - k, UG1 - k, 140 + i, stairs_st("polished_andesite", 'east'))
            S.fill(94 - k, UG1 - k + 1, 140 + i, 94 - k, UG1 - k + 4, 140 + i, "#air")
    for k in range(6): S.set(94 - k, UG1 - k + 1, 139, wall_run("polished_blackstone", 'x')); S.set(94 - k, UG1 - k + 1, 143, wall_run("polished_blackstone", 'x'))
    S.fill(95, UG1, 140, 96, UG1, 142, B("polished_andesite"))
    # --- станция метро (сжатая реконструкция): центральный зал с пилонами, боковые платформы, пути ---
    mx1, mx2, mz1, mz2 = 26, 73, 92, 108
    carve_room(mx1, mz1, mx2, mz2, METRO, 6, "polished_granite", "smooth_stone", "white_concrete")
    for x in range(mx1, mx2 + 1):
        for z in range(mz1, mz2 + 1):
            S.set(x, METRO, z, B("polished_granite") if (x // 2 + z) % 3 == 0 else B("polished_diorite") if z in range(97, 104) else B("polished_andesite"))
    # пути (по краям), опущены на 1, рельсы
    for z in list(range(mz1, mz1 + 3)) + list(range(mz2 - 2, mz2 + 1)):
        for x in range(mx1, mx2 + 1):
            S.set(x, METRO, z, B("gravel")); S.set(x, METRO - 1, z, B("stone"))
            S.set(x, METRO + 1, z, B("rail", shape="east_west", waterlogged="false") if z in (mz1 + 1, mz2 - 1) else "#air")
    for x in range(mx1, mx2 + 1):
        S.set(x, METRO + 1, mz1 + 3, slab_st("smooth_stone")) if False else None
    # пилоны и арки между залом и платформами
    for x in range(mx1 + 3, mx2 - 2, 6):
        for z in (mz1 + 7, mz2 - 7):
            S.fill(x, METRO + 1, z, x + 2, METRO + 6, z, B("white_terracotta"))
            S.fill(x, METRO + 1, z, x + 2, METRO + 1, z, B("polished_granite"))
            S.set(x, METRO + 5, z + (1 if z < 100 else -1), stairs_st("smooth_quartz", 'west', 'top')) if False else None
    for x in range(mx1 + 2, mx2 - 1, 4):
        S.set(x, METRO + 7, 100, B("sea_lantern")); chandelier(x, METRO + 7, 100, True) if x % 8 == 2 else None
    for x in range(mx1 + 5, mx2 - 4, 12): bench(x, METRO + 1, 100, 'x', 3, stone=True)
    sign(mx1, METRO + 4, 100, 'east', ["МАЙДАН", "НЕЗАЛЕЖНОСТІ"]) if S.solid(mx1 - 1, METRO + 4, 100) else None
    # эскалатор: наклонный ход длиной ~14 от нижнего уровня ТЦ к станции, с поручнями и светом
    ex, ez = 76, 100
    drop = UG2 - METRO
    for k in range(drop):
        for i in range(3):
            S.set(ex + k, METRO + 1 + k, ez + i, stairs_st("polished_andesite", 'west'))
            S.fill(ex + k, METRO + 2 + k, ez + i, ex + k, METRO + 5 + k, ez + i, "#air")
        S.set(ex + k, METRO + 2 + k, ez - 1, wall_run("polished_blackstone", 'x')); S.set(ex + k, METRO + 2 + k, ez + 3, wall_run("polished_blackstone", 'x'))
        S.fill(ex + k, METRO + 1 + k, ez - 2, ex + k, METRO + 6 + k, ez - 2, B("white_concrete"))
        S.fill(ex + k, METRO + 1 + k, ez + 4, ex + k, METRO + 6 + k, ez + 4, B("white_concrete"))
        S.fill(ex + k, METRO + 6 + k, ez - 1, ex + k, METRO + 6 + k, ez + 3, B("white_concrete"))
        if k % 3 == 0: S.set(ex + k, METRO + 6 + k, ez + 1, B("sea_lantern"))
        S.set(ex + k, METRO + k, ez, B("stone")) if False else None
    S.fill(mx2 + 1, METRO + 1, ez, ex - 1, METRO + 5, ez + 2, "#air")
    # кассовый вестибюль 12×8 наверху эскалатора, турникеты
    vx1 = ex + drop
    carve_room(vx1, 96, vx1 + 11, 103, UG2, 4, "polished_granite", "white_concrete", "white_concrete")
    S.fill(vx1 - 1, UG2 + 1, ez, vx1 - 1, UG2 + 4, ez + 2, "#air")
    for z in (97, 99, 101):
        S.set(vx1 + 5, UG2 + 1, z, trap_st("iron", 'east', "bottom", True))
    furnish(Room("metro", vx1 + 6, 96, vx1 + 11, 102, UG2 + 1, 4, 'south', vx1 + 7))
    # проход из вестибюля в нижний уровень ТЦ
    S.fill(vx1 + 6, UG2 + 1, 103, vx1 + 9, UG2 + 4, lz1, "#air")
    S.fill(vx1 + 6, UG2, 103, vx1 + 9, UG2, lz1, B("polished_andesite"))
    S.fill(vx1 + 5, UG2, 103, vx1 + 5, UG2 + 5, lz1, B("white_concrete")); S.fill(vx1 + 10, UG2, 103, vx1 + 10, UG2 + 5, lz1, B("white_concrete"))
    S.fill(vx1 + 6, UG2 + 5, 103, vx1 + 9, UG2 + 5, lz1, B("white_concrete"))
    # проход из перехода вниз в вестибюль
    for k in range(UG1 - UG2):
        for i in range(3):
            S.set(px1 + 1 + i, UG1 - k, 110 - k, stairs_st("polished_andesite", 'south'))
            S.fill(px1 + 1 + i, UG1 - k + 1, 110 - k, px1 + 1 + i, UG1 - k + 4, 110 - k, "#air")
    S.fill(px1, UG2, 98, px1 + 4, UG2 + 5, 104, B("white_concrete"))
    S.fill(px1 + 1, UG2 + 1, 98, px1 + 3, UG2 + 4, 104, "#air")
    S.fill(vx1 + 12, UG2 + 1, 99, px1, UG2 + 4, 101, "#air")
    S.fill(vx1 + 12, UG2, 99, px1, UG2, 101, B("polished_granite"))
    S.fill(vx1 + 12, UG2 + 5, 98, px1, UG2 + 5, 102, B("white_concrete"))
    for x in range(vx1 + 12, px1 + 1): S.set(x, UG2 + 1, 98, B("white_concrete")); S.set(x, UG2 + 1, 102, B("white_concrete"))
    # указатели «УКРИТТЯ» (укрытие для механики тревоги)
    for (x, y, z, f) in ((px1, UG1 + 2, 90, 'east'), (gx1 + 1, UG1 + 2, mallz, 'east'), (mx1 + 1, METRO + 3, 98, 'east')):
        if S.solid(x - 1, y, z): sign(x, y, z, f, ["УКРИТТЯ", "Укрытие", "Shelter"])
    for i in range(6): spawn(70 + i * 9, UG1 + 1, mallz, random.choice(["regular", "regular", "volunteer"]))
    for i in range(4): spawn(30 + i * 10, METRO + 1, 100, "regular")
