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
    private static void waitRender(Object sp) {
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
    private static void pressF1(ClientGameTestContext ctx) {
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

    private static void clearChat(Object mc) {
        try {
            Object gui = mc.getClass().getField("gui").get(mc);
            Object chat = gui.getClass().getMethod("getChat").invoke(gui);
            chat.getClass().getMethod("clearMessages", boolean.class).invoke(chat, false);
        } catch (Exception e) {
            System.out.println("[shots] clearChat failed " + e);
        }
    }

    @Override
    public void runTest(ClientGameTestContext context) {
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
        try (TestSingleplayerContext sp = context.worldBuilder().create()) {
            var server = sp.getServer();
            server.runCommand("gamemode spectator @a");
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
