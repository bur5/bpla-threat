package com.bpla.threat.shots;

import com.bpla.threat.BplaConfig;
import com.bpla.threat.BplaStats;
import com.bpla.threat.Difficulty;
import com.bpla.threat.ModEntities;
import com.bpla.threat.Restore;
import com.bpla.threat.ShelterManager;
import com.bpla.threat.ThreatManager;
import com.bpla.threat.client.ConfigScreen;
import com.bpla.threat.shelter.RobotShelter;
import com.bpla.threat.shelter.Shelter;
import com.bpla.threat.shelter.ShelterKind;
import com.bpla.threat.shelter.ShelterTests;
import com.bpla.threat.shelter.VillageShelters;
import com.bpla.threat.tcc.CampWorld;
import com.bpla.threat.tcc.TccCamp;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestServerContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.client.gui.components.ContainerObjectSelectionList;
import net.minecraft.client.gui.components.CycleButton;
import net.minecraft.client.gui.components.EditBox;
import net.minecraft.client.gui.components.events.ContainerEventHandler;
import net.minecraft.client.gui.components.events.GuiEventListener;
import net.minecraft.core.BlockPos;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.npc.villager.Villager;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;

import java.lang.reflect.Field;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.util.Locale;

/**
 * Робот-игрок, одиночная игра: запуск, сложность в деле, экран настроек, деревенские укрытия под настоящими ударами,
 * учебная тревога, побег из учебки. Ожидаемые числа записаны здесь отдельно от кода мода — по таблицам README.
 */
@SuppressWarnings("UnstableApiUsage")
final class RobotSolo {
    private RobotSolo() {
    }

    static void run(ClientGameTestContext ctx) {
        BplaConfig.replace(new BplaConfig());
        Robot.language(ctx, "ru_ru");
        Robot.idle(ctx);
        Robot.part("difficulty", () -> flat(ctx));
        Robot.part("leftovers", RobotSolo::leftovers);
        Robot.part("settings", () -> settings(ctx));
        BplaConfig saved = BplaConfig.get().copy();
        Robot.part("village", () -> village(ctx));
        BplaConfig.replace(saved);                                         // этот файл прочитает второй запуск игры
        List<String> raw = Robot.rawKeys();
        Robot.check("translated", raw.isEmpty(), "надписей без перевода " + raw.size() + " " + raw);
        Robot.finish();
    }

    // ================================================================ запуск и сложность

    /** README, таблица «Сложность»: малая волна (дни, дроны), большая атака (дни, тревог за ночь, дронов на игрока), облава (работников, забирают). */
    private record Spec(double smallFrom, double smallTo, int fewFrom, int fewTo, double bigFrom, double bigTo, int alertsFrom, int alertsTo,
                        int swarmFrom, int swarmTo, int crewFrom, int crewTo, int quotaFrom, int quotaTo) {
    }

    private static Spec spec(Difficulty d) {
        return switch (d) {
            case EASY -> new Spec(4, 8, 1, 2, 20, 35, 1, 2, 3, 6, 4, 5, 1, 2);
            case NORMAL -> new Spec(2, 5, 2, 3, 10, 20, 2, 4, 6, 12, 5, 8, 3, 4);
            case HARD -> new Spec(1, 2.5, 3, 5, 5, 10, 3, 5, 9, 15, 7, 10, 4, 6);
        };
    }

