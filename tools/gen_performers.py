"""Текстуры артистов концерта (собственные образы, не копии реальных людей):
look 0 «Пані Конфетті» — малиновое платье в пайетках, золотой пояс, вінок из цветов с лентами, светлые кудри;
look 1 «Мадам Перо» — изумрудный комбинезон, золотые эполеты, белые перчатки, плюмаж и обруч с камнем, чёрное каре;
look 2 «Діва Соняшник» — платье цвета подсолнуха с синей отделкой, соняшник-ореол, рыжая коса.
Для каждого образа — дива и 4 танцора (2 девушки, 2 парня) в тех же цветах. Плюс гастрольный фургон.
PNG 128×256 (раскладка 64×128, вдвое мельче пиксель)."""
import math, os, random, sys
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from performer_geom import EXTRA
from gen_tcc_textures import jitter, faces

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../src/main/resources/assets/bpla_threat/textures/entity/performer/')
S = 2
CLEAR = (0, 0, 0, 0)

LOOKS = [
    dict(dress=(205, 38, 112), accent=(232, 186, 58), hair=(236, 206, 120), lips=(196, 30, 84), shadow=(150, 60, 170),
         skin=(238, 196, 170), shoes=(232, 186, 58)),
    dict(dress=(18, 132, 96), accent=(226, 182, 60), hair=(28, 24, 26), lips=(150, 20, 40), shadow=(30, 110, 90),
         skin=(226, 186, 156), shoes=(20, 20, 22), gloves=(245, 245, 245)),
    dict(dress=(242, 190, 28), accent=(38, 88, 196), hair=(160, 70, 36), lips=(200, 60, 60), shadow=(60, 110, 210),
         skin=(240, 200, 172), shoes=(38, 88, 196)),
]


class Tex:
    def __init__(s):
        s.img = Image.new("RGBA", (64 * S, 128 * S), CLEAR)
        s.px = s.img.load()

    def rect(s, x, y, w, h, fn):
        """Прямоугольник в единицах раскладки; fn(i, j, W, H) → цвет для каждого пикселя PNG."""
        X, Y, W, H = x * S, y * S, w * S, h * S
        for j in range(H):
            for i in range(W):
                c = fn(i, j, W, H)
                if c is not None: s.px[X + i, Y + j] = c


def sequin(base, rnd):
    """Пайетки: основа с дрожанием, светлые и тёмные чешуйки, редкие белые блики."""
    def f(i, j, W, H):
        r = rnd.random()
        if r < 0.018: return (250, 250, 245, 255)
        if r < 0.11: return jitter(tuple(min(255, v + 38) for v in base), 6, rnd)
        if r < 0.19: return jitter(tuple(max(0, v - 30) for v in base), 6, rnd)
        return jitter(base, 7, rnd)
    return f


def solid(c, rnd, a=4):
    return lambda i, j, W, H: jitter(c, a, rnd)


# раскладка гуманоида 64×64 (части: голова, шапка-слой, тело, руки, ноги)
HEAD = [(8, 0, 8, 8), (16, 0, 8, 8), (0, 8, 8, 8), (8, 8, 8, 8), (16, 8, 8, 8), (24, 8, 8, 8)]
HAT = {'top': (40, 0, 8, 8), 'right': (32, 8, 8, 8), 'front': (40, 8, 8, 8), 'left': (48, 8, 8, 8), 'back': (56, 8, 8, 8)}
BODY = [(20, 16, 8, 4), (28, 16, 8, 4), (16, 20, 4, 12), (20, 20, 8, 12), (28, 20, 4, 12), (32, 20, 8, 12)]
RARM = [(44, 16, 4, 4), (48, 16, 4, 4), (40, 20, 4, 12), (44, 20, 4, 12), (48, 20, 4, 12), (52, 20, 4, 12)]
LARM = [(36, 48, 4, 4), (40, 48, 4, 4), (32, 52, 4, 12), (36, 52, 4, 12), (40, 52, 4, 12), (44, 52, 4, 12)]
RLEG = [(4, 16, 4, 4), (8, 16, 4, 4), (0, 20, 4, 12), (4, 20, 4, 12), (8, 20, 4, 12), (12, 20, 4, 12)]
LLEG = [(20, 48, 4, 4), (24, 48, 4, 4), (16, 52, 4, 12), (20, 52, 4, 12), (24, 52, 4, 12), (28, 52, 4, 12)]


