"""Генератор таблиц добычи Майдана (bpla_threat:chests/*).

Структура каждой таблицы:
  main   — тематические вещи комнаты, 4–8 бросков, нормальные количества;
  bulk   — 1–2 «запаса» (стопки еды/ресурсов), чтобы контейнер не выглядел пустым;
  rare   — редкие ценности (~4 % на контейнер);
  legend — именные вещи Майдана (~0,3 % на контейнер; по всему Майдану — около десятка).
Формат 26.3: у записи одна функция в ключе "modifier" (проверено в CI)."""
import json, os, copy

OUT = os.path.join(os.path.dirname(__file__), "../../src/main/resources/data/bpla_threat/loot_table/chests")
OLD = {}
for f in os.listdir(OUT):
    if f.endswith(".json"):
        OLD[f[:-5]] = json.load(open(os.path.join(OUT, f)))


KEPT_FILE = os.path.join(os.path.dirname(__file__), "kept.json")
if not os.path.exists(KEPT_FILE):        # снимок листовок/книг/зелий из исходных таблиц (один раз)
    snap = {k: [e for p in v["pools"] for e in p["entries"]
                if e.get("name") in ("minecraft:written_book", "minecraft:potion", "minecraft:splash_potion")] for k, v in OLD.items()}
    json.dump(snap, open(KEPT_FILE, "w"), ensure_ascii=False, indent=1)
KEPT = json.load(open(KEPT_FILE))


def kept(table):
    """Записи исходной таблицы, которые сохраняем как есть (листовки, книги, зелья с компонентами)."""
    return copy.deepcopy(KEPT.get(table, []))


def it(name, w=1, lo=None, hi=None, comps=None):
    e = {"type": "minecraft:item", "name": name if ":" in name else "minecraft:" + name, "weight": w}
    if comps is not None:
        e["modifier"] = {"type": "minecraft:set_components", "components": comps}
    elif lo is not None:
        e["modifier"] = {"type": "minecraft:set_count", "count": {"type": "minecraft:uniform", "min": lo, "max": hi or lo}}
    return e


def empty(w):
    return {"type": "minecraft:empty", "weight": w}


def ref(table, w=1):
    return {"type": "minecraft:loot_table", "value": "bpla_threat:chests/" + table, "weight": w}


def pool(entries, lo, hi=None):
    return {"rolls": {"type": "minecraft:uniform", "min": lo, "max": hi if hi is not None else lo}, "entries": entries}


def name(t, color="gold"):
    return {"text": t, "color": color, "italic": False}


def lore(*lines):
    return [{"text": l, "color": "gray", "italic": True} for l in lines]