    private static void flat(ClientGameTestContext ctx) throws Exception {
        try (TestSingleplayerContext sp = ctx.worldBuilder().adjustSettings(s -> s.setAllowCommands(true)).create()) {
            TestServerContext server = sp.getServer();
            Robot.listen(ctx);
            server.runCommand("gamemode creative @a");
            server.runCommand("time set noon");
            server.runCommand("tick rate 100");
            server.runOnServer(s -> {
                BplaConfig c = BplaConfig.get();
                c.ballisticRandom = c.tccEnabled = c.concertEnabled = false;
                c.falseAlarmChance = c.nightPreference = 0;                 // атаки настоящие и не ждут ночи
                c.warningSeconds = 3;
                c.alertMinSeconds = 5;
            });
            ctx.waitTicks(20);
            long t = System.currentTimeMillis();
            Robot.command(ctx, "bpla status");
            ctx.waitTicks(20);
            Robot.shot(ctx, "01_world");
            boolean loaded = FabricLoader.getInstance().isModLoaded("bpla_threat");
            Robot.check("start", loaded && Robot.heard(t, "CHAT", "Тревоги нет"), "мод загружен " + loaded + ", /bpla status отвечает "
                    + Robot.heard(t, "CHAT", "Тревоги нет"));

            // --- как часто: настоящий планировщик мода 12 раз назначает следующие атаки
            double[] smallAvg = new double[3], bigAvg = new double[3];
            for (Difficulty d : Difficulty.values()) {
                Spec w = spec(d);
                t = System.currentTimeMillis();
                Robot.command(ctx, "bpla difficulty " + d.id);
                ctx.waitTicks(10);
                boolean said = Robot.heard(t, "CHAT", "Сложность:");
                if (d == Difficulty.HARD) Robot.shot(ctx, "02_difficulty_hard");
                double lo = 1e9, hi = 0, blo = 1e9, bhi = 0;
                int n = 12;
                for (int i = 0; i < n; i++) {
                    server.runOnServer(s -> BplaStats.global().nextSmallWave = BplaStats.global().nextBigAttack = 0);
                    ctx.waitTicks(21);
                    double[] days = server.computeOnServer(s -> new double[]{(BplaStats.global().nextSmallWave - s.overworld().getGameTime()) / 24000.0,
                            (BplaStats.global().nextBigAttack - s.overworld().getGameTime()) / 24000.0});
                    lo = Math.min(lo, days[0]);
                    hi = Math.max(hi, days[0]);
                    blo = Math.min(blo, days[1]);
                    bhi = Math.max(bhi, days[1]);
                    smallAvg[d.ordinal()] += days[0] / n;
                    bigAvg[d.ordinal()] += days[1] / n;
                }
                double e = 0.01;
                Robot.check("difficulty_schedule_" + d.id, said && lo >= w.smallFrom - e && hi <= w.smallTo + e && blo >= w.bigFrom - e && bhi <= w.bigTo + e,
                        String.format(Locale.ROOT, "малая волна через %.2f–%.2f дн. (надо %s–%s), большая через %.1f–%.1f (надо %s–%s)", lo, hi, w.smallFrom, w.smallTo, blo, bhi, w.bigFrom, w.bigTo));
            }
            Robot.check("difficulty_order", smallAvg[0] > smallAvg[1] && smallAvg[1] > smallAvg[2] && bigAvg[0] > bigAvg[1] && bigAvg[1] > bigAvg[2],
                    String.format(Locale.ROOT, "в среднем до малой волны: легко %.1f, нормально %.1f, тяжело %.1f дн.; до большой %.0f / %.0f / %.0f",
                            smallAvg[0], smallAvg[1], smallAvg[2], bigAvg[0], bigAvg[1], bigAvg[2]));

            // --- какой силы: атака наступает по расписанию, считаем настоящие дроны в небе
            int[] few = new int[3];
            for (Difficulty d : Difficulty.values()) {
                Spec w = spec(d);
                Robot.command(ctx, "bpla difficulty " + d.id);
                ctx.waitTicks(5);
                few[d.ordinal()] = attack(ctx, server, false, 660, null)[0];
                Robot.check("difficulty_small_" + d.id, few[d.ordinal()] >= w.fewFrom && few[d.ordinal()] <= w.fewTo,
                        "в малой волне дронов " + few[d.ordinal()] + " (надо " + w.fewFrom + "–" + w.fewTo + ")");
            }
            int[] swarm = new int[3];
            for (Difficulty d : new Difficulty[]{Difficulty.EASY, Difficulty.HARD}) {
                Spec w = spec(d);
                Robot.command(ctx, "bpla difficulty " + d.id);
                ctx.waitTicks(5);
                int[] a = attack(ctx, server, true, 1140, d == Difficulty.HARD ? "02_swarm_hard" : null);
                swarm[d.ordinal()] = a[0];
                Robot.check("difficulty_big_" + d.id, a[0] >= w.swarmFrom && a[0] <= w.swarmTo && a[1] >= w.alertsFrom && a[1] <= w.alertsTo,
                        "в большой атаке дронов " + a[0] + " (надо " + w.swarmFrom + "–" + w.swarmTo + "), тревог за ночь " + a[1] + " (надо " + w.alertsFrom + "–" + w.alertsTo + ")");
            }
            Robot.check("drones_fly", frozen == 0, "за пять атак зависло в небе на краю прогрузки дронов " + frozen);
            Robot.check("difficulty_felt", swarm[0] < swarm[2] && few[0] < few[2], "дронов: малая " + few[0] + " → " + few[2] + ", большая " + swarm[0] + " → " + swarm[2]);

            // --- облава: сколько приедет и скольких хотят увезти
            for (Difficulty d : new Difficulty[]{Difficulty.EASY, Difficulty.HARD}) {
                Spec w = spec(d);
                Robot.command(ctx, "bpla difficulty " + d.id);
                ctx.waitTicks(5);
                Robot.command(ctx, "bpla tcc raid");
                ctx.waitTicks(10);
                String st = server.computeOnServer(s -> com.bpla.threat.tcc.TccRaids.status());
                var m = java.util.regex.Pattern.compile("работников \\d+/(\\d+) .*забрали \\d+/(\\d+)").matcher(st);
                boolean ok = m.find();
                int crew = ok ? Integer.parseInt(m.group(1)) : -1, quota = ok ? Integer.parseInt(m.group(2)) : -1;
                Robot.check("difficulty_raid_" + d.id, crew >= w.crewFrom && crew <= w.crewTo && quota >= w.quotaFrom && quota <= w.quotaTo,
                        "работников " + crew + " (надо " + w.crewFrom + "–" + w.crewTo + "), забирают " + quota + " (надо " + w.quotaFrom + "–" + w.quotaTo + "); " + st);
                server.runCommand("bpla tcc stop");
                ctx.waitTicks(5);
            }
            // мир закрываем посреди большой атаки: сирена воет, следующие тревоги этой ночи уже назначены, часть дронов ещё не вылетела
            attack(ctx, server, true, 80, null);
            server.runOnServer(s -> BplaStats.global().nextBigAttack = s.overworld().getGameTime());
            ctx.waitTicks(100);
            server.runCommand("bpla camp build");                           // и посреди стройки учебки
            ctx.waitTicks(5);
            wasBuilding = CampWorld.isBuilding();
            Robot.say("закрываю мир посреди атаки и стройки: фаза " + ThreatManager.phase() + ", учебка строится " + wasBuilding);
        }
    }

    private static boolean wasBuilding;

    /** Дроны, которые появились, но так и не сдвинулись: мир вокруг них стоит на паузе (край прогрузки). */
    private static int frozen;

