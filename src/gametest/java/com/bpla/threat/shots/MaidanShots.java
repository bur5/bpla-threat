package com.bpla.threat.shots;

import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

/**
 * Скриншоты Майдана из настоящего клиента: ставит Майдан командой, затем по списку видов (bpla_views.txt,
 * генерируется tools/gen4) переносит наблюдателя и снимает кадр. Ночные кадры — без солнца.
 */
@SuppressWarnings("UnstableApiUsage")
public class MaidanShots implements FabricClientGameTest {
    private record View(String name, double x, double y, double z, float yaw, float pitch, boolean night) {
    }

    /** Скрыть интерфейс (поле/метод в разных версиях называется по-разному — через отражение). */
    private static void hideGui(Object mc) {
        for (String holder : new String[]{"options", "gui"}) {
            try {
                Object o = mc.getClass().getField(holder).get(mc);
                for (String f : new String[]{"hideGui", "hidden"}) {
                    try {
                        var fld = o.getClass().getField(f);
                        if (fld.getType() == boolean.class) { fld.setBoolean(o, true); return; }
                    } catch (NoSuchFieldException ignored) {
                    }
                }
                for (var m : o.getClass().getMethods()) {
                    if (m.getName().equals("setHideGui") || (m.getName().equals("setHidden") && m.getParameterCount() == 1)) {
                        m.invoke(o, true);
                        return;
                    }
                }
            } catch (Exception ignored) {
            }
        }
        System.out.println("[shots] hideGui not found");
    }

    /** Дождаться отрисовки чанков: sp.getConnection().getClientLevel().waitForChunksRender() (имена — через отражение). */
    static void waitRender(Object sp) {
        Object[] roots = {sp, call(sp, "getConnection")};
        for (Object r : roots) {
            if (r == null) continue;
            for (String n : new String[]{"getClientLevel", "getClientWorld"}) {
                Object w = call(r, n);
                if (w != null && call(w, "waitForChunksRender") != NONE) return;
            }
        }
        if (!warned) { System.out.println("[shots] waitForChunksRender not found"); warned = true; }
    }

    private static boolean warned;
    private static final Object NONE = new Object();

    private static Object call(Object o, String name) {
        try {
            var m = o.getClass().getMethod(name);
            m.setAccessible(true);
            Object r = m.invoke(o);
            return r == null ? Boolean.TRUE : r;
        } catch (NoSuchMethodException e) {
            for (Class<?> i : o.getClass().getInterfaces()) {
                try {
                    Object r = i.getMethod(name).invoke(o);
                    return r == null ? Boolean.TRUE : r;
                } catch (Exception ignored) {
                }
            }
            return name.startsWith("wait") ? NONE : null;
        } catch (Exception e) {
            return name.startsWith("wait") ? NONE : null;
        }
    }

    /** Спрятать интерфейс клавишей F1 через тестовый ввод. */
    static void pressF1(ClientGameTestContext ctx) {
        try {
            Object in = ctx.getInput();
            for (var m : in.getClass().getMethods()) {
                if (m.getName().equals("pressKey") && m.getParameterCount() == 1 && m.getParameterTypes()[0] == int.class) {
                    m.invoke(in, 290);
                    System.out.println("[shots] F1 pressed");
                    return;
                }
            }
            for (var m : in.getClass().getMethods()) System.out.println("[shots] input method " + m);
        } catch (Exception e) {
            System.out.println("[shots] F1 failed " + e);
        }
    }

    static void clearChat(Object mc) {
        try {
            Object gui = mc.getClass().getField("gui").get(mc);
            Object chat = gui.getClass().getMethod("getChat").invoke(gui);
            chat.getClass().getMethod("clearMessages", boolean.class).invoke(chat, false);
        } catch (Exception e) {
            System.out.println("[shots] clearChat failed " + e);
        }
    }

    private static void robot(ClientGameTestContext context, String mode) {
        try {
            switch (mode) {
                case "robot_solo" -> RobotSolo.run(context);
                case "robot_restart" -> RobotSolo.afterRestart(context);
                case "robot_client" -> RobotClient.run(context);
                default -> throw new IllegalArgumentException(mode);
            }
        } catch (RuntimeException e) {
            throw e;
        } catch (Exception e) {
            throw new RuntimeException(e);
        }
    }

