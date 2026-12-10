"""Быстрый предпросмотр интерьеров генератора: блоки сцены рисуются кубиками плоских цветов
(по ключевым словам имени блока), крыша срезается по max_y. Для проверки расстановки, не для красоты."""
import math, re
from PIL import Image, ImageDraw

COL = [
    ('sea_lantern', (215, 235, 228)), ('froglight', (240, 232, 214)), ('glowstone', (240, 205, 120)), ('lantern', (235, 190, 90)),
    ('torch', (250, 210, 90)), ('glass_pane', (190, 215, 228)), ('glass', (190, 215, 228)), ('iron_bars', (120, 122, 126)),
    ('iron_trapdoor', (175, 175, 175)), ('iron_door', (190, 190, 190)), ('iron_block', (210, 210, 210)), ('anvil', (70, 70, 72)),
    ('bookshelf', (120, 80, 50)), ('lectern', (160, 120, 70)), ('barrel', (120, 88, 52)), ('chest', (160, 115, 50)),
    ('crafting_table', (140, 100, 60)), ('furnace', (110, 110, 110)), ('smoker', (100, 90, 80)), ('cauldron', (70, 70, 74)),
    ('bed', (170, 40, 40)), ('wool', None), ('banner', (60, 90, 190)), ('sign', (180, 150, 100)),
    ('flower_pot', (120, 70, 50)), ('potted', (60, 120, 50)), ('leaves', (60, 110, 40)), ('grass_block', (90, 140, 60)),
    ('dirt_path', (150, 125, 80)), ('dirt', (125, 90, 60)), ('sand', (215, 200, 150)), ('gravel', (130, 125, 120)),
    ('water', (60, 90, 200)), ('quartz', (235, 230, 225)), ('calcite', (225, 225, 220)), ('diorite', (200, 200, 200)),
    ('andesite', (140, 140, 140)), ('smooth_stone', (165, 165, 165)), ('stone_brick', (120, 120, 120)), ('cobblestone', (115, 115, 115)),
    ('blackstone', (45, 40, 45)), ('deepslate', (75, 75, 80)), ('brick', (150, 80, 65)), ('mud_brick', (140, 110, 85)),
    ('stripped_dark_oak', (75, 55, 35)), ('dark_oak', (65, 42, 22)), ('stripped_spruce', (115, 90, 55)), ('spruce', (110, 80, 50)),
    ('stripped_birch', (200, 180, 130)), ('birch', (195, 175, 120)), ('jungle', (160, 115, 80)), ('acacia', (170, 95, 50)),
    ('mangrove', (120, 55, 50)), ('cherry', (220, 170, 165)), ('bamboo', (200, 180, 90)), ('crimson', (120, 50, 70)), ('warped', (50, 120, 115)),
    ('oak', (165, 135, 85)), ('hay', (200, 170, 60)), ('carpet', None), ('concrete_powder', None), ('concrete', None),
    ('terracotta', None), ('stained', None), ('copper', (190, 110, 80)), ('chain', (60, 60, 65)), ('stone', (125, 125, 125)),
]
DYES = {'white': (232, 232, 230), 'light_gray': (160, 160, 155), 'gray': (85, 88, 92), 'black': (28, 28, 32), 'brown': (110, 72, 45),
        'red': (160, 40, 35), 'orange': (220, 115, 30), 'yellow': (235, 195, 45), 'lime': (110, 180, 40), 'green': (75, 95, 40),
        'cyan': (40, 125, 135), 'light_blue': (90, 160, 215), 'blue': (50, 60, 160), 'purple': (110, 45, 155), 'magenta': (170, 65, 160),
        'pink': (225, 135, 160)}


def color(name):
    n = name.split('[')[0].replace('minecraft:', '')
    for k, c in COL:
        if k in n:
            if c is None:
                for d in sorted(DYES, key=len, reverse=True):
                    if n.startswith(d + '_'):
                        c = DYES[d]
                        if 'terracotta' in n: c = tuple(int(v * 0.8 + 30) for v in c)
                        return c
                return (160, 100, 75) if 'terracotta' in n else (200, 200, 200)
            return c
    return (180, 120, 200)          # неизвестное — сиреневым, чтобы бросалось в глаза


