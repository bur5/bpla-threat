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
    // --- Случайная тревога ---
    public boolean randomEnabled = true;
    /** Сколько тревог в среднем за один реальный час (0.5 = примерно раз в 2 часа). */
    public double randomAlertsPerHour = 0.5;
    /** Минимальная пауза между случайными тревогами, сек. */
    public int randomCooldownSeconds = 1200;
    /** Минимум игроков онлайн для случайной тревоги. */
    public int minPlayersOnline = 1;

    // --- Длительность ---
    public int warningSeconds = 15;      // от сирены до появления дронов
    public int minDurationSeconds = 180;
    public int maxDurationSeconds = 420;

    // --- Дополнительные дроны (налёт) ---
    public boolean extraDrones = true;
    public int extraDroneIntervalSeconds = 25;
    public double extraDroneChance = 0.5;
    public int maxDronesNearPlayer = 3;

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
    public double targetWeightBuildings = 0.25;  // постройки и жители
    public double targetWeightMobs = 0.05;       // любые мобы: овцы, скелеты, коровы...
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

    private static BplaConfig INSTANCE = new BplaConfig();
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
                    if (c != null) INSTANCE = c;
                }
            }
            try (Writer w = Files.newBufferedWriter(p)) {
                GSON.toJson(INSTANCE, w); // дописываем новые поля, если их не было
            }
        } catch (Exception e) {
            BplaThreat.LOG.error("Не удалось прочитать конфиг bpla_threat.json, использую значения по умолчанию", e);
        }
    }
}