    @Override
    public void runTest(ClientGameTestContext context) {
        String robot = System.getProperty("bpla.shots.mode", "");
        if (robot.startsWith("robot")) {                               // робот-игрок (ci/robot): проверки, а не витрина
            robot(context, robot);
            return;
        }
        List<View> views = new ArrayList<>();
        try (var in = MaidanShots.class.getResourceAsStream("/bpla_views.txt")) {
            if (in != null) {
                BufferedReader r = new BufferedReader(new InputStreamReader(in, StandardCharsets.UTF_8));
                String line;
                while ((line = r.readLine()) != null) {
                    line = line.trim();
                    if (line.isEmpty() || line.startsWith("#")) continue;
                    String[] p = line.split("\\s+");
                    views.add(new View(p[0], Double.parseDouble(p[1]), Double.parseDouble(p[2]), Double.parseDouble(p[3]),
                            Float.parseFloat(p[4]), Float.parseFloat(p[5]), p.length > 6 && p[6].equals("1")));
                }
            }
        } catch (Exception e) {
            throw new RuntimeException(e);
        }
        int limit = Integer.getInteger("bpla.shots.limit", 1000);
        int ox = 0, oy = 8, oz = 0;          // origin: execute positioned 0 40 0 → y = 40 - ground(32)
        context.runOnClient(c -> {
            hideGui(c);
            c.options.renderDistance().set(12);
        });
        String mode = "all";
        try (var in = MaidanShots.class.getResourceAsStream("/bpla_shots_mode.txt")) {
            if (in != null) mode = new String(in.readAllBytes(), StandardCharsets.UTF_8).trim();
        } catch (Exception ignored) {
        }
        String only = System.getProperty("bpla.shots.mode", "");       // -PshotsMode=… — другой набор кадров без правки файла
        if (!only.isEmpty()) mode = only;
        System.out.println("[shots] mode " + mode);
        if (mode.contains("modmenu")) ConfigShots.modMenu(context);
        if (mode.contains("config")) ConfigShots.run(context);
        if (mode.contains("concert")) ConcertShots.run(context);
        if (!mode.contains("shelter") && !mode.contains("tcc") && !mode.contains("maidan") && !mode.contains("all")) return;
        if (mode.contains("shelter")) {
            ShelterShots.run(context);
            if (!mode.contains("tcc") && !mode.contains("maidan")) return;
        }
        try (TestSingleplayerContext sp = context.worldBuilder().create()) {
            var server = sp.getServer();
            server.runCommand("gamemode spectator @a");
            if (mode.contains("tcc")) {
                server.runCommand("time set noon");
                context.waitTicks(200);
                pressF1(context);
                tccShots(context, sp);
                if (mode.contains("camp")) campShots(context, sp);
                if (!mode.contains("maidan")) return;
            }
            server.runCommand("execute positioned 0 40 0 run bpla maidan");
            server.runCommand("time set noon");
            context.waitTicks(260);           // сообщение о режиме игры в чате успевает погаснуть
            pressF1(context);
            context.runOnClient(MaidanShots::clearChat);
            boolean night = false;
            int n = 0;
            for (View v : views) {
                if (n++ >= limit) break;
                if (v.night() != night) {
                    server.runCommand(v.night() ? "time set midnight" : "time set noon");
                    night = v.night();
                }
                server.runCommand(String.format(java.util.Locale.ROOT, "tp @a %.2f %.2f %.2f %.1f %.1f",
                        ox + v.x(), oy + v.y(), oz + v.z(), v.yaw(), v.pitch()));
                boolean far = v.name().startsWith("over") || v.name().startsWith("street") || v.name().startsWith("monument")
                        || v.name().startsWith("hotel_steps") || v.name().startsWith("belt") || v.name().startsWith("camp");
                context.waitTicks(far ? 60 : 3);
                waitRender(sp);
                context.waitTicks(far ? 20 : 2);
                context.runOnClient(MaidanShots::clearChat);
                context.takeScreenshot(v.name());
            }
            // ракеты в полёте: три типа
            server.runCommand("time set noon");
            String[] types = {"iskander", "kinzhal", "oreshnik"};
            for (int i = 0; i < types.length; i++) {
                double tx = 170 + i * 30, tz = 300;
                server.runCommand(String.format(java.util.Locale.ROOT, "tp @a %.1f 60 %.1f 180 -35", tx, tz + 60));
                context.waitTicks(3);
                waitRender(sp);
                server.runCommand(String.format(java.util.Locale.ROOT, "execute positioned %.1f 8 %.1f run bpla missile %s", tx, tz, types[i]));
                context.waitTicks(14);
                context.takeScreenshot("missile_" + types[i]);
                context.waitTicks(60);
            }
        }
        if (Boolean.getBoolean("bpla.shots.terrain")) terrainShots(context);
    }