# ---------------- именные вещи ----------------
UA_PATTERNS = [{"pattern": "minecraft:half_horizontal", "color": "blue"}]
CHRONICLE = {
    "title": "Літопис Майдану", "author": "Свідки",
    "pages": [
        "ЛІТОПИС МАЙДАНУ\n2013–2014\n\nЗаписано тими, хто стояв на площі.",
        "21 листопада 2013\nУряд зупинив підготовку угоди про асоціацію з ЄС. Увечері на Майдан вийшли перші люди.",
        "30 листопада\nНа світанку силовики розігнали студентів. 1 грудня на вулиці Києва вийшли сотні тисяч.",
        "Грудень\nНамети, барикади, польові кухні, сцена, медпункти. Майдан став містом у місті.",
        "16 січня 2014\nУхвалено закони, що обмежували протести. За кілька днів почалися сутички на Грушевського.",
        "18–20 лютого\nНайтрагічніші дні протесту. Загинули десятки людей — їх назвали Небесною сотнею.",
        "22 лютого\nВерховна Рада проголосувала за усунення Януковича з посади президента.\n\nПам'ятаємо.",
    ],
}
LEGEND = {
    "vyshyvanka": it("leather_chestplate", 1, comps={
        "minecraft:custom_name": name("Вишиванка"),
        "minecraft:lore": lore("Біла сорочка з червоним узором.", "Її шили для свята, а вдягли на барикади."),
        "minecraft:dyed_color": 15921906,
        "minecraft:trim": {"pattern": "minecraft:flow", "material": "minecraft:redstone"},
        "minecraft:enchantments": {"minecraft:protection": 4, "minecraft:unbreaking": 3, "minecraft:mending": 1},
        "minecraft:attribute_modifiers": [
            {"type": "minecraft:armor", "id": "bpla_threat:vyshyvanka_armor", "amount": 8.0, "operation": "add_value", "slot": "chest"},
            {"type": "minecraft:armor_toughness", "id": "bpla_threat:vyshyvanka_toughness", "amount": 2.0, "operation": "add_value", "slot": "chest"},
        ],
    }),
    "helmet": it("leather_helmet", 1, comps={
        "minecraft:custom_name": name("Каска сотника"),
        "minecraft:lore": lore("Жовта, з синьою смугою — розмалювали фарбою з балончика.", "Пережила не один штурм."),
        "minecraft:dyed_color": 16373276,
        "minecraft:trim": {"pattern": "minecraft:flow", "material": "minecraft:lapis"},
        "minecraft:enchantments": {"minecraft:protection": 4, "minecraft:projectile_protection": 4, "minecraft:unbreaking": 3},
        "minecraft:attribute_modifiers": [
            {"type": "minecraft:armor", "id": "bpla_threat:helmet_armor", "amount": 3.0, "operation": "add_value", "slot": "head"},
            {"type": "minecraft:armor_toughness", "id": "bpla_threat:helmet_toughness", "amount": 2.0, "operation": "add_value", "slot": "head"},
            {"type": "minecraft:knockback_resistance", "id": "bpla_threat:helmet_kb", "amount": 0.1, "operation": "add_value", "slot": "head"},
        ],
    }),
    "shield": it("shield", 1, comps={
        "minecraft:custom_name": name("Щит Майдану"),
        "minecraft:lore": lore("Саморобний щит самооборони.", "На ньому — синьо-жовтий прапор."),
        "minecraft:base_color": "yellow",
        "minecraft:banner_patterns": UA_PATTERNS,
        "minecraft:enchantments": {"minecraft:unbreaking": 3, "minecraft:mending": 1},
    }),
    "club": it("stick", 1, comps={
        "minecraft:custom_name": name("Кийок сотні"),
        "minecraft:lore": lore("Звичайна палиця. Але в руках сотні — зброя."),
        "minecraft:enchantments": {"minecraft:knockback": 2, "minecraft:sharpness": 5, "minecraft:unbreaking": 3},
        "minecraft:enchantment_glint_override": True,
        "minecraft:attribute_modifiers": [
            {"type": "minecraft:attack_damage", "id": "bpla_threat:club_damage", "amount": 8.0, "operation": "add_value", "slot": "mainhand"},
            {"type": "minecraft:attack_speed", "id": "bpla_threat:club_speed", "amount": -2.4, "operation": "add_value", "slot": "mainhand"},
        ],
    }),
    "chronicle": it("written_book", 1, comps={
        "minecraft:written_book_content": CHRONICLE,
        "minecraft:enchantment_glint_override": True,
    }),
    "flag": it("yellow_banner", 1, comps={
        "minecraft:custom_name": name("Прапор з барикад"),
        "minecraft:lore": lore("Простріляний вітром і часом.", "Його тримали на барикаді Інститутської."),
        "minecraft:banner_patterns": UA_PATTERNS,
    }),
}

RARE = [
    it("diamond", 3, 1, 3), it("golden_apple", 3, 1, 2), it("emerald", 4, 4, 12),
    it("enchanted_book", 2, comps={"minecraft:stored_enchantments": {"minecraft:mending": 1}}),
    it("enchanted_book", 2, comps={"minecraft:stored_enchantments": {"minecraft:protection": 4}}),
    it("enchanted_book", 2, comps={"minecraft:stored_enchantments": {"minecraft:unbreaking": 3}}),
    it("enchanted_golden_apple", 1), it("totem_of_undying", 1), it("netherite_scrap", 1, 1, 2), it("experience_bottle", 3, 4, 12),
]


# Пластинки — отдельными предметами (теговая запись в 26.3 имеет другой формат и ломает загрузку таблиц)
import os as _os
_DISCS = [l.strip() for l in open(_os.path.join(_os.path.dirname(__file__), "../../src/main/resources/assets/bpla_threat/discs.txt"), encoding="utf-8") if l.strip()]
DISC_ENTRIES = [it("bpla_threat:" + d, 1) for d in _DISCS]


def table(main, main_rolls, bulk, rare_chance=0.04, legend_chance=0.003, extra=(), disc_chance=0.005):
    pools = [pool(main, *main_rolls)]
    if bulk: pools.append(pool(bulk, 1, 2))
    rw = sum(e["weight"] for e in RARE)
    pools.append(pool(RARE + [empty(round(rw * (1 - rare_chance) / rare_chance))], 1))
    lw = len(LEGEND)
    if legend_chance > 0: pools.append(pool(list(LEGEND.values()) + [empty(round(lw * (1 - legend_chance) / legend_chance))], 1))
    n = len(DISC_ENTRIES)
    pools.append(pool(DISC_ENTRIES + [empty(round(n * (1 - disc_chance) / disc_chance))], 1))       # пластинка
    pools += list(extra)
    return {"type": "minecraft:chest", "pools": pools}


