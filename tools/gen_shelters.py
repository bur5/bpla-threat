"""Чертежи укрытий для деревень → src/main/resources/bpla_threat/shelters/{big,cellar}.json

Координаты: x — вправо, y — вверх (0 — уровень, на котором стоят у входа), z — вглубь (вход смотрит на −z, «север»).
Особые «блоки»:
  #keep  — не трогать (остаётся грунт)
  #safe  — воздух внутри: зал, комнаты (здесь — «в укрытии»)
  #stair — воздух на лестнице и в тамбуре
  #clear — место перед входом: должно быть свободно
  #top   — верхний слой грунта, как вокруг (дёрн/песок); ставится, только если там пусто
  #soil  — земля/песок под ним
  #path  — тропинка (на траве)
  @wood  — порода дерева деревни (дуб/ель/акация/…)
Предпросмотр: python3 tools/gen_shelters.py preview → /tmp/shelter_*.png
"""
import collections, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '../src/main/resources/bpla_threat/shelters/')
M = 'minecraft:'


class Plan:
    def __init__(s, name):
        s.name = name
        s.c = {}
        s.signs, s.chests, s.data, s.slots, s.vents, s.paints = [], [], [], [], [], []
        s.approach = s.landing = None
        s.stage, s.stage_dir, s.stage_slots = [], [0, 1], []

    def set(s, x, y, z, st):
        s.c[(x, y, z)] = st if st[0] in '#@' or ':' in st else M + st

    def get(s, x, y, z):
        return s.c.get((x, y, z), '#keep')

    def fill(s, x0, y0, z0, x1, y1, z1, st):
        for x in range(min(x0, x1), max(x0, x1) + 1):
            for y in range(min(y0, y1), max(y0, y1) + 1):
                for z in range(min(z0, z1), max(z0, z1) + 1): s.set(x, y, z, st)

    def sign(s, x, y, z, facing, lines, wood='@wood', color='black', glow=False):
        s.set(x, y, z, f'{wood}_wall_sign[facing={facing}]')
        s.signs.append(dict(pos=[x, y, z], lines=(list(lines) + [''] * 4)[:4], color=color, glow=glow))

    def chest(s, x, y, z, facing, loot):
        s.set(x, y, z, f'chest[facing={facing}]')
        s.chests.append(dict(pos=[x, y, z], loot='bpla_threat:chests/' + loot))

    def slot(s, x, y, z, look=None):
        assert s.get(x, y, z) in ('#safe',), (s.name, x, y, z, s.get(x, y, z))
        s.slots.append([x, y, z] + list(look or (x, y, z)))

    def concert(s, spots, direction, slots):
        """Концерт в укрытии: места артистов (первое — дива), куда они смотрят (dx, dz) и какие места публики при этом заняты."""
        for q in spots: assert s.get(*q) == '#safe', (s.name, 'место артиста занято', q, s.get(*q))
        s.stage, s.stage_dir = [list(q) for q in spots], list(direction)
        s.stage_slots = sorted(i for i, q in enumerate(s.slots) if (q[0], q[2]) in slots)
        assert len(s.stage_slots) == len(slots), (s.name, 'нет такого места', slots)


# ======================================================================
# Большое убежище: оголовок (бетонный клин с лестницей) + подземный зал с медпунктом, техническим отсеком и детским уголком
# ======================================================================

