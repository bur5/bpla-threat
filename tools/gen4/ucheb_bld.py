"""Здания учебки: кирпичная/силикатная коробка с окнами по этажам, цоколь, пилястры, карниз, пологая двускатная
кровля (шифер или крашеная жесть), крыльцо с козырьком, табличка; внутри — поэтажные планы (arch.plan_floor)."""
import random
from core import *
from furniture import *
import arch
from arch import plan_floor, stair_core, parquet, wall_line, Room, furnish
import ucheb_rooms as R

# палитры: стена, вариация стены, цоколь, обрамление окон, кровля (материал ступеней/плит), карниз
STYLES = {
    "brick": dict(wall="bricks", wall2="mud_bricks", base="polished_andesite", trim="smooth_stone", roof="andesite", eave="stone_brick"),
    "silicate": dict(wall="calcite", wall2="diorite", base="stone_bricks", trim="smooth_stone", roof="andesite", eave="stone_brick"),
    "plaster": dict(wall="white_terracotta", wall2="light_gray_terracotta", base="stone_bricks", trim="smooth_quartz", roof="oxidized_cut_copper", eave="smooth_quartz"),
    "yellow": dict(wall="yellow_terracotta", wall2="white_terracotta", base="polished_andesite", trim="smooth_quartz", roof="oxidized_cut_copper", eave="smooth_quartz"),
    "concrete": dict(wall="light_gray_concrete", wall2="andesite", base="polished_andesite", trim="smooth_stone", roof="cobbled_deepslate", eave="polished_andesite"),
    "hangar": dict(wall="light_gray_concrete", wall2="gray_concrete", base="polished_andesite", trim="smooth_stone", roof="weathered_cut_copper", eave="polished_andesite"),
}
FH = 5          # от пола до пола
CORR_DECOR = []


def roof_mat(m):
    """Материал ступеней/плит по имени кровли."""
    return m


def wall_block(P, x, y, z):
    return B(P["wall2"]) if (x * 7 + y * 5 + z * 3) % 17 == 0 else B(P["wall"])