FOOD = [it("bread", 10, 2, 8), it("baked_potato", 8, 2, 8), it("cooked_beef", 6, 1, 5), it("cooked_porkchop", 6, 1, 5),
        it("cooked_chicken", 5, 1, 4), it("apple", 6, 2, 6), it("carrot", 5, 3, 10), it("potato", 5, 3, 12), it("beetroot", 4, 2, 8),
        it("cookie", 3, 3, 10), it("pumpkin_pie", 3, 1, 3), it("honey_bottle", 3, 1, 3), it("mushroom_stew", 2), it("beetroot_soup", 2),
        it("cooked_salmon", 3, 1, 4), it("milk_bucket", 2), it("sugar", 3, 2, 8), it("egg", 3, 2, 8), it("wheat", 3, 4, 12), it("cake", 1)]
FOOD_BULK = [it("bread", 4, 12, 24), it("potato", 3, 16, 32), it("baked_potato", 3, 8, 16), it("carrot", 2, 12, 24), it("apple", 2, 8, 16),
             it("cooked_beef", 2, 6, 12)]
RES = [it("oak_log", 6, 8, 24), it("spruce_log", 6, 8, 24), it("oak_planks", 5, 16, 48), it("coal", 6, 6, 20), it("charcoal", 4, 4, 12),
       it("iron_ingot", 5, 3, 10), it("iron_nugget", 4, 8, 24), it("copper_ingot", 3, 4, 12), it("cobblestone", 4, 16, 48),
       it("bricks", 2, 8, 24), it("sand", 3, 16, 32), it("gravel", 2, 8, 24), it("string", 4, 4, 16), it("leather", 3, 2, 8),
       it("torch", 5, 8, 24), it("lantern", 2, 1, 3), it("bucket", 2), it("water_bucket", 1), it("flint_and_steel", 2),
       it("iron_axe", 2), it("iron_shovel", 2), it("iron_pickaxe", 2), it("shears", 2), it("lead", 2, 1, 3), it("iron_chain", 2, 2, 6),
       it("rail", 1, 4, 12), it("gold_ingot", 1, 1, 4), it("redstone", 2, 4, 16), it("glass", 2, 8, 16)]
RES_BULK = [it("oak_log", 3, 24, 48), it("coal", 3, 16, 32), it("cobblestone", 2, 32, 64), it("iron_ingot", 1, 8, 16), it("sand", 2, 32, 64)]
SELFDEF = [it("shield", 6), it("iron_helmet", 5), it("chainmail_chestplate", 3), it("leather_chestplate", 4), it("leather_leggings", 4),
           it("leather_boots", 4), it("iron_sword", 3), it("stone_sword", 4), it("wooden_sword", 4), it("stick", 6, 4, 12),
           it("bow", 3), it("arrow", 5, 8, 24), it("crossbow", 1), it("bpla_threat:molotov", 7, 2, 6), it("firework_rocket", 3, 2, 8),
           it("iron_chestplate", 1), it("iron_leggings", 1), it("cobblestone", 4, 16, 32), it("bread", 4, 2, 6), it("cooked_beef", 3, 1, 4),
           it("torch", 3, 4, 12), it("flint_and_steel", 2)]
CLOTHES = [it("leather_chestplate", 6), it("leather_leggings", 6), it("leather_boots", 6), it("leather_helmet", 5),
           it("white_wool", 5, 2, 8), it("black_wool", 3, 2, 8), it("blue_wool", 3, 2, 8), it("yellow_wool", 3, 2, 8), it("red_wool", 2, 2, 6),
           it("white_carpet", 3, 2, 6), it("string", 4, 4, 12), it("leather", 4, 2, 8), it("white_bed", 2), it("chainmail_boots", 1)]
HQ = [it("paper", 10, 8, 32), it("book", 6, 2, 6), it("writable_book", 4), it("map", 4), it("compass", 3), it("clock", 2),
      it("ink_sac", 4, 2, 8), it("feather", 3, 2, 6), it("emerald", 4, 2, 6), it("spyglass", 2), it("goat_horn", 1),
      it("name_tag", 2), it("yellow_banner", 2), it("blue_banner", 2), it("candle", 3, 1, 4), it("coffee" if False else "cocoa_beans", 2, 2, 8),
      it("bread", 3, 1, 4), it("cookie", 3, 2, 6), it("bpla_threat:molotov", 1, 1, 2), it("glass_bottle", 2, 1, 4), it("lectern", 1)]