def big():
    p = Plan('big')
    F = -9                                                 # уровень пола зала (на нём стоят)
    CON, DARK, HULL, CEIL = 'light_gray_concrete', 'gray_concrete', 'deepslate_tiles', 'smooth_stone'
    PIL, GREEN, WHITE = 'polished_deepslate', 'waxed_oxidized_cut_copper', 'white_concrete'
    BULB = 'waxed_copper_bulb[lit=true,powered=false]'
    # ---- оболочка зала: x 3..15, z 1..13 ----
    p.fill(3, F - 1, 1, 15, F + 4, 13, HULL)
    p.fill(4, F, 2, 14, F + 2, 12, '#safe')
    for x in range(3, 16):                                  # стены: панель цвета больничной краски, выше — побелка
        for z in range(1, 14):
            if x in (3, 15) or z in (1, 13):
                pil = (x in (3, 15) and z in (1, 5, 9, 13)) or (z in (1, 13) and x in (3, 7, 11, 15))
                for y in range(F, F + 3): p.set(x, y, z, PIL if pil else GREEN if y == F else WHITE)
    for x in range(4, 15):                                  # пол и потолок
        for z in range(2, 13):
            p.set(x, F - 1, z, 'polished_andesite' if (x + z) % 2 else 'smooth_stone')
            p.set(x, F + 3, z, PIL if x in (7, 11) else CEIL)
    for z in range(6, 13):
        for x in (7, 11): p.set(x, F + 3, z, PIL)
    # ---- перегородка z=5 и три комнаты z 2..4 ----
    for x in range(4, 15):
        for y in range(F, F + 3): p.set(x, y, 5, PIL if x in (7, 11) else GREEN if y == F else WHITE)
    for x in (7, 11):
        for z in range(2, 5):
            for y in range(F, F + 3): p.set(x, y, z, GREEN if y == F else WHITE)
    for x in (5, 9, 13):
        p.set(x, F, 5, '#safe'); p.set(x, F + 1, 5, '#safe')
    for x, z in ((5, 3), (9, 3), (13, 3), (5, 8), (9, 7), (9, 11), (13, 8), (5, 11), (13, 11)): p.set(x, F + 3, z, BULB)
    # ---- шахта лестницы: x 0..3, вход с z=0 ----
    top = {1: 2, 2: 2}                                      # до какой высоты воздух над ступенью
    for z in range(1, 11):
        step = -(z - 1)                                     # уровень блока-ступени (z ≥ 2)
        lo = 0 if z == 1 else step + 1
        hi = 2 if z <= 2 else step + 3
        for y in range((-1 if z == 1 else step - 1), hi + 2):
            for x in (0, 3):
                cur = p.get(x, y, z)
                if x == 3 and y <= F + 4 and cur != '#keep': continue        # общая стена с залом — уже стоит
                p.set(x, y, z, DARK if y <= -1 and (y - step) == 0 else CON)
        for x in (1, 2):
            for y in range(lo, hi + 1): p.set(x, y, z, '#stair')
            if z == 1: p.set(x, -1, z, 'polished_andesite')
            else:
                p.set(x, step, z, 'andesite_stairs[facing=north]')
                p.set(x, step - 1, z, HULL)
        # свод: ступенями вниз
        for x in range(0, 4):
            p.set(x, hi + 1, z, CON if z <= 2 or hi + 1 < 0 else 'light_gray_concrete_stairs[facing=north]')
        if hi + 1 < 0:
            for x in range(0, 4):
                if p.get(x, hi + 2, z) == '#keep' and hi + 2 < -1: p.set(x, hi + 2, z, HULL)
    # площадка внизу z 11..12, проём в зал через x=3
    p.fill(0, F - 1, 11, 3, F + 4, 13, HULL)
    for x in (1, 2):
        for z in (11, 12):
            for y in range(F, F + 3): p.set(x, y, z, '#safe')
            p.set(x, F - 1, z, 'polished_andesite')
            p.set(x, F + 3, z, CEIL)
    for z in range(11, 14):
        for y in range(F, F + 3): p.set(0, y, z, CON if y > F else DARK)
    for x in (0, 1, 2):
        for y in range(F, F + 3): p.set(x, y, 13, CON if y > F else DARK)
    p.set(1, F + 3, 12, BULB)
    for z, hinge in ((11, 'left'), (12, 'right')):          # гермодверь (открыта)
        p.set(3, F, z, f'iron_door[facing=east,half=lower,hinge={hinge},open=true,powered=false]')
        p.set(3, F + 1, z, f'iron_door[facing=east,half=upper,hinge={hinge},open=true,powered=false]')
        p.set(3, F + 2, z, 'iron_block')
    p.set(3, F, 13, PIL); p.set(3, F + 1, 13, PIL); p.set(3, F + 2, 13, PIL)
    for y in range(F, F + 3): p.set(3, y, 10, 'iron_block')
    # свет на лестнице — в стене x=0
    p.set(0, 1, 2, BULB); p.set(0, -2, 5, BULB); p.set(0, -6, 9, BULB)
    # ---- оголовок спереди ----
    for x in range(0, 4):
        for y in range(-1, 4): p.set(x, y, 0, CON)
    for x in (1, 2):
        p.set(x, 0, 0, '#stair'); p.set(x, 1, 0, '#stair'); p.set(x, -1, 0, 'polished_andesite')
    for x in range(0, 4): p.set(x, 3, 0, 'light_gray_concrete_slab[type=bottom]')
    for x in range(0, 4): p.set(x, 3, 1, 'light_gray_concrete_slab[type=bottom]'); p.set(x, 3, 2, 'light_gray_concrete_slab[type=bottom]')
    for z in (1, 2):
        for x in (1, 2): p.set(x, 2, z, CON)
    for x, y, z in ((0, 0, 0), (3, 0, 0), (0, 0, 3), (3, 0, 4), (0, 0, 1), (3, 0, 2)): p.set(x, y, z, DARK)
    for y in (0, 1): p.set(0, y, 0, 'red_concrete' if y == 1 else DARK); p.set(3, y, 0, 'red_concrete' if y == 1 else DARK)
    p.set(0, 2, 0, 'red_concrete'); p.set(3, 2, 0, 'red_concrete'); p.set(1, 2, 0, 'red_concrete'); p.set(2, 2, 0, 'red_concrete')
    p.paints.append((2.0, 2.14, -0.02, 'УКРИТТЯ', 2.7))
    p.sign(0, 1, -1, 'north', ['УКРИТТЯ', 'місць: 20', 'вхід вільний', ''], color='white', glow=True)
    for x in (1, 2):
        for y in (0, 1): p.set(x, y, -1, '#clear'); p.set(x, y, -2, '#clear')
        p.set(x, -1, -1, '#path'); p.set(x, -1, -2, '#path')
    # ---- зал: два ряда лавок со столами, нары вдоль стены, лавка у задней стены ----
    for x in range(7, 11):
        p.set(x, F, 8, '@wood_stairs[facing=north,half=bottom]')
        p.set(x, F, 9, '@wood_slab[type=top]')
        p.set(x, F, 10, '@wood_stairs[facing=south,half=bottom]')
    p.set(7, F, 9, '@wood_planks'); p.set(10, F, 9, '@wood_planks')
    p.set(8, F + 1, 9, 'white_candle[candles=3,lit=true]'); p.set(10, F + 1, 9, 'flower_pot')
    for z, wool in ((7, 'gray'), (9, 'green'), (11, 'light_blue')):   # двухъярусные нары
        for x in (13, 14):
            p.set(x, F, z, f'{wool}_wool_slab[type=bottom]')
            p.set(x, F + 1, z, '@wood_slab[type=top]')
            p.set(x, F + 2, z, 'white_carpet' if x == 14 else f'{wool}_carpet')
    for z in (8, 10):
        for y in (F, F + 1): p.set(14, y, z, '@wood_planks' if y == F else '@wood_trapdoor[facing=west,half=bottom,open=false]')
        p.set(13, F, z, '#safe')
    for z in (6, 12): p.set(14, F, z, '#safe')
    p.set(14, F, 12, 'decorated_pot')
    for x in range(6, 12): p.set(x, F, 12, '@wood_stairs[facing=south,half=bottom]')
    p.set(5, F, 12, 'potted_fern')
    # ---- медпункт x 4..6 ----
    for x in range(4, 7):
        for z in range(2, 5): p.set(x, F - 1, z, 'white_concrete' if (x + z) % 2 else 'smooth_quartz')
    p.chest(4, F, 2, 'south', 'shelter_medkit')
    p.set(5, F, 2, 'quartz_slab[type=top]')
    p.set(6, F, 2, 'white_wool_slab[type=bottom]'); p.set(6, F, 3, 'white_wool_slab[type=bottom]'); p.set(6, F, 4, 'red_wool_slab[type=bottom]')
    p.set(5, F + 2, 2, 'white_wall_banner[facing=south]')
    p.data.append(dict(pos=[5, F + 2, 2], snbt='{patterns:[{pattern:"minecraft:straight_cross",color:"red"}]}'))
    p.sign(4, F + 2, 6, 'south', ['', 'МЕДПУНКТ', '✚', ''], color='red')
    # ---- технический отсек x 8..10: генератор, вода, припасы ----
    p.set(8, F, 2, 'furnace[facing=south,lit=true]'); p.set(8, F + 1, 2, 'waxed_copper_grate'); p.set(8, F + 2, 2, 'waxed_copper_grate')
    p.set(9, F, 2, 'iron_block'); p.set(9, F + 1, 2, 'iron_trapdoor[facing=south,half=bottom,open=false]')
    p.set(10, F, 2, 'light_blue_stained_glass'); p.set(10, F + 1, 2, 'light_blue_stained_glass'); p.set(10, F + 2, 2, 'iron_block')
    p.set(10, F, 3, 'light_blue_stained_glass'); p.set(10, F + 1, 3, 'iron_trapdoor[facing=west,half=bottom,open=false]')
    p.chest(8, F, 4, 'east', 'shelter_supplies')
    p.set(8, F + 1, 3, 'lever[face=wall,facing=east,powered=true]')
    p.sign(8, F + 2, 6, 'south', ['', 'ГЕНЕРАТОР', 'ВОДА', ''], color='blue')
    # ---- дитячий куточок x 12..14 ----
    kids = ['yellow', 'light_blue', 'pink', 'lime', 'orange', 'white']
    for i, (x, z) in enumerate([(x, z) for x in range(12, 15) for z in range(2, 5)]):
        p.set(x, F - 1, z, kids[i % 6] + '_wool')
    p.set(12, F, 2, 'red_wool'); p.set(12, F + 1, 2, 'yellow_wool_slab[type=bottom]'); p.set(14, F, 2, 'blue_wool')
    p.set(13, F, 2, '@wood_stairs[facing=north,half=bottom]')
    p.set(14, F, 4, 'cake')
    p.set(12, F + 1, 4, '#safe')
    p.set(13, F + 2, 2, 'light_blue_wall_banner[facing=south]')
    p.data.append(dict(pos=[13, F + 2, 2], snbt='{patterns:[{pattern:"minecraft:flower",color:"yellow"},{pattern:"minecraft:triangles_bottom",color:"lime"}]}'))
    p.sign(12, F + 2, 6, 'south', ['', 'ДИТЯЧИЙ', 'КУТОЧОК', ''], color='orange')
    # ---- правила на входе в зал ----
    p.sign(1, F + 1, 12, 'north', ['УКРИТТЯ', 'Без паніки.', 'Допоможіть', 'старшим і малим'])
    # ---- вентиляция: грибки на поверхности (ставятся, если сверху свободно) ----
    p.vents = [[9, F + 4, 3], [13, F + 4, 10]]
    p.approach = [1, 0, -2]
    p.landing = [2, F, 11]
    look = (9, F + 1, 9)
    for x, z in ((8, 7), (9, 11), (10, 7), (8, 11), (7, 7), (10, 11), (7, 11), (9, 7), (12, 9), (12, 7), (12, 11), (6, 9), (6, 7), (11, 9)): p.slot(x, F, z, look)
    for x, z in ((5, 3), (12, 3), (13, 4), (14, 3), (9, 4), (5, 7)): p.slot(x, F, z, (x, F + 1, z + 3))
    # концерт: дива у западной стены, лицом к столам; подтанцовка полукругом за ней
    p.concert([(5, F, 8), (4, F, 7), (4, F, 9), (5, F, 6), (5, F, 10)], (1, 0), [(6, 9), (6, 7), (5, 7)])
    return p


