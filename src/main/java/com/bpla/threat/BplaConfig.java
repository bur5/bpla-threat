package com.bpla.threat;

import com.google.gson.Gson;
import com.google.gson.GsonBuilder;
import net.fabricmc.loader.api.FabricLoader;

import java.io.Reader;
import java.io.Writer;
import java.nio.file.Files;
import java.nio.file.Path;

/** Настройки: config/bpla_threat.json (создаётся при первом запуске). */
public class BplaConfig {
    /** Подробный лог для отладки. */
    public boolean debug = false;
    /**
     * Последний выбранный пресет сложности: easy, normal или hard (команда /bpla difficulty или экран настроек).
     * Сам по себе ничего не меняет: пресет один раз записывает значения в поля ниже (какие — см. {@link Difficulty}).
     */
    public String difficulty = "normal";

    // --- Распорядок атак (игровые дни; время идёт, только когда на сервере есть игроки) ---
    /** Малая волна: 2–3 дрона, ПВО обычно справляется. */
    public double smallWaveDaysMin = 2.0;
    public double smallWaveDaysMax = 5.0;
    public int smallWaveDronesMin = 2;
    public int smallWaveDronesMax = 3;
    /** Большая атака: рой, несколько волн за ночь. */
    public double bigAttackDaysMin = 10.0;
    public double bigAttackDaysMax = 20.0;
    public int bigAttackAlertsMin = 2;      // сколько тревог за ночь
    public int bigAttackAlertsMax = 4;
    public int bigWaveDronesMin = 6;        // дронов на игрока в одной тревоге
    public int bigWaveDronesMax = 12;
    public int bigAlertGapSecondsMin = 90;  // перерыв между тревогами большой атаки
    public int bigAlertGapSecondsMax = 240;
    /** Доля атак, которые подождут ночи (остальные могут начаться и днём). */
    public double nightPreference = 0.75;
    /** Тревога заканчивается, когда дронов в небе не осталось (но не раньше чем через столько секунд). */
    public int alertMinSeconds = 40;
    public int alertMaxSeconds = 420;

    // --- Общее ---
    public boolean randomEnabled = true; // включает распорядок атак выше
    /** Минимальная пауза между тревогами, сек. */
    public int randomCooldownSeconds = 120;
    /** Минимум игроков онлайн для атак по расписанию. */
    public int minPlayersOnline = 1;

    // --- Длительность ---
    public int warningSeconds = 15;      // от сирены до появления дронов

    // --- Поведение дрона ---
    /** SHAHED — высоко летит и пикирует на цель, взрыв при ударе. FPV — догоняет на малой высоте, шипит и взрывается как крипер. */
    public String flightMode = "SHAHED";
    public double cruiseHeight = 20.0;    // высота полёта над землёй, блоков
    public double cruiseSpeed = 0.40;
    public double diveSpeed = 0.95;
    public double detectRange = 64.0;
    public double diveDistance = 14.0;    // с какого расстояния (по горизонтали) начинает пикировать
    public double igniteDistance = 2.5;   // только FPV: на каком расстоянии поджигает фитиль
    public double explosionPower = 3.0;   // 3.0 = как у обычного крипера

    // --- Цели (вес = примерная доля атак) ---
    public double targetWeightPlayer = 0.70;
    public double targetWeightBuildings = 0.20;  // постройки и жители
    public double targetWeightMobs = 0.10;       // остальное: мобы, животные, деревья, земля
    public int buildingSearchRadius = 48;
    /** Блоки из модов (кроме природных) считаются постройками. */
    public boolean modBlocksCountAsBuildings = true;
    /** Блоки внутри сгенерированных структур (деревни, замки, здания из модов) — тоже постройки. */
    public boolean structuresCountAsBuildings = true;
    /** Свои блоки-цели: полный id или часть названия, например "mymod:" или "_hull". */
    public java.util.List<String> extraBuildingBlocks = new java.util.ArrayList<>();
    /** Корабли/техника из модов: часть id типа сущности. */
    public java.util.List<String> vehicleKeywords = new java.util.ArrayList<>(java.util.List.of(
            "ship", "boat", "cog", "brigantine", "galley", "drakkar", "raft", "airship", "zeppelin",
            "vessel", "sloop", "frigate", "submarine", "balloon"));
    /** Атаковать и обычные ванильные лодки. */
    public boolean vanillaBoatsAreTargets = false;

