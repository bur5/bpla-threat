"""Предпросмотр кубических моделей Minecraft (бус, работники) без запуска игры.
Каждая грань куба режется на тексели; тексели рисуются как четырёхугольники с сортировкой по глубине.
Соглашения те же, что у генератора текстур (tools/gen_tcc_textures.py → faces()):
north = перед (−Z), south = зад (+Z), west = борт +X, east = борт −X, up = верх, down = низ.
Текстура на гранях — «как видно снаружи»: u слева направо, v сверху вниз."""
import math
from PIL import Image, ImageDraw


def faces(u, v, w, h, d):
    return {'down': (u + d, v, w, d), 'up': (u + d + w, v, w, d), 'west': (u, v + d, d, h),
            'north': (u + d, v + d, w, h), 'east': (u + d + w, v + d, d, h), 'south': (u + 2 * d + w, v + d, w, h)}


def rot(p, rx, ry, rz):
    x, y, z = p
    # порядок как у ModelPart: Z, затем Y, затем X (применяем к вектору: сначала X)
    if rx:
        c, s = math.cos(rx), math.sin(rx)
        y, z = y * c - z * s, y * s + z * c
    if ry:
        c, s = math.cos(ry), math.sin(ry)
        x, z = x * c + z * s, -x * s + z * c
    if rz:
        c, s = math.cos(rz), math.sin(rz)
        x, y = x * c - y * s, x * s + y * c
    return (x, y, z)