# ======================================================================
# Погреб у частного дома: каменный фасад с дверью, земляной горбик, ступени вниз, комната 5×4
# ======================================================================

def cellar():
    p = Plan('cellar')
    F = -5
    ST = ['stone_bricks', 'cobblestone', 'stone_bricks', 'mossy_stone_bricks', 'stone_bricks', 'cracked_stone_bricks', 'cobblestone', 'stone_bricks']
    wall = lambda x, y, z: ST[(x * 7 + y * 5 + z * 3 + x * y) % 8]
    BULB = 'waxed_copper_bulb[lit=true,powered=false]'
    # ---- комната: внутри x 0..4, z 7..10 ----
    for x in range(-1, 6):
        for y in range(F - 1, F + 4):
            for z in range(6, 12): p.set(x, y, z, wall(x, y, z))
    p.fill(0, F, 7, 4, F + 1, 10, '#safe')
    p.fill(1, F + 2, 7, 3, F + 2, 10, '#safe')
    for z in range(7, 11):                                    # свод
        p.set(0, F + 2, z, 'stone_brick_stairs[facing=west,half=top]')
        p.set(4, F + 2, z, 'stone_brick_stairs[facing=east,half=top]')
        for x in range(0, 5): p.set(x, F - 1, z, 'packed_mud' if (x * 3 + z) % 4 else 'mud_bricks')
        for x in (-1, 5): p.set(x, F + 3, z, '#keep')
    for x in (-1, 5):
        for y in range(F + 3, F + 4):
            for z in range(6, 12): p.set(x, y, z, '#keep')
    # ---- лестница: внутри x=2, z 1..6 ----
    for z in range(1, 7):
        step = -(z - 1)
        hi = 1 if z <= 3 else step + 3
        for y in range((-1 if z == 1 else step - 1), hi + 2):
            for x in (1, 3):
                if z == 6 and y <= F + 3: continue
                p.set(x, y, z, wall(x, y, z))
        for y in range(0 if z == 1 else step + 1, hi + 1): p.set(2, y, z, '#stair')
        if z == 1: p.set(2, -1, 1, 'cobblestone')
        else:
            p.set(2, step, z, 'cobblestone_stairs[facing=north]')
            p.set(2, step - 1, z, wall(2, step - 1, z))
        p.set(2, hi + 1, z, '@wood_planks' if z <= 4 else wall(2, hi + 1, z))
        for x in (1, 3): p.set(x, hi + 1, z, wall(x, hi + 1, z))
        # земля сверху и по бокам: горбик
        for x in (1, 2, 3):
            if hi + 2 >= 0: p.set(x, hi + 2, z, '#top')
        for x in (0, 4):
            for y in range(-1, hi + 1): p.set(x, y, z, '#top' if y == hi else '#soil')
    for z in range(7, 11):                                    # горбик над комнатой
        for x in range(0, 5):
            edge = x in (0, 4) or z == 10
            p.set(x, -1, z, '#soil' if not edge else '#top')
            if not edge: p.set(x, 0, z, '#top')
    # ---- фасад z=0 ----
    for x in range(0, 5):
        for y in range(-1, 4):
            if y == 3 and x not in (1, 2, 3): continue
            p.set(x, y, 0, wall(x, y, 0))
    p.set(0, 2, 0, 'cobblestone_slab[type=bottom]'); p.set(4, 2, 0, 'cobblestone_slab[type=bottom]')
    p.set(1, 3, 0, 'cobblestone_slab[type=bottom]'); p.set(3, 3, 0, 'cobblestone_slab[type=bottom]'); p.set(2, 3, 0, 'chiseled_stone_bricks')
    p.set(2, 0, 0, '@wood_door[facing=south,half=lower,hinge=left,open=false]')
    p.set(2, 1, 0, '@wood_door[facing=south,half=upper,hinge=left,open=false]')
    p.set(2, 2, 0, '@wood_planks')
    p.paints.append((2.5, 2.2, -0.02, 'УКРИТТЯ', 2.0))
    p.sign(3, 1, -1, 'north', ['УКРИТТЯ', 'погріб', 'місць: 6', ''], color='white', glow=True)
    p.set(0, 1, -1, '#clear'); p.set(0, 0, -1, 'cobblestone_wall[up=true]'); p.set(0, 1, -1, 'lantern[hanging=false]')
    for x in (1, 2, 3):
        for y in (0, 1):
            if p.get(x, y, -1) == '#keep': p.set(x, y, -1, '#clear')
        p.set(x, -1, -1, '#path')
    for y in (0, 1): p.set(2, y, -2, '#clear')
    p.set(2, -1, -2, '#path')
    # ---- обстановка ----
    jars = ['honey_bottle', 'beetroot_soup', 'sweet_berries', 'honey_bottle', 'glow_berries', 'potion', 'dried_kelp', 'apple', 'honey_bottle']
    n = 0
    for z in (8, 9, 10):                                      # полки с консервацией
        for y in (F, F + 1):
            p.set(0, y, z, '@wood_shelf[facing=east]')
            items = ','.join('{Slot:%db,id:"minecraft:%s",count:1}' % (k, jars[(n + k * 2) % len(jars)]) for k in range(3))
            p.data.append(dict(pos=[0, y, z], snbt='{Items:[%s],align_items_to_bottom:1b}' % items))
            n += 1
    p.chest(0, F, 7, 'east', 'shelter_cellar')
    for z in (8, 9): p.set(4, F, z, 'light_gray_wool_slab[type=bottom]')
    p.set(4, F, 7, 'hay_block'); p.set(4, F + 1, 7, 'carved_pumpkin[facing=west]')
    p.set(4, F, 10, 'light_blue_stained_glass'); p.set(4, F + 1, 10, 'iron_trapdoor[facing=west,half=bottom,open=false]')
    p.set(2, F, 10, '@wood_stairs[facing=south,half=bottom]'); p.set(3, F, 10, '@wood_stairs[facing=south,half=bottom]')
    p.set(1, F, 10, 'decorated_pot')
    p.set(2, F + 2, 8, 'lantern[hanging=true]')
    p.set(1, F + 1, 11, BULB); p.set(2, F + 3, 10, wall(2, F + 3, 10))
    p.set(3, -1, 3, BULB)
    p.vents = [[4, F + 2, 9]]
    p.vents = [[3, F + 3, 9]]
    p.approach = [2, 0, -2]
    p.landing = [2, F, 7]
    for x, z in ((1, 9), (3, 9), (2, 9), (3, 8), (1, 8), (3, 7), (1, 7)): p.slot(x, F, z, (2, F + 1, 8))
    p.slots = p.slots[:6]
    # концерт в погребе: дива и двое танцоров у лавки, лицом к лестнице (остальным места нет)
    p.concert([(2, F, 9), (1, F, 9), (3, F, 9)], (0, -1), [(1, 9), (3, 9), (2, 9)])
    return p


