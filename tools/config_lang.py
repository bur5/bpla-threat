"""Тексты экрана настроек и пресетов сложности: bpla.config.* и bpla.difficulty.* в трёх lang-файлах.
Одна строка таблицы — «поле конфига | русский | украинский | английский». Добавил поле в BplaConfig.java — добавь строку
сюда и запусти python3 tools/config_lang.py. С ключом --check ничего не пишет, а проверяет (это делает CI):
у каждого поля есть подпись, раздел на экране (ConfigScreen.java) и во всех трёх языках одинаковый набор ключей."""
import collections, json, os, re, sys
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
D = os.path.join(ROOT, 'src/main/resources/assets/bpla_threat/lang/')
LANGS = ('ru_ru', 'uk_ua', 'en_us')

FIELDS = """
randomEnabled | Атаки по расписанию | Атаки за розкладом | Scheduled attacks
smallWaveDaysMin | Малая волна: раз в … дней, от | Мала хвиля: раз на … днів, від | Small wave: every … days, min
smallWaveDaysMax | Малая волна: раз в … дней, до | Мала хвиля: раз на … днів, до | Small wave: every … days, max
smallWaveDronesMin | Малая волна: дронов, от | Мала хвиля: дронів, від | Small wave: drones, min
smallWaveDronesMax | Малая волна: дронов, до | Мала хвиля: дронів, до | Small wave: drones, max
bigAttackDaysMin | Большая атака: раз в … дней, от | Велика атака: раз на … днів, від | Big attack: every … days, min
bigAttackDaysMax | Большая атака: раз в … дней, до | Велика атака: раз на … днів, до | Big attack: every … days, max
bigAttackAlertsMin | Большая атака: тревог за ночь, от | Велика атака: тривог за ніч, від | Big attack: alerts per night, min
bigAttackAlertsMax | Большая атака: тревог за ночь, до | Велика атака: тривог за ніч, до | Big attack: alerts per night, max
bigWaveDronesMin | Большая атака: дронов на игрока, от | Велика атака: дронів на гравця, від | Big attack: drones per player, min
bigWaveDronesMax | Большая атака: дронов на игрока, до | Велика атака: дронів на гравця, до | Big attack: drones per player, max
bigAlertGapSecondsMin | Перерыв между тревогами, сек., от | Перерва між тривогами, с, від | Pause between alerts, sec, min
bigAlertGapSecondsMax | Перерыв между тревогами, сек., до | Перерва між тривогами, с, до | Pause between alerts, sec, max
nightPreference | Доля атак, которые ждут ночи (0–1) | Частка атак, що чекають ночі (0–1) | Share of attacks waiting for night (0–1)
alertMinSeconds | Тревога длится не меньше, сек. | Тривога триває щонайменше, с | Alert lasts at least, sec
alertMaxSeconds | Тревога длится не больше, сек. | Тривога триває щонайбільше, с | Alert lasts at most, sec
randomCooldownSeconds | Пауза после тревоги, сек. | Пауза після тривоги, с | Cooldown after an alert, sec
minPlayersOnline | Игроков онлайн для атак, не меньше | Гравців онлайн для атак, щонайменше | Players online needed for attacks
warningSeconds | От сирены до дронов, сек. | Від сирени до дронів, с | From siren to drones, sec
falseAlarmChance | Шанс ложной тревоги (0–1) | Шанс хибної тривоги (0–1) | False alarm chance (0–1)
monitorIntervalSeconds | Сводка мониторинга каждые, сек. | Зведення моніторингу кожні, с | Monitoring report every, sec
flightMode | Как летает дрон | Як літає дрон | Drone flight mode
cruiseHeight | Высота полёта, блоков | Висота польоту, блоків | Flight height, blocks
cruiseSpeed | Скорость полёта | Швидкість польоту | Cruise speed
diveSpeed | Скорость в пике | Швидкість у піке | Dive speed
detectRange | Видит цель за … блоков | Бачить ціль за … блоків | Target detection range, blocks
diveDistance | Начинает пикировать за … блоков | Починає пікірувати за … блоків | Starts diving at, blocks
igniteDistance | FPV: поджигает фитиль за … блоков | FPV: запалює гніт за … блоків | FPV: ignites at, blocks
explosionPower | Сила взрыва (крипер = 3) | Сила вибуху (кріпер = 3) | Explosion power (creeper = 3)
raidSpawnDistanceMin | Прилетают с расстояния, от | Прилітають з відстані, від | Arrive from distance, min
raidSpawnDistanceMax | Прилетают с расстояния, до | Прилітають з відстані, до | Arrive from distance, max
attackSheltered | Бьют в крышу над игроком | Б'ють у дах над гравцем | Hit the roof above a player
shelterMaxDepth | Блоков над головой для безопасности | Блоків над головою для безпеки | Blocks overhead to be safe
lightningRodRadius | РЭБ (громоотвод): радиус, 0 — выкл. | РЕБ (громовідвід): радіус, 0 — вимк. | Jammer (lightning rod) radius, 0 = off
jammedDronesExplode | Заглушённые дроны взрываются | Заглушені дрони вибухають | Jammed drones explode
debrisFire | Горящие обломки поджигают траву | Палаючі уламки підпалюють траву | Burning debris starts fires
engineSoundRange | Слышно мотор, блоков | Чути мотор, блоків | Engine audible range, blocks
songEnabled | Песня дрона | Пісня дрона | Drone song
songChancePerDrone | Доля дронов с песней (0–1) | Частка дронів з піснею (0–1) | Share of drones with a song (0–1)
songRange | Слышно песню, блоков | Чути пісню, блоків | Song audible range, blocks
skyBoomRange | Слышно взрыв в небе, блоков | Чути вибух у небі, блоків | Sky explosion audible range, blocks
targetWeightPlayer | Доля атак на игроков | Частка атак на гравців | Share of attacks on players
targetWeightBuildings | Доля атак на постройки и жителей | Частка атак на будівлі й жителів | Share of attacks on buildings, villagers
targetWeightMobs | Доля атак на мобов и землю | Частка атак на мобів і землю | Share of attacks on mobs and ground
targetWeightAA | Шанс охоты на работающее ПВО (0–1) | Шанс полювання на діючу ППО (0–1) | Chance to hunt active air defense (0–1)
aaActiveMemorySeconds | ПВО «засвечено» после выстрела, сек. | ППО «засвічена» після пострілу, с | Air defense stays exposed, sec
buildingSearchRadius | Радиус поиска построек, блоков | Радіус пошуку будівель, блоків | Building search radius, blocks
modBlocksCountAsBuildings | Блоки из модов — постройки | Блоки з модів — будівлі | Modded blocks count as buildings
structuresCountAsBuildings | Деревни и структуры — постройки | Села й структури — будівлі | Generated structures count as buildings
extraBuildingBlocks | Свои блоки-цели (через запятую) | Власні блоки-цілі (через кому) | Extra target blocks (comma-separated)
vehicleKeywords | Техника из модов (части id) | Техніка з модів (частини id) | Modded vehicles (parts of ids)
vanillaBoatsAreTargets | Обычные лодки — тоже цель | Звичайні човни — теж ціль | Vanilla boats are targets
decoysEnabled | Ложные цели (стойки в броне) | Хибні цілі (стійки в броні) | Decoys (armor stands with armor)
decoyRadius | Ложные цели: радиус, блоков | Хибні цілі: радіус, блоків | Decoy radius, blocks
decoyChance | Ложные цели: шанс обмануть (0–1) | Хибні цілі: шанс обдурити (0–1) | Decoy success chance (0–1)
netsEnabled | Антидроновые сетки | Антидронові сітки | Anti-drone nets
airDefenseEnabled | ПВО из раздатчиков | ППО з роздавачів | Dispenser air defense
aaArrowRange | Стрелы: дальность, блоков | Стріли: дальність, блоків | Arrows: range, blocks
aaArrowDamage | Стрелы: урон | Стріли: шкода | Arrows: damage
aaArrowSpeed | Стрелы: скорость | Стріли: швидкість | Arrows: speed
aaInaccuracy | Стрелы: разброс | Стріли: розкид | Arrows: spread
aaArrowCooldownTicks | Стрелы: перезарядка, тиков | Стріли: перезаряджання, тіків | Arrows: cooldown, ticks
aaFireworkRange | Фейерверки: дальность, блоков | Феєрверки: дальність, блоків | Fireworks: range, blocks
aaFireworkCooldownTicks | Фейерверки: перезарядка, тиков | Феєрверки: перезаряджання, тіків | Fireworks: cooldown, ticks
aaRocketSpeed | Фейерверки: скорость | Феєрверки: швидкість | Fireworks: speed
samRange | ЗРК: дальность, блоков | ЗРК: дальність, блоків | SAM: range, blocks
samInterceptChance | ЗРК: шанс сбить баллистику (0–1) | ЗРК: шанс збити балістику (0–1) | SAM: ballistic intercept chance (0–1)
samRocketSpeed | ЗРК: скорость ракеты | ЗРК: швидкість ракети | SAM: rocket speed
searchlightsMatter | Ночью ПВО нужны прожекторы | Вночі ППО потрібні прожектори | Air defense needs searchlights at night
searchlightRadius | Прожектор: радиус, блоков | Прожектор: радіус, блоків | Searchlight radius, blocks
darkRangeFactor | Без прожектора: дальность × | Без прожектора: дальність × | Without searchlight: range ×
darkInaccuracyFactor | Без прожектора: разброс × | Без прожектора: розкид × | Without searchlight: spread ×
ballisticRandom | Случайные ракетные атаки | Випадкові ракетні атаки | Random missile attacks
ballisticPerHour | Ракетных атак в час, в среднем | Ракетних атак на годину, у середньому | Missile attacks per hour, average
ballisticWarningSeconds | Сирена до прилёта, сек. | Сирена до прильоту, с | Siren before impact, sec
ballisticMissilesMin | Ракет в атаке, от | Ракет в атаці, від | Missiles per attack, min
ballisticMissilesMax | Ракет в атаке, до | Ракет в атаці, до | Missiles per attack, max
ballisticTypeWeights | Веса: Искандер, Кинжал, Орешник | Ваги: Іскандер, Кинджал, Орєшнік | Weights: Iskander, Kinzhal, Oreshnik
ballisticPower | Сила взрыва ракеты | Сила вибуху ракети | Missile explosion power
ballisticBuildingRadius | Радиус поиска зданий, блоков | Радіус пошуку будівель, блоків | Building search radius, blocks
missileSpeed | Скорость ракеты, блоков за тик | Швидкість ракети, блоків за тік | Missile speed, blocks per tick
missileAltitude | Высота запуска, блоков | Висота запуску, блоків | Launch altitude, blocks
missileInterceptChance | Обычное ПВО: шанс сбить (0–1) | Звичайна ППО: шанс збити (0–1) | Basic air defense intercept chance (0–1)
missileSoundRange | Слышно прилёт, блоков | Чути приліт, блоків | Impact audible range, blocks
restoreEnabled | Разрушенное восстанавливается | Зруйноване відновлюється | Destruction is restored
restoreDelaySeconds | Через сколько после отбоя, сек. | За скільки після відбою, с | Delay after the all-clear, sec
restoreBlocksPerTick | Блоков за тик | Блоків за тік | Blocks per tick
restoreMobs | Погибшие мобы возвращаются | Загиблі моби повертаються | Killed mobs come back
tccEnabled | Облавы ТЦК | Облави ТЦК | TCC raids
tccRaidChancePerDay | Шанс облавы за игровой день (0–1) | Шанс облави за ігровий день (0–1) | Raid chance per game day (0–1)
tccVillageCooldownDays | Перерыв в одном селе, дней | Перерва в одному селі, днів | Cooldown per village, days
tccMinVillagers | Жителей, чтобы считалось селом | Жителів, щоб вважалося селом | Villagers needed to count as a village
tccMembersMin | Работников в облаве, от | Працівників в облаві, від | Raid members, min
tccMembersMax | Работников в облаве, до | Працівників в облаві, до | Raid members, max
tccQuotaMin | Квота: сколько забирают, от | Квота: скільки забирають, від | Quota: people taken, min
tccQuotaMax | Квота: сколько забирают, до | Квота: скільки забирають, до | Quota: people taken, max
tccRaidSeconds | Длительность облавы, сек. | Тривалість облави, с | Raid duration, sec
tccResistChance | Доля жителей, дающих отпор (0–1) | Частка жителів, що дають відсіч (0–1) | Share of villagers who resist (0–1)
tccPlayerCaptureChance | Шанс задержать игрока ударом (0–1) | Шанс затримати гравця ударом (0–1) | Chance to detain a player by a hit (0–1)
tccEscapeHits | Ударов, чтобы вырваться | Ударів, щоб вирватися | Hits to break free
tccEscapeDistance | Оторваться на … блоков | Відірватися на … блоків | Distance to get away, blocks
tccBusSpeed | Скорость буса | Швидкість буса | Bus speed
tccReturnDaysMin | Жители возвращаются через дней, от | Жителі повертаються за днів, від | Villagers return after days, min
tccReturnDaysMax | Жители возвращаются через дней, до | Жителі повертаються за днів, до | Villagers return after days, max
tccSettlementEntities | Жители из модов (id через запятую) | Жителі з модів (id через кому) | Modded villagers (ids, comma-separated)
campDays | Дней до удара по учебке | Днів до удару по навчальному центру | Days before the camp is hit
campRecaptureDays | То же после повторной поимки | Те саме після повторного затримання | Same after being caught again
campJailSeconds | Гауптвахта, сек. | Гауптвахта, с | Guardhouse time, sec
wantedDays | «В розыске» после побега, дней | «У розшуку» після втечі, днів | Wanted after an escape, days
concertEnabled | Концерты начинаются сами | Концерти починаються самі | Concerts start on their own
concertAfterVictoryChance | Шанс после победы над облавой (0–1) | Шанс після перемоги над облавою (0–1) | Chance after beating a raid (0–1)
concertMaidanDays | На Майдане: раз в … дней | На Майдані: раз на … днів | On Maidan: every … days
concertRandomChancePerDay | Фургон заедет сам: шанс в день (0–1) | Фургон заїде сам: шанс на день (0–1) | Tour van visit chance per day (0–1)
concertSongsMin | Номеров в концерте, от | Номерів у концерті, від | Songs per concert, min
concertSongsMax | Номеров в концерте, до | Номерів у концерті, до | Songs per concert, max
concertEncore | Номер на бис | Номер на біс | Encore
concertEncoreAudience | Зрителей для биса, не меньше | Глядачів для біса, щонайменше | Audience needed for an encore
concertVillagersCome | Жители собираются у сцены | Жителі збираються біля сцени | Villagers gather at the stage
concertShelterEnabled | По тревоге концерт уходит в укрытие | За тривоги концерт іде в укриття | Concert moves to a shelter on alert
shelterKeywords | Слова на табличке укрытия | Слова на табличці укриття | Shelter sign keywords
shelterRadius | Табличка действует на … блоков | Табличка діє на … блоків | Shelter sign radius, blocks
shelterSearchRadius | Стрелка ведёт с … блоков | Стрілка веде з … блоків | Arrow points from, blocks
villagersHide | Жители прячутся по сирене | Жителі ховаються, коли виє сирена | Villagers hide on the siren
villagersRunToShelters | Жители бегут в укрытия | Жителі біжать в укриття | Villagers run to shelters
villageSheltersEnabled | Мод строит укрытия в деревнях | Мод будує укриття в селах | Shelters are built in villages
villageShelterChance | Доля деревень с укрытиями (0–1) | Частка сіл з укриттями (0–1) | Share of villages with shelters (0–1)
villageShelterBigChance | Из них с большим убежищем (0–1) | З них із великим сховищем (0–1) | Of those with a big shelter (0–1)
villageCellarsMax | Погребов на деревню, до | Погребів на село, до | Cellars per village, max
maidanSnow | Снег на Майдане | Сніг на Майдані | Snow on Maidan
anthemIntervalMinutes | Гимн не чаще, чем раз в … минут | Гімн не частіше, ніж раз на … хвилин | Anthem at most every … minutes
anthemHearRange | Слышно гимн, блоков | Чути гімн, блоків | Anthem audible range, blocks
chantIntervalSeconds | Выкрики толпы каждые, сек. | Вигуки натовпу кожні, с | Crowd chants every, sec
discChanceDrone | Пластинка с шахеда (0–1) | Платівка з шахеда (0–1) | Disc from a drone (0–1)
discChanceMissile | Пластинка со сбитой ракеты (0–1) | Платівка зі збитої ракети (0–1) | Disc from a missile (0–1)
discChanceTcc | Пластинка с работника ТЦК (0–1) | Платівка з працівника ТЦК (0–1) | Disc from a TCC member (0–1)
discChanceTccCommander | Пластинка с командира ТЦК (0–1) | Платівка з командира ТЦК (0–1) | Disc from a TCC commander (0–1)
debug | Подробный лог (для отладки) | Докладний лог (для налагодження) | Detailed log (debugging)
"""

