"""Текстуры для облав: работники ТЦК (пиксельная форма ММ-14, кепка, шеврон «ТЦК» на груди и надпись на спине),
командир (тёмная кепка, планшет), новобранцы учебки (без шевронов, стрижка), бус (белый микроавтобус).
Скины 128×128 (двойное разрешение раскладки 64×64 — модель та же, детали вдвое мельче)."""
import math
import random
from PIL import Image

OUT = '/home/claude/bpla-threat/src/main/resources/assets/bpla_threat/textures/entity/'
CAMO = [(118, 112, 80), (88, 92, 62), (60, 66, 44), (146, 136, 100), (100, 98, 70)]
FONT = {  # 3×5
    'Т': ["###", ".#.", ".#.", ".#.", ".#."],
    'Ц': ["#.#", "#.#", "#.#", "#.#", "###"],
    'К': ["#.#", "##.", "#..", "##.", "#.#"],
    'З': ["##.", "..#", ".#.", "..#", "##."],
    'С': [".##", "#..", "#..", "#..", ".##"],
    'У': ["#.#", "#.#", ".##", "..#", "##."],
}


def jitter(c, a, rnd):
    d = rnd.randint(-a, a)
    return tuple(max(0, min(255, v + d)) for v in c) + (255,)


def camo_fill(px, x0, y0, w, h, rnd):
    """Цифровой камуфляж: пятна из квадратов 2×2 с кластеризацией."""
    cells = {}
    for y in range(y0, y0 + h, 2):
        for x in range(x0, x0 + w, 2):
            prev = cells.get((x - 2, y)) or cells.get((x, y - 2))
            c = prev if prev is not None and rnd.random() < 0.55 else rnd.choice(CAMO)
            cells[(x, y)] = c
            for dy in range(2):
                for dx in range(2):
                    if x + dx < x0 + w and y + dy < y0 + h: px[x + dx, y + dy] = jitter(c, 5, rnd)


def solid(px, x0, y0, w, h, c, rnd, a=6):
    for y in range(y0, y0 + h):
        for x in range(x0, x0 + w): px[x, y] = jitter(c, a, rnd)


def text(px, x0, y0, s, c, scale=1):
    x = x0
    for ch in s:
        g = FONT[ch]
        for j, row in enumerate(g):
            for i, v in enumerate(row):
                if v == '#':
                    for a in range(scale):
                        for b in range(scale): px[x + i * scale + a, y0 + j * scale + b] = c + (255,)
        if ch == 'Ц':                                 # хвостик
            for a in range(scale):
                for b in range(scale): px[x + 2 * scale + a, y0 + 5 * scale + b] = c + (255,)
        x += 4 * scale


R2 = lambda x, y, w, h: (2 * x, 2 * y, 2 * w, 2 * h)   # прямоугольник раскладки 64 → 128