def finish(p):
    xs, ys, zs = zip(*p.c)
    x0, y0, z0 = min(xs), min(ys), min(zs)
    w, h, d = max(xs) - x0 + 1, max(ys) - y0 + 1, max(zs) - z0 + 1
    pal, idx = ['#keep'], {'#keep': 0}
    runs, last, n = [], None, 0
    for y in range(h):
        for z in range(d):
            for x in range(w):
                st = p.get(x + x0, y + y0, z + z0)
                i = idx.setdefault(st, len(pal))
                if i == len(pal): pal.append(st)
                if i == last: n += 1
                else:
                    if n: runs += [n, last]
                    last, n = i, 1
    runs += [n, last]
    off = lambda q: [q[0] - x0, q[1] - y0, q[2] - z0]
    data = dict(name=p.name, w=w, h=h, d=d, ground=-y0, palette=pal, runs=runs, approach=off(p.approach), landing=off(p.landing),
                signs=[dict(s, pos=off(s['pos'])) for s in p.signs], chests=[dict(c, pos=off(c['pos'])) for c in p.chests],
                data=[dict(c, pos=off(c['pos'])) for c in p.data], vents=[off(v) for v in p.vents],
                paints=[dict(pos=[round(t[0] - x0, 3), round(t[1] - y0, 3), round(t[2] - z0, 3)], text=t[3], scale=t[4]) for t in p.paints],
                slots=[off(s[:3]) + off(s[3:]) for s in p.slots],
                stage=[off(s) for s in p.stage], stageDir=p.stage_dir, stageSlots=p.stage_slots)
    return data