OTHER = """
bpla.config.title | BPLA Threat — настройки | BPLA Threat — налаштування | BPLA Threat — settings
bpla.config.group | Раздел | Розділ | Section
bpla.config.search | Поиск настройки… | Пошук налаштування… | Search settings…
bpla.config.save | Сохранить | Зберегти | Save
bpla.config.saved | Настройки сохранены. | Налаштування збережено. | Settings saved.
bpla.config.nothing | Ничего не найдено | Нічого не знайдено | Nothing found
bpla.config.default | По умолчанию: %s | За замовчуванням: %s | Default: %s
bpla.config.reset | Вернуть значение по умолчанию | Повернути значення за замовчуванням | Reset to default
bpla.config.bad.number | Нужно число | Потрібне число | A number is needed
bpla.config.bad.integer | Нужно целое число | Потрібне ціле число | A whole number is needed
bpla.config.bad.range | Допустимо от %s до %s | Допустимо від %s до %s | Allowed: %s to %s
bpla.config.empty | пусто | порожньо | empty
bpla.config.mode.SHAHED | «Шахед»: пикирует | «Шахед»: пікірує | Shahed: dives
bpla.config.mode.FPV | FPV: догоняет | FPV: наздоганяє | FPV: chases
bpla.config.world | Действует сразу в одиночной игре и в мире, открытом для сети. | Діє одразу в одиночній грі та у світі, відкритому для мережі. | Applies at once in singleplayer and in a world opened to LAN.
bpla.config.remote | Ты на сервере: его настройки лежат на самом сервере (config/bpla_threat.json). Отсюда можно сменить только сложность — нужны права оператора. | Ти на сервері: його налаштування лежать на самому сервері (config/bpla_threat.json). Звідси можна змінити лише складність — потрібні права оператора. | You are on a server: its settings live on the server itself (config/bpla_threat.json). Only the difficulty can be changed from here, and you need to be an operator.
bpla.config.group.schedule | Расписание атак | Розклад атак | Attack schedule
bpla.config.group.drones | Дроны | Дрони | Drones
bpla.config.group.targets | Цели и обманки | Цілі та обманки | Targets and decoys
bpla.config.group.defense | ПВО | ППО | Air defense
bpla.config.group.ballistic | Баллистика | Балістика | Ballistic missiles
bpla.config.group.restore | Восстановление | Відновлення | Restoration
bpla.config.group.tcc | Облавы ТЦК и учебка | Облави ТЦК і навчальний центр | TCC raids and camp
bpla.config.group.concert | Концерты | Концерти | Concerts
bpla.config.group.shelter | Укрытия | Укриття | Shelters
bpla.config.group.maidan | Майдан | Майдан | Maidan
bpla.config.group.other | Пластинки и прочее | Платівки та інше | Discs and other
bpla.difficulty | Сложность | Складність | Difficulty
bpla.difficulty.easy | Легко | Легко | Easy
bpla.difficulty.normal | Нормально | Нормально | Normal
bpla.difficulty.hard | Тяжело | Важко | Hard
bpla.difficulty.custom | своя (значения изменены вручную) | власна (значення змінено вручну) | custom (values edited by hand)
bpla.difficulty.set | Сложность: %s. Уже назначенные атаки сдвинуты. | Складність: %s. Уже призначені атаки зсунуто. | Difficulty: %s. Attacks already planned were shifted.
bpla.difficulty.now | Сложность сейчас: %s | Складність зараз: %s | Current difficulty: %s
bpla.difficulty.not_saved | Не удалось записать конфиг: после перезапуска сложность вернётся к прежней. | Не вдалося записати конфіг: після перезапуску складність повернеться до попередньої. | Could not write the config: the old difficulty will be back after a restart.
bpla.difficulty.info.small | Малые волны: раз в %s игр. дн., дронов %s | Малі хвилі: раз на %s ігр. дн., дронів %s | Small waves: every %s game days, %s drones
bpla.difficulty.info.big | Большие атаки: раз в %s игр. дн., тревог за ночь %s | Великі атаки: раз на %s ігр. дн., тривог за ніч %s | Big attacks: every %s game days, %s alerts per night
bpla.difficulty.info.ballistic | Баллистика: в среднем %s атак в час, ракет %s | Балістика: у середньому %s атак на годину, ракет %s | Ballistic: %s attacks per hour on average, %s missiles
bpla.difficulty.info.tcc | Облавы ТЦК: шанс %s%% в день, забирают %s | Облави ТЦК: шанс %s%% на день, забирають %s | TCC raids: %s%% chance per day, %s people taken
bpla.difficulty.info.concert | Концерт после победы над облавой: шанс %s%% | Концерт після перемоги над облавою: шанс %s%% | Concert after beating a raid: %s%% chance
"""