def thin(name):
    n = name.split('[')[0]
    return any(k in n for k in ('carpet', 'pressure_plate', 'rail', 'sign', 'banner', 'button', 'torch', 'flower', 'tripwire'))


def render(S, x1, y1, z1, x2, y2, z2, out, eye=None, size=(900, 600), fov=50):
    cx, cy, cz = (x1 + x2) / 2, y1 + 1, (z1 + z2) / 2
    if eye is None: eye = (cx + (x2 - x1) * 0.25, y2 + max(x2 - x1, z2 - z1) * 1.05, z2 + (z2 - z1) * 0.35)
    f = [cx - eye[0], cy - eye[1], cz - eye[2]]
    n = math.sqrt(sum(a * a for a in f)); f = [a / n for a in f]
    r = [-f[2], 0, f[0]]; n = math.hypot(r[0], r[2]); r = [r[0] / n, 0, r[2] / n]
    u = [r[1] * f[2] - r[2] * f[1], r[2] * f[0] - r[0] * f[2], r[0] * f[1] - r[1] * f[0]]
    W, H = size
    k = (H / 2) / math.tan(math.radians(fov) / 2)

    def P(p):
        d = [p[0] - eye[0], p[1] - eye[1], p[2] - eye[2]]
        c = (sum(a * b for a, b in zip(d, r)), sum(a * b for a, b in zip(d, u)), sum(a * b for a, b in zip(d, f)))
        return c

    polys = []
    solid = lambda v: v not in (None, '#air', '#keep') and not v.startswith('#')
    for x in range(x1, x2 + 1):
        for y in range(y1, y2 + 1):
            for z in range(z1, z2 + 1):
                v = S.get(x, y, z)
                if not solid(v): continue
                c = color(v)
                h = 0.08 if thin(v) else 1.0
                faces = []
                if not solid(S.get(x, y + 1, z)) or y == y2 or h < 1: faces.append(('t', [(x, y + h, z), (x + 1, y + h, z), (x + 1, y + h, z + 1), (x, y + h, z + 1)], 1.0))
                for (dx, dz, sh) in ((1, 0, 0.8), (-1, 0, 0.7), (0, 1, 0.9), (0, -1, 0.75)):
                    nb = S.get(x + dx, y, z + dz)
                    if solid(nb) and not thin(nb) and h == 1 and x1 <= x + dx <= x2 and z1 <= z + dz <= z2: continue
                    if dx == 1: q = [(x + 1, y, z), (x + 1, y + h, z), (x + 1, y + h, z + 1), (x + 1, y, z + 1)]
                    elif dx == -1: q = [(x, y, z), (x, y + h, z), (x, y + h, z + 1), (x, y, z + 1)]
                    elif dz == 1: q = [(x, y, z + 1), (x, y + h, z + 1), (x + 1, y + h, z + 1), (x + 1, y, z + 1)]
                    else: q = [(x, y, z), (x, y + h, z), (x + 1, y + h, z), (x + 1, y, z)]
                    nrm = (dx, 0, dz)
                    ctr = [sum(p[i] for p in q) / 4 for i in range(3)]
                    if sum(nrm[i] * (eye[i] - ctr[i]) for i in range(3)) <= 0: continue
                    faces.append(('s', q, sh))
                for _, q, sh in faces:
                    cs = [P(p) for p in q]
                    if min(c_[2] for c_ in cs) <= 0.5: continue
                    polys.append((sum(c_[2] for c_ in cs) / 4, [(W / 2 + k * c_[0] / c_[2], H / 2 - k * c_[1] / c_[2]) for c_ in cs], tuple(int(a * sh) for a in c)))
    img = Image.new('RGB', size, (150, 190, 230))
    d = ImageDraw.Draw(img)
    for _, pts, col in sorted(polys, key=lambda t: -t[0]):
        d.polygon(pts, fill=col, outline=tuple(max(0, a - 25) for a in col))
    img.save(out)
    return img
