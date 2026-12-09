"""Превью шаблона: вид сверху (верхний непрозрачный блок, затенение по высоте) и разрезы по этажам."""
import numpy as np, hashlib
from PIL import Image

COL = {"grass_block": (96, 150, 60), "gravel": (130, 126, 122), "coarse_dirt": (112, 82, 58), "podzol": (92, 66, 40), "water": (50, 90, 200),
       "gray_concrete": (70, 72, 76), "white_concrete": (225, 228, 230), "smooth_stone": (160, 160, 160), "iron_bars": (110, 110, 115),
       "bricks": (150, 85, 70), "stone_bricks": (125, 125, 125), "dark_oak_planks": (66, 44, 22), "spruce_planks": (114, 84, 48),
       "oak_planks": (160, 130, 80), "white_terracotta": (210, 178, 160), "light_gray_concrete": (140, 140, 134), "sand": (218, 210, 160),
       "deepslate_tiles": (55, 55, 58), "polished_andesite": (132, 134, 133), "red_concrete": (142, 32, 32), "yellow_concrete": (240, 175, 20),
       "blue_concrete": (45, 47, 143), "green_concrete": (73, 91, 36), "black_concrete": (10, 12, 16), "cobweb": (220, 220, 220),
       "tuff": (108, 109, 102), "mud_bricks": (137, 103, 79), "andesite": (136, 136, 136), "stone": (125, 125, 125), "cyan_terracotta": (86, 91, 91)}


def color(name):
    if name is None or name.startswith("#"): return None
    n = name.split("[")[0].replace("minecraft:", "")
    for k in (n, n.replace("_stairs", "").replace("_slab", "").replace("_wall", "")):
        if k in COL: return COL[k]
    if "glass" in n: return (170, 200, 220)
    if "leaves" in n: return (60, 110, 40)
    if "log" in n or "wood" in n: return (100, 75, 45)
    if "carpet" in n or "wool" in n: return (150, 120, 120)
    h = hashlib.md5(n.encode()).digest()
    return (80 + h[0] % 140, 80 + h[1] % 140, 80 + h[2] % 140)


def top(S, path, scale=3, y0=None):
    W, H, D = S.g.shape
    img = Image.new("RGB", (W, D), (30, 60, 30))
    px = img.load()
    lut = [color(p) for p in S.pal]
    for x in range(W):
        col = S.g[x]
        for z in range(D):
            c = col[:, z]
            for y in range(H - 1 if y0 is None else y0, -1, -1):
                v = c[y]
                if v <= 1: continue
                rgb = lut[v]
                if rgb is None: continue
                k = 0.65 + 0.35 * min(1, y / 30)
                px[x, z] = tuple(int(a * k) for a in rgb)
                break
    img.resize((W * scale, D * scale), Image.NEAREST).save(path)


def slice_(S, path, y, scale=4, box=None):
    W, H, D = S.g.shape
    x1, z1, x2, z2 = box or (0, 0, W - 1, D - 1)
    img = Image.new("RGB", (x2 - x1 + 1, z2 - z1 + 1), (0, 0, 0))
    px = img.load()
    lut = [color(p) for p in S.pal]
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            v = S.g[x, y, z]
            rgb = lut[v] if v > 1 else None
            if rgb is None:
                v2 = S.g[x, y - 1, z]
                rgb = tuple(int(a * 0.5) for a in (lut[v2] or (0, 0, 0))) if v2 > 1 and lut[v2] else (20, 20, 20)
            px[x - x1, z - z1] = rgb
    img.resize(((x2 - x1 + 1) * scale, (z2 - z1 + 1) * scale), Image.NEAREST).save(path)