def check(p):
    """Самопроверка: все места достижимы от входа (ходьба по 1 блоку вверх/вниз), зал закрыт со всех сторон."""
    air = ('#safe', '#stair', '#clear')
    passable = lambda st: st in air or any(k in st for k in ('_door', 'sign', 'banner', 'carpet', 'lever'))
    def stand(x, y, z):
        if not (passable(p.get(x, y, z)) and passable(p.get(x, y + 1, z))): return False
        b = p.get(x, y - 1, z)
        return b not in air
    # ступени и плиты — на них тоже стоят: уровень «y», блок под ногами — полублок
    start = tuple(p.approach); q, seen = collections.deque([start]), {start}
    while q:
        x, y, z = q.popleft()
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            for dy in (0, -1, 1):
                n = (x + dx, y + dy, z + dz)
                if n in seen or not stand(*n): continue
                seen.add(n); q.append(n); break
    bad = [s for s in p.slots + p.stage if tuple(s[:3]) not in seen]
    assert not bad, (p.name, 'недостижимы места', bad)
    assert tuple(p.landing) in seen, (p.name, 'площадка недостижима')
    leaks = []
    for (x, y, z), st in p.c.items():
        if st != '#safe' and st != '#stair': continue
        for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
            if p.get(x + d[0], y + d[1], z + d[2]) == '#keep': leaks.append((x, y, z, d))
    assert not leaks, (p.name, 'дыры в оболочке', leaks[:10])
    assert len({tuple(s[:3]) for s in p.slots}) == len(p.slots)
    for poi in ('barrel', 'bed[', 'bell', 'cauldron', 'composter', 'smoker', 'blast_furnace', 'lectern', 'loom', 'stonecutter', 'grindstone', 'smithing', 'brewing', 'cartography', 'fletching', 'lightning_rod', 'dispenser', 'lodestone'):
        for st in p.c.values(): assert poi not in st or 'straw' in st, (p.name, 'рабочее место жителей / ПВО внутри укрытия', st)