    /** На каком расстоянии слышно мотор дрона, блоков. */
    public double engineSoundRange = 90.0;
    /** Песня, которую играет дрон в полёте. */
    public boolean songEnabled = true;
    /** Доля дронов с песней (1.0 = все, 0.3 = примерно каждый третий). */
    public double songChancePerDrone = 1.0;
    /** На каком расстоянии слышно песню, блоков. */
    public double songRange = 90.0;

    // --- Укрытия и громоотвод ---
    /** true — дрон бьёт в крышу над игроком, который прячется в доме. false — игроков под крышей не трогает. */
    public boolean attackSheltered = true;
    /** Если над глазами больше стольких блоков (подвал, пещера, бункер) — игрок в безопасности. */
    public int shelterMaxDepth = 6;
    /** Радиус защиты громоотвода (блоков). Дроны в этом радиусе глохнут и падают, игроков в нём не атакуют. 0 — выключить. */
    public int lightningRodRadius = 16;
    /** true — подавленный дрон взрывается при падении, false — просто разбивается. */
    public boolean jammedDronesExplode = false;

    // --- Ложная тревога и мониторинг ---
    /** Доля случайных тревог, которые окажутся ложными (сирена есть, атаки нет). */
    public double falseAlarmChance = 0.15;
    /** Как часто мониторинг пишет обстановку во время атаки, сек. */
    public int monitorIntervalSeconds = 45;
    /** С какого расстояния прилетают дроны налёта (с направления, которое объявил мониторинг). */
    public int raidSpawnDistanceMin = 70;
    public int raidSpawnDistanceMax = 100;

    // --- ПВО (раздатчик под открытым небом) ---
    public boolean airDefenseEnabled = true;
    public double aaArrowRange = 40.0;
    public double aaFireworkRange = 64.0;
    public double aaArrowDamage = 4.0;
    public double aaArrowSpeed = 3.0;
    public double aaInaccuracy = 1.5;
    public int aaArrowCooldownTicks = 12;
    public int aaFireworkCooldownTicks = 40;
    public double aaRocketSpeed = 2.2;
    // ЗРК: раздатчик с фейерверками на магнетите
    public double samRange = 160.0;
    public double samInterceptChance = 0.45;
    public double samRocketSpeed = 6.5;
    // прожекторы: ночью ПВО без прожектора хуже видит
    public boolean searchlightsMatter = true;
    public int searchlightRadius = 8;
    public double darkRangeFactor = 0.6;
    public double darkInaccuracyFactor = 3.0;
    // ложные цели: стойки для брони в броне
    public boolean decoysEnabled = true;
    public double decoyRadius = 40.0;
    public double decoyChance = 0.6;
    // антидроновые сетки: цепи, решётки, паутина над крышей
    public boolean netsEnabled = true;
    // восстановление разрушений после атаки
    public boolean restoreEnabled = true;
    public int restoreDelaySeconds = 90;
    public int restoreBlocksPerTick = 200;
    public boolean restoreMobs = true;
    // баллистика: радиус поиска зданий вокруг игрока
    public int ballisticBuildingRadius = 64;
    // гимн на Майдане слышно в этом радиусе от точки сбора
    public double anthemHearRange = 160.0;
    /** Шанс, что дрон выберет целью работающее ПВО (если оно рядом стреляло). */
    public double targetWeightAA = 0.25;
    /** Сколько секунд после выстрела ПВО считается «засвеченным» для дронов. */
    public int aaActiveMemorySeconds = 60;
    /** Горящие обломки сбитых дронов поджигают траву/дерево. */
    public boolean debrisFire = true;
    /** Дальность звука взрыва в небе, блоков. */
    public double skyBoomRange = 160.0;