    /** Подвести расписание к атаке и дождаться её. Возвращает: сколько дронов вылетело, сколько тревог за ночь назначено. */
    private static int[] attack(ClientGameTestContext ctx, TestServerContext server, boolean big, int ticks, String shot) throws Exception {
        server.runCommand("kill @e[type=minecraft:creeper]");               // крипер под небом сам становится дроном — считаем только прилетевших
        server.runCommand("kill @e[type=bpla_threat:drone]");
        ctx.waitTicks(3);
        int before = server.computeOnServer(s -> {
            long far = s.overworld().getGameTime() + 1_000_000;
            BplaStats.global().nextSmallWave = big ? far : s.overworld().getGameTime();
            BplaStats.global().nextBigAttack = big ? s.overworld().getGameTime() : far;
            return BplaStats.global().drones;
        });
        for (int i = 0; i < 60 && !server.computeOnServer(s -> ThreatManager.isAlert()); i++) ctx.waitTick();
        int alerts = 1 + (int) secret(ThreatManager.class, "bigAlertsLeft");
        for (int i = 0; i < 100 && server.computeOnServer(s -> ThreatManager.phase() != ThreatManager.Phase.ACTIVE); i++) ctx.waitTick();
        for (int i = 0; i < ticks && server.computeOnServer(s -> ThreatManager.isAlert()); i += 10) {
            ctx.waitTicks(10);
            if (shot != null && i >= 170) {
                Vec3 at = server.computeOnServer(s -> {
                    ServerPlayer p = s.getPlayerList().getPlayers().get(0);
                    Vec3 best = null;
                    for (Entity e : s.overworld().getEntities(ModEntities.DRONE, Entity::isAlive))
                        if (e.distanceTo(p) < 26 && (best == null || e.position().distanceTo(p.position()) < best.distanceTo(p.position()))) best = e.position();
                    return best;
                });
                if (at != null) {
                    ctx.runOnClient(c -> {
                        Vec3 d = at.subtract(c.player.getEyePosition());
                        c.player.setYRot((float) Math.toDegrees(Math.atan2(-d.x, d.z)));
                        c.player.setXRot((float) -Math.toDegrees(Math.atan2(d.y, Math.hypot(d.x, d.z))));
                    });
                    Robot.shot(ctx, shot);
                    shot = null;
                }
            }
        }
        int drones = server.computeOnServer(s -> BplaStats.global().drones) - before;
        frozen += server.computeOnServer(s -> (int) s.overworld().getEntities(ModEntities.DRONE, Entity::isAlive).stream().filter(e -> e.tickCount == 0).count());
        server.runCommand("bpla stop");
        ctx.waitTicks(5);
        return new int[]{drones, alerts};
    }

    private static Object secret(Class<?> in, String field) throws ReflectiveOperationException {
        Field f = in.getDeclaredField(field);
        f.setAccessible(true);
        return f.get(null);
    }

    /** Мир закрыт — от его атаки ничего не должно остаться, иначе она продолжится в другом мире. */
    private static void leftovers() throws Exception {
        String left = "";
        if (ThreatManager.isAlert()) left += " тревога идёт";
        if ((int) secret(ThreatManager.class, "bigAlertsLeft") > 0) left += " назначены ещё тревоги";
        if ((boolean) secret(ThreatManager.class, "bigWaiting") || (boolean) secret(ThreatManager.class, "smallWaiting")) left += " атака ждёт ночи";
        if (!((Collection<?>) secret(ThreatManager.class, "spawnQueue")).isEmpty()) left += " дроны ждут вылета";
        Robot.check("world_leftovers", left.isEmpty(), left.isEmpty() ? "после выхода из мира атака забыта" : "после выхода из мира осталось:" + left);
        Robot.check("camp_leftovers", wasBuilding && !CampWorld.isBuilding(), "мир закрыт посреди стройки учебки " + wasBuilding
                + "; стройка продолжится в следующем мире " + CampWorld.isBuilding());
    }

    // ================================================================ экран настроек

    private static void settings(ClientGameTestContext ctx) throws Exception {
        BplaConfig.replace(new BplaConfig());
        Robot.big(ctx);
        ctx.setScreen(() -> new ConfigScreen(null));
        ctx.waitTicks(5);
        ctx.takeScreenshot("03_settings");
        ctx.clickScreenButton("bpla.difficulty.hard");
        ConfigShots.search(ctx, "квота");
        ctx.runOnClient(c -> ConfigShots.firstBox(c).setValue("много"));
        ctx.waitTicks(3);
        ctx.takeScreenshot("03_settings_bad_value");
        boolean blocked = ctx.computeOnClient(c -> !ConfigShots.canSave(c));
        Robot.check("settings_bad_value", blocked, "«много» вместо числа: кнопка «Сохранить» выключена " + blocked);
        ctx.runOnClient(c -> ConfigShots.firstBox(c).setValue("5"));
        ConfigShots.search(ctx, "concertEncore");
        ctx.runOnClient(c -> {                                             // переключатель «вкл/выкл» — щелчком, как мышкой
            for (GuiEventListener row : ((ContainerEventHandler) ConfigShots.find(c.gui.screen(), ContainerObjectSelectionList.class)).children()) {
                CycleButton<?> b = ConfigShots.find((ContainerEventHandler) row, CycleButton.class);
                if (b == null) continue;
                b.mouseScrolled(b.getX() + 5, b.getY() + 5, 0, -1);
                return;
            }
            throw new IllegalStateException("нет переключателя");
        });
        ctx.waitTicks(3);
        ctx.takeScreenshot("03_settings_changed");
        ctx.clickScreenButton("bpla.config.save");
        ctx.waitTicks(5);
        Robot.idle(ctx);
        java.nio.file.Path path = FabricLoader.getInstance().getConfigDir().resolve("bpla_threat.json");
        boolean written = Files.exists(path);                               // файла нет — настройки не сохранились, это и есть ответ проверки
        JsonObject file = written ? JsonParser.parseString(Files.readString(path)).getAsJsonObject() : new JsonObject();
        String inFile = file.get("tccQuotaMin") + ", " + file.get("concertEncore") + ", " + file.get("bigAttackDaysMin");
        BplaConfig now = BplaConfig.get();
        Robot.check("settings_saved", now.tccQuotaMin == 5 && !now.concertEncore && now.bigAttackDaysMin == 5 && inFile.equals("5, false, 5.0"),
                "в игре: квота " + now.tccQuotaMin + ", бис " + now.concertEncore + ", большая атака от " + now.bigAttackDaysMin
                        + " дн.; в файле: " + (written ? inFile : "файла настроек нет"));
        ctx.setScreen(net.minecraft.client.gui.screens.TitleScreen::new);
    }

