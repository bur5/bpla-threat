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
            c.options.hideGui = true;
            c.options.renderDistance().set(8);
        });
        try (TestSingleplayerContext sp = context.worldBuilder().create()) {
            var server = sp.getServer();
            server.runCommand("gamemode spectator @a");
            server.runCommand("execute positioned 0 40 0 run bpla maidan");
            server.runCommand("time set noon");
            context.waitTicks(40);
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
                context.waitTicks(3);
                sp.getClientLevel().waitForChunksRender();
                context.waitTicks(2);
                context.takeScreenshot(v.name());
            }
            // ракеты в полёте: три типа
            server.runCommand("time set noon");
            String[] types = {"iskander", "kinzhal", "oreshnik"};
            for (int i = 0; i < types.length; i++) {
                double tx = 170 + i * 30, tz = 300;
                server.runCommand(String.format(java.util.Locale.ROOT, "tp @a %.1f 60 %.1f 180 -35", tx, tz + 60));
                context.waitTicks(3);
                sp.getClientLevel().waitForChunksRender();
                server.runCommand(String.format(java.util.Locale.ROOT, "execute positioned %.1f 8 %.1f run bpla missile %s", tx, tz, types[i]));
                context.waitTicks(14);
                context.takeScreenshot("missile_" + types[i]);
                context.waitTicks(60);
            }
        }
    }
}