    // --- Баллистика ---
    public boolean ballisticRandom = true;
    public double ballisticPerHour = 0.15;
    public int ballisticWarningSeconds = 20;
    /** Версия формата конфига (для автоматического обновления старых значений). */
    public int configVersion = 2;
    public double ballisticPower = 8.0;
    public int ballisticMissilesMin = 1;
    public int ballisticMissilesMax = 5;
    /** Веса типов ракет при случайной атаке: «Искандер», «Кинжал», «Орешник» (очень редкий). */
    public java.util.List<Integer> ballisticTypeWeights = new java.util.ArrayList<>(java.util.List.of(80, 18, 2));
    /** Скорость ракеты, блоков за тик (7 ≈ 140 м/с). */
    public double missileSpeed = 3.5;
    /** Шанс выпадения пластинки: со сбитого шахеда, с перехваченной ракеты, с ТЦК и с командира ТЦК. */
    public double discChanceDrone = 0.10;
    public double discChanceMissile = 0.30;
    public double discChanceTcc = 0.04;
    public double discChanceTccCommander = 0.25;
    public int missileAltitude = 200;
    /** Шанс, что ракета ПВО (фейерверк) собьёт баллистическую ракету. Стрелы её не сбивают. */
    public double missileInterceptChance = 0.10;
    /** На каком расстоянии слышно прилёт, блоков. */
    public double missileSoundRange = 320.0;

    // --- Облавы ТЦК ---
    /** Облавы в поселениях (ванильные деревни, деревни и города из модов). */
    public boolean tccEnabled = true;
    /** Примерная вероятность облавы за игровой день, пока игрок в поселении. */
    public double tccRaidChancePerDay = 0.35;
    /** Сколько жителей в радиусе 48 блоков нужно, чтобы место считалось поселением. */
    public int tccMinVillagers = 4;
    /** Жители из модов, которых тоже считают и забирают (id типа сущности). Ванильные жители — всегда. */
    public java.util.List<String> tccSettlementEntities = new java.util.ArrayList<>(java.util.List.of(
            "minecolonies:citizen", "mca:male_villager", "mca:female_villager", "guardvillagers:guard",
            "easy_npc:humanoid", "taterzens:npc", "villagersplus:villager"));
    /** Перерыв между облавами в одном поселении, игровых дней. */
    public double tccVillageCooldownDays = 3.0;
    public int tccMembersMin = 5;
    public int tccMembersMax = 8;
    /** Сколько человек забирают, после чего уезжают. */
    public int tccQuotaMin = 3;
    public int tccQuotaMax = 4;
    /** Сколько длится облава, сек. */
    public int tccRaidSeconds = 300;
    /** Доля жителей, которые дают отпор. */
    public double tccResistChance = 0.25;
    /** Шанс, что удар обычного работника задержит игрока (удар командира задерживает всегда). */
    public double tccPlayerCaptureChance = 0.25;
    /** Сколько ударов по конвоиру нужно, чтобы вырваться, и на какое расстояние оторваться. */
    public int tccEscapeHits = 4;
    public int tccEscapeDistance = 12;
    /** Скорость буса, блоков за тик. */
    public double tccBusSpeed = 0.32;
    /** Через сколько игровых дней забранные жители возвращаются. */
    public double tccReturnDaysMin = 2.0;
    public double tccReturnDaysMax = 4.0;

    // --- Учебка ---
    /** Сколько игровых дней до удара по учебке (после повторной поимки — меньше). */
    public double campDays = 2.0;
    public double campRecaptureDays = 1.0;
    /** Гауптвахта, сек. */
    public int campJailSeconds = 100;
    /** «У розшуку» после побега, игровых дней. */
    public double wantedDays = 3.0;

    // --- Концерты (дива с подтанцовкой) ---
    public boolean concertEnabled = true;
    /** Шанс, что после победы над облавой ТЦК в деревню приедет концерт. */
    public double concertAfterVictoryChance = 0.5;
    /** Вечерний концерт на сцене Майдана — раз в столько игровых дней (если игрок рядом). */
    public double concertMaidanDays = 2.0;
    /** Шанс в сутки, что гастрольный фургон сам заедет к игроку в мире. */
    public double concertRandomChancePerDay = 0.04;
    /** Сколько номеров подряд в одном концерте: от и до. Поставь 1 и 1 — будет один номер, как раньше. */
    public int concertSongsMin = 2;
    public int concertSongsMax = 3;
    /** Ещё один номер «на бис», если зрителей (игроков, жителей, протестующих) не меньше этого числа. */
    public boolean concertEncore = true;
    public int concertEncoreAudience = 8;
    /** Жители деревни собираются у сцены на время концерта. */
    public boolean concertVillagersCome = true;
    /** Тревога прерывает концерт: дива уводит зрителей в укрытие и допевает там (укрытия нет — пауза до отбоя). false — поёт под сирену. */
    public boolean concertShelterEnabled = true;