    /** Второй запуск игры: значения, сохранённые на экране в первом, на месте — и в моде, и на самом экране. */
    static void afterRestart(ClientGameTestContext ctx) {
        BplaConfig now = BplaConfig.get();
        Robot.part("settings_restart", () -> {
            Robot.check("settings_after_restart", now.tccQuotaMin == 5 && !now.concertEncore && now.bigAttackDaysMin == 5 && now.smallWaveDaysMax == 2.5,
                    "после перезапуска игры: квота " + now.tccQuotaMin + " (надо 5), бис " + now.concertEncore + " (надо false), большая атака от " + now.bigAttackDaysMin + " дн. (надо 5)");
            Robot.big(ctx);
            if (FabricLoader.getInstance().isModLoaded("modmenu")) ConfigShots.modMenu(ctx);
            Robot.language(ctx, "ru_ru");
            ctx.setScreen(() -> new ConfigScreen(null));
            ConfigShots.search(ctx, "квота");
            String shown = ctx.computeOnClient(c -> ConfigShots.firstBox(c).getValue());
            ctx.waitTicks(3);
            ctx.takeScreenshot("03_settings_after_restart");
            Robot.check("settings_shown_after_restart", "5".equals(shown), "на экране квота «" + shown + "»");
            ctx.setScreen(net.minecraft.client.gui.screens.TitleScreen::new);
            Robot.idle(ctx);
        });
        Robot.finish();
    }

    // ================================================================ деревня: укрытия, учебная тревога, побег

    private static final BlockPos VILLAGE = new BlockPos(-457, 64, -5);     // снежная деревня в мире bpla-shelters

    private static int top(ServerLevel l, double x, double z) {
        return l.getHeight(Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, (int) Math.floor(x), (int) Math.floor(z));
    }

    private static List<Villager> villagers(MinecraftServer s) {
        return s.overworld().getEntitiesOfClass(Villager.class, new AABB(VILLAGE).inflate(90, 60, 90), Villager::isAlive);
    }

    private static int[] inside(TestServerContext server) {
        return server.computeOnServer(s -> {
            int in = 0;
            List<Villager> all = villagers(s);
            for (Villager v : all) if (VillageShelters.inside(v)) in++;
            return new int[]{in, all.size()};
        });
    }

    /** Ждать, пока внизу соберётся не меньше half жителей (или, наоборот, никого). Возвращает {внизу, всего, через сколько тиков}. */
    private static int[] waitInside(ClientGameTestContext ctx, TestServerContext server, boolean down, int limit) {
        int[] n = inside(server);
        int best = n[0], t = 0, still = 0;
        for (; t < limit; t += 20) {
            ctx.waitTicks(20);
            n = inside(server);
            if (down ? n[0] >= n[1] * 0.9 : n[0] == 0) break;
            still = n[0] == best ? still + 20 : 0;
            best = n[0];
            if (down && n[0] >= n[1] * 0.6 && still > 300) break;            // остальные ушли по домам — больше не придут
        }
        return new int[]{n[0], n[1], t};
    }

    private static void village(ClientGameTestContext ctx) throws Exception {
        BplaConfig.replace(new BplaConfig());
        try (TestSingleplayerContext sp = ctx.worldBuilder().setUseConsistentSettings(false).adjustSettings(s -> {
            s.setSeed("bpla-shelters");
            s.setAllowCommands(true);
        }).create()) {
            TestServerContext server = sp.getServer();
            Robot.listen(ctx);
            server.runOnServer(s -> {
                BplaConfig c = BplaConfig.get();
                c.debug = true;
                c.randomEnabled = c.ballisticRandom = c.tccEnabled = c.concertEnabled = false;
                c.villageSheltersEnabled = false;                           // сами не строятся — построит команда игрока
                c.villageShelterBigChance = 1;
                c.alertMinSeconds = 240;                                    // сама тревога посреди проверок не закончится
            });
            server.runCommand("gamemode spectator @a");
            server.runCommand("time set 5000");
            server.runCommand("weather clear");
            server.runCommand("tick rate 60");
            server.runCommand(String.format("tp @a %d %d %d 0 60", VILLAGE.getX(), VILLAGE.getY() + 40, VILLAGE.getZ()));
            for (int i = 0; i < 60 && inside(server)[1] < 8; i++) ctx.waitTicks(20);
            ctx.waitTicks(100);
            Robot.part("shelter", () -> shelter(ctx, sp));
            Robot.part("drill", () -> drill(ctx, sp));
            Robot.part("escape", () -> escape(ctx, sp));
        }
    }

    private static Vec3 plan(Shelter s, double x, double y, double z) {
        double[] p = ShelterShots.world(s, new double[]{x, y, z});
        return new Vec3(p[0], p[1], p[2]);
    }

    private static Shelter big(TestServerContext server) {
        return server.computeOnServer(s -> VillageShelters.all().stream().filter(x -> x.kind == ShelterKind.BIG).findFirst().orElse(null));
    }