    /** ТЦК: строй всех ролей (спереди и со спины), бус с четырёх сторон, сцена облавы с жителем на поводке. */
    private static void tccShots(ClientGameTestContext context, TestSingleplayerContext sp) {
        var server = sp.getServer();
        int X = -300, Z = -300;
        server.runCommand(String.format("forceload add %d %d %d %d", X - 32, Z - 32, X + 32, Z + 32));
        server.runCommand(String.format(java.util.Locale.ROOT, "tp @a %d 120 %d", X, Z));
        context.waitTicks(80);
        int g = server.computeOnServer(s -> {
            var l = s.overworld();
            l.getChunk(X >> 4, Z >> 4);
            l.getChunk(X >> 4, (Z + 16) >> 4);
            return l.getHeight(net.minecraft.world.level.levelgen.Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, X, Z);
        });
        System.out.println("[shots] tcc ground " + g);
        int[] roles = {0, 1, 2, 4, 5};
        for (int i = 0; i < roles.length; i++) {
            server.runCommand(String.format(java.util.Locale.ROOT, "summon bpla_threat:tcc %d %d %d {BplaRole:%d,NoAI:1b,Rotation:[180f,0f],Tags:[\"shot\"]}",
                    X - 4 + i * 2, g, Z, roles[i]));
        }
        server.runCommand(String.format(java.util.Locale.ROOT, "summon bpla_threat:bus %d %d %d {Rotation:[90f,0f]}", X, g, Z + 14));
        server.runCommand(String.format(java.util.Locale.ROOT, "summon minecraft:villager %d %d %d {NoAI:1b,Tags:[\"shotv\"],Rotation:[180f,0f]}", X + 6, g, Z + 9));
        server.runCommand(String.format(java.util.Locale.ROOT, "summon bpla_threat:tcc %d %d %d {BplaRole:0,NoAI:1b,Rotation:[0f,0f],Tags:[\"shotc\"]}", X + 4, g, Z + 9));
        context.waitTicks(20);
        server.runOnServer(s -> {
            var l = s.overworld();
            var box = new net.minecraft.world.phys.AABB(X - 20, g - 4, Z - 20, X + 20, g + 8, Z + 30);
            var vs = l.getEntitiesOfClass(net.minecraft.world.entity.npc.villager.Villager.class, box, e -> true);
            var cs = l.getEntitiesOfClass(com.bpla.threat.entity.TccEntity.class, box, e -> e.getZ() > Z + 5);
            if (!vs.isEmpty() && !cs.isEmpty()) vs.get(0).setLeashedTo(cs.get(0), true);
        });
        context.waitTicks(10);
        Object[][] shots = {
                {"tcc_front", X + 0.5, g + 1.6, Z - 4.5, 0f, 8f},
                {"tcc_close", X + 0.5, g + 1.7, Z - 2.2, 0f, 10f},
                {"tcc_back", X + 0.5, g + 1.6, Z + 4.0, 180f, 8f},
                {"bus_side", X + 0.5, g + 1.5, Z + 21.5, 180f, 4f},
                {"bus_door", X + 1.5, g + 1.6, Z + 7.0, 0f, 6f},
                {"bus_front", X - 7.5, g + 1.6, Z + 14.5, -90f, 5f},
                {"bus_back", X + 7.5, g + 1.6, Z + 14.5, 90f, 5f},
                {"bus_34", X - 5.5, g + 2.6, Z + 9.5, -50f, 12f},
                {"raid_scene", X + 12.0, g + 3.0, Z + 2.0, 55f, 14f},
        };
        for (Object[] v : shots) {
            server.runCommand(String.format(java.util.Locale.ROOT, "tp @a %.2f %.2f %.2f %.1f %.1f", v[1], v[2], v[3], v[4], v[5]));
            context.waitTicks(30);
            waitRender(sp);
            context.waitTicks(4);
            context.runOnClient(MaidanShots::clearChat);
            context.takeScreenshot((String) v[0]);
        }
        // лица крупно: все 6 вариантов работников (каждый второй — в балаклаве), командир, охранник в балаклаве
        int fx = X + 20;
        int gf = server.computeOnServer(s -> {
            var l = s.overworld();
            l.getChunk(fx >> 4, Z >> 4);
            return l.getHeight(net.minecraft.world.level.levelgen.Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, fx, Z);
        });
        int[][] who = {{0, 0}, {0, 1}, {0, 2}, {0, 3}, {0, 4}, {0, 5}, {2, -1}, {4, 2}};
        for (int i = 0; i < who.length; i++) {
            java.util.UUID u = uuidFor(who[i][1], who[i][0] == 4 ? 3 : 6);
            server.runCommand(String.format(java.util.Locale.ROOT, "summon bpla_threat:tcc %.1f %d %d {BplaRole:%d,NoAI:1b,Rotation:[180f,0f],UUID:%s}",
                    fx - 6 + i * 1.6, gf, Z, who[i][0], intArray(u)));
        }
        server.runCommand(String.format(java.util.Locale.ROOT, "tp @a %.2f %.2f %.2f 0 6", fx + 0.0, gf + 1.65, Z - 4.2));
        context.waitTicks(30);
        waitRender(sp);
        context.runOnClient(MaidanShots::clearChat);
        context.takeScreenshot("tcc_faces");
        server.runCommand(String.format(java.util.Locale.ROOT, "tp @a %.2f %.2f %.2f 0 4", fx - 1.2, gf + 1.7, Z - 2.3));
        context.waitTicks(20);
        context.takeScreenshot("tcc_faces_close");
        // салон буса: сесть внутрь (как задержанный)
        server.runCommand("gamemode creative @a");
        server.runCommand(String.format(java.util.Locale.ROOT, "tp @a %d %d %d", X, g, Z + 12));
        context.waitTicks(10);
        server.runCommand("execute as @a run ride @s mount @e[type=bpla_threat:bus,limit=1,sort=nearest]");
        context.waitTicks(30);
        server.runCommand("execute as @a at @s run tp @s ~ ~ ~ 90 18");
        context.waitTicks(20);
        context.runOnClient(MaidanShots::clearChat);
        context.takeScreenshot("bus_inside");
        server.runCommand("execute as @a run ride @s dismount");
        server.runCommand("gamemode spectator @a");
    }