    // --- Укрытия ---
    /** Табличка с любым из этих слов — укрытие. */
    public java.util.List<String> shelterKeywords = new java.util.ArrayList<>(java.util.List.of(
            "укрыт", "укрит", "сховищ", "бомбоубеж", "shelter"));
    public int shelterRadius = 8;
    public int shelterSearchRadius = 128;
    public boolean villagersHide = true;
    /** Укрытия в деревнях: большое убежище у площади и погреба возле домов. false — новые не появляются. */
    public boolean villageSheltersEnabled = true;
    /** Доля деревень, в которых есть укрытия (0–1). */
    public double villageShelterChance = 0.6;
    /** Доля таких деревень, где кроме погребов есть большое убежище. */
    public double villageShelterBigChance = 0.75;
    /** Сколько погребов бывает в одной деревне: от 1 до этого числа. 0 — без погребов. */
    public int villageCellarsMax = 3;
    /** По сирене жители бегут в укрытие, если оно рядом и есть места. */
    public boolean villagersRunToShelters = true;

    // --- Майдан ---
    /** Снег на Майдане (по умолчанию выключен; в снежных биомах он и так есть). */
    public boolean maidanSnow = false;
    public int anthemIntervalMinutes = 15;
    public int chantIntervalSeconds = 25;

    /** Экран настроек меняет конфиг из потока клиента, поэтому volatile. */
    private static volatile BplaConfig INSTANCE = new BplaConfig();
    /** Файл есть, но не читается (опечатка в JSON): прежде чем перезаписать, отложим его копию. */
    private static boolean broken;
    private static final Gson GSON = new GsonBuilder().setPrettyPrinting().create();

    public static BplaConfig get() {
        return INSTANCE;
    }

    private static Path path() {
        return FabricLoader.getInstance().getConfigDir().resolve("bpla_threat.json");
    }

    public static void load() {
        Path p = path();
        try {
            if (Files.exists(p)) {
                try (Reader r = Files.newBufferedReader(p)) {
                    BplaConfig c = GSON.fromJson(r, BplaConfig.class);
                    if (c != null) {
                        if (c.configVersion < 2) {          // v2: ракеты медленнее (видно модель и след)
                            if (c.missileSpeed >= 6.9) c.missileSpeed = 3.5;
                            c.configVersion = 2;
                        }
                        INSTANCE = c;
                    }
                }
            }
            broken = false;
            save(); // дописываем новые поля, если их не было
        } catch (Exception e) {
            broken = true;
            BplaThreat.LOG.error("Не удалось прочитать конфиг bpla_threat.json, использую значения по умолчанию", e);
        }
    }

    /** Записать текущие настройки в файл (через временный файл, чтобы сбой посреди записи не испортил конфиг). */
    public static boolean save() {
        Path p = path(), tmp = p.resolveSibling("bpla_threat.json.tmp");
        try {
            if (broken && Files.exists(p)) {
                Files.copy(p, p.resolveSibling("bpla_threat.json.broken"), java.nio.file.StandardCopyOption.REPLACE_EXISTING);
                broken = false;
            }
            try (Writer w = Files.newBufferedWriter(tmp)) {
                GSON.toJson(INSTANCE, w);
            }
            Files.move(tmp, p, java.nio.file.StandardCopyOption.REPLACE_EXISTING);
            return true;
        } catch (Exception e) {
            BplaThreat.LOG.error("Не удалось записать конфиг bpla_threat.json", e);
            return false;
        }
    }

    /** Независимая копия настроек (для экрана настроек и пресетов). */
    public BplaConfig copy() {
        return GSON.fromJson(GSON.toJson(this), BplaConfig.class);
    }

    /** Заменить настройки целиком и сохранить. Расписание атак подстраивается отдельно: {@link ThreatManager#onConfigChanged}. */
    public static boolean replace(BplaConfig c) {
        INSTANCE = c;
        return save();
    }
}
