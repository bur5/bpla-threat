"""Текстуры для облав: работники ТЦК (пиксельная форма ММ-14, кепка, шеврон «ТЦК» на груди и надпись на спине),
командир (тёмная кепка, планшет), новобранцы учебки (без шевронов, стрижка), бус (белый микроавтобус).
Скины 128×128 (двойное разрешение раскладки 64×64 — модель та же, детали вдвое мельче)."""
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


def skin(seed, kind):
    """kind: 'tcc' | 'commander' | 'recruit' | 'guard'."""
    rnd = random.Random(seed)
    img = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    px = img.load()
    skin_c = rnd.choice([(224, 180, 150), (210, 165, 135), (230, 190, 160), (200, 150, 120)])
    hair = rnd.choice([(70, 45, 30), (30, 25, 20), (120, 85, 50), (90, 90, 90)])
    # голова (кожа), волосы/стрижка
    for r in ((8, 0, 8, 8), (16, 0, 8, 8), (0, 8, 8, 8), (8, 8, 8, 8), (16, 8, 8, 8), (24, 8, 8, 8)): solid(px, *R2(*r), skin_c, rnd, 5)
    short = kind == 'recruit'
    hc = tuple(int(v * (0.85 if short else 1)) for v in (hair if not short else (skin_c[0] - 60, skin_c[1] - 60, skin_c[2] - 60)))
    solid(px, *R2(8, 0, 8, 8), hc, rnd, 6)
    for (x, y) in ((0, 8), (16, 8), (24, 8)): solid(px, *R2(x, y, 8, 2 if short else 3), hc, rnd, 6)
    solid(px, *R2(24, 8, 8, 8), hc, rnd, 6)
    # лицо (передняя грань головы 8..15 × 8..15 → 16..31 × 16..31)
    fx, fy = 16, 16
    for (dx, c) in ((3, (245, 245, 245)), (4, (40, 30, 25)), (10, (40, 30, 25)), (11, (245, 245, 245))):
        for k in range(2): px[fx + dx, fy + 8 + k] = c + (255,)
    for dx in (2, 3, 4, 5, 10, 11, 12, 13): px[fx + dx, fy + 6] = tuple(int(v * 0.5) for v in hair) + (255,)      # брови
    for dx in range(5, 11): px[fx + dx, fy + 12] = (150, 90, 80, 255)                                         # рот
    if rnd.random() < 0.5 and kind != 'recruit':
        for dx in range(5, 11): px[fx + dx, fy + 11] = tuple(int(v * 0.6) for v in hair) + (255,)            # усы
    for dx in range(2, 14): px[fx + dx, fy + 14] = jitter(tuple(int(v * 0.92) for v in skin_c), 4, rnd)     # щетина/тень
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
    for x in range(80, 112):
        for y in (60, 61, 62, 63): px[x, y] = jitter(skin_c, 4, rnd)
    for y in range(32, 40):
        for x in range(96, 104): px[x, y] = jitter(skin_c, 4, rnd)          # низ кисти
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
    """Белый микроавтобус 256×256 под BusModel: кузов 32×36×88, капот 32×16×10, колёса, бамперы, зеркала.
    Правый борт (WEST): перед справа в текстуре, сдвижная дверь. Левый (EAST): перед слева, дверь водителя."""
    rnd = random.Random(7)
    img = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    px = img.load()
    white, glass, dark, seam = (234, 236, 238), (28, 34, 40), (30, 30, 32), (178, 182, 186)
    def rect(x, y, w, h, c, a=3):
        solid(px, x, y, w, h, c, rnd, a)
    def win(x, y, w, h):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                hl = (xx - x + (yy - y)) % 11 == 0          # блик
                px[xx, yy] = (70, 82, 92, 255) if hl else jitter(glass, 3, rnd)
    B = faces(0, 0, 32, 36, 88)
    for k in ('down',): rect(*B[k], (52, 52, 54))
    rect(*B['up'], (222, 225, 228))
    x, y, w, h = B['up']
    for yy in range(y + 6, y + h - 6, 14):                     # рёбра крыши
        for xx in range(x + 2, x + w - 2): px[xx, yy] = (200, 203, 206, 255)
    # борта: f — расстояние от переднего края кузова (0..88)
    for side in ('west', 'east'):
        x, y, w, h = B[side]
        rect(x, y, w, h, white)
        col = (lambda f: x + w - 1 - f) if side == 'west' else (lambda f: x + f)
        for f in range(88):
            for r in range(36):
                X = col(f)
                if 5 <= r <= 15:                                  # окна
                    if 2 <= f <= 13: px[X, y + r] = jitter(glass, 3, rnd)            # окно кабины
                    elif 18 <= f <= 40 or 44 <= f <= 64 or 68 <= f <= 84:
                        if r >= 6: px[X, y + r] = jitter(glass, 3, rnd)
                if r == 26: px[X, y + r] = (205, 208, 212, 255)                       # молдинг
                if r >= 33: px[X, y + r] = jitter((60, 62, 64), 3, rnd)                # нижний пластик
        # колёсные арки (передняя f 2..14, задняя 70..82) — тёмные полукруги
        for (a, b) in ((1, 15), (69, 83)):
            cx = (a + b) / 2
            for f in range(a, b + 1):
                for r in range(27, 36):
                    if ((f - cx) / 7.2) ** 2 + ((r - 36) / 9.0) ** 2 < 1: px[col(f), y + r] = (24, 24, 26, 255)
        # двери: кабина (f 1..15), сдвижная справа (f 17..41)
        for f in (1, 15) + ((17, 41) if side == 'west' else ()):
            for r in range(3, 33): px[col(f), y + r] = seam + (255,)
        for f in (11, 12): px[col(f), y + 19] = (90, 92, 96, 255)                    # ручка кабины
        if side == 'west':
            for f in (20, 21, 22): px[col(f), y + 20] = (90, 92, 96, 255)            # ручка сдвижной
            for f in range(17, 42): px[col(f), y + 3] = seam + (255,)                  # направляющая
        # бак/указатель поворота
        px[col(16), y + 22] = (240, 150, 40, 255)
    # перед кузова: лобовое стекло (низ закрыт капотом)
    x, y, w, h = B['north']
    rect(x, y, w, h, white)
    win(x + 2, y + 3, w - 4, 13)
    for xx in range(x + 2, x + w - 2): px[xx, y + 2] = (40, 40, 44, 255)              # уплотнитель
    # зад: две створки с окнами, фонари, номер
    x, y, w, h = B['south']
    rect(x, y, w, h, white)
    win(x + 3, y + 5, 12, 11); win(x + 17, y + 5, 12, 11)
    for yy in range(y + 2, y + 33): px[x + 16, yy] = seam + (255,)
    for yy in range(y + 8, y + 24):
        for xx in (x, x + 1, x + w - 2, x + w - 1): px[xx, yy] = (190, 25, 25, 255) if yy < y + 20 else (240, 150, 40, 255)
    plate(px, x + 10, y + 27)
    for yy in range(y + 33, y + 36):
        for xx in range(x, x + w): px[xx, yy] = jitter((60, 62, 64), 3, rnd)
    # капот
    Hd = faces(0, 126, 32, 16, 10)
    for k in ('up', 'west', 'east', 'south'): rect(*Hd[k], white)
    rect(*Hd['down'], (50, 50, 52))
    x, y, w, h = Hd['north']
    rect(x, y, w, h, white)
    for yy in range(y + 3, y + 9):
        for xx in range(x + 8, x + w - 8): px[xx, yy] = (35, 36, 40, 255) if (yy - y) % 2 else (70, 72, 76, 255)   # решётка
    for yy in range(y + 2, y + 7):
        for xx in list(range(x + 1, x + 7)) + list(range(x + w - 7, x + w - 1)): px[xx, yy] = (245, 240, 200, 255)
    for xx in (x + 1, x + w - 2): px[xx, y + 8] = (240, 150, 40, 255)
    for yy in range(y + 11, y + 16):
        for xx in range(x, x + w): px[xx, yy] = jitter((58, 60, 62), 3, rnd)
    plate(px, x + 10, y + 11)
    x, y, w, h = Hd['up']                                       # дворники
    for xx in range(x + 4, x + 14): px[xx, y + 8] = (30, 30, 30, 255)
    for xx in range(x + 18, x + 28): px[xx, y + 8] = (30, 30, 30, 255)
    # колёса: шина + диск на боковинах
    Wh = faces(0, 154, 4, 12, 12)
    for k, r in Wh.items(): rect(*r, (24, 24, 26))
    for k in ('west', 'east'):
        x, y, w, h = Wh[k]
        for yy in range(y + 3, y + 9):
            for xx in range(x + 3, x + 9): px[xx, yy] = (150, 152, 158, 255) if (xx - x - 6) ** 2 + (yy - y - 6) ** 2 > 2 else (90, 92, 96, 255)
    # бамперы и зеркала — тёмный пластик
    for r in faces(40, 154, 34, 4, 3).values(): rect(*r, (56, 58, 60))
    for r in faces(40, 164, 34, 4, 2).values(): rect(*r, (56, 58, 60))
    for r in faces(120, 154, 3, 4, 2).values(): rect(*r, (40, 42, 44))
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
    for i in range(4): skin(100 + i, 'tcc').save(OUT + f'tcc/tcc_{i}.png')
    skin(200, 'commander').save(OUT + 'tcc/commander.png')
    for i in range(3): skin(300 + i, 'recruit').save(OUT + f'tcc/recruit_{i}.png')
    for i in range(2): skin(400 + i, 'guard').save(OUT + f'tcc/guard_{i}.png')
    skin(500, 'doctor').save(OUT + 'tcc/doctor.png')
    skin(600, 'cook').save(OUT + 'tcc/cook.png')
    skin(700, 'driver').save(OUT + 'tcc/driver.png')
    bus()
    print("ok")
