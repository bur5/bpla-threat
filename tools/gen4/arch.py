"""Архитектура: фасады (сталинский неоклассицизм трёх типов, модернизм Дома профсоюзов, гостиница),
поэтажные планы с коридорами, лестничными клетками, комнатами по назначению (ТЗ, разделы 7–11, 15, 23)."""
from core import *
from furniture import *


class Facade:
    """u — вдоль фасада, d — наружу от плоскости стены (0 — плоскость, <0 — внутрь)."""

    def __init__(s, face, plane, u0, u1):
        s.face, s.plane, s.u0, s.u1 = face, plane, u0, u1
        s.out = face
        s.inn = OPP[face]
        s.axis = 'x' if face in ('south', 'north') else 'z'
        s.along_pos = 'east' if s.axis == 'x' else 'south'
        s.along_neg = OPP[s.along_pos]

    def xyz(s, u, y, d):
        if s.face == 'south': return (u, y, s.plane + d)
        if s.face == 'north': return (u, y, s.plane - d)
        if s.face == 'east': return (s.plane + d, y, u)
        return (s.plane - d, y, u)

    def set(s, u, y, d, st):
        x, yy, z = s.xyz(u, y, d)
        S.set(x, yy, z, st)

    def get(s, u, y, d):
        x, yy, z = s.xyz(u, y, d)
        return S.get(x, yy, z)

    def st(s, mat, key, half="bottom"):
        f = {'out': s.out, 'in': s.inn, 'pos': s.along_pos, 'neg': s.along_neg}[key]
        return stairs_st(mat, f, half)

    def stair(s, u, y, d, mat, key, half="bottom"):
        s.set(u, y, d, s.st(mat, key, half))

    def pane(s, color=None):
        return pane(color, s.axis)

    def run(s, mat):
        return wall_run(mat, s.axis)


from collections import Counter as _C
STATS_EXT = _C()


def _free_out(F, u, y, d=1):
    x, yy, z = F.xyz(u, y, d)
    return S.is_air(x, yy, z)


def blk(name):
    if name in ("quartz_pillar",): return B(name, axis="y")
    return B(name)


# ---------- палитры (ТЗ: основная 65–80%, отделка 15–25%, акцент 5–10%) ----------
PAL_A = dict(wall="smooth_sandstone", wall2="sandstone", trim="smooth_quartz", trim_st="smooth_quartz", pil="cut_sandstone",
             cap="chiseled_sandstone", base="polished_granite", base2="granite", base_st="polished_granite", bal="sandstone",
             frame="dark_oak", roof="deepslate_tile")
PAL_B = dict(wall="white_terracotta", wall2="light_gray_terracotta", trim="smooth_quartz", trim_st="smooth_quartz", pil="quartz_pillar",
             cap="chiseled_quartz_block", base="polished_granite", base2="granite", base_st="polished_granite", bal="diorite",
             frame="dark_oak", roof="deepslate_tile")
PAL_C = dict(wall="smooth_sandstone", wall2="cut_sandstone", trim="smooth_sandstone", trim_st="smooth_sandstone", pil="cut_sandstone",
             cap="chiseled_sandstone", base="polished_andesite", base2="andesite", base_st="polished_andesite", bal="sandstone",
             frame="spruce", roof="deepslate_tile")
PAL_PO = dict(wall="smooth_sandstone", wall2="cut_sandstone", trim="quartz_block", trim_st="quartz", pil="quartz_pillar",
              cap="chiseled_sandstone", base="polished_granite", base2="brown_terracotta", base_st="polished_granite", bal="sandstone",
              frame="dark_oak", roof="deepslate_tile")
PAL_HOTEL = dict(wall="smooth_sandstone", wall2="white_terracotta", trim="smooth_quartz", trim_st="smooth_quartz", pil="cut_sandstone",
                 cap="chiseled_sandstone", base="polished_granite", base2="polished_andesite", base_st="polished_granite", bal="sandstone",
                 frame="dark_oak", roof="deepslate_tile")


def slabn(mat):
    return {"quartz_block": "quartz", "cut_sandstone": "cut_sandstone"}.get(mat, mat)


# ====================== Парадный вход ======================
def entrance_portal(F, b, ww, yg, hh, P):
    """Портал главного входа: колонны по бокам проёма, козырёк на консолях, фронтончик, фонари под козырьком,
    ступени-площадка и коврик перед дверью."""
    ul, ur = b, b + ww + 1
    for u in (ul, ur):                                        # колонны (выступают на 1–2 блока)
        for y in range(yg - 1, yg + hh + 1):
            F.set(u, y, 1, B("quartz_pillar", axis="y") if y >= yg else blk(P['base']))
            F.set(u, y, 2, B("quartz_pillar", axis="y") if y >= yg else blk(P['base']))
        F.set(u, yg + hh + 1, 1, B("chiseled_quartz_block")); F.set(u, yg + hh + 1, 2, B("chiseled_quartz_block"))
    for u in range(ul - 1, ur + 2):                           # козырёк-антаблемент
        for d in (1, 2, 3):
            F.set(u, yg + hh + 2, d, B("smooth_quartz"))
        F.stair(u, yg + hh + 2, 4, "smooth_quartz", 'in', 'top')
        F.set(u, yg + hh + 3, 3, slab_st("smooth_quartz"))
    mid = (ul + ur) // 2
    for k, u in enumerate(range(mid - 2, mid + 3)):           # фронтончик
        h = 2 - abs(u - mid)
        for y in range(yg + hh + 3, yg + hh + 3 + h + 1):
            F.set(u, y, 2, B("smooth_quartz") if y < yg + hh + 3 + h else B("chiseled_quartz_block") if u == mid else slab_st("smooth_quartz"))
    for u in (ul, ur):                                        # фонари под козырьком у колонн
        if F.get(u, yg + hh + 1, 3) in ("#air", None) or True:
            F.set(u, yg + hh + 1, 3, B("iron_chain", axis="y", waterlogged="false"))
            F.set(u, yg + hh, 3, lantern_st(True))
    for u in range(ul + 1, ur):                               # площадка входа: полированная плита и коврик
        F.set(u, yg - 1, 1, blk(P['base'])); F.set(u, yg - 1, 2, blk(P['base']))
        F.set(u, yg, 1, "#air"); F.set(u, yg, 2, "#air")
        if ul + 1 < u < ur - 1: F.set(u, yg, 1, B("red_carpet"))
    STATS_EXT['portals'] += 1