def rows(t, prefix=''):
    for line in t.strip().splitlines():
        k, *v = [c.strip() for c in line.split('|')]
        assert len(v) == 3, line
        yield prefix + k, v


def load(n):
    return json.load(open(D + n + '.json', encoding='utf-8'), object_pairs_hook=collections.OrderedDict)


table = collections.OrderedDict(list(rows(FIELDS, 'bpla.config.field.')) + list(rows(OTHER)))
cfg = open(os.path.join(ROOT, 'src/main/java/com/bpla/threat/BplaConfig.java'), encoding='utf-8').read()
fields = re.findall(r'^ {4}public (?!static|class)[\w.<>]+ (\w+) =', cfg, re.M)
hidden = {'difficulty', 'configVersion'}                       # сложность — кнопками, версия формата — служебная
bad = [f for f in fields if f not in hidden and 'bpla.config.field.' + f not in table]
bad += [k for k in table if k.startswith('bpla.config.field.') and k.split('.')[-1] not in fields]
scr = os.path.join(ROOT, 'src/client/java/com/bpla/threat/client/ConfigScreen.java')
if os.path.exists(scr):
    s = open(scr, encoding='utf-8').read()
    bad += [f + ' (нет раздела в ConfigScreen.java)' for f in fields if f not in hidden and '"' + f + '"' not in s]

if '--check' in sys.argv:
    langs = {n: load(n) for n in LANGS}
    for i, n in enumerate(LANGS):
        bad += [f'{n}: {k}' for k, v in table.items() if langs[n].get(k) != v[i]]
        bad += [f'{n}: лишний или недостающий ключ {k}' for k in set(langs[n]) ^ set(langs['uk_ua'])]
    print('настроек', len(fields), 'ключей', len(langs['uk_ua']), 'ошибок', len(bad))
else:
    for i, n in enumerate(LANGS):
        d = load(n)
        end = '\n' if open(D + n + '.json', encoding='utf-8').read().endswith('\n') else ''
        for k in [k for k in d if k.startswith(('bpla.config.', 'bpla.difficulty')) and k not in table]: del d[k]
        for k, v in table.items(): d[k] = v[i]
        with open(D + n + '.json', 'w', encoding='utf-8') as f:
            json.dump(d, f, ensure_ascii=False, indent=2)
            f.write(end)
    print('записано ключей', len(table))
if bad: sys.exit('ОШИБКИ:\n' + '\n'.join(bad))