    private static void shelter(ClientGameTestContext ctx, TestSingleplayerContext sp) throws Exception {
        TestServerContext server = sp.getServer();
        long t0 = System.currentTimeMillis();
        Robot.command(ctx, "bpla shelter village");
        ctx.waitTicks(60);
        int built = server.computeOnServer(s -> VillageShelters.all().size());
        int missing = server.computeOnServer(s -> VillageShelters.all().stream().mapToInt(x -> RobotShelter.missing(s.overworld(), x)).sum());
        Shelter big = big(server);
        Robot.check("shelter_village", big != null && built >= 2 && missing == 0 && Robot.heard(t0, "CHAT", "Укрытий построено: " + built),
                "построено " + built + ", убежище " + big + ", блоков не на месте " + missing);
        if (big == null) return;
        Robot.camera(ctx, sp, plan(big, -4.5, 4.2, -7), plan(big, 2.5, .6, 3));
        Robot.shot(ctx, "04_shelter_built");

        // --- настоящая тревога: игрок у входа видит стрелку, жители бегут вниз
        int[] calm = inside(server);
        server.runCommand("gamemode creative @a");
        Vec3 gate = Vec3.atBottomCenterOf(big.entrance), stand = plan(big, -3, 0, -9);
        double sy = server.computeOnServer(s -> (double) top(s.overworld(), stand.x, stand.z));
        Robot.camera(ctx, sp, new Vec3(stand.x, sy + 1.62, stand.z), gate.add(0, 1.2, 0));
        t0 = System.currentTimeMillis();
        Robot.clearChat(ctx);
        Robot.command(ctx, "bpla start small");
        ctx.waitTicks(45);                                                   // две с небольшим секунды после сирены
        Robot.shot(ctx, "04_alarm");
        Robot.check("alarm_player", Robot.heard(t0, "ESOUND", "alert.siren") && Robot.heard(t0, "TITLE", "УГРОЗА БПЛА"),
                "сирена " + Robot.heard(t0, "ESOUND", "alert.siren") + ", надпись " + Robot.heard(t0, "TITLE", "УГРОЗА БПЛА"));
        // Стрелка к укрытию в первые секунды: крупно под надписью, а не над панелью, где её закрывает чат, и поворачивается вместе с игроком.
        // Высота экрана в точках интерфейса — от 240 (масштаб игра подбирает сама): подзаголовок кончается в 240/2-28 = 92 точках от низа,
        // чат начинается в 40 и занимает 9 на строку, то есть до него не достают 5 строк.
        String ahead = Robot.last(t0, "SUB", "Укрытие:");
        int lines = Robot.chatLines(ctx, t0);
        server.runCommand("execute as @a at @s run tp @s ~ ~ ~ ~180 ~");
        ctx.waitTicks(3);
        long turned = System.currentTimeMillis();
        ctx.waitTicks(15);
        String behind = Robot.last(turned, "SUB", "Укрытие:");
        Robot.check("alarm_arrow", ahead != null && ahead.contains("⬆") && behind != null && behind.contains("⬇") && 40 + 9 * lines <= 92,
                "через 2 с после сирены крупно под надписью: «" + ahead + "», игрок повернулся спиной — «" + behind + "»; строк в чате " + lines + " (до подсказки не достают 5)");
        server.runCommand("gamemode spectator @a");
        server.runCommand("title @a clear");
        filmRush(ctx, sp, "04_villagers_run");
        int[] n = waitInside(ctx, server, true, 1300);
        Robot.check("villagers_run", calm[0] == 0 && n[0] >= 6 && n[0] >= n[1] * 0.5, "до тревоги внизу " + calm[0] + ", по тревоге " + n[0] + " из " + n[1] + " жителей");
        // под ударами в зале должны быть люди: иногда вся деревня расходится по погребам, а взрывы над пустым залом ничего не доказывают
        for (int i = server.computeOnServer(s -> RobotShelter.people(s.overworld(), big)), k = 0; i < 4; i++, k += 2) {
            Vec3 seat = Vec3.atBottomCenterOf(big.world(big.blueprint().slots[k]));
            server.runCommand(String.format(Locale.ROOT, "summon minecraft:villager %.1f %.1f %.1f", seat.x, seat.y + 0.6, seat.z));      // место бывает на лавке
        }
        ctx.waitTicks(60);
        Robot.camera(ctx, sp, plan(big, 4.6, -7.1, 6.4), plan(big, 12, -8.6, 10.6));
        Robot.shot(ctx, "04_villagers_inside");

        // --- удары: три настоящие ракеты с неба (над залом, в крышу входа, прямо в проём) и двенадцать взрывов вплотную
        Robot.camera(ctx, sp, plan(big, -14, 9, -16), gate);
        java.util.Map<Long, net.minecraft.world.level.block.state.BlockState> was = server.computeOnServer(s -> snapshot(s.overworld(), big));
        float[] hp = server.computeOnServer(s -> health(s));
        BlockPos hall = big.world(big.blueprint().slots[0]);
        double[][] at = {{hall.getX() + 0.5, hall.getZ() + 0.5}, {gate.x, gate.z}, {big.landing.getX() + 0.5, big.landing.getZ() + 0.5}};
        for (double[] a : at) {
            int y = server.computeOnServer(s -> top(s.overworld(), a[0], a[1]));
            server.runCommand(String.format(Locale.ROOT, "execute positioned %.1f %d %.1f run bpla missile kinzhal", a[0], y, a[1]));
            ctx.waitTicks(90);
        }
        ctx.waitTicks(60);
        int crater = server.computeOnServer(s -> Restore.pendingBlocks());
        String blast = server.computeOnServer(s -> ShelterTests.blast(s.overworld(), big));
        ctx.waitTicks(20);
        int broken = server.computeOnServer(s -> RobotShelter.missing(s.overworld(), big));
        float[] hp2 = server.computeOnServer(s -> health(s));
        Robot.shot(ctx, "04_blast");
        var inHall = java.util.regex.Pattern.compile("people=(\\d+)").matcher(blast);
        Robot.check("blast_shelter", broken == 0 && crater > 20 && blast.contains("SHELTER_BLAST_OK") && inHall.find() && Integer.parseInt(inHall.group(1)) >= 3,
                "пробито блоков укрытия " + broken + ", а грунта вокруг выбито ракетами " + crater + " (значит, взрывы были); " + blast);
        Robot.check("blast_people", hp[0] >= 6 && hp2[0] == hp[0] && hp2[1] >= hp[1], "внизу жителей " + hp[0] + " → " + hp2[0] + ", их здоровье " + hp[1] + " → " + hp2[1]);

        // --- отбой: жители выходят. Если вход завалило или залило (рядом река и грядки), ждут внизу, пока воронка не зарастёт
        server.runCommand("bpla stop");
        n = waitInside(ctx, server, false, 600);
        int stayed = n[0], seconds = n[2] / 20;
        String why = stayed == 0 ? "" : " (" + server.computeOnServer(s -> trapped(s, big)) + ")";
        if (stayed > 0) {
            Robot.camera(ctx, sp, plan(big, 4.6, -7.1, 6.4), plan(big, 12, -8.6, 10.6));
            Robot.shot(ctx, "04_waiting_below");
        }
        // --- воронка зарастает, а на дне стоят люди: четверо жителей и сам игрок
        List<BlockPos> pits = server.computeOnServer(s -> pits(s.overworld(), was, 5));
        server.runCommand("gamemode survival @a");
        for (int i = 0; i < pits.size(); i++) {
            Vec3 p = Vec3.atBottomCenterOf(pits.get(i));
            server.runCommand(String.format(Locale.ROOT, i == 0 ? "tp @a %.1f %.1f %.1f" : "summon minecraft:villager %.1f %.1f %.1f {NoAI:1b,Tags:[\"robot_pit\"]}", p.x, p.y, p.z));
        }
        ctx.waitTicks(10);
        server.runCommand("bpla restore");
        ctx.waitTicks(320);                                                  // воронка зарастает за пару секунд, задохнуться в земле можно за 10
        String buried = server.computeOnServer(s -> buried(s.overworld(), s.getPlayerList().getPlayers().get(0)));
        Robot.check("restore_people", pits.size() == 5 && buried.isEmpty(), "на дне воронки стояли " + (pits.size() - 1) + " жителя и игрок, глубина до "
                + pits.stream().mapToInt(p -> big.entrance.getY() - p.getY()).max().orElse(0) + " блоков; под землёй или ранены после восстановления: " + (buried.isEmpty() ? "никого" : buried));
        Robot.clearChat(ctx);
        Robot.shot(ctx, "04_lifted");                                        // глазами игрока, который стоял в воронке
        server.runOnServer(s -> villagers(s).stream().filter(v -> v.entityTags().contains("robot_pit")).forEach(Entity::discard));
        server.runCommand("gamemode spectator @a");
        Robot.camera(ctx, sp, plan(big, -14, 9, -16), gate);
        for (int i = 0; i < 40 && server.computeOnServer(s -> Restore.pendingBlocks()) > 0; i++) ctx.waitTicks(10);      // трава под ногами игрока ждала, пока он уйдёт
        int left = server.computeOnServer(s -> Restore.pendingBlocks());
        Robot.shot(ctx, "04_restored");
        String diff = server.computeOnServer(s -> differences(s.overworld(), was));
        broken = server.computeOnServer(s -> VillageShelters.all().stream().mapToInt(x -> RobotShelter.missing(s.overworld(), x)).sum());
        Robot.check("craters_restored", left == 0 && diff.startsWith("0 ") && broken == 0, "ждут восстановления " + left + "; не вернулось блоков " + diff + " из " + was.size()
                + " вокруг укрытия; в самих укрытиях блоков не на месте " + broken);
        n = waitInside(ctx, server, false, 1200);
        Robot.check("villagers_return", n[0] == 0, "через " + seconds + " с после отбоя внизу осталось " + stayed + why + "; когда воронка заросла — " + n[0]);
    }