def face(t, rnd, L, diva, female, smile=True):
    """Лицо 16×16 (PNG) на передней грани головы: тени, глаза, брови, губы; у дивы — ресницы, тени, румяна, серьги."""
    px = t.px
    fx, fy = 8 * S, 8 * S
    sk = L['skin']
    dk = lambda c, k: tuple(max(0, int(v * k)) for v in c)
    for dy in range(16):
        for dx in range(16):
            k = 1.0 - 0.06 * (dx in (0, 1, 14, 15)) - 0.04 * (dy >= 14)
            px[fx + dx, fy + dy] = jitter(dk(sk, k), 3, rnd)
    hair = L['hair'] if diva else rnd.choice([(40, 30, 24), (120, 80, 40), (200, 170, 100), (70, 40, 26), (20, 20, 22)])
    brow = dk(hair, 0.6) if hair[0] > 60 else (30, 26, 24)
    for dx in (3, 4, 5, 10, 11, 12): px[fx + dx, fy + 7] = jitter(brow, 3, rnd)
    if diva or female:
        for dx in (2, 3, 4, 5, 10, 11, 12, 13): px[fx + dx, fy + 8] = jitter(L['shadow'] if diva else dk(sk, 0.85), 5, rnd)   # тени для век
    iris = rnd.choice([(50, 90, 150), (70, 50, 30), (60, 110, 70)]) if not diva else (40, 70, 140)
    for c0 in (2, 11):
        px[fx + c0, fy + 9] = jitter((236, 232, 228), 3, rnd)
        px[fx + c0 + 1, fy + 9] = jitter(iris, 2, rnd)
        px[fx + c0 + 2, fy + 9] = jitter((236, 232, 228), 3, rnd)
        if diva or female:
            for dx in (c0 - 1, c0, c0 + 1, c0 + 2, c0 + 3):
                if 0 <= dx < 16: px[fx + dx, fy + 8] = (24, 20, 22, 255) if dx in (c0 - 1, c0 + 3) or diva else px[fx + dx, fy + 8]   # ресницы
    for dy in (9, 10, 11): px[fx + 8, fy + dy] = jitter(dk(sk, 0.86), 2, rnd)              # нос
    px[fx + 7, fy + 11] = jitter(dk(sk, 0.78), 2, rnd); px[fx + 8, fy + 11] = jitter(dk(sk, 0.78), 2, rnd)
    if diva or female:
        for (dx, dy) in ((2, 11), (3, 11), (12, 11), (13, 11)): px[fx + dx, fy + dy] = jitter((236, 150, 150), 6, rnd)   # румяна
    lip = L['lips'] if (diva or female) else dk(sk, 0.62)
    for dx in range(6, 10): px[fx + dx, fy + 13] = jitter(lip, 3, rnd)
    if smile:
        px[fx + 5, fy + 12] = jitter(dk(lip, 0.85), 3, rnd); px[fx + 10, fy + 12] = jitter(dk(lip, 0.85), 3, rnd)   # лёгкая улыбка
        if diva:
            for dx in range(7, 9): px[fx + dx, fy + 14] = jitter(dk(lip, 0.85), 3, rnd)                       # нижняя губа
    if diva:                                                                                               # серьги
        for (x, y) in ((0, 12), (0, 13), (15, 12), (15, 13)): px[fx + x, fy + y] = jitter(L['accent'], 8, rnd)
    return hair