    /** UUID, при котором TccRenderer выберет нужный вариант скина (Math.floorMod(hash / 7, 12) % n == want); want < 0 — любой. */
    private static java.util.UUID uuidFor(int want, int n) {
        java.util.Random r = new java.util.Random(want * 31L + n);
        while (true) {
            java.util.UUID u = new java.util.UUID(r.nextLong(), r.nextLong());
            if (want < 0 || Math.floorMod(u.hashCode() / 7, 12) % n == want) return u;
        }
    }

    private static String intArray(java.util.UUID u) {
        long m = u.getMostSignificantBits(), l = u.getLeastSignificantBits();
        return String.format("[I;%d,%d,%d,%d]", (int) (m >> 32), (int) m, (int) (l >> 32), (int) l);
    }

    /** Учебка в своём измерении: общий вид, КПП, ВЛК, казармы, плац, автопарк, слабое место, вышка, столовая, ночь. */
    private static void campShots(ClientGameTestContext context, TestSingleplayerContext sp) {
        var server = sp.getServer();
        server.runCommand("bpla camp build");
        for (int i = 0; i < 30; i++) {
            context.waitTicks(40);
            boolean ok = server.computeOnServer(s -> com.bpla.threat.tcc.CampWorld.isBuilt());
            if (ok) break;
        }
        System.out.println("[shots] camp built: " + server.computeOnServer(s -> com.bpla.threat.tcc.CampWorld.isBuilt()));
        int ox = -150, oy = 35, oz = -124;
        Object[][] views = {
                {"camp_over", 150, 75, 262, 180f, 38f, false},
                {"camp_over_nw", 18, 52, 18, -45f, 28f, false},
                {"camp_kpp_yard", 150, 13.5, 227, 180f, 6f, false},
                {"camp_vlk", 164.5, 11.6, 204.5, 180f, 4f, false},
                {"camp_barracks", 64, 13, 76, 180f, 6f, false},
                {"camp_dorm", 47.5, 15.6, 44.5, -90f, 12f, false},
                {"camp_parade", 158.5, 16, 172, 180f, 10f, false},
                {"camp_garage", 104, 14, 187.5, 90f, 6f, false},
                {"camp_weak", 41, 13, 187.5, 90f, 6f, false},
                {"camp_tower", 41, 22, 37, 135f, 10f, false},
                {"camp_canteen", 225.5, 10, 100.5, 180f, 8f, false},
                {"camp_hq", 190, 30, 74, -124f, 20f, false},
                {"camp_range", 119, 19, 140, 90f, 16f, false},
                {"camp_obstacle", 80, 18, 70, 0f, 28f, false},
                {"camp_smoking", 122, 17, 197, 137f, 19f, false},
                {"camp_guardhouse", 245.5, 13.5, 147, 180f, 8f, false},
                {"camp_armory", 216.5, 13.5, 146, 180f, 8f, false},
                {"camp_culvert", 262, 17, 190, -150f, 30f, false},
                {"camp_gym_in", 143.5, 10, 82.5, 180f, 10f, false},
                {"camp_lockers_in", 213.5, 10.2, 46.2, 132f, 14f, false},
                {"camp_kpp_hall", 168.5, 10.3, 208.0, 25f, 10f, false},
                {"camp_supply", 203.5, 21, 179.5, 0f, 38f, false},
                {"camp_corridor", 45.5, 11.6, 49.5, -90f, 4f, false},
                {"camp_class", 209.5, 20.2, 46.2, 180f, 10f, false},
                {"camp_kitchen", 212.5, 11.6, 85.5, 180f, 8f, false},
                {"camp_boiler", 200, 22, 210, 147f, 21f, false},
                {"camp_night", 150, 34, 168, 180f, 24f, true},
        };
        boolean night = false;
        for (Object[] v : views) {
            boolean n = (Boolean) v[6];
            if (n != night) {
                server.runCommand(n ? "time set midnight" : "time set noon");
                night = n;
            }
            double x = ox + ((Number) v[1]).doubleValue(), y = oy + ((Number) v[2]).doubleValue(), z = oz + ((Number) v[3]).doubleValue();
            server.runCommand(String.format(java.util.Locale.ROOT, "execute in bpla_threat:training_camp run tp @a %.2f %.2f %.2f %.1f %.1f",
                    x, y, z, (Float) v[4], (Float) v[5]));
            context.waitTicks(((String) v[0]).contains("over") || n ? 120 : 50);
            waitRender(sp);
            context.waitTicks(10);
            context.runOnClient(MaidanShots::clearChat);
            context.takeScreenshot((String) v[0]);
        }
        server.runCommand("time set noon");
        // сценарий игрока: привезли в учебку (бус во двор КПП), ВЛК, затем побег командой
        server.runCommand("execute in minecraft:overworld run tp @a -300 -59 -290");
        context.waitTicks(40);
        server.runCommand("gamemode survival @a");
        server.runCommand("give @a minecraft:diamond_sword");
        server.runCommand("give @a minecraft:bread 5");
        server.runCommand("execute as @a run bpla camp go");
        context.waitTicks(60);
        context.takeScreenshot("camp_bus_ride");
        context.waitTicks(400);
        pressF1(context);                       // интерфейс виден: полоса «до отправки», титры
        context.takeScreenshot("camp_arrived");
        server.runCommand(String.format(java.util.Locale.ROOT, "execute in bpla_threat:training_camp run tp @a %.2f %.2f %.2f 180 0", ox + 164.5, oy + 10.0, oz + 197.5));
        context.waitTicks(30);
        context.takeScreenshot("camp_fit");
        server.runCommand("execute as @a run bpla camp status");
        server.runCommand("execute as @a run bpla camp escape");
        context.waitTicks(60);
        context.takeScreenshot("camp_escaped");
        server.runCommand("bpla perf camp_tour_and_ride");
        pressF1(context);
        server.runCommand("gamemode spectator @a");
        // облава с игроком рядом: жители, бус, работники ТЦК
        raidScene(context, sp);
    }