    /** Почему жители не выходят: где стоят, есть ли вода на лестнице, видят ли дорогу к выходу. */
    private static String trapped(MinecraftServer s, Shelter big) {
        ServerLevel l = s.overworld();
        int wet = 0;
        for (BlockPos p : BlockPos.betweenClosed(big.landing.offset(-3, -1, -3), big.entrance.offset(3, 2, 3))) if (!l.getFluidState(p).isEmpty()) wet++;
        StringBuilder out = new StringBuilder("воды на пути от лестницы до входа: клеток " + wet + "; у входа " + name(l.getBlockState(big.entrance)) + ", под ним " + name(l.getBlockState(big.entrance.below())));
        for (Villager v : villagers(s)) {
            if (!VillageShelters.inside(v)) continue;
            var path = v.getNavigation().createPath(big.entrance, 0);
            out.append(String.format(Locale.ROOT, "; житель %.1f %.1f %.1f в воде %b, дорога %s", v.getX(), v.getY(), v.getZ(), v.isInWater(),
                    path == null ? "нет" : path.canReach() ? "есть" : "обрывается у " + path.getTarget().toShortString() + " после " + path.getNodeCount() + " шагов"));
        }
        return out.append("; лестница внизу ").append(big.landing.toShortString()).append(", вход ").append(big.entrance.toShortString()).toString();
    }