def skin(seed, kind, mask=False):
    """kind: 'tcc' | 'commander' | 'recruit' | 'guard' | 'doctor' | 'cook' | 'driver'; mask — балаклава и чёрные перчатки."""
    rnd = random.Random(seed)
    img = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    px = img.load()
    skin_c = rnd.choice([(224, 180, 150), (210, 165, 135), (230, 190, 160), (200, 150, 120)])
    hair = rnd.choice([(70, 45, 30), (30, 25, 20), (120, 85, 50), (90, 90, 90)])
    # голова (кожа), волосы/стрижка
    for r in ((8, 0, 8, 8), (16, 0, 8, 8), (0, 8, 8, 8), (8, 8, 8, 8), (16, 8, 8, 8), (24, 8, 8, 8)): solid(px, *R2(*r), skin_c, rnd, 5)
    short = kind == 'recruit'
    hc = hair if not short else tuple(int((a * 0.45 + b * 0.55) * 0.85) for a, b in zip(skin_c, hair))   # новобранцы — под машинку
    solid(px, *R2(8, 0, 8, 8), hc, rnd, 6)
    for (x, y) in ((0, 8), (16, 8), (24, 8)): solid(px, *R2(x, y, 8, 2 if short else 3), hc, rnd, 6)
    solid(px, *R2(24, 8, 8, 8), hc, rnd, 6)
    # лицо (передняя грань головы 8..15 × 8..15 → 16..31 × 16..31): строгое — прямые густые брови со сведёнными
    # внутренними краями, узкие глаза, тень носа, сжатые губы, щетина/усы; часть работников — в балаклавах
    fx, fy = 16, 16
    dark = lambda c, k: tuple(max(0, int(v * k)) for v in c)
    shade = lambda dx, dy, k: px.__setitem__((fx + dx, fy + dy), jitter(dark(skin_c, k), 3, rnd))
    for dy in range(16):                                              # объём: виски и низ лица чуть темнее
        for dx in range(16):
            k = 1.0 - 0.07 * (dx in (0, 1, 14, 15)) - 0.05 * (dy >= 13) - 0.06 * (dy in (6, 7))
            if k < 1.0: shade(dx, dy, k)
    brow = dark(hair, 0.55) if not mask else (20, 20, 22)
    for dx in (2, 3, 4, 5, 10, 11, 12, 13): px[fx + dx, fy + 7] = jitter(brow, 3, rnd)      # брови
    for dx in (5, 6, 9, 10): px[fx + dx, fy + 8] = jitter(brow, 3, rnd)                   # сведены к переносице
    eye_w, iris = (236, 232, 226), rnd.choice([(52, 40, 30), (40, 56, 70), (64, 70, 52)])
    for c0 in (2, 11):                                                 # узкие глаза: белок–радужка–белок, сверху — веко
        px[fx + c0, fy + 9] = jitter(dark(eye_w, 0.78), 3, rnd)        # уголок в тени
        px[fx + c0 + 1, fy + 9] = jitter(iris, 2, rnd)
        px[fx + c0 + 2, fy + 9] = jitter(eye_w, 3, rnd)
        for dx in (c0, c0 + 1, c0 + 2): shade(dx, 8, 0.78) if dx not in (5, 6, 9, 10) else None
    for dx in (2, 3, 4, 5, 10, 11, 12, 13): shade(dx, 10, 0.9)                            # мешки/тень под глазами
    for dy in (9, 10): shade(8, dy, 0.82)                                                  # тень носа
    for dx in (7, 8): shade(dx, 11, 0.72)                                                  # низ носа
    shade(6, 11, 0.86); shade(9, 11, 0.86)
    lip = (int(skin_c[0] * 0.62), int(skin_c[1] * 0.45), int(skin_c[2] * 0.42))
    for dx in range(5, 11): px[fx + dx, fy + 13] = jitter(lip, 3, rnd)                    # сжатые губы
    shade(4, 13, 0.8); shade(11, 13, 0.8)                                                  # уголки вниз
    beard = rnd.random() if kind != 'recruit' else 0.0
    stub = tuple(int(a * 0.62 + b * 0.38) for a, b in zip(dark(skin_c, 0.86), dark(hair, 0.9)))
    mix = 0.0 if beard < 0.25 else 0.45 if beard < 0.8 else 0.85       # чисто выбрит / щетина / борода
    for dy in range(11, 16):
        for dx in range(1, 15):
            if dy == 13 and 5 <= dx <= 10: continue
            if dy == 11 and 6 <= dx <= 9 and mix < 0.8: continue         # под носом щетина реже
            m = mix * (0.8 if dy == 11 or dx in (1, 14) else 1.0)
            if m <= 0: continue
            base = px[fx + dx, fy + dy][:3]
            c = tuple(int(a * (1 - m) + b * m) for a, b in zip(base, stub if mix < 0.8 else dark(hair, 0.85)))
            px[fx + dx, fy + dy] = jitter(c, 3, rnd)
    if kind != 'recruit' and rnd.random() < 0.4:
        for dx in range(5, 11): px[fx + dx, fy + 12] = jitter(dark(hair, 0.75), 3, rnd)   # усы
    if mask:
        knit = (24, 25, 27)
        for r in ((8, 0, 8, 8), (16, 0, 8, 8), (0, 8, 8, 8), (16, 8, 8, 8), (24, 8, 8, 8)): solid(px, *R2(*r), knit, rnd, 4)
        for dy in range(16):                                          # лицо закрыто, кроме прорези для глаз
            for dx in range(16):
                if not (7 <= dy <= 10 and 1 <= dx <= 14): px[fx + dx, fy + dy] = jitter(knit, 4, rnd)
        for dx in range(1, 15): px[fx + dx, fy + 7] = jitter((18, 18, 20), 2, rnd)          # кромка прорези
        for dx in range(1, 15): px[fx + dx, fy + 10] = jitter((30, 30, 32), 2, rnd)
    # кепка (слой головы 32..63): верх + 2 ряда по бокам, козырёк спереди
    if kind not in ('recruit', 'doctor', 'cook'):
        cap = (55, 60, 42) if kind != 'commander' else (40, 44, 32)
        camo_fill(px, *R2(40, 0, 8, 8), rnd) if kind != 'commander' else solid(px, *R2(40, 0, 8, 8), cap, rnd, 4)
        for (x, y) in ((32, 8), (40, 8), (48, 8), (56, 8)):
            if kind == 'commander': solid(px, *R2(x, y, 8, 3), cap, rnd, 4)
            else: camo_fill(px, *R2(x, y, 8, 3), rnd)
        for dx in range(0, 16): px[80 + dx, 22] = (35, 38, 28, 255)            # козырёк — тень над глазами
        if kind == 'commander':                                                 # кокарда
            px[87, 18] = (230, 200, 40, 255); px[88, 18] = (230, 200, 40, 255)
    # туловище, руки, ноги — камуфляж (врач — белый халат, повар — белая куртка и фартук)
    white = kind in ('doctor', 'cook')
    fillf = (lambda *r: solid(px, *r, (232, 234, 236), rnd, 5)) if white else (lambda *r: camo_fill(px, *r, rnd))
    for r in ((20, 16, 8, 4), (28, 16, 8, 4), (16, 20, 4, 12), (20, 20, 8, 12), (28, 20, 4, 12), (32, 20, 8, 12)): fillf(*R2(*r))
    for r in ((44, 16, 4, 4), (48, 16, 4, 4), (40, 20, 4, 12), (44, 20, 4, 12), (48, 20, 4, 12), (52, 20, 4, 12)): fillf(*R2(*r))
    for r in ((4, 16, 4, 4), (8, 16, 4, 4), (0, 20, 4, 12), (4, 20, 4, 12), (8, 20, 4, 12), (12, 20, 4, 12)):
        if kind == 'doctor': solid(px, *R2(*r), (40, 50, 70), rnd, 4)     # тёмные брюки под халатом
        else: camo_fill(px, *R2(*r), rnd)
    if kind == 'doctor':
        for y in range(40, 64): px[47, y] = (200, 202, 205, 255); px[48, y] = (200, 202, 205, 255)        # шов халата
        for (x, y) in ((44, 46), (51, 46)): px[x, y] = (180, 30, 30, 255); px[x + 1, y] = (180, 30, 30, 255)   # крестик
        for x in range(42, 54, 1): px[x, 41] = (60, 110, 160, 255) if 44 <= x <= 51 else px[x, 41]            # стетоскоп
    if kind == 'cook':
        solid(px, 42, 48, 12, 14, (245, 245, 245), rnd, 3)                # фартук
        solid(px, 80, 0, 16, 16, (248, 248, 248), rnd, 2)                 # колпак сверху (слой шапки)
        for (x, y) in ((64, 16), (80, 16), (96, 16), (112, 16)): solid(px, x, y, 16, 6, (248, 248, 248), rnd, 2)
    # кисти рук — кожа, ботинки — чёрные, ремень
    hand = (30, 30, 32) if mask else skin_c                                  # в балаклаве — чёрные тактические перчатки
    for x in range(80, 112):
        for y in (60, 61, 62, 63): px[x, y] = jitter(hand, 4, rnd)
    for y in range(32, 40):
        for x in range(96, 104): px[x, y] = jitter(hand, 4, rnd)          # низ кисти
    for x in range(0, 32):
        for y in range(56, 64): px[x, y] = jitter((28, 26, 24), 3, rnd)
    for x in range(32, 80): px[x, 60] = (40, 36, 30, 255); px[x, 61] = (40, 36, 30, 255)                    # ремень
    if kind in ('tcc', 'commander', 'guard'):
        # шеврон на груди: тёмная планка с надписью, флаг над ней
        lab = "ТЦК" if kind != 'guard' else "ЗСУ"
        solid(px, 42, 43, 13, 8, (25, 28, 30), rnd, 2)
        text(px, 43, 44, lab, (235, 235, 235))
        for x in range(44, 48):
            px[x, 54] = (40, 90, 200, 255); px[x, 55] = (240, 200, 40, 255)
        # надпись на спине крупно
        solid(px, 64, 42, 16, 12, (25, 28, 30), rnd, 2)
        text(px, 66, 45, lab, (235, 235, 235))
        # флаг на правом плече
        for x in range(82, 86):
            px[x, 42] = (40, 90, 200, 255); px[x, 43] = (40, 90, 200, 255)
            px[x, 44] = (240, 200, 40, 255); px[x, 45] = (240, 200, 40, 255)
    if kind == 'commander':                                     # планшет-папка на боку
        solid(px, 32, 48, 6, 10, (90, 60, 35), rnd, 4)
    return img