def shell(x1, z1, x2, z2, floors, P, win_every=4, win_skip=(), win_w=2, door_cells=()):
    """Наружные стены 1 блок: цоколь (2 ряда), стены, окна 2×2 на каждом этаже, подоконники и перемычки,
    угловые пилястры, межэтажный пояс, карниз. Возвращает уровень верхнего перекрытия."""
    top = G - 1 + floors * FH
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            if not (x in (x1, x2) or z in (z1, z2)): continue
            for y in range(G - 1, top + 1):
                st = B(P["base"]) if y <= G else wall_block(P, x, y, z)
                S.set(x, y, z, st)
            # пилястры по углам и межэтажные пояса
            if (x in (x1, x2)) and (z in (z1, z2)):
                for y in range(G + 1, top + 1): S.set(x, y, z, B(P["trim"]))
    for f in range(floors):
        yF = G - 1 + f * FH
        if f > 0:
            for x in range(x1, x2 + 1):
                for z in (z1, z2):
                    S.set(x, yF, z, B(P["trim"]))
            for z in range(z1, z2 + 1):
                for x in (x1, x2):
                    S.set(x, yF, z, B(P["trim"]))
        # окна по длинным сторонам
        for face, plane, a0, a1 in (('north', z1, x1, x2), ('south', z2, x1, x2), ('west', x1, z1, z2), ('east', x2, z1, z2)):
            ax = 'x' if face in ('north', 'south') else 'z'
            out = FACES[face]
            span = a1 - a0
            n = max(0, (span - 3) // win_every)
            off = a0 + (span - (n - 1) * win_every - win_w) // 2 + 1 if n > 0 else a0
            for k in range(n):
                u = off + k * win_every
                if any(abs(u - c) <= 1 for c in win_skip if c is not None) and face == 'south': continue
                if any((face, u + i) in door_cells and f == 0 for i in range(win_w)): continue
                for i in range(win_w):
                    for dy in (2, 3):
                        x, z = (u + i, plane) if ax == 'x' else (plane, u + i)
                        S.set(x, yF + dy, z, pane(None, ax))
                    x, z = (u + i, plane) if ax == 'x' else (plane, u + i)
                    S.set(x + out[0], yF + 1, z + out[1], B(f"{P['trim']}_slab", type="top", waterlogged="false") if P['trim'] != "smooth_quartz" else B("smooth_quartz_slab", type="top", waterlogged="false"))
                    S.set(x, yF + 4, z, B(P["trim"]))
    # карниз: перевёрнутые ступени по периметру
    em = P["eave"]
    for x in range(x1 - 1, x2 + 2):
        for z, f in ((z1 - 1, 'south'), (z2 + 1, 'north')):
            S.set(x, top, z, stairs_st(em, f, "top"))
    for z in range(z1, z2 + 1):
        for x, f in ((x1 - 1, 'east'), (x2 + 1, 'west')):
            S.set(x, top, z, stairs_st(em, f, "top"))
    # водосточные трубы
    for (x, z) in ((x1 - 1, z1 + 1), (x2 + 1, z1 + 1), (x1 - 1, z2 - 1), (x2 + 1, z2 - 1)):
        for y in range(G, top):
            S.set(x, y, z, B("polished_deepslate_wall", up="true", north="none", south="none", east="none", west="none", waterlogged="false"))
    return top


def gable_roof(x1, z1, x2, z2, y, P, along='x', chimneys=1):
    """Пологая двускатная кровля (подъём 1 блок на 2 клетки), фронтоны из материала стены, конёк."""
    m = P["roof"]
    slab_t = lambda t: B(f"{m}_slab", type=t, waterlogged="false")
    if along == 'x':
        n = (z2 - z1 + 3) // 2
        for k in range(n + 1):
            yy = y + 1 + k // 2
            half = "bottom" if k % 2 == 0 else "top"
            for x in range(x1 - 1, x2 + 2):
                for z in (z1 - 1 + k, z2 + 1 - k):
                    if z1 - 1 <= z <= z2 + 1: S.set(x, yy, z, slab_t(half))
                    for yb in range(y + 1, yy):
                        if x1 <= x <= x2 and z1 <= z <= z2 and S.is_air(x, yb, z): pass
            # фронтоны
            for z in range(z1 - 1 + k, z2 + 2 - k):
                if z1 <= z <= z2:
                    for yb in range(y + 1, yy + (1 if half == "top" else 0)):
                        S.set(x1, yb, z, wall_block(P, x1, yb, z)); S.set(x2, yb, z, wall_block(P, x2, yb, z))
        # чердачные слуховые окна во фронтонах
        cz = (z1 + z2) // 2
        S.set(x1, y + 2, cz, B("spruce_trapdoor", facing="west", half="bottom", open="true", powered="false", waterlogged="false"))
        S.set(x2, y + 2, cz, B("spruce_trapdoor", facing="east", half="bottom", open="true", powered="false", waterlogged="false"))
        for i in range(chimneys):
            cx = x1 + (i + 1) * (x2 - x1) // (chimneys + 1)
            ytop = y + 1 + n // 2
            for yy in range(y + 1, ytop + 3): S.set(cx, yy, cz - 2, B("bricks"))
            S.set(cx, ytop + 3, cz - 2, B("brick_slab", type="bottom", waterlogged="false"))
    else:
        n = (x2 - x1 + 3) // 2
        for k in range(n + 1):
            yy = y + 1 + k // 2
            half = "bottom" if k % 2 == 0 else "top"
            for z in range(z1 - 1, z2 + 2):
                for x in (x1 - 1 + k, x2 + 1 - k):
                    if x1 - 1 <= x <= x2 + 1: S.set(x, yy, z, slab_t(half))
            for x in range(x1 - 1 + k, x2 + 2 - k):
                if x1 <= x <= x2:
                    for yb in range(y + 1, yy + (1 if half == "top" else 0)):
                        S.set(x, yb, z1, wall_block(P, x, yb, z1)); S.set(x, yb, z2, wall_block(P, x, yb, z2))


def flat_roof(x1, z1, x2, z2, y, P):
    """Плоская кровля с парапетом: рубероид (тёмный бетон с заплатками), вентшахты, антенна."""
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            n = noise2(x * 1.3, z * 1.3, 9)
            S.set(x, y, z, B("gray_concrete" if n > 0.25 else "light_gray_concrete" if n > 0.12 else "andesite"))
    for x in range(x1, x2 + 1):
        for z in (z1, z2): S.set(x, y + 1, z, B(f"{P['trim']}_slab", type="bottom", waterlogged="false") if P['trim'] != "smooth_quartz" else B("smooth_quartz_slab", type="bottom", waterlogged="false"))
    for z in range(z1, z2 + 1):
        for x in (x1, x2): S.set(x, y + 1, z, B(f"{P['trim']}_slab", type="bottom", waterlogged="false") if P['trim'] != "smooth_quartz" else B("smooth_quartz_slab", type="bottom", waterlogged="false"))
    for i in range(max(1, (x2 - x1) // 16)):
        vx = x1 + 5 + i * 16
        if vx < x2 - 3:
            S.fill(vx, y + 1, z1 + 3, vx + 1, y + 2, z1 + 3, B("light_gray_concrete"))
            S.set(vx, y + 3, z1 + 3, B("iron_trapdoor", facing="north", half="bottom", open="false", powered="false", waterlogged="false"))


def porch(x, z, face, w=3, P=None, label=None, lamp=True, wood="dark_oak", double=True):
    """Крыльцо: ступени, площадка, козырёк на двух столбах, двустворчатая дверь, лампа и табличка."""
    dx, dz = FACES[face]
    ax = 'x' if face in ('north', 'south') else 'z'
    ux, uz = (1, 0) if ax == 'x' else (0, 1)
    # дверь в стене (x,z) — по центру крыльца
    if double:
        door(x, G, z, face, wood, "left"); door(x + ux, G, z + uz, face, wood, "right")
        cells = [(x, z), (x + ux, z + uz)]
    else:
        door(x, G, z, face, wood); cells = [(x, z)]
    S.set(x, G + 2, z, B(P["trim"])) if P else None
    # площадка и ступени
    for i in range(-1, w + (1 if double else 0)):
        for k in (1, 2):
            px, pz = x + ux * i + dx * k, z + uz * i + dz * k
            S.set(px, G - 1, pz, B("polished_andesite"))
        px, pz = x + ux * i + dx * 3, z + uz * i + dz * 3
        S.set(px, G - 1, pz, B("polished_andesite"))
    # козырёк
    for i in range(-2, w + (2 if double else 1)):
        for k in (1, 2, 3):
            S.set(x + ux * i + dx * k, G + 3, z + uz * i + dz * k, B("smooth_stone_slab", type="bottom", waterlogged="false"))
    for i in (-2, w + (1 if double else 0)):
        for y in range(G, G + 3):
            S.set(x + ux * i + dx * 3, y, z + uz * i + dz * 3, B("polished_andesite_wall", up="true", north="none", south="none", east="none", west="none", waterlogged="false"))
    if lamp:
        S.set(x + dx, G + 2, z + dz, B("lantern", hanging="true", waterlogged="false")) if False else None
        S.set(x + ux * 2 + dx * 2 if double else x + dx * 2, G + 2, z + uz * 2 + dz * 2 if double else z + dz * 2, B("lantern", hanging="true", waterlogged="false"))
    if label:
        sx, sz = x - ux * 2, z - uz * 2
        S.set(sx + dx, G + 1, sz + dz, B("dark_oak_wall_sign", facing=face, waterlogged="false"))
        S.bes.append(('sign', sx + dx, G + 1, sz + dz, (list(label) + ["", "", "", ""])[:4]))
    return cells


def camp_corridor_decor(x1, x2, zc, cw, y, h):
    """Коридор казармы: огнетушители, стенды, скамьи, цветы, «тумбочка дневального» с флагом."""
    k = 0
    for z, wz, face_in in ((zc, zc - 1, 'south'), (zc + cw - 1, zc + cw, 'north')):
        x = x1 + 2
        while x <= x2 - 2:
            near = any("_door" in (S.get(xx, y, wz) or "") for xx in range(x - 1, x + 3))
            if near or not S.solid(x, y + 1, wz):
                x += 1; continue
            kind = k % 4; k += 1
            if kind == 0 and S.is_air(x, y, z) and S.is_air(x + 1, y, z):
                for xx in (x, x + 1): S.set(xx, y, z, stairs_st("spruce", OPP[face_in]))
                x += 5; continue
            if kind == 1:
                S.set(x, y, z, B("red_concrete") if False else B("red_terracotta")) if False else None
                S.set(x, y + 1, wz, B("red_concrete")); x += 5; continue                     # пожарный щит (красная панель)
            if kind == 2 and h >= 3:
                S.set(x, y + 1, z, B("dark_oak_wall_sign", facing=face_in, waterlogged="false"))
                S.bes.append(('sign', x, y + 1, z, random.choice(R.BOARDS))); x += 5; continue
            if kind == 3:
                S.set(x, y, z, B("potted_fern") if False else B("flower_pot")) if False else S.set(x, y, z, B("spruce_slab", type="top", waterlogged="false"))
                S.set(x, y + 1, z, B(random.choice(["potted_fern", "potted_cactus", "potted_spider_lily" if False else "potted_dandelion"])))
                x += 5; continue
            x += 1


arch.corridor_decor = camp_corridor_decor


def entry_x(x1, rooms, kind):
    """Центр комнаты-вестибюля в списке комнат (как их расставит plan_floor)."""
    x = x1
    for (k, w, *e) in rooms:
        rx1, rx2 = x, x + w - 1
        if k == kind: return (rx1 + rx2) // 2
        x = rx2 + 2
    return None


def building(x1, z1, x2, z2, floors, style, plans, name=None, door_x=None, roof="gable", stair_x=None, cw=5,
             wall="white_terracotta", corridor_floor="linoleum", runner="brown", labels=None, door_face='south', porch_w=2,
             entry="orderly", bars=False):
    """Здание с коридором вдоль x: plans — [(north_rooms, south_rooms)] на каждый этаж; комнаты — (вид, ширина).
    Главный вход — с юга (или севера) в комнату-вестибюль entry."""
    P = STYLES[style]
    side_list = plans[0][1] if door_face == 'south' else plans[0][0]
    ex = entry_x(x1 + 1, side_list, entry)
    door_x = door_x if door_x is not None else (ex if ex is not None else (x1 + x2) // 2)
    pz = z2 if door_face == 'south' else z1
    top = shell(x1, z1, x2, z2, floors, P, win_skip=(door_x, door_x + 1),
                door_cells={(door_face, door_x), (door_face, door_x + 1)})
    ys = [G - 1 + f * FH for f in range(floors + 1)]
    ix1, iz1, ix2, iz2 = x1 + 1, z1 + 1, x2 - 1, z2 - 1
    zc = iz1 + (iz2 - iz1 + 1 - cw) // 2
    sx = stair_x if stair_x is not None else ix2 - 6
    rooms = []
    for f in range(floors):
        n, s_ = plans[min(f, len(plans) - 1)]
        rs = plan_floor(ix1, iz1, ix2, iz2, ys[f], ys[f + 1], zc, cw, n, s_, sx, wall=wall, corridor_floor=corridor_floor,
                        runner=runner, ceiling_cornice=False, labels=labels, end_kinds=("camp_store", "camp_store"))
        rooms += [(f, r) for r in rs]
    if floors > 1: stair_core(sx, zc, ys, mat="stone_brick")
    # вход: двери в наружной стене и в стене вестибюля, проход очищен
    cells = porch(door_x, pz, door_face, 2, P, label=name)
    for (cx, cz) in cells:
        k = 1 if door_face == 'south' else -1
        z = cz - k
        while iz1 <= z <= iz2 and z not in range(zc, zc + cw):
            for yy in (G, G + 1):
                v = S.get(cx, yy, z) or ""
                if not ("_door" in v): S.set(cx, yy, z, "#air")
            if "terracotta" in (S.get(cx, G + 2, z) or "") or "stripped" in (S.get(cx, G, z) or ""):
                pass
            z -= k
        # дверь из вестибюля в коридор — проём
        for yy in (G, G + 1):
            S.set(cx, yy, zc + cw if door_face == 'south' else zc - 1, "#air")
    if bars:                                   # решётки на окнах (оружейка, гауптвахта)
        for x in range(x1, x2 + 1):
            for z in range(z1, z2 + 1):
                for y in range(G, top):
                    v = S.get(x, y, z) or ""
                    if "glass_pane" in v: S.set(x, y, z, v.replace("glass_pane", "iron_bars"))
    if roof == "gable": gable_roof(x1, z1, x2, z2, top, P, 'x' if x2 - x1 >= z2 - z1 else 'z', chimneys=max(1, (x2 - x1) // 20))
    else: flat_roof(x1, z1, x2, z2, top, P)
    return rooms, top