    /**
     * Дно воронки: клетки, где до ударов был сплошной грунт до самой поверхности, минимум в два слоя, а теперь пусто и есть на чём стоять.
     * Самые глубокие, не ближе 3 блоков друг к другу.
     */
    private static List<BlockPos> pits(ServerLevel l, java.util.Map<Long, net.minecraft.world.level.block.state.BlockState> was, int n) {
        List<BlockPos> all = new ArrayList<>();
        for (long k : was.keySet()) {
            BlockPos p = BlockPos.of(k);
            if (!was.containsKey(p.above().asLong()) || !l.getBlockState(p).isAir() || !l.getBlockState(p.above()).isAir()
                    || l.getBlockState(p.below()).getCollisionShape(l, p.below()).isEmpty()) continue;
            boolean solid = true, open = false;
            for (net.minecraft.core.Direction d : net.minecraft.core.Direction.Plane.HORIZONTAL)      // рядом не пещера и не подвал
                solid &= was.containsKey(p.relative(d).asLong()) && was.containsKey(p.above().relative(d).asLong());
            for (BlockPos q = p; solid && q.getY() < p.getY() + 30; q = q.above()) {
                boolean here = was.containsKey(q.asLong());
                solid = !(open && here);                                     // над поверхностью — дом или дерево: выйти наверх там некуда
                open |= !here;
            }
            if (solid) all.add(p);
        }
        all.sort(java.util.Comparator.<BlockPos>comparingInt(BlockPos::getY).thenComparing(java.util.Comparator.naturalOrder()));
        List<BlockPos> out = new ArrayList<>();
        for (BlockPos p : all) if (out.size() < n && out.stream().allMatch(q -> q.distSqr(p) >= 9)) out.add(p);
        return out;
    }

    /** Кто из стоявших в воронке остался под землёй, ранен или задохнулся; пусто — все целы и наверху. */
    private static String buried(ServerLevel l, ServerPlayer player) {
        StringBuilder out = new StringBuilder();
        List<LivingEntity> all = new ArrayList<>(l.getEntitiesOfClass(Villager.class, new AABB(VILLAGE).inflate(90, 60, 90), v -> v.isAlive() && v.entityTags().contains("robot_pit")));
        if (all.size() != 4) out.append(" живых жителей ").append(all.size()).append(" из 4");
        all.add(player);
        for (LivingEntity e : all) {
            int top = top(l, e.getX(), e.getZ());
            if (e.isInWall() || e.getHealth() < e.getMaxHealth() || e.getY() < top - 1.01)
                out.append(String.format(Locale.ROOT, " %s y=%.1f (земля %d, в стене %b, здоровье %.0f)", e == player ? "игрок" : "житель", e.getY(), top, e.isInWall(), e.getHealth()));
        }
        return out.toString();
    }

    /** Снимок «жители бегут вниз»: ждём, пока у какого-нибудь входа соберутся несколько жителей, и на миг останавливаем время. */
    private static void filmRush(ClientGameTestContext ctx, TestSingleplayerContext sp, String name) {
        TestServerContext server = sp.getServer();
        Shelter[] at = {null};
        for (int i = 0; i < 60 && at[0] == null; i++) {
            ctx.waitTicks(4);
            int want = 4 - i / 20;                                           // четверо, а не дождались — трое, потом двое
            server.runOnServer(s -> {
                for (Shelter x : VillageShelters.all())
                    if (s.overworld().getEntitiesOfClass(Villager.class, new AABB(x.entrance).inflate(7, 3, 7), v -> v.getY() > x.entrance.getY() - 1.5).size() >= want) at[0] = x;
            });
        }
        if (at[0] == null) at[0] = big(server);
        Vec3 door = Vec3.atBottomCenterOf(at[0].entrance), out = door.subtract(Vec3.atBottomCenterOf(at[0].landing)).multiply(1, 0, 1).normalize();
        // откуда снимать: перед входом, не с крыши соседнего дома и чтобы вход было видно
        Vec3 eye = server.computeOnServer(s -> {
            for (double far : new double[]{9, 7, 5})
                for (double side : new double[]{4, -4, 0}) {
                    Vec3 e = door.add(out.scale(far)).add(-out.z * side, 3.5, out.x * side);
                    if (top(s.overworld(), e.x, e.z) > e.y - 1) continue;
                    if (s.overworld().clip(new net.minecraft.world.level.ClipContext(e, door.add(0, 1.2, 0), net.minecraft.world.level.ClipContext.Block.VISUAL,
                            net.minecraft.world.level.ClipContext.Fluid.NONE, net.minecraft.world.phys.shapes.CollisionContext.empty())).getType() == net.minecraft.world.phys.HitResult.Type.MISS) return e;
                }
            return door.add(out.scale(6)).add(0, 5, 0);
        });
        server.runCommand("tick freeze");
        Robot.aim(ctx, sp, eye, door.add(0, 1, 0));
        Robot.clearChat(ctx);
        Robot.shot(ctx, name);
        server.runCommand("tick unfreeze");
    }

    /** Твёрдые блоки в 24 клетках вокруг входа. Вода, снег и растения не в счёт: они и без взрывов растут, тают и текут. */
    private static java.util.Map<Long, net.minecraft.world.level.block.state.BlockState> snapshot(ServerLevel l, Shelter s) {
        java.util.Map<Long, net.minecraft.world.level.block.state.BlockState> m = new java.util.HashMap<>();
        for (BlockPos p : BlockPos.betweenClosed(s.entrance.offset(-24, -20, -24), s.entrance.offset(24, 16, 24))) {
            var st = l.getBlockState(p);
            if (!st.isAir() && st.getFluidState().isEmpty() && !st.getCollisionShape(l, p).isEmpty()) m.put(p.asLong(), st);
        }
        return m;
    }

    private static String differences(ServerLevel l, java.util.Map<Long, net.minecraft.world.level.block.state.BlockState> was) {
        int n = 0;
        java.util.Map<String, Integer> what = new java.util.TreeMap<>();
        for (var e : was.entrySet()) {
            var now = l.getBlockState(BlockPos.of(e.getKey()));
            if (now.getBlock() == e.getValue().getBlock()) continue;
            String a = name(e.getValue()), b = name(now);
            if (a.equals("dirt") && b.equals("grass_block") || a.equals("grass_block") && b.equals("dirt") || a.equals("farmland") || a.equals("ice") || a.equals("snow")) continue;
            n++;
            what.merge(a + "→" + b, 1, Integer::sum);
        }
        return n + " " + what;
    }