def faces(u, v, w, h, d):
    """UV-раскладка куба Minecraft: DOWN, UP, WEST(правый борт), NORTH(перед), EAST(левый борт), SOUTH(зад)."""
    return {'down': (u + d, v, w, d), 'up': (u + d + w, v, w, d), 'west': (u, v + d, d, h),
            'north': (u + d, v + d, w, h), 'east': (u + d + w, v + d, d, h), 'south': (u + 2 * d + w, v + d, w, h)}


def bus():
    """Тёмно-синий микроавтобус в духе VW Transporter (геометрия — tools/bus_geom.py, текстура 512×256).
    Правый борт (модельный −X = грань west, как правая рука у мобов): сдвижная дверь и её направляющая; левый (+X, west): дверь водителя, лючок бака.
    Внутренние грани (стыки коробок) прозрачные — изнутри салон открыт: сиденья, пол, обшивка потолка."""
    import sys, os
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from bus_geom import PARTS, TEX_W, TEX_H
    rnd = random.Random(11)
    img = Image.new("RGBA", (TEX_W, TEX_H), (0, 0, 0, 0))
    px = img.load()
    NAVY = (27, 42, 78)
    BLACK = (26, 27, 29)
    GLASS = (17, 21, 27)
    CHROME = (186, 191, 197)
    SEAM = (13, 20, 38)
    CLEAR = (0, 0, 0, 0)

    def navy(Yh, k=0):
        """Металлик: светлее к крыше, темнее к порогу; k — доп. сдвиг яркости."""
        t = (Yh - 4) / 30.0
        c = tuple(int(v * (0.86 + 0.24 * t) + k) for v in NAVY)
        return jitter(c, 2, rnd)

    def glass(a, b, sky=0.0):
        """a — по горизонтали 0..1, b — по вертикали 0..1 (0 — верх): тонировка с отражением неба сверху и бликом."""
        t = (1 - b)
        c = (int(GLASS[0] + 22 * t + 40 * sky * t), int(GLASS[1] + 28 * t + 48 * sky * t), int(GLASS[2] + 36 * t + 60 * sky * t))
        if abs((a * 2.2 + b * 0.9) % 1.0 - 0.5) < 0.07: c = tuple(min(255, v + 30) for v in c)
        return jitter(c, 2, rnd)

    def F(name):
        u, v, x, y, z, w, h, d, pose = PARTS[name]
        return faces(u, v, w, h, d), (w, h, d)

    def fill(rect, fn):
        x0, y0, w, h = rect
        for j in range(h):
            for i in range(w): px[x0 + i, y0 + j] = fn(i, j, w, h)

    def clear(name, *keys):
        fc, _ = F(name)
        for k in keys: fill(fc[k], lambda i, j, w, h: CLEAR)

    def side(name, Ytop, z0, fn):
        """Борта: fn(z, Yh, side) → цвет; z — модельная z (перед −), Yh — высота; side = 'L' (west, +X) / 'R' (east, −X)."""
        fc, (w, h, d) = F(name)
        for key, sd in (('west', 'R'), ('east', 'L')):          # west = модельный minX = правый борт машины
            x0, y0, ww, hh = fc[key]
            for j in range(hh):
                for i in range(ww):
                    f = (ww - 1 - i) if key == 'west' else i            # f — от переднего края
                    px[x0 + i, y0 + j] = fn(z0 + f + 0.5, Ytop - j - 0.5, sd)

    # ---------------- нижняя часть кузова: пороги, арки, двери ----------------
    ARCH = ((-24, 6), (24, 6))

    def lower_px(z, Yh, sd):
        for (zc, yc) in ARCH:
            r2 = (z - zc) ** 2 + (Yh - yc) ** 2
            if r2 < 7.2 ** 2: return jitter((14, 14, 16), 2, rnd)
            if r2 < 8.3 ** 2: return jitter(BLACK, 2, rnd)                  # накладка арки
        if Yh < 6.0: return jitter(BLACK, 2, rnd)                             # пластиковый порог
        if 16.5 < Yh < 17.5: return navy(Yh, 22)                              # рёбро-«молдинг» по борту
        if 15.5 < Yh < 16.5: return navy(Yh, -7)
        for zs in (-30.5, -9.5) + ((13.5,) if sd == 'R' else ()):            # стыки дверей
            if abs(z - zs) < 0.5 and Yh > 6: return jitter(SEAM, 2, rnd)
        if sd == 'L' and abs(z - -12) < 1 and 15 < Yh < 16: return jitter(BLACK, 1, rnd)      # ручка водителя
        if sd == 'R' and abs(z - -12) < 1 and 15 < Yh < 16: return jitter(BLACK, 1, rnd)
        if sd == 'R' and abs(z - -7) < 1 and 14 < Yh < 15: return jitter(BLACK, 1, rnd)       # ручка сдвижной
        if sd == 'L' and abs(z - 30) < 1.2 and 14.5 < Yh < 16.5: return navy(Yh, -6)          # лючок бака
        if abs(z - -29.5) < 0.6 and 15 < Yh < 16: return (235, 140, 35, 255)                # повторитель
        return navy(Yh)
    side('lower', 19, -31, lower_px)
    fc, _ = F('lower')
    fill(fc['up'], lambda i, j, w, h: jitter((34, 34, 36), 2, rnd))          # днище (видимый низ — регион 'up')
    clear('lower', 'down', 'north')                                          # видимый верх — регион 'down'
    # зад нижней части: дверь багажника, ручка, номер
    def rear_low(i, j, w, h):
        Yh = 19 - j - 0.5
        if i in (0, w - 1) and Yh > 6: return navy(Yh, -6)
        if 7.5 < Yh < 8.5 and 12 <= i <= 17: return jitter(CHROME, 3, rnd)
        return navy(Yh)
    fill(fc['south'], rear_low)
    x, y, w, h = fc['south']
    plate(px, x + 9, y + 6)
    for xx in range(x + 8, x + 22): px[xx, y + 5] = jitter(BLACK, 1, rnd); px[xx, y + 10] = jitter(BLACK, 1, rnd)

    # ---------------- верхняя часть: окна, стойки, крыша ----------------
    def upper_px(z, Yh, sd):
        if Yh > 33: return navy(Yh, 10)                                          # кромка крыши
        if Yh < 20: return navy(Yh)                                              # подоконная линия
        win = 20.5 < Yh < 32.2
        if sd == 'R' and 19.6 < Yh < 20.4 and z > 13: return jitter(SEAM, 1, rnd)   # направляющая сдвижной двери
        if z < -10:                                                             # окно двери кабины
            return glass((z + 18) / 8, (32 - Yh) / 12) if win else navy(Yh)
        if z < -8: return jitter(BLACK, 2, rnd)                                  # стойка B
        if z < 31:
            if abs(z - 13.5) < 0.6 or (sd == 'L' and abs(z - 13.5) < 0.6): return jitter(BLACK, 2, rnd)
            return glass((z + 8) / 39, (32 - Yh) / 12) if win else navy(Yh)
        if z < 37: return glass((z - 31) / 6, (32 - Yh) / 12) if (win and Yh > 21) else navy(Yh)
        return navy(Yh)                                                          # стойка D
    side('upper', 34, -18, upper_px)
    fc, _ = F('upper')
    def roof(i, j, w, h):
        c = navy(34, 16)
        if i in (3, w - 4): c = navy(34, 6)                                     # водостоки
        if j % 12 == 6 and 4 < i < w - 5: c = navy(34, 12)
        return c
    fill(fc['down'], roof)                                                   # крыша = видимый верх
    def rear_up(i, j, w, h):
        Yh = 34 - j - 0.5
        if i <= 1 or i >= w - 2:                                                # вертикальные фонари
            if 22 < Yh < 32: return (182, 22, 24, 255) if Yh > 25 else (230, 140, 40, 255) if Yh > 23.5 else (220, 220, 220, 255)
            return navy(Yh)
        if j == 0 and 12 <= i <= 17: return (190, 20, 20, 255)                 # стоп-сигнал
        if 3 <= i <= w - 4 and 21 < Yh < 32.5:
            if i in (3, w - 4) or Yh < 21.7 or Yh > 31.8: return jitter(BLACK, 1, rnd)
            return glass((i - 3) / (w - 6), (32 - Yh) / 11)
        return navy(Yh)
    fill(fc['south'], rear_up)
    clear('upper', 'up', 'north')

    # ---------------- кабина: ступени (боковые окна у стойки A) ----------------
    for nm, top in (('s1', 22), ('s2', 25), ('s3', 29), ('s4', 31)):
        def stp(z, Yh, sd):
            if Yh < 20: return navy(Yh)
            return glass(0.3, (32 - Yh) / 12)
        side(nm, top, PARTS[nm][4], stp)
        clear(nm, 'up', 'down', 'north', 'south')

    # ---------------- лобовое стекло, капот, морда ----------------
    fc, (w, h, d) = F('ws')
    def ws_top(i, j, ww, hh):
        if i == 0 or i == ww - 1 or j == 0 or j >= hh - 2: return jitter(BLACK, 1, rnd)
        if j == hh - 3 and (3 <= i <= 12 or 17 <= i <= 26): return jitter((12, 12, 13), 1, rnd)   # дворники
        return glass(i / ww, j / hh, sky=0.9)                              # j=0 — верхний край стекла (у крыши)
    fill(fc['down'], ws_top)                                                 # наружная сторона стекла
    for k in ('west', 'east', 'north', 'south'): fill(fc[k], lambda i, j, ww, hh: jitter(BLACK, 1, rnd))
    fill(fc['up'], lambda i, j, ww, hh: jitter((96, 104, 112), 2, rnd))      # изнутри — светлее (виден из салона)
    fc, _ = F('hood')
    fill(fc['down'], lambda i, j, ww, hh: navy(17, 8 if i in (6, ww - 7) else 4))
    for k in ('west', 'east', 'north'): fill(fc[k], lambda i, j, ww, hh: navy(16))
    fill(fc['up'], lambda i, j, ww, hh: CLEAR)
    fill(fc['south'], lambda i, j, ww, hh: jitter(BLACK, 1, rnd))           # «жабо» под стеклом с дворниками
    fc, _ = F('nose')
    def nose_front(i, j, ww, hh):
        Yh = 15 - j - 0.5
        if Yh > 10.5:                                                           # фары и решётка с хромом
            r = j
            if i <= 7 or i >= ww - 8:
                k = i if i <= 7 else ww - 1 - i
                if r == 0 or r == 3 or k == 0 or k == 7: return jitter((70, 74, 80), 2, rnd)
                if k in (2, 3) and r in (1, 2): return (250, 250, 238, 255)
                if r == 2: return (232, 236, 240, 255)                          # ДХО-полоска
                return jitter((200, 206, 214), 3, rnd)
            if r in (0, 2): return jitter(CHROME, 3, rnd)
            return jitter((16, 16, 18), 2, rnd)
        return navy(Yh)
    fill(fc['north'], nose_front)
    side('nose', 15, -38, lambda z, Yh, sd: (235, 140, 35, 255) if (z < -36.5 and 11 < Yh < 13) else navy(Yh))
    clear('nose', 'down', 'south')
    fill(fc['up'], lambda i, j, ww, hh: jitter((30, 30, 32), 1, rnd))

    # ---------------- бамперы ----------------
    fc, _ = F('bumpf')
    for k in fc: fill(fc[k], lambda i, j, ww, hh: jitter(BLACK, 2, rnd))
    x, y, ww, hh = fc['north']
    for j in range(2, 5):
        for i in range(7, ww - 7): px[x + i, y + j] = (14, 14, 15, 255) if (i + j) % 2 else (34, 35, 37, 255)   # нижняя решётка
    for i in (2, 3, ww - 4, ww - 3): px[x + i, y + 3] = (236, 236, 226, 255)                                      # противотуманки
    plate(px, x + 10, y + 0)
    fc, _ = F('bumpr')
    for k in fc: fill(fc[k], lambda i, j, ww, hh: jitter(BLACK, 2, rnd))
    x, y, ww, hh = fc['south']
    for i in (1, 2, ww - 3, ww - 2): px[x + i, y + 1] = (150, 20, 20, 255)

    # ---------------- колёса: круглые (углы прозрачные) ----------------
    fc, _ = F('wfr')
    for k in ('north', 'south', 'up', 'down'):
        fill(fc[k], lambda i, j, ww, hh: jitter((20, 20, 22), 2, rnd) if (j % 3) else jitter((34, 34, 36), 2, rnd))
    for k in ('west', 'east'):
        def wheel(i, j, ww, hh):
            r = math.hypot(i + 0.5 - ww / 2, j + 0.5 - hh / 2)
            if r > 6.05: return CLEAR
            if r > 4.1: return jitter((22, 22, 24), 2, rnd)
            a = math.atan2(j + 0.5 - hh / 2, i + 0.5 - ww / 2)
            if r < 1.2: return (60, 62, 66, 255)
            if r > 3.3: return jitter((120, 124, 130), 3, rnd)
            return jitter((168, 172, 178), 3, rnd) if math.cos(5 * a) > -0.2 else (54, 56, 60, 255)
        fill(fc[k], wheel)

    # ---------------- зеркала ----------------
    fc, _ = F('mirr')
    for k in fc: fill(fc[k], lambda i, j, ww, hh: jitter(BLACK, 2, rnd))
    fill(fc['south'], lambda i, j, ww, hh: (70, 80, 92, 255) if 0 < i < ww - 1 and 0 < j < hh - 1 else jitter(BLACK, 1, rnd))

    # ---------------- салон ----------------
    fc, _ = F('dash')
    for k in fc: fill(fc[k], lambda i, j, ww, hh: jitter((36, 37, 40), 2, rnd))
    x, y, ww, hh = fc['down']
    for j in range(hh):
        for i in range(ww): px[x + i, y + j] = jitter((30, 31, 33), 2, rnd)
    for (u, v, w, h) in ((256, 0, 194, 69),):                                  # пол — рифлёная резина
        for j in range(h):
            for i in range(w): px[u + i, v + j] = jitter((40, 40, 42), 2, rnd) if (i + j) % 4 else jitter((30, 30, 32), 2, rnd)
    for j in range(56):                                                        # потолок — серая обшивка
        for i in range(168): px[256 + i, 72 + j] = jitter((196, 196, 190), 3, rnd)
    for j in range(16):                                                        # ткань сидений
        for i in range(80): px[256 + i, 132 + j] = jitter((86, 92, 106), 4, rnd) if (i // 2 + j // 2) % 2 else jitter((74, 80, 94), 4, rnd)
    img.save(OUT + 'bus.png')


def plate(px, x, y):
    """Номерной знак 12×4: синяя полоска UA слева, точки-символы."""
    for yy in range(y, y + 4):
        for xx in range(x, x + 12): px[xx, yy] = (245, 245, 245, 255)
        px[x, yy] = (30, 70, 180, 255); px[x + 1, yy] = (30, 70, 180, 255)
    for xx in (x + 3, x + 4, x + 6, x + 7, x + 8, x + 10):
        px[xx, y + 1] = (20, 20, 20, 255); px[xx, y + 2] = (20, 20, 20, 255)


if __name__ == "__main__":
    import os
    os.makedirs(OUT + 'tcc', exist_ok=True)
    for i in range(6): skin(100 + i, 'tcc', mask=i % 2 == 1).save(OUT + f'tcc/tcc_{i}.png')       # каждый второй — в балаклаве
    skin(200, 'commander').save(OUT + 'tcc/commander.png')
    for i in range(4): skin(300 + i, 'recruit').save(OUT + f'tcc/recruit_{i}.png')
    for i in range(3): skin(400 + i, 'guard', mask=i == 2).save(OUT + f'tcc/guard_{i}.png')
    skin(500, 'doctor').save(OUT + 'tcc/doctor.png')
    skin(600, 'cook').save(OUT + 'tcc/cook.png')
    skin(700, 'driver').save(OUT + 'tcc/driver.png')
    bus()
    print("ok")