def hair_layer(t, rnd, hair, style):
    """Волосы: голова (верх и бока) + объёмный слой-шапка. style: curls | bob | braid | short | pony."""
    for r in HEAD:
        if r == (8, 8, 8, 8): continue
        t.rect(*r, lambda i, j, W, H: jitter(hair, 8, rnd) if (r != (0, 8, 8, 8) and r != (16, 8, 8, 8)) or j < (12 if style != 'short' else 5) else None)
    t.rect(8, 8, 8, 8, lambda i, j, W, H: jitter(hair, 8, rnd) if j < (3 if style != 'short' else 2) else None)   # чёлка/линия волос
    curl = lambda i, j, W, H: (jitter(tuple(min(255, v + 25) for v in hair), 6, rnd) if (i // 2 + j // 2) % 2 else jitter(hair, 8, rnd))
    if style in ('curls', 'bob', 'braid', 'pony'):
        t.rect(*HAT['top'], curl)
        for k in ('right', 'left', 'back'):
            depth = 16 if style in ('curls', 'bob') else 10
            t.rect(*HAT[k], lambda i, j, W, H: curl(i, j, W, H) if j < depth else None)
        t.rect(*HAT['front'], lambda i, j, W, H: curl(i, j, W, H) if j < 3 or (style in ('curls', 'bob') and (i < 2 or i >= W - 2) and j < 14) else None)
        if style == 'braid':
            t.rect(*HAT['back'], lambda i, j, W, H: jitter(tuple(max(0, v - 25) for v in hair), 6, rnd) if 6 <= i <= 9 else (curl(i, j, W, H) if j < 6 else None))


def gown(t, rnd, L, kind):
    """kind: diva | dancer_f | dancer_m."""
    d, a = L['dress'], L['accent']
    if kind == 'diva':
        for r in BODY + RLEG + LLEG: t.rect(*r, sequin(d, rnd))
        for r in RARM + LARM: t.rect(*r, sequin(d, rnd))
        # пояс и окантовка
        t.rect(20, 28, 8, 1, solid(a, rnd, 8)); t.rect(32, 28, 8, 1, solid(a, rnd, 8)); t.rect(16, 28, 4, 1, solid(a, rnd, 8)); t.rect(28, 28, 4, 1, solid(a, rnd, 8))
        for r in (RLEG[2:] + LLEG[2:]):
            x, y, w, h = r
            t.rect(x, y + h - 1, w, 1, solid(L['shoes'], rnd, 6))
        if 'gloves' in L:
            for r in RARM[2:] + LARM[2:]:
                x, y, w, h = r
                t.rect(x, y + 5, w, h - 5, solid(L['gloves'], rnd, 3))
            t.rect(48, 16, 4, 4, solid(L['gloves'], rnd, 3)); t.rect(40, 48, 4, 4, solid(L['gloves'], rnd, 3))
            t.rect(44, 16, 4, 4, solid(a, rnd, 8)); t.rect(36, 48, 4, 4, solid(a, rnd, 8))            # эполеты
        else:
            for r in RARM[2:] + LARM[2:]:
                x, y, w, h = r
                t.rect(x, y + 9, w, h - 9, solid(L['skin'], rnd, 4))                               # кисти
            t.rect(48, 16, 4, 4, solid(L['skin'], rnd, 3)); t.rect(40, 48, 4, 4, solid(L['skin'], rnd, 3))
        t.rect(22, 20, 4, 1, solid(L['skin'], rnd, 3))                                            # вырез
        t.rect(23, 21, 2, 2, solid(a, rnd, 10))                                                   # брошь
    else:
        top = d if kind == 'dancer_f' else a
        bot = a if kind == 'dancer_f' else (30, 30, 34)
        for r in BODY: t.rect(*r, sequin(top, rnd))
        for r in RARM + LARM:
            x, y, w, h = r
            if h == 12:
                t.rect(x, y, w, 5, sequin(top, rnd))
                t.rect(x, y + 5, w, h - 5, solid(L['skin'], rnd, 4))
            else:
                t.rect(x, y, w, h, sequin(top, rnd) if y in (16, 48) and x in (44, 36) else solid(L['skin'], rnd, 4))
        for r in RLEG + LLEG: t.rect(*r, sequin(bot, rnd) if kind == 'dancer_f' else solid(bot, rnd, 5))
        for r in (RLEG[2:] + LLEG[2:]):
            x, y, w, h = r
            t.rect(x, y + h - 1, w, 1, solid((245, 245, 245) if kind == 'dancer_m' else L['shoes'], rnd, 4))
        if kind == 'dancer_f':                                                                      # голые голени у юбки
            for r in (RLEG[2:] + LLEG[2:]):
                x, y, w, h = r
                t.rect(x, y + 6, w, h - 7, solid(L['skin'], rnd, 4))
        else:
            t.rect(20, 28, 8, 1, solid((20, 20, 22), rnd, 3)); t.rect(32, 28, 8, 1, solid((20, 20, 22), rnd, 3))


def headpiece(t, rnd, L, look):
    """Головные уборы: заполняются только части своего образа (остальные прозрачные)."""
    for name, (u, v, x, y, z, w, h, d, pose, looks) in EXTRA.items():
        if look not in looks: continue
        fc = faces(u, v, w, h, d)
        if name.startswith('wr_f'):
            col = rnd.choice([(220, 40, 50), (250, 210, 40), (60, 110, 220), (250, 250, 250), (240, 120, 170)])
            for r in fc.values(): t.rect(*r, solid(col, rnd, 12))
            t.rect(fc['down'][0], fc['down'][1], 1, 1, solid((250, 220, 60), rnd, 6))                 # серединка цветка
        elif name.startswith('wr_rib'):
            col = (40, 90, 210) if name.endswith('1') else (240, 200, 40)
            for r in fc.values(): t.rect(*r, solid(col, rnd, 8))
        elif name.startswith('wr_'):
            for r in fc.values():
                t.rect(*r, lambda i, j, W, H: rnd.choice([(250, 210, 40, 255), (230, 50, 60, 255), (250, 250, 250, 255)]) if rnd.random() < 0.18
                       else jitter((56, 124, 46), 12, rnd))
        elif name.startswith('pl_'):
            def feather(i, j, W, H, name=name):
                cx = W / 2 - 0.5
                if abs(i - cx) > (W / 2) * (0.35 + 0.65 * min(1, j / (H * 0.35))): return CLEAR
                if abs(i - cx) < 0.6: return jitter((200, 190, 210), 4, rnd)                        # стержень
                base = (250, 250, 252) if name == 'pl_c' else (150, 80, 200)
                return jitter(base if j > 3 else (200, 150, 240), 10, rnd)
            for k, r in fc.items(): t.rect(*r, feather)
        elif name.startswith('bd_gem'):
            for r in fc.values(): t.rect(*r, solid((40, 200, 120), rnd, 12))
        elif name.startswith('bd_'):
            for r in fc.values(): t.rect(*r, lambda i, j, W, H: jitter(L['accent'], 14, rnd) if (i // 2) % 2 else jitter((250, 236, 180), 8, rnd))
        elif name.startswith('sf_'):
            def flower(i, j, W, H):
                cx, cy = W / 2 - 0.5, H / 2 - 0.5
                rr = math.hypot(i - cx, j - cy) / (W / 2)
                ang = math.atan2(j - cy, i - cx)
                petal = 0.78 + 0.22 * abs(math.cos(ang * 7))
                if rr > petal: return CLEAR
                if rr < 0.42: return jitter((90, 55, 25), 10, rnd) if (i + j) % 2 else jitter((60, 36, 16), 8, rnd)
                return jitter((250, 200, 30), 10, rnd) if rr < petal - 0.08 else jitter((220, 150, 20), 8, rnd)

            def flower_back(i, j, W, H):                                                     # с изнанки — зелёная чашечка
                c = flower(i, j, W, H)
                if c == CLEAR: return c
                cx, cy = W / 2 - 0.5, H / 2 - 0.5
                rr = math.hypot(i - cx, j - cy) / (W / 2)
                return jitter((70, 120, 40), 10, rnd) if rr < 0.55 else jitter((230, 180, 30), 10, rnd)
            t.rect(*fc['north'], flower)
            t.rect(*fc['south'], flower_back)


def make(look, kind, seed):
    rnd = random.Random(seed)
    L = dict(LOOKS[look])
    t = Tex()
    for r in HEAD: t.rect(*r, solid(L['skin'], rnd, 4))
    diva = kind == 'diva'
    female = kind != 'dancer_m'
    if not diva: L['skin'] = rnd.choice([(232, 190, 160), (210, 160, 130), (180, 130, 100), (236, 200, 176)])
    for r in HEAD: t.rect(*r, solid(L['skin'], rnd, 4))
    hair = face(t, rnd, L, diva, female)
    style = ['curls', 'bob', 'braid'][look] if diva else (rnd.choice(['pony', 'bob', 'curls']) if female else 'short')
    hair_layer(t, rnd, hair, style)
    gown(t, rnd, L, kind)
    if diva: headpiece(t, rnd, L, look)
    elif female and look == 0:                                                     # у танцовщиц — маленькие цветы в волосах
        pass
    return t.img


def tour_van():
    """Гастрольный фургон: та же развёртка, что у буса (bus.png), перекрашенная: фиолетовый металлик,
    розово-золотые волны по бортам, золотые диски колёс."""
    src = Image.open(os.path.join(OUT, '../bus.png')).convert('RGBA')
    px = src.load()
    W, H = src.size
    rnd = random.Random(5)
    for y in range(H):
        for x in range(W):
            r, g, b, a = px[x, y]
            if a == 0: continue
            # тёмно-синий металлик кузова → фиолетовый
            if b > r + 25 and b > g + 15 and r < 70:
                k = (r + g + b) / (27 + 42 + 78)
                px[x, y] = (int(110 * k), int(36 * k), int(140 * k), a)
            elif 150 < r < 200 and abs(r - g) < 12 and abs(g - b) < 12 and y >= 113 and y < 137:   # диски → золото
                px[x, y] = (230, 186, 60, a)
    # волны на бортах (нижняя часть кузова)
    from bus_geom import PARTS
    u, v, x0, y0, z0, w, h, d, pose = PARTS['lower']
    for (fx, fy, fw, fh) in ((u, v + d, d, h), (u + d + w, v + d, d, h)):
        for i in range(fw):
            for j in range(fh):
                wave = 4 + 2.2 * math.sin(i / 5.0)
                if abs(j - wave) < 1.1: px[fx + i, fy + j] = (245, 120, 200, 255)
                elif abs(j - wave - 2.4) < 0.9: px[fx + i, fy + j] = (240, 200, 70, 255)
                elif rnd.random() < 0.012 and j < 9: px[fx + i, fy + j] = (255, 240, 160, 255)
    src.save(os.path.join(OUT, '../bus_tour.png'))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for look in range(3):
        make(look, 'diva', 900 + look).save(OUT + f'diva_{look}.png')
        for i in range(4):
            make(look, 'dancer_f' if i % 2 == 0 else 'dancer_m', 1000 + look * 10 + i).save(OUT + f'dancer_{look}_{i}.png')
    tour_van()
    print("ok")