    private static String name(net.minecraft.world.level.block.state.BlockState s) {
        return net.minecraft.core.registries.BuiltInRegistries.BLOCK.getKey(s.getBlock()).getPath();
    }

    private static float[] health(MinecraftServer s) {
        float n = 0, hp = 0;
        for (Villager v : villagers(s))
            if (VillageShelters.inside(v)) {
                n++;
                hp += v.getHealth();
            }
        return new float[]{n, hp};
    }

    /** Учебная тревога: /bpla shelter drill 60 — жители вниз, ни сирены, ни дронов, через минуту всё само заканчивается. */
    private static void drill(ClientGameTestContext ctx, TestSingleplayerContext sp) throws Exception {
        TestServerContext server = sp.getServer();
        int before = inside(server)[0], drones = server.computeOnServer(s -> BplaStats.global().drones);
        long t0 = System.currentTimeMillis(), tick0 = server.computeOnServer(s -> (long) s.getTickCount());
        Robot.command(ctx, "bpla shelter drill 60");
        filmRush(ctx, sp, "05_drill");
        boolean said = Robot.heard(t0, "CHAT", "Учебная тревога на 60 сек.");
        int[] down = waitInside(ctx, server, true, 1050);
        boolean alert = server.computeOnServer(s -> ShelterManager.anyAlert());
        while (server.computeOnServer(s -> (long) s.getTickCount()) < tick0 + 60 * 20 + 40) ctx.waitTicks(10);
        int[] up = waitInside(ctx, server, false, 1600);
        int flew = server.computeOnServer(s -> BplaStats.global().drones) - drones;
        Robot.check("drill", said && before == 0 && down[0] >= 6 && down[0] >= down[1] * 0.5 && up[0] == 0 && !alert && flew == 0,
                "внизу " + before + " → " + down[0] + " из " + down[1] + " за " + down[2] / 20 + " с → " + up[0] + " после отбоя; дронов " + flew + ", боевая тревога " + alert);
    }

    /** Побег из учебки (ревью, находка 1): чанк дома выгружен, раньше игрока ставило в бедрок на дне мира. */
    private static void escape(ClientGameTestContext ctx, TestSingleplayerContext sp) throws Exception {
        TestServerContext server = sp.getServer();
        double hx = VILLAGE.getX() + 0.5, hz = VILLAGE.getZ() + 30.5;
        int hy = server.computeOnServer(s -> top(s.overworld(), hx, hz));
        server.runCommand("gamemode survival @a");
        server.runCommand(String.format(Locale.ROOT, "tp @a %.1f %d %.1f", hx, hy, hz));
        server.runCommand("clear @a");
        server.runCommand("give @a minecraft:diamond 7");
        server.runCommand("item replace entity @a armor.chest with minecraft:diamond_chestplate");
        ctx.waitTicks(20);
        long t0 = System.currentTimeMillis();
        Robot.command(ctx, "bpla camp go");
        for (int i = 0; i < 80 && !Robot.heard(t0, "CHAT", "камеру схову"); i++) ctx.waitTicks(10);
        ctx.waitTicks(20);
        Robot.shot(ctx, "07_camp");
        boolean stashed = server.computeOnServer(s -> {
            ServerPlayer p = s.getPlayerList().getPlayers().get(0);
            return CampWorld.isCamp(p.level()) && TccCamp.isInCamp(p) && count(p, Items.DIAMOND) == 0 && count(p, Items.LEATHER_CHESTPLATE) == 1;
        });
        Robot.check("camp_arrival", stashed, "игрок в учебке, форма надета, вещи в шкафчике: " + stashed);
        boolean unloaded = false;
        for (int i = 0; i < 90 && !unloaded; i++) {
            ctx.waitTicks(20);
            unloaded = server.computeOnServer(s -> !s.overworld().hasChunk((int) Math.floor(hx) >> 4, (int) Math.floor(hz) >> 4));
        }
        server.runOnServer(s -> {                                            // ушёл далеко за забор — так мод и засчитывает побег
            ServerPlayer p = s.getPlayerList().getPlayers().get(0);
            Vec3 out = CampWorld.w(150, CampWorld.ground + 1, 300);
            p.teleportTo(out.x, out.y, out.z);
        });
        ctx.waitTicks(60);
        Object[] r = server.computeOnServer(s -> {
            ServerPlayer p = s.getPlayerList().getPlayers().get(0);
            BlockPos b = p.blockPosition();
            return new Object[]{p.level() == s.overworld(), p.getY(), p.isInWall(), !p.level().getBlockState(b.below()).isAir(), p.gameMode.getGameModeForPlayer() == GameType.SURVIVAL,
                    Math.hypot(p.getX() - hx, p.getZ() - hz)};
        });
        ctx.waitTicks(100);
        float hp = server.computeOnServer(s -> s.getPlayerList().getPlayers().get(0).getHealth());
        Robot.render(ctx, sp);
        Robot.shot(ctx, "07_escaped_home");
        Robot.check("escape_home", unloaded && (boolean) r[0] && Math.abs((double) r[1] - hy) < 6 && !(boolean) r[2] && (boolean) r[3] && (boolean) r[4] && (double) r[5] < 3 && hp >= 19,
                "чанк дома был выгружен " + unloaded + "; дома " + r[0] + ", y=" + r[1] + " (вышел из дома на y=" + hy + "), в стене " + r[2] + ", обычный режим " + r[4] + ", здоровье через 5 с " + hp);
    }

    private static int count(ServerPlayer p, net.minecraft.world.item.Item item) {
        int n = 0;
        for (int i = 0; i < p.getInventory().getContainerSize(); i++) {
            ItemStack s = p.getInventory().getItem(i);
            if (s.is(item)) n += s.getCount();
        }
        return n;
    }
}