    private static void raidScene(ClientGameTestContext context, TestSingleplayerContext sp) {
        var server = sp.getServer();
        int X = 400, Z = 400;
        server.runCommand(String.format("forceload add %d %d %d %d", X - 80, Z - 80, X + 80, Z + 80));
        server.runCommand(String.format(java.util.Locale.ROOT, "execute in minecraft:overworld run tp @a %d 120 %d", X, Z));
        context.waitTicks(80);
        int g = server.computeOnServer(s -> {
            var l = s.overworld();
            l.getChunk(X >> 4, Z >> 4);
            return l.getHeight(net.minecraft.world.level.levelgen.Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, X, Z);
        });
        for (int i = 0; i < 7; i++) server.runCommand(String.format(java.util.Locale.ROOT, "summon minecraft:villager %d %d %d", X - 6 + i * 2, g, Z + (i % 3) * 3));
        server.runCommand(String.format(java.util.Locale.ROOT, "execute positioned %d %d %d run bpla tcc raid", X, g, Z));
        server.runCommand(String.format(java.util.Locale.ROOT, "tp @a %d %d %d -30 28", X - 4, g + 9, Z - 14));
        context.waitTicks(120);
        context.takeScreenshot("raid_bus_coming");
        context.waitTicks(260);
        context.takeScreenshot("raid_active");
        // игрок рядом с бусом: работники ловят жителей, командир задерживает игрока (видно «Затримано», верёвку, полосу)
        server.runCommand("gamemode survival @a");
        server.runCommand(String.format(java.util.Locale.ROOT, "tp @a %d %d %d -90 12", X + 4, g, Z - 2));
        for (int i = 0; i < 12; i++) {                      // ждём, пока подойдут с проверкой документов
            context.waitTicks(10);
            boolean checking = server.computeOnServer(s -> s.overworld().getEntitiesOfClass(com.bpla.threat.entity.TccEntity.class,
                    new net.minecraft.world.phys.AABB(X - 30, g - 5, Z - 30, X + 30, g + 10, Z + 30), e -> e.sayUntil > 0).size() > 0);
            if (checking) break;
        }
        context.runOnClient(MaidanShots::clearChat);
        context.takeScreenshot("raid_docs");
        context.waitTicks(110);
        context.takeScreenshot("raid_leash");
        server.runCommand("bpla perf raid_with_player");
        context.waitTicks(120);
        context.takeScreenshot("raid_detained");
        server.runCommand("bpla tcc status");
        // облава уезжает с задержанным: бус увозит в учебку (беглец — срок 1 сутки)
        boolean delivered = false;
        for (int i = 0; i < 30 && !delivered; i++) {
            context.waitTicks(100);
            delivered = server.computeOnServer(s -> s.getPlayerList().getPlayers().stream().anyMatch(com.bpla.threat.tcc.TccCamp::isInCamp));
        }
        System.out.println("[shots] delivered by raid: " + delivered);
        context.waitTicks(60);
        context.takeScreenshot("raid_to_camp");
        server.runCommand("execute as @a at @s if dimension minecraft:overworld run bpla camp go");
        context.waitTicks(420);
        // смерть внутри — не побег: очнулся в санчасти, срок прежний
        server.runCommand("kill @a");
        context.waitTicks(40);
        respawn(context);
        context.waitTicks(60);
        context.takeScreenshot("camp_revived");
        context.waitTicks(200);
        server.runCommand("bpla perf camp_with_player");
        server.runCommand("bpla camp status");
        // последняя ночь: тревога, удары, кто внутри — «Не встиг». Камера — на невидимой площадке над лагерем
        server.runCommand("effect give @a minecraft:resistance 600 255 true");
        server.runCommand("execute in bpla_threat:training_camp run fill -1 74 65 1 74 67 minecraft:barrier");
        server.runCommand("execute in bpla_threat:training_camp run tp @a 0.5 75 66.5 180 25");
        server.runCommand("bpla camp strike");
        context.waitTicks(130);
        context.takeScreenshot("camp_alert");
        context.waitTicks(1250);
        context.takeScreenshot("camp_strike1");
        context.waitTicks(150);
        context.takeScreenshot("camp_strike2");
        server.runCommand("bpla perf camp_strike");
        context.waitTicks(130);
        context.takeScreenshot("camp_too_late");
        respawn(context);
        context.waitTicks(100);
        context.takeScreenshot("camp_home_after");
        server.runCommand("bpla camp status");
        server.runCommand("gamemode spectator @a");
        server.runCommand("execute in bpla_threat:training_camp run tp @a 0 110 138 180 38");
        context.waitTicks(300);
        waitRender(sp);
        context.takeScreenshot("camp_after_strike");
        server.runCommand("bpla tcc status");
        // этап 3: забранные облавой жители возвращаются в деревню — ветеран / поранений / нова професія
        server.runCommand(String.format(java.util.Locale.ROOT, "execute in minecraft:overworld run tp @a %d %d %d -30 28", X - 4, g + 9, Z - 14));
        server.runCommand("bpla tcc return");
        context.waitTicks(240);
        context.takeScreenshot("tcc_returned");
        server.runCommand(String.format(java.util.Locale.ROOT, "execute in minecraft:overworld run tp @a %d %d %d -30 20", X - 2, g + 3, Z - 6));
        context.waitTicks(40);
        context.takeScreenshot("tcc_returned_close");
        concertScene(context, sp, X, g, Z);
    }