def preview(p, tag):
    from boxview import view
    keep = {k: v for k, v in p.c.items()}
    xs, ys, zs = zip(*p.c)
    ground = {}
    for x in range(min(xs) - 5, max(xs) + 6):
        for z in range(min(zs) - 4, max(zs) + 5):
            if p.get(x, -1, z) == '#keep' and p.get(x, 0, z) not in ('#stair',): ground[(x, -1, z)] = '#top'
    both = dict(ground); both.update(keep)
    return both


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    for f_ in (big, cellar):
        p = f_()
        check(p)
        d = finish(p)
        json.dump(d, open(OUT + p.name + '.json', 'w'), ensure_ascii=False, separators=(',', ':'))
        print(p.name, d['w'], d['h'], d['d'], 'палитра', len(d['palette']), 'мест', len(d['slots']), os.path.getsize(OUT + p.name + '.json'), 'байт')
        if 'preview' in sys.argv:
            from boxview import view
            c = preview(p, p.name)
            if p.name == 'big':
                view(c, '/tmp/shelter_big_out.png', (-4.5, 4.2, -7), (2.5, 0.6, 3), fov=55)
                view(c, '/tmp/shelter_big_out2.png', (10, 6, -5), (3, 0.2, 4), fov=60)
                view(c, '/tmp/shelter_big_hall.png', (5.0, -7.3, 6.4), (12, -8.6, 10.6), fov=80)
                view(c, '/tmp/shelter_big_hall2.png', (12.4, -7.3, 12.5), (6, -8.4, 6.5), fov=80)
                view(c, '/tmp/shelter_big_stairs.png', (2.0, 1.5, -1.6), (2.0, -4, 8), fov=70)
                view(c, '/tmp/shelter_big_cut.png', (9, 12, 22), (8, -8, 7), fov=48, skip=lambda x, y, z, s: y > -7 or z > 12)
            else:
                view(c, '/tmp/shelter_cellar_out.png', (-3.2, 3.0, -6), (2.4, 0.6, 3), fov=55)
                view(c, '/tmp/shelter_cellar_out2.png', (9.5, 4.5, -3), (2, 0, 5), fov=55)
                view(c, '/tmp/shelter_cellar_in.png', (2.5, -3.2, 7.1), (2.5, -4.3, 10.5), fov=95)
                view(c, '/tmp/shelter_cellar_cut.png', (12, 6, 4), (2, -2.5, 6), fov=50, skip=lambda x, y, z, s: x > 2 or (x, y, z) not in p.c)