MEDIC = [it("paper", 5, 4, 12), it("white_wool", 5, 2, 8), it("string", 4, 2, 8), it("honey_bottle", 5, 1, 4), it("golden_carrot", 3, 2, 6),
         it("glistering_melon_slice", 3, 1, 4), it("glass_bottle", 4, 2, 6), it("milk_bucket", 3), it("apple", 4, 2, 6),
         it("golden_apple", 2), it("suspicious_stew", 1), it("cocoa_beans", 2, 2, 6)]
POST = [it("paper", 8, 8, 32), it("book", 4, 1, 4), it("writable_book", 3), it("map", 3), it("bundle", 4), it("string", 4, 4, 12),
        it("name_tag", 2), it("emerald", 3, 2, 8), it("barrel", 2), it("bread", 3, 2, 6), it("leather", 3, 2, 6), it("candle", 2, 1, 3),
        it("cookie", 2, 3, 8), it("white_wool", 2, 2, 6)]
HOTEL = [it("bread", 5, 1, 4), it("apple", 4, 1, 4), it("cookie", 3, 2, 6), it("paper", 4, 2, 8), it("book", 4, 1, 3), it("white_bed", 2),
         it("candle", 3, 1, 3), it("honey_bottle", 3, 1, 2), it("spyglass", 1), it("compass", 2), it("clock", 2), it("emerald", 3, 1, 5),
         it("gold_nugget", 3, 3, 12), it("leather_boots", 2), it("leather_chestplate", 2), it("white_wool", 3, 2, 6), it("flower_pot", 2),
         it("glass_bottle", 2, 1, 3), it("music_disc_cat" if False else "music_disc_far", 1)]
SHOP = [it("emerald", 6, 2, 8), it("paper", 3, 2, 8), it("book", 3, 1, 3), it("bread", 4, 2, 6), it("cookie", 3, 3, 10), it("apple", 3, 2, 6),
        it("honey_bottle", 2, 1, 3), it("glass_bottle", 3, 2, 6), it("candle", 3, 2, 6), it("flower_pot", 2, 1, 3), it("lantern", 2, 1, 2),
        it("leather_boots", 2), it("leather_chestplate", 2), it("white_wool", 2, 2, 6), it("clock", 1), it("compass", 1),
        it("gold_nugget", 3, 4, 16), it("music_disc_far", 1), it("music_disc_cat", 1), it("spyglass", 1), it("yellow_banner", 2),
        it("blue_banner", 2), it("dried_kelp", 2, 4, 12), it("cocoa_beans", 2, 2, 8), it("sweet_berries", 3, 4, 12)]
TENT = [it("bread", 8, 2, 6), it("baked_potato", 6, 2, 6), it("cooked_porkchop", 5, 1, 4), it("apple", 4, 1, 4), it("honey_bottle", 3, 1, 2),
        it("white_wool", 4, 1, 4), it("torch", 5, 2, 8), it("coal", 5, 2, 8), it("oak_log", 4, 4, 12), it("candle", 3, 1, 3),
        it("leather_helmet", 2), it("leather_chestplate", 2), it("leather_boots", 2), it("shield", 2), it("stick", 4, 2, 8),
        it("bpla_threat:molotov", 6, 1, 4), it("flint_and_steel", 2), it("paper", 4, 1, 6), it("yellow_banner", 2), it("blue_banner", 2),
        it("glass_bottle", 3, 1, 3)]