    /** Концерт после облавы: гастрольный фургон, номер с подтанцовкой, финал с подарками; потом три образа дивы в ряд. */
    private static void concertScene(ClientGameTestContext context, TestSingleplayerContext sp, int X, int g, int Z) {
        var server = sp.getServer();
        server.runOnServer(s -> {                                         // здесь — один номер; сет-лист и укрытие снимает ConcertShots
            var c = com.bpla.threat.BplaConfig.get();
            c.concertSongsMin = c.concertSongsMax = 1;
            c.concertEncore = false;
        });
        server.runCommand("gamemode spectator @a");
        server.runCommand("time set 6000");
        server.runCommand(String.format(java.util.Locale.ROOT, "execute in minecraft:overworld positioned %d %d %d run bpla concert van", X, g, Z + 6));
        server.runCommand("bpla concert status");
        server.runCommand(String.format(java.util.Locale.ROOT, "tp @a %d %d %d -30 26", X - 6, g + 10, Z - 12));
        context.waitTicks(140);
        context.runOnClient(MaidanShots::clearChat);
        context.takeScreenshot("concert_van_coming");
        for (int i = 0; i < 70 && !server.computeOnServer(s -> com.bpla.threat.concert.Concert.status().contains("SHOW")); i++) context.waitTicks(10);
        server.runCommand("bpla concert status");
        context.waitTicks(80);
        double[] v = server.computeOnServer(s -> {
            for (var e : s.overworld().getEntitiesOfClass(com.bpla.threat.entity.PerformerEntity.class,
                    new net.minecraft.world.phys.AABB(X - 80, g - 20, Z - 80, X + 80, g + 30, Z + 80), e -> e.role() == com.bpla.threat.entity.PerformerEntity.DIVA))
                return new double[]{e.getX(), e.getY(), e.getZ(), e.faceYaw};
            return null;
        });
        if (v != null) {
            double yr = Math.toRadians(v[3]);
            double fx = -Math.sin(yr), fz = Math.cos(yr);
            float camYaw = (float) (v[3] + 180);
            server.runCommand(String.format(java.util.Locale.ROOT, "tp @a %.2f %.2f %.2f %.1f 14", v[0] + fx * 11, v[1] + 4.5, v[2] + fz * 11, camYaw));
            context.waitTicks(30);
            context.runOnClient(MaidanShots::clearChat);
            context.takeScreenshot("concert_show");
            server.runCommand(String.format(java.util.Locale.ROOT, "tp @a %.2f %.2f %.2f %.1f 6", v[0] + fx * 4.5, v[1] + 1.9, v[2] + fz * 4.5, camYaw));
            context.waitTicks(200);
            context.runOnClient(MaidanShots::clearChat);
            context.takeScreenshot("concert_show_close");
            server.runCommand("bpla perf concert");
            context.waitTicks(260);
            server.runCommand(String.format(java.util.Locale.ROOT, "tp @a %.2f %.2f %.2f %.1f 10", v[0] + fx * 8 + fz * 3, v[1] + 2.6, v[2] + fz * 8 - fx * 3, camYaw - 18));
            context.waitTicks(20);
            context.runOnClient(MaidanShots::clearChat);
            context.takeScreenshot("concert_show2");
        } else {
            System.out.println("[shots] concert: diva not found");
        }
        for (int i = 0; i < 140 && !server.computeOnServer(s -> com.bpla.threat.concert.Concert.status().contains("FINALE")); i++) context.waitTicks(10);
        context.waitTicks(30);
        context.runOnClient(MaidanShots::clearChat);
        context.takeScreenshot("concert_finale");
        for (int i = 0; i < 160 && server.computeOnServer(s -> com.bpla.threat.concert.Concert.active()); i++) context.waitTicks(10);
        server.runCommand("bpla concert status");
        context.takeScreenshot("concert_after");
        // дива и подтанцовка крупно (статично, NoAI): спереди, вблизи, сзади, сбоку
        int lx = X + 30, lz = Z - 30;
        int lg = server.computeOnServer(s -> {
            var l = s.overworld();
            l.getChunk(lx >> 4, lz >> 4);
            return l.getHeight(net.minecraft.world.level.levelgen.Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, lx, lz);
        });
        server.runCommand(String.format(java.util.Locale.ROOT, "summon bpla_threat:performer %.1f %d %.1f {BplaRole:0,BplaLook:0,BplaIdx:0,NoAI:1b,Rotation:[180f,0f]}",
                lx + 0.5, lg, lz + 0.5));
        for (int i = 0; i < 4; i++)
            server.runCommand(String.format(java.util.Locale.ROOT, "summon bpla_threat:performer %.1f %d %.1f {BplaRole:1,BplaLook:0,BplaIdx:%d,NoAI:1b,Rotation:[180f,0f]}",
                    lx + 0.5 + (i < 2 ? -2.4 - 2.2 * i : 2.4 + 2.2 * (i - 2)), lg, lz + 2.0, i));
        server.runCommand(String.format(java.util.Locale.ROOT, "execute positioned %d %d %d run rotate @e[type=bpla_threat:performer,distance=..12] 180 0", lx, lg, lz));
        server.runCommand(String.format(java.util.Locale.ROOT, "tp @a %.2f %.2f %.2f 0 6", lx + 0.5, lg + 2.4, lz - 6.5));
        context.waitTicks(40);
        waitRender(sp);
        context.runOnClient(MaidanShots::clearChat);
        context.takeScreenshot("concert_lineup");
        server.runCommand(String.format(java.util.Locale.ROOT, "tp @a %.2f %.2f %.2f 0 16", lx + 0.5, lg + 2.5, lz - 3.4));
        context.waitTicks(20);
        context.takeScreenshot("concert_lineup_close");
        server.runCommand(String.format(java.util.Locale.ROOT, "tp @a %.2f %.2f %.2f 180 10", lx + 0.5, lg + 2.6, lz + 6.5));
        context.waitTicks(20);
        context.takeScreenshot("concert_lineup_back");
        server.runCommand(String.format(java.util.Locale.ROOT, "tp @a %.2f %.2f %.2f 63 8", lx + 4.5, lg + 2.3, lz - 1.5));
        context.waitTicks(20);
        context.takeScreenshot("concert_lineup_side");
    }