# ====================== Сталинский фасад ======================
def stalin_facade(F, yg, gh, floors, fh, P, kind="A", shops=None, door_bays=(), balcony_floors=(3,), loggia=False):
    """kind: A — парадный жилой (пилястры, балконы), C — торговый/административный (витрины, пояса), PO — почтамт (колоссальный ордер).
    yg — уровень пола 1 этажа (на котором стоят), gh — высота 1 этажа (от пола до пола), fh — типового."""
    u0, u1 = F.u0, F.u1
    BAY = 5 if kind != "C" else 4
    top = yg - 1 + gh + floors * fh
    bays = list(range(u0 + 1, u1 - BAY + 1, BAY))
    # центровка ритма
    rest = (u1 - u0 + 1) - 1 - len(bays) * BAY
    off = rest // 2
    bays = [b + off for b in bays]
    # --- цоколь и 1 этаж (рустовка: чередование рядов и швы) ---
    for u in range(u0, u1 + 1):
        for y in range(yg - 1, yg - 1 + gh):
            k = (y - yg + 1)
            st = blk(P['base']) if k % 2 == 0 else blk(P['base2'])
            if k <= 1: st = blk(P['base'])
            F.set(u, y, 0, st)
            F.set(u, y, -1, blk(P['base']))
            F.set(u, y, -2, blk(P['wall']))
        F.stair(u, yg - 1, 1, P['base_st'], 'in')                    # выступ цоколя
        F.set(u, yg, 1, slab_st(slabn(P['base_st'])))                 # цокольный пояс
    for bi, b in enumerate(bays):
        is_door = bi in door_bays
        ww = BAY - 1
        hh = gh - 3                                                   # высота проёма
        for u in range(b + 1, b + 1 + ww):
            for y in range(yg, yg + hh):
                F.set(u, y, 0, "#air"); F.set(u, y, -1, "#air")
                F.set(u, y, -2, "#air" if is_door else F.pane())
            F.set(u, yg - 1, 0, blk(P['base'])) if False else None
        # арка (перевёрнутые ступени в углах) и замковый камень
        F.stair(b + 1, yg + hh - 1, 0, P['base_st'], 'neg', 'top')
        F.stair(b + ww, yg + hh - 1, 0, P['base_st'], 'pos', 'top')
        F.set(b + 1 + ww // 2, yg + hh, 1, blk(P['cap'])) if ww % 2 == 1 else None
        # рама витрины
        if not is_door:
            for y in range(yg, yg + hh - 1):
                F.set(b + 1, y, -2, log(f"stripped_{P['frame']}", "y")); F.set(b + ww, y, -2, log(f"stripped_{P['frame']}", "y"))
            for u in range(b + 1, b + 1 + ww):
                F.set(u, yg, -2, B(f"{P['frame']}_planks"))                  # подоконная часть витрины
                F.set(u, yg - 1, 0, blk(P['base']))
        else:
            mid = b + 1 + (ww - 2) // 2
            x, y, z = F.xyz(mid, yg, -2)
            S.set(x, y, z, B(f"{P['frame']}_door", facing=F.out, half="lower", hinge="left", open="false", powered="false"))
            S.set(x, y + 1, z, B(f"{P['frame']}_door", facing=F.out, half="upper", hinge="left", open="false", powered="false"))
            x, y, z = F.xyz(mid + 1, yg, -2)
            S.set(x, y, z, B(f"{P['frame']}_door", facing=F.out, half="lower", hinge="right", open="false", powered="false"))
            S.set(x, y + 1, z, B(f"{P['frame']}_door", facing=F.out, half="upper", hinge="right", open="false", powered="false"))
            for u in range(b + 1, b + 1 + ww):
                if u not in (mid, mid + 1):
                    for y in range(yg, yg + 2): F.set(u, y, -2, blk(P['base']))
                for y in range(yg + 2, yg + hh):          # фрамуга над дверями — остеклённая
                    F.set(u, y, -2, F.pane())
            entrance_portal(F, b, ww, yg, hh, P)
        # маркиза над витриной магазина: настил из люков и цветной тент сверху
        if shops and not is_door and shops[bi % len(shops)]:
            col = ["red", "green", "blue", "brown", "cyan"][bi % 5]
            for u in range(b + 1, b + 1 + ww):
                for d in (1, 2):
                    if _free_out(F, u, yg + hh, d) or d == 1:
                        F.set(u, yg + hh, d, trap_st("spruce", F.out, "top", False))
                        F.set(u, yg + hh + 1, d, B(f"{col}_carpet")) if _free_out(F, u, yg + hh + 1, d) else None
            STATS_EXT['awnings'] += 1
        # вывеска
        if shops:
            label = shops[bi % len(shops)]
            if label and not is_door:
                yy = yg + gh - 2
                for u in range(b + 1, b + 1 + ww): F.set(u, yy, 0, B("dark_oak_planks"))
                x, y, z = F.xyz(b + 1 + ww // 2, yy, 1)
                sign(x, y, z, F.out, label, wood="dark_oak")
    # пояс над 1 этажом (2 слоя)
    yb = yg - 1 + gh
    for u in range(u0, u1 + 1):
        F.stair(u, yb, 1, P['trim_st'], 'in', 'top')
        F.set(u, yb + 1, 1, slab_st(slabn(P['trim'])))
    # --- верхние этажи ---
    for f in range(1, floors + 1):
        yF = yb + (f - 1) * fh
        for u in range(u0, u1 + 1):
            for y in range(yF, yF + fh):
                v = (u * 7 + y * 3) % 13
                F.set(u, y, 0, blk(P['wall2'] if v == 0 else P['wall']))
                F.set(u, y, -1, blk(P['wall']))
                F.set(u, y, -2, blk(P['wall']))
        for bi, b in enumerate(bays):
            if kind == "C":
                ws = (b + 1, b + 2, b + 3)
            else:
                ws = (b + 2, b + 3)
            wh = min(3, fh - 2)
            for wu in ws:
                for k in range(1, wh + 1):
                    F.set(wu, yF + k, 0, "#air"); F.set(wu, yF + k, -1, F.pane()); F.set(wu, yF + k, -2, "#air")
                F.set(wu, yF + 1, -1, F.pane())
                F.set(wu, yF, 1, slab_st(slabn(P['trim']), "top"))                     # подоконник
                F.stair(wu, yF + wh + 1, 1, P['trim_st'], 'in', 'top')                    # сандрик
            # наличник в плоскости стены и замковый камень
            for k in range(1, wh + 1):
                F.set(ws[0] - 1, yF + k, 0, blk(P['trim'])); F.set(ws[-1] + 1, yF + k, 0, blk(P['trim']))
            F.set(ws[len(ws) // 2], yF + wh + 1, 0, blk(P['cap']))
            if random.random() < 0.07 and f < floors and _free_out(F, ws[-1] + 1, yF + 1, 2):
                F.set(ws[-1] + 1, yF + 1, 1, B("light_gray_concrete")); STATS_EXT['ac'] += 1
            # откосы: ступени по бокам проёма (на плоскости стены)
            if kind != "C":
                for k in range(1, wh + 1):
                    F.stair(ws[0] - 1, yF + k, 1, P['trim_st'], 'pos') if f == 1 else None
                    F.stair(ws[-1] + 1, yF + k, 1, P['trim_st'], 'neg') if f == 1 else None
                if f == 1:                                                                # фронтон бельэтажа
                    F.stair(ws[0], yF + wh + 2, 1, P['trim_st'], 'pos'); F.stair(ws[-1], yF + wh + 2, 1, P['trim_st'], 'neg')
            # балконы / лоджии
            if f in balcony_floors and bi % 2 == 1 and kind != "C":
                for u in range(b + 1, b + BAY):
                    F.set(u, yF, 1, blk(P['trim'])); F.set(u, yF, 2, slab_st(slabn(P['trim']), "top"))
                    F.stair(u, yF - 1, 1, P['trim_st'], 'in', 'top'); F.stair(u, yF - 1, 2, P['trim_st'], 'in', 'top')
                    F.set(u, yF + 1, 2, wall_run(P['bal'], F.axis))
                for u in (b + 1, b + BAY - 1):
                    F.set(u, yF + 1, 2, wall_post(P['bal']))
                    F.set(u, yF + 1, 1, wall_run(P['bal'], 'z' if F.axis == 'x' else 'x'))
                # балконная дверь
                x, y, z = F.xyz(ws[0], yF + 1, -1)
                S.set(x, y, z, B("spruce_door", facing=F.inn, half="lower", hinge="left", open="false", powered="false"))
                S.set(x, y + 1, z, B("spruce_door", facing=F.inn, half="upper", hinge="left", open="false", powered="false"))
                if random.random() < 0.6:
                    x, y, z = F.xyz(b + BAY - 1, yF + 1, 1)
                    S.set(x, y, z, B("potted_spruce_sapling") if random.random() < 0.5 else B("flower_pot"))
        # пилястры
        if kind == "C":
            # горизонтальные пояса на каждом этаже вместо пилястр
            for u in range(u0, u1 + 1): F.set(u, yF, 1, slab_st(slabn(P['trim']), "top")) if not F.get(u, yF, 1) or "slab" not in (F.get(u, yF, 1) or "") else None
        else:
            for b in bays + [bays[-1] + BAY] if bays else []:
                if b > u1: continue
                for y in range(yF, yF + fh): F.set(b, y, 1, blk(P['pil']))
                if f == 1: F.set(b, yF, 1, blk(P['cap']))
                if f == floors: F.set(b, yF + fh - 1, 1, blk(P['cap']))
    # углы — рустованные пилоны
    for u in (u0, u1):
        for y in range(yb, top + 1):
            F.set(u, y, 1, blk(P['trim'] if (y - yb) % 2 == 0 else P['wall2']))
    # --- карниз в 3 слоя и аттик с балюстрадой ---
    for u in range(u0 - 1, u1 + 2):
        F.stair(u, top, 1, P['trim_st'], 'in', 'top')
        F.stair(u, top + 1, 2, P['trim_st'], 'in', 'top')
        F.set(u, top + 1, 1, blk(P['trim']))
        F.set(u, top + 2, 2, slab_st(slabn(P['trim'])))
        F.set(u, top + 2, 1, blk(P['wall']))
        F.set(u, top + 3, 1, F.run(P['bal']) if (u - u0) % BAY else blk(P['trim']))
        if (u - u0) % BAY == 0: F.set(u, top + 4, 1, slab_st(slabn(P['trim'])))
    return top


def side_facade(F, yg, gh, floors, fh, P, every=4, top=None):
    """Боковой/дворовый фасад: рустованный цоколь, межэтажные пояса, наличники с замковым камнем, лопатки-пилястры,
    угловые рустованные пилоны, водосточные трубы, кондиционеры, карниз с сухариками."""
    top = top if top is not None else yg - 1 + gh + floors * fh
    yb = yg - 1 + gh
    for u in range(F.u0, F.u1 + 1):
        for y in range(yg - 1, top + 1):
            base = y < yb
            if base: st = blk(P['base'] if (y - yg) % 2 == 0 or (u + (y // 2)) % 4 else P['base2'])
            else: st = blk(P['wall2'] if (u * 7 + y * 3) % 13 == 0 else P['wall'])
            F.set(u, y, 0, st)
            F.set(u, y, -1, blk(P['wall'])); F.set(u, y, -2, blk(P['wall']))
    wins = list(range(F.u0 + 3, F.u1 - 2, every))
    for f in range(0, floors + 1):
        yF = yg - 1 if f == 0 else yb + (f - 1) * fh
        wh = 3 if f == 0 else min(3, fh - 2)
        for u in wins:
            for wu in (u, u + 1):
                for k in range(1, wh + 1):
                    F.set(wu, yF + k, 0, "#air"); F.set(wu, yF + k, -1, F.pane()); F.set(wu, yF + k, -2, "#air")
                F.set(wu, yF, 1, slab_st(slabn(P['trim']), "top")) if f > 0 else None
                F.stair(wu, yF + wh + 1, 1, P['trim_st'], 'in', 'top')
            # наличник: боковины из отделочного камня в плоскости стены, замковый камень над проёмом
            for k in range(1, wh + 1):
                F.set(u - 1, yF + k, 0, blk(P['trim'])); F.set(u + 2, yF + k, 0, blk(P['trim']))
            F.set(u - 1, yF + wh + 1, 0, blk(P['trim'])); F.set(u + 2, yF + wh + 1, 0, blk(P['trim']))
            if f > 0:
                F.set(u, yF + wh + 1, 0, blk(P['cap'])); F.set(u + 1, yF + wh + 1, 0, blk(P['cap']))
                # кондиционер у части окон (Киев 2013 — повсюду)
                if random.random() < 0.10 and _free_out(F, u - 1, yF + 1):
                    F.set(u - 1, yF + 1, 1, B("light_gray_concrete")); STATS_EXT['ac'] += 1
    # межэтажные пояса и цокольный карниз
    for u in range(F.u0, F.u1 + 1):
        F.stair(u, yg - 1, 1, P['base_st'], 'in') if _free_out(F, u, yg - 1) else None
        if _free_out(F, u, yb): F.stair(u, yb, 1, P['trim_st'], 'in', 'top')
        for f in range(2, floors + 1):
            y = yb + (f - 1) * fh
            if _free_out(F, u, y): F.set(u, y, 1, slab_st(slabn(P['trim']), "top"))
    # лопатки между осями окон и угловые пилоны
    for i in range(len(wins) - 1):
        uu = (wins[i] + 1 + wins[i + 1]) // 2 + 1
        if (i % 2) == 1:
            for y in range(yb + 1, top):
                if _free_out(F, uu, y): F.set(uu, y, 1, blk(P['pil']))
    for u in (F.u0, F.u1):
        for y in range(yg - 1, top + 1):
            if _free_out(F, u, y): F.set(u, y, 1, blk(P['trim'] if (y - yg) % 2 == 0 else P['wall2']))
    # водосточные трубы у углов
    for u in (F.u0 + 1, F.u1 - 1):
        for y in range(yg - 1, top):
            if _free_out(F, u, y): F.set(u, y, 1, B("polished_deepslate_wall", up="true", north="none", south="none", east="none", west="none", waterlogged="false"))
    # карниз: ступени, сухарики через блок, плита
    for u in range(F.u0 - 1, F.u1 + 2):
        F.stair(u, top, 1, P['trim_st'], 'in', 'top')
        if u % 2 == 0: F.stair(u, top - 1, 1, P['trim_st'], 'in', 'top') if _free_out(F, u, top - 1) else None
        F.set(u, top + 1, 1, slab_st(slabn(P['trim'])))
    return top


def roof(x1, z1, x2, z2, y, P, hip=4):
    """Кровля за аттиком: скатная из черепицы по периметру, плоская середина, вентшахты, снег пятнами."""
    S.fill(x1, y, z1, x2, y, z2, B("smooth_stone"))
    m = P['roof']
    for k in range(hip):
        yy = y + 1 + k
        for x in range(x1 + 2 + k, x2 - 1 - k):
            S.set(x, yy, z1 + 2 + k, stairs_st(m, 'south')); S.set(x, yy, z2 - 2 - k, stairs_st(m, 'north'))
        for z in range(z1 + 2 + k, z2 - 1 - k):
            S.set(x1 + 2 + k, yy, z, stairs_st(m, 'east')); S.set(x2 - 2 - k, yy, z, stairs_st(m, 'west'))
    S.fill(x1 + 2 + hip, y + hip, z1 + 2 + hip, x2 - 2 - hip, y + hip, z2 - 2 - hip, B(f"{m}s"))
    # вентиляция
    for i in range(max(1, (x2 - x1) // 14)):
        vx = x1 + 6 + i * 14
        vz = (z1 + z2) // 2
        if vx < x2 - 4:
            S.fill(vx, y + hip + 1, vz, vx + 1, y + hip + 2, vz, B("bricks"))
            S.set(vx, y + hip + 3, vz, slab_st("stone_brick")); S.set(vx + 1, y + hip + 3, vz, slab_st("stone_brick"))
    # снег на скатах и у парапета
    for x in range(x1, x2 + 1):
        for z in range(z1, z2 + 1):
            for yy in range(y + hip + 4, y - 1, -1):
                v = S.get(x, yy, z) or ""
                if v.startswith("#") or v == "": continue
                if "stairs" in v or v.endswith("tiles") or "smooth_stone" in v or "slab" in v:
                    if noise2(x, z, 3) > 0.42 and S.is_air(x, yy + 1, z): S.set(x, yy + 1, z, snow_st(1 + int(noise2(x, z, 5) * 3)))
                break


# ====================== Интерьеры ======================
def parquet(x1, z1, x2, z2, y, kind="oak"):
    for x in range(min(x1, x2), max(x1, x2) + 1):
        for z in range(min(z1, z2), max(z1, z2) + 1):
            if kind == "oak":       # «ёлочка» из дуба и ели
                st = B("oak_planks") if ((x + z // 2) // 2 + z) % 2 == 0 else B("spruce_planks")
            elif kind == "dark":
                st = B("dark_oak_planks") if (x + 2 * z) % 5 else B("spruce_planks")
            elif kind == "tile":
                st = B("polished_diorite") if (x + z) % 2 else B("smooth_stone")
            elif kind == "marble":
                st = B("smooth_quartz") if ((x // 2) + (z // 2)) % 2 else B("polished_diorite")
            elif kind == "granite":
                st = B("polished_granite") if ((x // 3) + (z // 3)) % 2 else B("smooth_stone")
            elif kind == "linoleum":
                st = B("light_gray_terracotta") if (x + z) % 4 else B("white_terracotta")
            elif kind == "kitchen":
                st = B("white_concrete") if (x + z) % 2 else B("light_gray_concrete")
            else:
                st = B(kind)
            S.set(x, y, z, st)


def wall_line(x1, z1, x2, z2, y, h, wall="white_terracotta", wains="stripped_dark_oak_wood"):
    """Перегородка: нижний ряд — тёмная панель, выше — штукатурка."""
    for x in range(min(x1, x2), max(x1, x2) + 1):
        for z in range(min(z1, z2), max(z1, z2) + 1):
            S.set(x, y, z, B(wains, axis="y") if "wood" in wains or "log" in wains else B(wains))
            for yy in range(y + 1, y + h): S.set(x, yy, z, B(wall))


def cornice(x1, z1, x2, z2, y, mat="smooth_quartz"):
    """Потолочный карниз по периметру комнаты (перевёрнутые ступени, прижаты к стене)."""
    for x in range(x1, x2 + 1):
        if S.is_air(x, y, z1): S.set(x, y, z1, stairs_st(mat, 'north', 'top'))
        if S.is_air(x, y, z2): S.set(x, y, z2, stairs_st(mat, 'south', 'top'))
    for z in range(z1, z2 + 1):
        if S.is_air(x1, y, z): S.set(x1, y, z, stairs_st(mat, 'west', 'top'))
        if S.is_air(x2, y, z): S.set(x2, y, z, stairs_st(mat, 'east', 'top'))


class Room:
    def __init__(s, kind, x1, z1, x2, z2, y, h, door_side, door_x, label=None):
        s.kind, s.x1, s.z1, s.x2, s.z2, s.y, s.h = kind, x1, z1, x2, z2, y, h
        s.door_side = door_side          # сторона, где дверь (north/south)
        s.door_x = door_x
        s.label = label

    @property
    def back(s):
        return OPP[s.door_side]

    def back_z(s):
        return s.z1 if s.back == 'north' else s.z2

    def front_z(s):
        return s.z2 if s.back == 'north' else s.z1

    def inward(s):
        """Направление от задней стены в комнату."""
        return s.door_side


def keep_door_clear(r, x, z):
    return abs(x - r.door_x) <= 1 and abs(z - r.front_z()) <= 1


def furnish(r):
    from interior import furnish5
    if furnish5(r): return
    k = r.kind
    x1, z1, x2, z2, y, h = r.x1, r.z1, r.x2, r.z2, r.y, r.h
    W_ = x2 - x1 + 1; D_ = z2 - z1 + 1
    cx, cz = (x1 + x2) // 2, (z1 + z2) // 2
    bz = r.back_z(); fz = r.front_z(); inw = r.inward()
    idz = FACES[inw][1]
    def along_back(fn, step=3, start=1, end=1):
        for x in range(x1 + start, x2 - end + 1, step):
            fn(x)
    if k in ("office", "admin", "archive", "comms", "journalists", "post_office", "staff"):
        parquet(x1, z1, x2, z2, y - 1, "oak" if k != "archive" else "linoleum")
        if k == "archive":
            for z in range(z1, z2 + 1, 2):
                if z != fz: bookcase(x1, y, z, 'east', 1, 2); bookcase(x2, y, z, 'west', 1, 2)
            desk(cx, y, bz + idz, inw)
        else:
            along_back(lambda x: desk(x, y, bz + idz, inw, items=True), 3, 1, 2)
            if D_ >= 6:
                for x in range(x1 + 1, x2 - 1, 3): desk(x, y, bz + idz * 3, inw)
            bookcase(x1, y, fz - idz, 'east', 1, 2) if D_ > 3 else None
            wardrobe(x2, y, fz - idz, 'west', 1, 2)
            if k == "comms":
                for x in range(x1 + 1, x2, 2): put(x, y + 1, bz + idz, B("note_block", instrument="harp", note="0", powered="false")) if False else put(x, y + 1, bz + idz, B("lightning_rod", facing="up", powered="false", waterlogged="false"))
            if k == "journalists":
                for x in range(x1 + 2, x2 - 1, 4): put(x, y, cz, B("tripod" if False else "barrel", facing="up", open="false"))
            if k == "post_office":
                food_boxes(x1, y, bz + idz, 3, 'x', "maidan_post")
            elif random.random() < 0.5:
                chest(x2, y, bz + idz, 'west', "maidan_hq")
        put(cx, y, cz, B(random.choice(["red_carpet", "brown_carpet", "green_carpet"])))
    elif k == "meeting":
        parquet(x1, z1, x2, z2, y - 1, "dark")
        for x in range(x1 + 2, x2 - 1):
            put(x, y, cz, slab_st("dark_oak", "top"))
            chair(x, y, cz - 1, 'south', "dark_oak"); chair(x, y, cz + 1, 'north', "dark_oak")
        flag_ua(x1 + 1, y + 1, bz, 3, 2) if W_ > 6 else None
    elif k == "press_hall":
        parquet(x1, z1, x2, z2, y - 1, "dark")
        # стол выступающих у задней стены, задник с флагами, ряды стульев, «камеры»
        for x in range(x1 + 2, x2 - 1):
            put(x, y, bz + idz, slab_st("dark_oak", "top"))
            if x % 3 == 0: put(x, y + 1, bz + idz, B("end_rod", facing="up"))
            chair(x, y, bz + idz * 2, OPP[inw]) if False else None
        for x in range(x1 + 2, x2 - 1, 2): chair(x, y, bz, inw, "dark_oak") if False else None
        if W_ >= 9:
            flag_ua(x1 + 1, y + 1, bz, 3, 2); flag_eu(x2 - 3, y + 1, bz, 3, 2)
            for x in range(x1 + 4, x2 - 3): S.set(x, y + 2, bz, B("blue_wool") if x % 2 else B("yellow_wool"))
        rows = range(bz + idz * 4, fz - idz, idz * 2) if idz != 0 else []
        for z in rows:
            for x in range(x1 + 1, x2):
                if abs(x - cx) > 0: chair(x, y, z, OPP[inw])
        for x in (x1 + 1, x2 - 1):
            put(x, y, fz - idz, fence_st("spruce")); put(x, y + 1, fz - idz, B("observer", facing=OPP[inw], powered="false"))
    elif k == "reception":                       # вестибюль Дома профсоюзов
        parquet(x1, z1, x2, z2, y - 1, "granite")
        reception(cx - 2, y, bz + idz * 2, inw, 5, 2)
        bench(x1 + 1, y, fz - idz, 'x', 3, stone=True)
        for x in range(x1 + 1, x2, 3): radiator(x, y, bz, inw) if False else None
        sign_x = cx
        food_boxes(x2 - 2, y, bz + idz, 2, 'x')
        spawn(cx, y, bz + idz * 3, "volunteer")
    elif k == "info":
        parquet(x1, z1, x2, z2, y - 1, "linoleum")
        counter(x1 + 1, y, bz + idz * 2, inw, min(4, W_ - 2))
        put(x1, y + 1, bz, B("lectern", facing=inw, has_book="false", powered="false"))
        spawn(cx, y, bz + idz, "volunteer")
    elif k in ("aid_intake", "clothes_sorting", "supplies", "storage"):
        parquet(x1, z1, x2, z2, y - 1, "polished_andesite")
        for x in range(x1, x2 + 1, 2):
            if abs(x - r.door_x) <= 1: continue
            r_ = random.random()
            if k == "clothes_sorting":
                clothes_bag(x, y, bz); clothes_bag(x, y + 1, bz) if r_ < 0.5 else None
            elif k == "aid_intake":
                food_boxes(x, y, bz, 1, 'x', "maidan_storage" if r_ < 0.2 else None)
            else:
                trapdoor(x, y, bz, 'north', "spruce")
                if r_ < 0.3: chest(x, y + 1, bz, inw, "maidan_storage")
                elif r_ < 0.55: barrel(x, y + 1, bz, "maidan_storage")
                elif r_ < 0.8: firewood(x, y + 1, bz, 1, 'x', 1)
                else: put(x, y + 1, bz, B("white_wool"))
        if k in ("clothes_sorting", "aid_intake"):
            work_table(cx - 1, y, cz, 3, 2, "spruce")
            coat_rack(x1 + 1, y, fz - idz * 2, 'x', min(4, W_ - 2)) if k == "clothes_sorting" else None
            spawn(cx, y, cz + idz * 2, "volunteer")
    elif k == "volunteers":
        parquet(x1, z1, x2, z2, y - 1, "oak")
        dining_table(x1 + 2, y, cz, min(3, W_ - 4), 'x')
        sofa(x1 + 1, y, bz + idz, inw, 3) if W_ >= 6 else None
        put(x2, y, bz + idz, B("smoker", facing=inw, lit="false"))
        spawn(cx, y, cz + idz * 2, "volunteer")
    elif k == "wc":
        parquet(x1, z1, x2, z2, y - 1, "kitchen")
        for x in range(x1, x2 + 1, 2):
            sink(x, y, bz, inw)
            put(x, y + 1, bz, B("glass_pane", **({'east': "true", 'west': "true", 'north': "false", 'south': "false", 'waterlogged': "false"}))) if False else None
    elif k == "kitchen":
        parquet(x1, z1, x2, z2, y - 1, "kitchen")
        industrial_stove(x1 + 1, y, bz, inw, max(3, W_ - 4))
        for x in range(x1 + 2, x2 - 1, 4): kitchen_table(x, y, cz, 2, 'x')
        big_pot(x1, y, cz); big_pot(x2, y, cz) if W_ > 8 else None
        fridge(x2, y, bz + idz * 2, OPP['east'] if False else 'west')
        food_boxes(x1, y, fz - idz, 3, 'x', "maidan_kitchen")
        chest(x2, y, fz - idz, 'west', "maidan_kitchen")
        for i in range(2): spawn(cx - 2 + i * 3, y, cz + idz, "volunteer")
    elif k == "kitchen_cold":
        parquet(x1, z1, x2, z2, y - 1, "kitchen")
        for x in range(x1, x2 + 1, 2): fridge(x, y, bz, inw)
        kitchen_table(x1 + 1, y, cz, min(4, W_ - 2), 'x')
        sink(x2, y, cz, 'west')
    elif k == "food_store":
        parquet(x1, z1, x2, z2, y - 1, "polished_andesite")
        for x in range(x1, x2 + 1):
            if abs(x - r.door_x) <= 1: continue
            food_boxes(x, y, bz, 1, 'x', "maidan_kitchen" if x % 4 == 0 else None)
            food_boxes(x, y, bz + idz, 1, 'x') if x % 2 else None
    elif k == "dining":
        parquet(x1, z1, x2, z2, y - 1, "dark")
        # раздача у задней стены, столы разного размера, центральный проход 3 блока
        counter(x1 + 1, y, bz + idz, inw, min(6, W_ - 2))
        for x in range(x1 + 1, x1 + min(6, W_ - 2) + 1):
            if x % 2 == 0: put(x, y + 1, bz + idz, B("cauldron"))
        tables = []
        for x in range(x1 + 1, x2 - 2, 5):
            if abs(x + 1 - cx) <= 2: continue
            for z in range(bz + idz * 4, fz - idz * 1, idz * 3) if idz else []:
                n = random.choice([2, 3, 3, 4])
                dining_table(x, y, z, min(n, x2 - x - 1), 'x')
        spawn(cx, y, bz + idz * 2, "volunteer")
        for i in range(3): spawn(x1 + 3 + i * 4, y, cz, "regular")
    elif k in ("med_reception", "med_exam", "med_dressing", "med_ward", "med_store", "med_staff"):
        parquet(x1, z1, x2, z2, y - 1, "kitchen" if k != "med_staff" else "linoleum")
        if k == "med_ward":
            for x in range(x1, x2, 3):
                med_couch(x, y, bz, inw) if False else bed(x, y, bz + idz, OPP[inw] if False else ('north' if idz > 0 else 'south'), 'white')
                screen(x + 1, y, bz, 'z', 1, "light_blue") if x + 1 < x2 else None
            for x in range(x1, x2, 3):
                if D_ > 6: bed(x, y, fz - idz * 2, ('south' if idz > 0 else 'north'), 'white')
            spawn(cx, y, cz, "volunteer")
        elif k == "med_exam":
            bed(x1, y, bz + idz, 'north' if idz > 0 else 'south', 'white')
            desk(x2 - 1, y, bz + idz, inw)
            med_cabinet(x2 - 1, y, fz - idz, OPP[inw])
            screen(x1 + 1, y, cz, 'x', 2, "white")
            spawn(cx, y, cz, "volunteer")
        elif k == "med_dressing":
            for x in range(x1, x2, 3): stretcher(x, y, cz, 'x')
            med_cabinet(x1, y, bz + idz, inw)
            sink(x2, y, bz + idz, 'west')
        elif k == "med_store":
            for x in range(x1, x2 + 1):
                if abs(x - r.door_x) <= 1: continue
                med_cabinet(x, y, bz, inw) if x % 2 == 0 else None
        elif k == "med_reception":
            counter(x1 + 1, y, bz + idz * 2, inw, min(3, W_ - 2))
            bench(x1, y, fz - idz, 'x', min(3, W_ - 1))
            S.fill(cx - 1, y + 2, bz, cx + 1, y + 2, bz, B("red_concrete")); S.set(cx, y + 1, bz, B("red_concrete")); S.set(cx, y + 3, bz, B("red_concrete")) if h > 3 else None
        else:
            sofa(x1 + 1, y, bz + idz, inw, 2); coffee_table(x1 + 1, y, bz + idz * 2)
            put(x2, y, bz + idz, B("smoker", facing=inw, lit="false"))
    elif k in ("dorm_neat", "dorm_crowded"):
        parquet(x1, z1, x2, z2, y - 1, "linoleum")
        crowded = k == "dorm_crowded"
        for x in range(x1, x2 + 1, 2):
            if abs(x - r.door_x) <= 1: continue
            for z in (bz, bz + idz * 3) if (D_ >= 7 and crowded) else (bz,):
                if random.random() < (0.95 if crowded else 0.75):
                    sleeping_bag(x, y, z, 'z' if idz else 'x') if idz > 0 else sleeping_bag(x, y, z - 1, 'z')
                    if random.random() < 0.5: clothes_bag(x + 1, y, z) if x + 1 <= x2 and S.is_air(x + 1, y, z) else None
        if not crowded:
            bed(x2, y, cz, 'north', random.choice(["gray", "brown", "green"])) if D_ >= 5 else None
        for z in range(min(z1, z2), max(z1, z2) + 1, 3):
            if random.random() < 0.35: barrel(x1, y, z, "maidan_tent") if S.is_air(x1, y, z) else None
        if crowded: drying_line(x1 + 1, y, fz - idz, 'x', min(3, W_ - 4)) if W_ >= 7 else None
        banner_wall(cx, y + 2, bz, inw, random.choice(["blue", "yellow", "white"])) if h > 3 else None
        spawn(cx, y, cz, random.choice(["regular", "regular", "selfdefense"]))
    elif k in ("tech", "vent"):
        parquet(x1, z1, x2, z2, y - 1, "smooth_stone")
        for x in range(x1 + 1, x2, 3): generator(x, y, bz, inw)
        if k == "vent":
            for x in range(x1 + 1, x2, 4): S.fill(x, y, cz, x + 1, y + h - 2, cz, B("iron_block"))
    elif k == "post_hall":       # операционный зал почтамта (двусветный)
        parquet(x1, z1, x2, z2, y - 1, "marble")
        # почтовые окна вдоль задней стены за стеклом
        for x in range(x1 + 1, x2):
            put(x, y, bz + idz * 2, stairs_st("dark_oak", OPP[inw], "top"))
            put(x, y + 1, bz + idz * 2, pane(None, 'x') if x % 3 else B("dark_oak_planks"))
            put(x, y + 2, bz + idz * 2, B("dark_oak_planks"))
        for x in range(x1 + 2, x2 - 1, 3):
            put(x, y, bz + idz, chair if False else stairs_st("spruce", inw if False else OPP[OPP[inw]]))
            spawn(x, y, bz + idz, "volunteer") if x % 9 == 2 else None
        # колонны зала, стойки для заполнения бланков, скамьи
        for x in range(x1 + 4, x2 - 3, 6):
            for z in (cz - 2, cz + 2):
                S.fill(x, y, z, x, y + h - 1, z, B("quartz_pillar", axis="y"))
        for x in range(x1 + 3, x2 - 2, 6):
            put(x + 2, y, cz, B("lectern", facing="north", has_book="false", powered="false"))
        for x in range(x1 + 2, x2 - 2, 6): bench(x, y, fz - idz * 2, 'x', 3)
        food_boxes(x1, y, bz + idz * 3, 2, 'x', "maidan_post")
    elif k == "parcel":
        parquet(x1, z1, x2, z2, y - 1, "polished_andesite")
        for x in range(x1, x2 + 1, 2): food_boxes(x, y, bz, 1, 'x', "maidan_post" if x % 6 == 0 else None)
        work_table(cx - 1, y, cz, 3, 2, "spruce")
        trolley(x2, y, cz, 'west')
    elif k == "hotel_lobby":
        parquet(x1, z1, x2, z2, y - 1, "granite")
        reception(cx - 2, y, bz + idz * 2, inw, 5, 2)
        for x in (x1 + 2, x2 - 2):
            for z in (cz - 2, cz + 2):
                S.fill(x, y, z, x, y + h - 1, z, B("quartz_pillar", axis="y"))
        sofa(x1 + 1, y, fz - idz * 2, OPP[inw], 3); coffee_table(x1 + 2, y, fz - idz * 3)
        sofa(x2 - 3, y, fz - idz * 2, OPP[inw], 3); coffee_table(x2 - 2, y, fz - idz * 3)
        armchair(cx, y, cz + idz, OPP[inw])
        for x in (x1, x2): put(x, y, bz + idz, B("potted_spruce_sapling") if False else B("flower_pot")); put(x, y, cz, B("potted_fern"))
        coat_rack(x1 + 1, y, bz + idz, 'x', 3)
        spawn(cx, y, bz + idz, "volunteer"); spawn(cx + 3, y, cz, "regular")
    elif k in ("banquet", "restaurant"):
        parquet(x1, z1, x2, z2, y - 1, "dark")
        for x in range(x1 + 1, x2 - 2, 4):
            for z in range(min(z1, z2) + 2, max(z1, z2) - 1, 3):
                dining_table(x, y, z, 2 if k == "restaurant" else 3, 'x')
        counter(x1, y, bz + idz, inw, min(4, W_)) if k == "restaurant" else None
    elif k.startswith("hotel_"):
        hotel_room(r)
    elif k == "apartment":
        apartment(r)
    elif k.startswith("shop_"):
        shop(r)
    else:
        parquet(x1, z1, x2, z2, y - 1, "oak")


def hotel_room(r):
    x1, z1, x2, z2, y = r.x1, r.z1, r.x2, r.z2, r.y
    bz, fz = r.back_z(), r.front_z(); inw = r.inward(); idz = FACES[inw][1]
    parquet(x1, z1, x2, z2, y - 1, "oak")
    # санузел 2×3 у входа
    bx = x2 - 1
    for z in range(min(fz, fz - idz * 2), max(fz, fz - idz * 2) + 1):
        S.set(bx - 1, y, z, B("white_terracotta")); S.set(bx - 1, y + 1, z, B("white_terracotta")); S.set(bx - 1, y + 2, z, B("white_terracotta"))
    door(bx - 1, y, fz - idz, 'west', "birch")
    sink(bx + 0, y, fz - idz * 2, 'west') if True else None
    head = OPP[inw]
    kind = r.kind
    if kind == "hotel_double":
        bed(x1, y, bz + idz, head if False else ('north' if idz > 0 else 'south'), "white")
        bed(x1 + 2, y, bz + idz, ('north' if idz > 0 else 'south'), "white")
        put(x1 + 1, y, bz, B("barrel", facing="up", open="false")); put(x1 + 1, y + 1, bz, lantern_st(False))
    else:
        bed(x1, y, bz + idz, ('north' if idz > 0 else 'south'), "light_gray" if kind != "hotel_suite" else "red")
        if kind == "hotel_suite": bed(x1 + 1, y, bz + idz, ('north' if idz > 0 else 'south'), "red")
        put(x1 + (2 if kind == "hotel_suite" else 1), y, bz, B("barrel", facing="up", open="false")); put(x1 + (2 if kind == "hotel_suite" else 1), y + 1, bz, lantern_st(False))
    # телевизор и стол
    put(x2, y, bz, B("dark_oak_planks")); put(x2, y + 1, bz, trap_st("dark_oak", inw, "bottom", True))
    desk(x2 - 1, y, bz + idz * 2, 'west' if False else inw, with_chair=True) if (x2 - x1) >= 4 else None
    wardrobe(x1, y, fz - idz, 'east', 1, 2)
    if kind == "hotel_suite":
        sofa(x1 + 1, y, fz - idz * 2, inw, 2); coffee_table(x1 + 1, y, fz - idz * 3) if abs(fz - bz) > 5 else None
    if kind == "hotel_journalist":
        for i in range(2): put(x1 + 1 + i, y, (bz + fz) // 2, B("black_wool") if i == 0 else B("gray_wool"))   # кейсы, сумки
        put(x2 - 1, y + 1, bz + idz * 2, trap_st("iron", inw, "bottom", True))                                 # ноутбук
        if random.random() < 0.6: chest(x1, y, (bz + fz) // 2 + idz, 'east', "maidan_hotel")
    for x in range(x1 + 1, x2 - 1):
        for z in range(min(bz, fz) + 1, max(bz, fz)):
            if S.is_air(x, y, z) and random.random() < 0.5: carpet(x, y, z, "red" if (x + z) % 3 else "brown")


def apartment(r):
    """Квартира: прихожая, гостиная, спальня, кухня, ванная — перегородками внутри комнаты-квартиры."""
    x1, z1, x2, z2, y, h = r.x1, r.z1, r.x2, r.z2, r.y, r.h
    bz, fz = r.back_z(), r.front_z(); inw = r.inward(); idz = FACES[inw][1]
    parquet(x1, z1, x2, z2, y - 1, "oak")
    W_ = x2 - x1 + 1
    # прихожая 3 у двери, далее перегородка с проёмом; спальня слева, гостиная справа
    hz = fz - idz * 3
    if abs(hz - bz) >= 3:
        for x in range(x1, x2 + 1):
            if abs(x - r.door_x) > 0: S.set(x, y, hz, B("stripped_dark_oak_wood", axis="y")); [S.set(x, yy, hz, B("white_terracotta")) for yy in range(y + 1, y + h)]
        door(r.door_x, y, hz, inw, "spruce")
    mx = x1 + W_ // 2
    for z in range(min(bz, hz) + 1, max(bz, hz)):
        S.set(mx, y, z, B("stripped_dark_oak_wood", axis="y")); [S.set(mx, yy, z, B("white_terracotta")) for yy in range(y + 1, y + h)]
    door(mx, y, (bz + hz) // 2, 'east', "spruce")
    # спальня (x1..mx-1)
    bed(x1, y, bz + idz, ('north' if idz > 0 else 'south'), random.choice(["red", "blue", "light_gray", "brown"]))
    if mx - x1 >= 4: bed(x1 + 1, y, bz + idz, ('north' if idz > 0 else 'south'), random.choice(["red", "blue", "light_gray", "brown"]))
    wardrobe(mx - 1, y, bz, inw, 1, 2)
    put(x1, y, (bz + hz) // 2, B("barrel", facing="up", open="false")); put(x1, y + 1, (bz + hz) // 2, lantern_st(False))
    # гостиная (mx+1..x2)
    sofa(mx + 1, y, bz + idz, inw, min(3, x2 - mx - 1))
    coffee_table(mx + 2, y, bz + idz * 2) if abs(hz - bz) > 3 else None
    bookcase(x2, y, hz - idz, 'west', 1, 2) if abs(hz - bz) > 2 else None
    put(x2, y, bz, B("dark_oak_planks")); put(x2, y + 1, bz, trap_st("dark_oak", inw, "bottom", True))
    for x in range(mx + 1, x2):
        for z in range(min(bz, hz) + 1, max(bz, hz)):
            if S.is_air(x, y, z) and random.random() < 0.7: carpet(x, y, z, "red" if (x * 3 + z) % 5 else "orange")
    # кухня в прихожей зоне: плита, мойка, холодильник; ванная — котёл с водой
    put(x1, y, fz - idz, B("furnace", facing='east', lit="false")); put(x1, y, fz - idz * 2, B("water_cauldron", level="3"))
    put(x2, y, fz - idz, B("iron_block")); put(x2, y + 1, fz - idz, B("iron_trapdoor", facing="west", half="bottom", open="true", powered="false", waterlogged="false"))
    banner_wall(x1, y + 2, (bz + hz) // 2, 'east', random.choice(["white", "light_gray"])) if h > 3 else None   # занавеска
    if random.random() < 0.4: chest(mx - 1, y, hz - idz, 'west', "maidan_hotel")


SHOP_LABEL = {"shop_food": ["ГАСТРОНОМ"], "shop_cafe": ["КАВ'ЯРНЯ"], "shop_pharm": ["АПТЕКА"], "shop_kiosk": ["КІОСК", "Преса"],
              "shop_hardware": ["ГОСПТОВАРИ"], "shop_clothes": ["ОДЯГ"], "shop_shoes": ["ВЗУТТЯ"], "shop_souvenir": ["СУВЕНІРИ"],
              "shop_books": ["КНИГИ"]}


def shop(r):
    x1, z1, x2, z2, y = r.x1, r.z1, r.x2, r.z2, r.y
    k = r.kind
    bz, fz = r.back_z(), r.front_z(); inw = r.inward(); idz = FACES[inw][1]
    cx, cz = (x1 + x2) // 2, (z1 + z2) // 2
    parquet(x1, z1, x2, z2, y - 1, "dark" if k == "shop_cafe" else "tile")
    decor = {"shop_food": "food", "shop_pharm": "pharm", "shop_hardware": "tools", "shop_clothes": "clothes",
             "shop_shoes": "clothes", "shop_books": "books", "shop_souvenir": "mixed", "shop_kiosk": "mixed", "shop_cafe": "mixed"}[k]
    # стеллажи вдоль задней стены (за ней — коридор), проход к двери свободен
    for x in range(x1, x2 + 1, 3):
        if abs(x - r.door_x) <= 2: continue
        if x + 2 <= x2: shelf(x, y, bz, inw, 2 if x + 2 > x2 - 1 else 3 if abs(x + 2 - r.door_x) > 2 else 2, decor, loot="maidan_shop" if x == x1 else None)
    # прилавок поперёк
    zc = bz + idz * 3
    if min(z1, z2) < zc < max(z1, z2):
        counter(x1 + 1, y, zc, OPP[inw] if False else inw, max(2, min(4, (x2 - x1) // 2)))
        chest(x1, y, zc, inw, "maidan_shop")
        spawn(x1 + 2, y, bz + idz * 2, "trader")
    if k == "shop_cafe":
        for x in range(cx, x2, 3):
            for z in range(zc + idz * 2, fz, idz * 3) if idz else []:
                put(x, y, z, fence_st("dark_oak")); put(x, y + 1, z, B("dark_oak_pressure_plate", powered="false"))
                chair(x - 1, y, z, 'east', "dark_oak"); chair(x + 1, y, z, 'west', "dark_oak")
        put(x1, y, bz + idz, B("smoker", facing=inw, lit="true"))
    if k == "shop_clothes":
        coat_rack(cx, y, cz + idz, 'x', min(4, x2 - cx))
    ceiling_light(cx, y + r.h, cz)


# ---------- поэтажная планировка ----------
def stair_core(sx, zc, y_floors, lane_w=2, mat="stone_brick", rail=True):
    """Парадная лестница у торца коридора: две дорожки по lane_w (zc.. и zc+lane_w+1..), между ними площадка.
    Марши по оси x, на каждом этаже меняют направление. y_floors — уровни перекрытий снизу вверх
    (последний — крыша: марша на крышу нет, иначе лестница упирается в кровлю)."""
    for i in range(len(y_floors) - 2):
        yF, yN = y_floors[i], y_floors[i + 1]
        n = yN - yF
        up = i % 2 == 0
        lanes = range(zc, zc + lane_w) if up else range(zc + lane_w + 1, zc + 2 * lane_w + 1)
        for lz in lanes:
            # n ступеней: последняя — в плоскости перекрытия, верх её совпадает с полом этажа (без прыжка)
            for k in range(n):
                x = sx + k if up else sx + (n - 1) - k
                S.set(x, yF + 1 + k, lz, stairs_st(mat, "east" if up else "west"))
                for yy in range(yF + 2 + k, min(yF + 5 + k, yN + 3)):
                    S.set(x, yy, lz, "#air")
                if k < n - 1: S.set(x, yN, lz, "#air")
        # перила по краю проёма в средней полосе следующего этажа
        if rail:
            mz = zc + lane_w
            for k in range(n - 1):
                x = sx + k if up else sx + (n - 1) - k
                if S.is_air(x, yN + 1, mz):
                    S.set(x, yN + 1, mz, B("polished_blackstone_wall", east="none", west="none", north="none", south="none", up="true", waterlogged="false")) if (x - sx) % 3 == 0 else None
    return sx + max(y_floors[i + 1] - y_floors[i] for i in range(len(y_floors) - 1))


def plan_floor(x1, z1, x2, z2, yF, yN, zc, cw, north, south, stair_x, wall="white_terracotta", corridor_floor="tile",
               runner="red", ceiling_cornice=True, double_doors=False, reserved=None, labels=None, end_kinds=("storage", "office")):
    """Один этаж: коридор вдоль x шириной cw (zc..zc+cw-1), комнаты по сторонам. north/south — [(вид, ширина)...].
    reserved — x-диапазоны по сторонам, где комнату не ставить (двусветный зал снизу)."""
    y = yF + 1
    h = yN - yF - 1
    S.fill(x1, y, z1, x2, yN - 1, z2, "#air")
    S.fill(x1, yF, z1, x2, yF, z2, B("spruce_planks"))
    S.fill(x1, yN, z1, x2, yN, z2, B("smooth_stone"))
    parquet(x1, zc, x2, zc + cw - 1, yF, corridor_floor)
    # ковровая дорожка почти во всю ширину коридора: красная середина, тёмные края
    rz = list(range(zc + 1, zc + cw - 1)) if cw >= 4 else list(range(zc, zc + cw))      # узкий коридор — дорожка во всю ширину
    for x in range(x1, x2 + 1):
        for z in rz:
            edge = len(rz) >= 3 and z in (rz[0], rz[-1])
            S.set(x, y, z, B(f"{'green' if runner == 'red' else 'brown'}_carpet" if edge else f"{runner}_carpet"))
    for x in range(x1 + 3, x2 - 1, 6):
        S.set(x, yN - 1, zc + cw // 2, lantern_st(True))
    rooms = []
    for side, kinds, zA, zB, wz, dface in (("n", north, z1, zc - 2, zc - 1, 'south'), ("s", south, zc + cw + 1, z2, zc + cw, 'north')):
        if zB - zA < 1: continue
        x = x1
        for (kind, w, *extra) in kinds:
            rx1, rx2 = x, min(stair_x - 2, x + w - 1)
            if rx2 - rx1 < 2: break
            res = reserved.get(side) if reserved else None
            skip = res and any(a <= rx1 <= b or a <= rx2 <= b for (a, b) in res)
            # стена коридора и между комнатами
            wall_line(rx1, wz, rx2 + 1, wz, y, h, wall)
            wall_line(rx2 + 1, min(zA, zB), rx2 + 1, max(zA, zB), y, h, wall)
            if skip:
                x = rx2 + 2
                continue
            dx_ = (rx1 + rx2) // 2
            if double_doors and rx2 - rx1 >= 5:
                double_door(dx_, y, wz, dface, "dark_oak", 'x')
                if h >= 3: S.set(dx_, y + 2, wz, pane(None, 'x')); S.set(dx_ + 1, y + 2, wz, pane(None, 'x'))
            else:
                door(dx_, y, wz, dface, "spruce")
                if h >= 3: S.set(dx_, y + 2, wz, pane(None, 'x'))
            r = Room(kind, rx1, min(zA, zB), rx2, max(zA, zB), y, h, 'north' if side == 's' else 'south', dx_)
            rooms.append(r)
            furnish(r)
            if ceiling_cornice and h >= 4: cornice(rx1, min(zA, zB), rx2, max(zA, zB), yN - 1)
            lz = (zA + zB) // 2
            if kind not in ("post_hall",) and getattr(r, 'lit', False) is False and False:
                chandelier(dx_, yN, lz)            # свет ставит шаблон комнаты — без второй люстры другого вида
            if labels and kind in labels:
                lx = dx_ + (2 if not double_doors else 3)
                lzz = wz + (1 if side == 'n' else -1)
                if S.is_air(lx, y + 1, lzz): sign(lx, y + 1, lzz, 'south' if side == 'n' else 'north', labels[kind])
            x = rx2 + 2
        # угловая комната за лестничной клеткой (вход из коридора у площадки лестницы)
        ex1 = stair_x - 1
        if x2 - ex1 >= 4 and abs(zB - zA) >= 2 and end_kinds:
            kind = end_kinds[0 if side == "n" else 1]
            wall_line(ex1, min(zA, zB), ex1, max(zA, zB), y, h, wall)
            wall_line(ex1, wz, x2, wz, y, h, wall)
            dxe = x2 - 1
            door(dxe, y, wz, dface, "spruce")
            r = Room(kind, ex1 + 1, min(zA, zB), x2, max(zA, zB), y, h, 'north' if side == 's' else 'south', dxe)
            rooms.append(r)
            furnish(r)
            lz = (zA + zB) // 2
            pass                                   # свет — от шаблона комнаты
    corridor_decor(x1, min(x2, stair_x - 3), zc, cw, y, h)
    CORR.append((x1, min(x2, stair_x - 3), zc, cw, y, S.bld))
    return rooms


CORR = []


def corridor_decor(x1, x2, zc, cw, y, h):
    """Обстановка коридора у стен между дверями: скамьи, растения, кулер, доска объявлений, тумбы, большие картины."""
    from deco import painting
    for z, wz, face_in in ((zc, zc - 1, 'south'), (zc + cw - 1, zc + cw, 'north')):
        k = random.randint(0, 4)
        x = x1 + 2
        while x <= x2 - 2:
            near_door = any("_door" in (S.get(xx, y, wz) or "") or "pane" in (S.get(xx, y, wz) or "") or "sign" in (S.get(xx, y + 1, z) or "")
                            for xx in range(x - 2, x + 4))
            if near_door or not S.solid(x, y + 1, wz):
                x += 1; continue
            kind = k % 5
            k += 1
            if kind == 0 and S.is_air(x, y + 1, z) and S.is_air(x + 1, y + 1, z) and S.solid(x + 1, y + 1, wz):
                for xx in (x, x + 1): S.set(xx, y, z, stairs_st("spruce", OPP[face_in]))          # скамья спинкой к стене
                if h >= 4 and random.random() < 0.7: painting(x - 1 if face_in == 'north' else x - 1, y + 2, wz + (1 if face_in == 'south' else -1), face_in, random.choice(["lowmist", "passage", "changing", "finding"])) if False else None
                x += 4; continue
            if kind == 1:
                S.set(x, y, z, B("flowering_azalea" if random.random() < 0.5 else "azalea")); x += 4; continue
            if kind == 2:
                S.set(x, y, z, B("white_concrete")); S.set(x, y + 1, z, B("light_blue_stained_glass")) if h >= 3 else None
                x += 4; continue
            if kind == 3 and h >= 3:
                S.set(x, y + 1, z, B("dark_oak_wall_sign", facing=face_in, waterlogged="false"))
                S.bes.append(('sign', x, y + 1, z, random.choice([["ОГОЛОШЕННЯ", "Збори штабу", "щодня о 19:00", ""],
                                                                 ["ПОТРІБНІ", "волонтери", "на кухню", "звертатись у штаб"],
                                                                 ["ГРАФІК", "чергувань", "сотень", "див. 2 поверх"],
                                                                 ["МЕДПУНКТ", "1 поверх", "цілодобово", ""]]))); x += 4; continue
            if kind == 4:
                S.set(x, y, z, B("spruce_planks")); S.set(x, y + 1, z, B("potted_fern")) if h >= 3 else None
                x += 4; continue
            x += 1
        # большие картины на стенах коридора (4×2) — между дверями, на высоте глаз
        if h >= 4:
            x = x1 + 3
            while x <= x2 - 5:
                if all(S.solid(xx, y + 2, wz) and S.solid(xx, y + 3, wz) and "door" not in (S.get(xx, y, wz) or "") for xx in range(x, x + 4)):
                    sx_ = x if face_in == 'south' else x + 3          # клетка-начало со стороны CCW(facing)
                    if painting(sx_, y + 2, z, face_in, random.choice(["lowmist", "passage", "changing", "finding"])):
                        x += 12; continue
                x += 1


def radiators_under_windows(F, y_floors, inner_d=-3):
    for yF in y_floors[:-1]:
        for u in range(F.u0, F.u1 + 1):
            if "pane" in (F.get(u, yF + 1, -1) or "") or "pane" in (F.get(u, yF + 1, -2) or ""):
                x, y, z = F.xyz(u, yF + 1, inner_d)
                if S.is_air(x, y, z): radiator(x, y, z, F.inn)
