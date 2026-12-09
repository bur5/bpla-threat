"""Приметы Майдана в интерьерах и на улице: флаги (баннеры с узором), таблички с назначением, каски самообороны,
щиты, запасы у баррикад (покрышки, мешки, дрова)."""
from core import *
from deco import gbe, frame, mannequin, STATS, support_ok, _ENT_CELLS


def flag(x, y, z, facing, kind="ua"):
    """Настенный флаг: Украина — жёлтое полотнище с синей верхней половиной; ЕС — синее с жёлтым кругом звёзд."""
    if not S.is_air(x, y, z) or (x, y, z) in _ENT_CELLS: return False
    if not S.is_air(x, y - 1, z) or (x, y - 1, z) in _ENT_CELLS: return False     # полотнище свисает на блок вниз
    if kind == "ua":
        S.set(x, y, z, B("yellow_wall_banner", facing=facing))
        gbe(x, y, z, '{patterns:[{pattern:"minecraft:half_horizontal",color:"blue"}]}')
    else:
        S.set(x, y, z, B("blue_wall_banner", facing=facing))
        gbe(x, y, z, '{patterns:[{pattern:"minecraft:circle",color:"yellow"},{pattern:"minecraft:flower",color:"blue"}]}')
    STATS['flags'] += 1
    return True


ROOM_SIGNS = {
    "T01": ["ШТАБ", "НАЦІОНАЛЬНОГО", "СПРОТИВУ"], "T02": ["ІНФОРМАЦІЙНИЙ", "ЦЕНТР"], "T03": ["ПРИЙОМ", "ДОПОМОГИ"],
    "T04": ["ОДЯГ", "сортування"], "T05": ["СКЛАД"], "T06": ["КУХНЯ"], "T07": ["ГАРЯЧИЙ ЦЕХ"], "T09": ["ПРОДУКТИ", "склад"],
    "T10": ["ЇДАЛЬНЯ"], "T11": ["ЗАЛ", "ПРЕС-КОНФЕРЕНЦІЙ"], "T12": ["ПРЕС-ЦЕНТР"], "T13": ["НАРАДИ"], "T14": ["КООРДИНАТОР"],
    "T16": ["ЗВ'ЯЗОК"], "T17": ["МЕДПУНКТ", "реєстрація"], "T18": ["ЛІКАР"], "T19": ["ПЕРЕВ'ЯЗОЧНА"], "T20": ["ПАЛАТА"],
    "T21": ["МЕДИКАМЕНТИ"], "T22": ["НІЧЛІГ"], "T23": ["НІЧЛІГ"], "T25": ["ВОЛОНТЕРИ", "відпочинок"], "T27": ["ТЕХНІЧНЕ"],
    "T29": ["ПОСИЛКИ"], "T26": ["WC"],
}
FLAG_ROOMS = {"T01", "T02", "T03", "T06", "T10", "T11", "T12", "T13", "T14", "T16", "T17", "T20", "T22", "T23", "T25", "T28"}


def room_marks(L, tid, wall_fn):
    """Флаги на стенах и табличка с назначением комнаты."""
    if tid in FLAG_ROOMS and L.h >= 3:
        n = 2 if L.W * L.D > 80 else 1
        kinds = ["ua", "ua", "eu"] if tid in ("T01", "T11", "T13") else ["ua"]
        for side in random.sample(['W', 'E', 'N'], 3):
            F = wall_fn(L, side)
            ln = L.W if side in 'NS' else L.D
            for _ in range(6):
                if n <= 0: break
                a = random.randint(1, max(1, ln - 2))
                dy = 2 if L.h >= 4 else 1
                x, y, z = F.xyz(a, 0, dy)
                bx, by, bz = F.xyz(a, -1, dy)
                if support_ok(bx, by, bz) and S.is_air(x, y - 1, z) and flag(x, y, z, F.face('in'), kinds[n % len(kinds)]):
                    n -= 1
            if n <= 0: break
    if tid in ROOM_SIGNS and L.h >= 3:
        F = wall_fn(L, 'S')
        for a in (L.du - 2, L.du + 2, L.du - 3, L.du + 3):
            if not (0 <= a < L.W): continue
            x, y, z = F.xyz(a, 0, 1)
            bx, by, bz = F.xyz(a, -1, 1)
            if S.is_air(x, y, z) and (x, y, z) not in _ENT_CELLS and support_ok(bx, by, bz):
                sign(x, y, z, F.face('in'), ROOM_SIGNS[tid]); STATS['room_signs'] += 1
                break


def selfdefense_post(x, y, z, facing):
    """Стойка самообороны: манекен в каске и тёмной куртке."""
    return mannequin(x, y, z, facing, "h" + random.choice(["2a2a2a", "3b4030", "1d2d50"]), 6)


def barricade_supplies(x1, z1, x2, z2, y, side_dx, side_dz):
    """Запасы у баррикады с внутренней стороны: покрышки, мешки со снегом, дрова, бочка с огнём."""
    import math
    xs = range(min(x1, x2), max(x1, x2) + 1); zs = range(min(z1, z2), max(z1, z2) + 1)
    cells = [(x, z) for x in xs for z in zs]
    edge = [(x + side_dx * 2, z + side_dz * 2) for (x, z) in cells
            if (side_dx and x == (max(xs) if side_dx > 0 else min(xs))) or (side_dz and z == (max(zs) if side_dz > 0 else min(zs)))]
    placed = 0
    for i, (x, z) in enumerate(edge):
        if i % 5 == 4 or not S.is_air(x, y, z) or not S.solid(x, y - 1, z): continue
        r = random.random()
        if r < 0.45:            # покрышки — стопка чёрного
            for k in range(random.randint(1, 3)): S.set(x, y + k, z, B("black_wool") if k % 2 == 0 else B("black_concrete"))
        elif r < 0.75:          # мешки
            S.set(x, y, z, B("white_wool")); S.set(x, y + 1, z, B("light_gray_wool")) if random.random() < 0.4 else None
        else:                   # дрова
            S.set(x, y, z, log(random.choice(["oak", "spruce", "birch"]), "x" if side_dz else "z"))
        placed += 1
    STATS['barricade_supplies'] += placed