T = {
    "maidan_kitchen": table(FOOD + [it("bowl", 3, 2, 6), it("smoker", 1), it("cauldron", 1)], (5, 9), FOOD_BULK),
    "maidan_storage": table(RES, (4, 8), RES_BULK),
    "maidan_selfdefense": table(SELFDEF + kept("maidan_tent"), (4, 8), [it("bpla_threat:molotov", 3, 3, 8), it("arrow", 2, 16, 32), it("cobblestone", 2, 32, 64)],
                                rare_chance=0.06, legend_chance=0.006),
    "maidan_tent": table(TENT + kept("maidan_tent"), (4, 8), [it("bread", 2, 6, 12), it("bpla_threat:molotov", 2, 2, 5), it("oak_log", 2, 8, 16)]),
    "maidan_clothes": table(CLOTHES, (4, 8), [it("white_wool", 2, 8, 16), it("leather", 1, 6, 12)], legend_chance=0.01),
    "maidan_hq": table(HQ + kept("maidan_hq") + kept("maidan_tent"), (4, 8), [it("paper", 3, 16, 48), it("book", 1, 4, 10)], legend_chance=0.006,
                       disc_chance=0.01),
    "maidan_medic": table(MEDIC + kept("maidan_medic"), (4, 8), [it("white_wool", 1, 6, 12), it("honey_bottle", 1, 3, 6)], rare_chance=0.06),
    "maidan_post": table(POST + kept("maidan_post"), (4, 8), [it("paper", 2, 16, 48), it("bundle", 1, 1, 3)]),
    "maidan_hotel": table(HOTEL + kept("maidan_hotel"), (3, 7), [it("bread", 1, 4, 8), it("white_wool", 1, 4, 8)]),
    "maidan_shop": table(SHOP, (4, 8), [it("emerald", 1, 4, 12), it("bread", 1, 6, 12)], disc_chance=0.02),
}
# сокровище штаба: гарантированно все именные вещи + ценности
T["maidan_treasure"] = {"type": "minecraft:chest", "pools": [
    pool([e], 1) for e in LEGEND.values()] + [
    pool([it("diamond", 1, 6, 12)], 1), pool([it("emerald", 1, 16, 32)], 1), pool([it("golden_apple", 1, 3, 6)], 1),
    pool([it("enchanted_golden_apple", 1)], 1), pool([it("totem_of_undying", 1)], 1),
    pool([it("enchanted_book", 1, comps={"minecraft:stored_enchantments": {"minecraft:mending": 1}})], 1),
]}
T["maidan_legend"] = {"type": "minecraft:chest", "pools": [pool(list(LEGEND.values()), 1)]}

# ---- учебка ----
CAMP_FOOD = [it("bread", 8, 1, 4), it("baked_potato", 6, 1, 4), it("cooked_porkchop", 3, 1, 2), it("apple", 4, 1, 3), it("cookie", 3, 2, 6),
             it("beetroot_soup", 2), it("mushroom_stew", 2), it("dried_kelp", 2, 2, 6)]
T["camp_kapterka"] = table([it("leather_chestplate", 6), it("leather_leggings", 6), it("leather_boots", 6), it("leather_helmet", 4),
                            it("green_wool", 4, 2, 6), it("brown_wool", 3, 2, 6), it("string", 3, 2, 8), it("shears", 2), it("leather", 3, 2, 6),
                            it("emerald", 3, 1, 3), it("paper", 3, 2, 6), it("candle", 2, 1, 2), it("compass", 1)] + CAMP_FOOD,
                           (3, 6), [it("bread", 1, 2, 6)], rare_chance=0.02, legend_chance=0.0, disc_chance=0.01)
T["camp_armory"] = table([it("crossbow", 4), it("bow", 4), it("arrow", 8, 8, 24), it("iron_sword", 4), it("shield", 4), it("iron_helmet", 3),
                          it("iron_chestplate", 2), it("chainmail_chestplate", 3), it("firework_rocket", 2, 2, 6), it("spyglass", 1),
                          it("tnt", 1), it("iron_ingot", 3, 2, 6), it("gunpowder", 3, 2, 8)], (3, 6), [it("arrow", 1, 16, 32)],
                         rare_chance=0.03, legend_chance=0.0, disc_chance=0.005)
T["camp_store"] = table(CAMP_FOOD + [it("paper", 5, 2, 10), it("book", 2), it("torch", 4, 4, 12), it("coal", 3, 2, 8), it("candle", 2, 1, 3),
                                     it("emerald", 3, 1, 4), it("string", 2, 2, 6), it("bucket", 1), it("glass_bottle", 2, 1, 3),
                                     it("white_wool", 2, 1, 4), it("lead", 1)], (3, 6), [it("bread", 1, 4, 8), it("potato", 1, 6, 12)],
                        rare_chance=0.02, legend_chance=0.0, disc_chance=0.01)
# ящик с инструментом в ремзоне: ножницы — всегда
T["camp_garage_tools"] = {"type": "minecraft:chest", "pools": [
    pool([it("shears", 1)], 1),
    pool([it("iron_ingot", 3, 1, 4), it("iron_nugget", 3, 4, 12), it("iron_chain", 2, 1, 3), it("flint_and_steel", 1), it("bucket", 2),
          it("lead", 2), it("string", 2, 2, 6), it("redstone", 2, 2, 6), it("coal", 3, 2, 6), it("emerald", 2, 1, 3)], 2, 4)]}

for k, v in T.items():
    json.dump(v, open(os.path.join(OUT, k + ".json"), "w"), ensure_ascii=False, indent=1)
print("tables:", sorted(T))