    /** Нажать «Возродиться» на экране смерти. */
    private static void respawn(ClientGameTestContext context) {
        context.runOnClient(c -> {
            try {
                if (c.player != null) c.player.getClass().getMethod("respawn").invoke(c.player);
            } catch (Exception e) {
                System.out.println("[shots] respawn failed: " + e);
            }
            // экран смерти закрываем, если он ещё открыт (имя метода в 26.3 могло смениться — ищем по сигнатуре)
            for (java.lang.reflect.Method m : c.getClass().getMethods()) {
                if (m.getName().startsWith("setScreen") && m.getParameterCount() == 1 && !m.getParameterTypes()[0].isPrimitive()) {
                    try {
                        m.invoke(c, (Object) null);
                    } catch (Exception ignored) {
                    }
                    break;
                }
            }
        });
    }

    /** Майдан в обычном мире (естественная генерация): вид на переходный пояс со всех четырёх сторон. */
    private static void terrainShots(ClientGameTestContext context) {
        try (TestSingleplayerContext sp = context.worldBuilder().setUseConsistentSettings(false)
                .adjustSettings(s -> s.setSeed("bpla-maidan-terrain")).create()) {
            var server = sp.getServer();
            server.runCommand("gamemode spectator @a");
            server.runCommand("time set noon");
            server.runCommand("gamerule doDaylightCycle false");
            net.minecraft.core.BlockPos c = server.computeOnServer(s -> {
                net.minecraft.server.level.ServerLevel l = s.overworld();
                var holder = l.registryAccess().lookupOrThrow(net.minecraft.core.registries.Registries.STRUCTURE)
                        .getOrThrow(com.bpla.threat.maidan.ModStructures.MAIDAN_KEY);
                var pair = l.getChunkSource().getGenerator().findNearestMapStructure(l, net.minecraft.core.HolderSet.direct(holder),
                        net.minecraft.core.BlockPos.ZERO, 150, false);
                return pair == null ? null : pair.getFirst();
            });
            if (c == null) { System.out.println("[shots] terrain: maidan not found"); return; }
            System.out.println("[shots] terrain: maidan at " + c);
            server.runCommand(String.format(java.util.Locale.ROOT, "tp @a %d 140 %d 0 90", c.getX(), c.getZ()));
            context.waitTicks(400);
            waitRender(sp);
            int gy = server.computeOnServer(s -> s.overworld().getHeight(net.minecraft.world.level.levelgen.Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, c.getX(), c.getZ()));
            int half = 190;
            int[][] dirs = {{0, -1, 0}, {1, 0, 90}, {0, 1, 180}, {-1, 0, -90}};
            String[] names = {"n", "e", "s", "w"};
            for (int i = 0; i < 4; i++) {
                double x = c.getX() + dirs[i][0] * half, z = c.getZ() + dirs[i][1] * half;
                float yaw = dirs[i][2] + 180;
                server.runCommand(String.format(java.util.Locale.ROOT, "tp @a %.1f %d %.1f %.1f 20", x, gy + 28, z, yaw));
                context.waitTicks(120);
                waitRender(sp);
                context.waitTicks(20);
                context.runOnClient(MaidanShots::clearChat);
                context.takeScreenshot("terrain_" + names[i]);
            }
            server.runCommand(String.format(java.util.Locale.ROOT, "tp @a %d %d %d 0 90", c.getX(), gy + 170, c.getZ()));
            context.waitTicks(120);
            waitRender(sp);
            context.takeScreenshot("terrain_top");
        } catch (Throwable t) {
            System.out.println("[shots] terrain failed " + t);
        }
    }
}