class Box:
    """Куб в координатах модели Minecraft (y вниз). pose = (ox, oy, oz, rx, ry, rz) — как PartPose."""

    def __init__(s, u, v, x, y, z, w, h, d, pose=(0, 0, 0, 0, 0, 0), ts=1, inflate=0.0):
        s.u, s.v, s.x, s.y, s.z, s.w, s.h, s.d, s.pose = u, v, x, y, z, w, h, d, pose
        s.ts, s.inf = ts, inflate

    def world(s, p):
        ox, oy, oz, rx, ry, rz = s.pose
        q = rot(p, rx, ry, rz)
        # как в игре: scale(-1,-1,1) и разворот на 180° → (x, -y, -z); земля на y=24; перед модели (−Z) смотрит в +Z
        return (q[0] + ox, 24 - (q[1] + oy), -(q[2] + oz))

    def quads(s):
        """Грани в точности как ModelPart.Cube: вершины и углы UV (u2,v1),(u1,v1),(u1,v2),(u2,v2)."""
        g = s.inf
        x0, y0, z0 = s.x - g, s.y - g, s.z - g
        x1, y1, z1 = s.x + s.w + g, s.y + s.h + g, s.z + s.d + g
        t = s.ts
        u, v, w, h, d = s.u * t, s.v * t, s.w * t, s.h * t, s.d * t
        V = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        f0, f1, f2, f3, f4, f5 = u, u + d, u + d + w, u + d + w + w, u + d + w + d, u + d + w + d + w
        f6, f7, f8 = v, v + d, v + d + h
        P = {'top': ((5, 4, 0, 1), f1, f6, f2, f7), 'bottom': ((2, 3, 7, 6), f2, f7, f3, f6),
             'right': ((0, 4, 7, 3), f0, f7, f1, f8), 'front': ((1, 0, 3, 2), f1, f7, f2, f8),
             'left': ((5, 1, 2, 6), f2, f7, f4, f8), 'back': ((4, 5, 6, 7), f4, f7, f5, f8)}
        cen = s.world(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
        for k, (idx, u1, v1, u2, v2) in P.items():
            pts = [s.world(V[i]) for i in idx]
            yield k, pts, (u1, v1, u2, v2), cen


def render(boxes, tex, out, eye, target, size=(640, 420), fov=38, bg=(150, 190, 230), ground=True):
    W, H = size
    ex, ey, ez = eye
    tx, ty, tz = target
    f = [tx - ex, ty - ey, tz - ez]
    n = math.sqrt(sum(a * a for a in f)); f = [a / n for a in f]
    r = [f[1] * 0 - f[2] * 1, f[2] * 0 - f[0] * 0, f[0] * 1 - f[1] * 0]        # f × up
    n = math.sqrt(sum(a * a for a in r)); r = [a / n for a in r]
    u = [r[1] * f[2] - r[2] * f[1], r[2] * f[0] - r[0] * f[2], r[0] * f[1] - r[1] * f[0]]
    k = (H / 2) / math.tan(math.radians(fov) / 2)

    def cam(p):
        d = [p[0] - ex, p[1] - ey, p[2] - ez]
        return (sum(a * b for a, b in zip(d, r)), sum(a * b for a, b in zip(d, u)), sum(a * b for a, b in zip(d, f)))

    def proj(c):
        return (W / 2 + k * c[0] / c[2], H / 2 - k * c[1] / c[2])

    img = Image.new("RGB", size, bg)
    dr = ImageDraw.Draw(img)
    if ground:
        g = []
        for i in range(-12, 13):
            for j in range(-12, 13):
                cs = [cam((i * 16 + a, 0, j * 16 + b)) for a, b in ((0, 0), (16, 0), (16, 16), (0, 16))]
                if min(c[2] for c in cs) <= 1: continue
                col = (96, 140, 70) if (i + j) % 2 else (102, 146, 74)
                g.append((sum(c[2] for c in cs), [proj(c) for c in cs], col))
        for _, pts, col in sorted(g, key=lambda t: -t[0]): dr.polygon(pts, fill=col)
    px = tex.load()
    polys = []
    for b in boxes:
        for name, pts, (u1, v1, u2, v2), bc in b.quads():
            if u1 == u2 or v1 == v2: continue
            P0, P1, P2, P3 = pts                    # (u2,v1) (u1,v1) (u1,v2) (u2,v2)
            fc = [sum(p[i] for p in pts) / 4 for i in range(3)]
            nrm = [fc[i] - bc[i] for i in range(3)]
            if all(abs(a) < 1e-6 for a in nrm):     # плоскость нулевой толщины — обе стороны
                nrm = None
            if nrm is not None and sum(nrm[i] * (eye[i] - fc[i]) for i in range(3)) <= 0: continue

            def at(sv, tv):                          # sv: 0 → u1, 1 → u2;  tv: 0 → v1, 1 → v2
                top = [P1[i] + (P0[i] - P1[i]) * sv for i in range(3)]
                bot = [P2[i] + (P3[i] - P2[i]) * sv for i in range(3)]
                return [top[i] + (bot[i] - top[i]) * tv for i in range(3)]
            ua, ub = sorted((u1, u2)); va, vb = sorted((v1, v2))
            for ty in range(int(va), int(vb)):
                for tx in range(int(ua), int(ub)):
                    c = px[tx, ty]
                    if len(c) == 4 and c[3] < 128: continue
                    s0, s1 = (tx - u1) / (u2 - u1), (tx + 1 - u1) / (u2 - u1)
                    t0, t1 = (ty - v1) / (v2 - v1), (ty + 1 - v1) / (v2 - v1)
                    cs = [cam(at(a, bq)) for a, bq in ((s0, t0), (s1, t0), (s1, t1), (s0, t1))]
                    if min(cc[2] for cc in cs) <= 1: continue
                    shade = {'top': 1.0, 'front': 0.92, 'back': 0.92, 'right': 0.8, 'left': 0.8, 'bottom': 0.6}[name]
                    polys.append((sum(cc[2] for cc in cs) / 4, [proj(cc) for cc in cs], tuple(int(v * shade) for v in c[:3])))
    for _, pts, col in sorted(polys, key=lambda t: -t[0]):
        dr.polygon(pts, fill=col, outline=col)
    img.save(out)
    return img
