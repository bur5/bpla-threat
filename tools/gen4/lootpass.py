"""Пост-проход: у каждого сундука/бочки — таблица добычи по назначению комнаты; в книжных полках-«ячейках» — настоящие книги."""
import re
import numpy as np
from core import *

ROOMS = []      # (x1, z1, x2, z2, y1, y2, tid)


def register(L, tid):
    x_a, z_a = L.xz(0, 0)
    x_b, z_b = L.xz(L.W - 1, L.D - 1)
    ROOMS.append((min(x_a, x_b) - 1, min(z_a, z_b) - 1, max(x_a, x_b) + 1, max(z_a, z_b) + 1, L.y - 1, L.y + L.h, tid))


TABLE = {
    # штаб, кабинеты, пресса, залы
    **{t: "maidan_hq" for t in ("T01", "T02", "T12", "T13", "T14", "T15", "T16", "T28", "T11", "T34", "T51")},
    # кухни, столовые, продуктовые склады
    **{t: "maidan_kitchen" for t in ("T06", "T07", "T08", "T09", "T10", "T40", "T43", "P05")},
    # медицина
    **{t: "maidan_medic" for t in ("T17", "T18", "T19", "T20", "T21", "P07")},
    # склады, мастерские, техника
    **{t: "maidan_storage" for t in ("T03", "T05", "T27", "T42")},
    # одежда
    **{t: "maidan_clothes" for t in ("T04", "T46", "T49")},
    # почта
    "T29": "maidan_post",
    # ночлег, гостиница, квартиры
    **{t: "maidan_hotel" for t in ("T22", "T23", "T24", "T25", "T30", "T31", "T32", "T33", "T35", "T36", "T37", "T38", "T39")},
    # магазины
    **{t: "maidan_shop" for t in ("T44", "T45", "T47", "T48", "T50")},
    # палатки: самооборона / обычные
    "P01": "maidan_selfdefense", "P10": "maidan_selfdefense",
}
SPECIAL = {}        # (x,y,z) -> таблица, назначенная явно (сокровище и т. п.)


def table_at(x, y, z):
    best = None
    for (x1, z1, x2, z2, y1, y2, tid) in ROOMS:
        if x1 <= x <= x2 and z1 <= z <= z2 and y1 <= y <= y2:
            best = tid
            break
    if best is None:
        if y < G - 2: return "maidan_shop"            # подземный ТЦ
        return "maidan_tent" if y <= G + 3 else "maidan_storage"
    if best.startswith("P"): return TABLE.get(best, "maidan_tent")
    return TABLE.get(best, "maidan_storage")


def run():
    have = {(x, y, z) for (k, x, y, z, *_r) in S.bes if k == 'chest'}
    pal = S.pal if hasattr(S, 'pal') else None
    n_cont = n_books = 0
    stats = {}
    ids = [i for i, n in enumerate(S.pal) if re.match(r"minecraft:(chest|barrel|trapped_chest)\b", n)]
    shelves = [i for i, n in enumerate(S.pal) if n.startswith("minecraft:chiseled_bookshelf")]
    if ids:
        xs, ys, zs = np.nonzero(np.isin(S.g, ids))
        # сокровище штаба: один сундук в кабинете штаба (T01), иначе — в любом кабинете штаба
        for want in ("T01", "T14", "T13"):
            boxes = [r for r in ROOMS if r[6] == want]
            cand = [(x, y, z) for x, y, z in zip(xs.tolist(), ys.tolist(), zs.tolist())
                    if any(b[0] <= x <= b[2] and b[1] <= z <= b[3] and b[4] <= y <= b[5] for b in boxes)]
            if cand:
                SPECIAL[cand[0]] = "maidan_treasure"; print("loot: сокровище штаба в", cand[0], want); break
        for x, y, z in zip(xs.tolist(), ys.tolist(), zs.tolist()):
            if (x, y, z) in have: continue
            st = S.pal[S.g[x, y, z]]
            if "type=left" in st:            # двойной сундук: таблица только у одной половины
                continue
            t = SPECIAL.get((x, y, z)) or table_at(x, y, z)
            S.bes.append(('chest', x, y, z, f"bpla_threat:chests/{t}"))
            n_cont += 1; stats[t] = stats.get(t, 0) + 1
    if shelves:
        xs, ys, zs = np.nonzero(np.isin(S.g, shelves))
        for x, y, z in zip(xs.tolist(), ys.tolist(), zs.tolist()):
            st = S.pal[S.g[x, y, z]]
            items = []
            for k in range(6):
                if f"slot_{k}_occupied=true" in st:
                    r = random.random()
                    it = "enchanted_book" if r < 0.02 else "writable_book" if r < 0.15 else "book"
                    items.append(f'{{Slot:{k}b,id:"minecraft:{it}",count:1}}')
            if items:
                gbe(x, y, z, "{Items:[" + ",".join(items) + "]}")
                n_books += 1
    print("loot: контейнеров с таблицей добавлено", n_cont, stats, "полок с книгами", n_books)


from deco import gbe
