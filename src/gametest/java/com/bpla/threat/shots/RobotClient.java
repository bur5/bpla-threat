package com.bpla.threat.shots;

import com.google.gson.Gson;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.minecraft.client.gui.screens.ConnectScreen;
import net.minecraft.client.gui.screens.DisconnectedScreen;
import net.minecraft.client.gui.screens.LevelLoadingScreen;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.gui.screens.TitleScreen;
import net.minecraft.client.multiplayer.ServerData;
import net.minecraft.client.multiplayer.resolver.ServerAddress;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.network.DisconnectionDetails;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.item.ItemStack;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.io.PrintWriter;
import java.lang.reflect.Field;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.SocketTimeoutException;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.TreeMap;

/**
 * Живой игрок на настоящем отдельном сервере: клиент выполняет команды сценария ci/robot/duo.py (строка по локальному сокету —
 * строка ответа). Два таких клиента — два игрока.
 */
@SuppressWarnings("UnstableApiUsage")
final class RobotClient {
    private RobotClient() {
    }

    private static boolean quit;

    static void run(ClientGameTestContext ctx) throws Exception {
        Robot.language(ctx, "ru_ru");
        Robot.idle(ctx);
        Socket sock = null;
        BufferedReader in = null;
        PrintWriter out = null;
        try (ServerSocket ss = new ServerSocket(Integer.getInteger("bpla.robot.port"), 1, InetAddress.getLoopbackAddress())) {
            ss.setSoTimeout(1);
            Robot.say("READY");
            while (!quit) {
                long t = System.nanoTime();
                ctx.waitTick();
                if (sock == null) {
                    try {
                        sock = ss.accept();
                        in = new BufferedReader(new InputStreamReader(sock.getInputStream(), StandardCharsets.UTF_8));
                        out = new PrintWriter(new java.io.OutputStreamWriter(sock.getOutputStream(), StandardCharsets.UTF_8), true);
                    } catch (SocketTimeoutException ignored) {
                    }
                } else if (in.ready()) {
                    String line = in.readLine(), reply;
                    try {
                        reply = "OK " + exec(ctx, line);
                    } catch (Throwable e) {
                        reply = "ERR " + e;
                        e.printStackTrace(System.out);
                    }
                    Robot.say(line + " → " + reply);
                    out.println(reply.replace('\n', ' '));
                }
                long left = 50 - (System.nanoTime() - t) / 1_000_000;          // 20 тактов в секунду, как у настоящего игрока
                if (left > 0) Thread.sleep(left);
            }
        }
        if (sock != null) sock.close();
        leave(ctx);
    }

    private static String exec(ClientGameTestContext ctx, String line) throws Exception {
        String[] p = line.split(" ", 2);
        String arg = p.length > 1 ? p[1] : "";
        switch (p[0]) {
            case "connect" -> {
                return connect(ctx, arg);
            }
            case "disconnect" -> leave(ctx);
            case "cmd" -> ctx.runOnClient(c -> c.player.connection.sendCommand(arg));
            case "shot" -> Robot.shot(ctx, arg);
            case "clear" -> {                                                // перед снимком: старый чат и всплывающие плашки
                Robot.clearChat(ctx);
                ctx.runOnClient(c -> c.gui.toastManager().clear());
            }
            case "crowd" -> {                                                // где стоят жители вокруг точки: x y z радиус
                double[] a = java.util.Arrays.stream(arg.split(" ")).mapToDouble(Double::parseDouble).toArray();
                return ctx.computeOnClient(c -> {
                    double x = 0, y = 0, z = 0;
                    int n = 0;
                    for (Entity e : c.level.entitiesForRendering()) {
                        if (!(e instanceof net.minecraft.world.entity.npc.villager.Villager) || e.distanceToSqr(a[0], a[1], a[2]) > a[3] * a[3]
                                || Math.abs(e.getY() - a[1]) > 1.5) continue;
                        x += e.getX();
                        y += e.getY();
                        z += e.getZ();
                        n++;
                    }
                    return new Gson().toJson(n == 0 ? new double[]{0} : new double[]{n, x / n, y / n, z / n});
                });
            }
            case "look" -> {
                String[] a = arg.split(" ");
                double[] me = ctx.computeOnClient(c -> new double[]{c.player.getX(), c.player.getEyeY(), c.player.getZ()});
                double dx = Double.parseDouble(a[0]) - me[0], dy = Double.parseDouble(a[1]) - me[1], dz = Double.parseDouble(a[2]) - me[2];
                ctx.getInput().lookAt((float) Math.toDegrees(Math.atan2(-dx, dz)), (float) -Math.toDegrees(Math.atan2(dy, Math.hypot(dx, dz))));
                ctx.waitTicks(3);
            }
            case "use" -> {                                                  // правая кнопка: бросить, нажать, открыть
                ctx.getInput().pressKey(o -> o.keyUse);
                ctx.waitTicks(3);
            }
            case "settings" -> {                                             // экран настроек на чужом сервере и кнопка сложности на нём
                Robot.big(ctx);
                ctx.setScreen(() -> new com.bpla.threat.client.ConfigScreen(null));
                ctx.waitTicks(3);
                ctx.takeScreenshot("03_settings_server");
                ctx.clickScreenButton("bpla.difficulty." + arg);
                ctx.waitTicks(3);
                Robot.idle(ctx);
            }
            case "forward" -> ctx.getInput().holdKeyFor(o -> o.keyUp, Integer.parseInt(arg));
            case "respawn" -> {
                ctx.runOnClient(c -> c.player.respawn());
                for (int i = 0; i < 200 && !ctx.computeOnClient(c -> c.player != null && c.player.isAlive() && c.gui.screen() == null); i++) ctx.waitTick();
            }
            case "state" -> {
                return state(ctx);
            }
            case "keys" -> {
                return Robot.rawKeys().toString();
            }
            case "quit" -> quit = true;
            default -> throw new IllegalArgumentException("не знаю команду " + line);
        }
        return "";
    }

    private static String connect(ClientGameTestContext ctx, String address) throws Exception {
        ctx.runOnClient(c -> ConnectScreen.startConnecting(c.gui.screen(), c, ServerAddress.parseString(address),
                new ServerData("robot", address, ServerData.Type.OTHER), false, null));
        long end = System.nanoTime() + 90_000_000_000L;
        while (System.nanoTime() < end) {
            ctx.waitTick();
            if (ctx.computeOnClient(c -> c.level != null && c.player != null && !(c.gui.screen() instanceof LevelLoadingScreen) && !(c.gui.screen() instanceof ConnectScreen))) {
                Robot.listen(ctx);
                ctx.waitTicks(20);
                return "";
            }
            String why = ctx.computeOnClient(c -> c.gui.screen() instanceof DisconnectedScreen s ? reason(s) : null);
            if (why != null) throw new IllegalStateException("сервер не пустил: " + why);
        }
        throw new IllegalStateException("не вошёл за 90 с, экран " + ctx.computeOnClient(c -> String.valueOf(c.gui.screen())));
    }

    private static String reason(Screen s) {
        try {
            Field f = DisconnectedScreen.class.getDeclaredField("details");
            f.setAccessible(true);
            return ((DisconnectionDetails) f.get(s)).reason().getString();
        } catch (ReflectiveOperationException e) {
            return e.toString();
        }
    }

    private static void leave(ClientGameTestContext ctx) {
        ctx.runOnClient(c -> {
            if (c.level == null) return;
            c.level.disconnect(Component.literal("robot"));
            c.disconnectWithSavingScreen();
        });
        ctx.waitFor(c -> c.level == null, 400);
        ctx.waitTicks(2);
        ctx.setScreen(TitleScreen::new);
        ctx.waitTicks(2);
    }

    /** Всё, что видно «глазами клиента»: где стоит, здоровье, вещи, кто рядом. */
    private static String state(ClientGameTestContext ctx) {
        return ctx.computeOnClient(c -> {
            Map<String, Object> m = new LinkedHashMap<>();
            m.put("screen", c.gui.screen() == null ? "" : c.gui.screen().getClass().getSimpleName());
            m.put("online", c.level != null);
            if (c.gui.screen() instanceof DisconnectedScreen s) m.put("reason", reason(s));
            if (c.level != null && c.player != null) {
                m.put("dim", c.level.dimension().identifier().toString());
                m.put("x", c.player.getX());
                m.put("y", c.player.getY());
                m.put("z", c.player.getZ());
                m.put("health", c.player.getHealth());
                m.put("wall", c.player.isInWall());
                m.put("mode", c.gameMode.getPlayerMode().getName());
                m.put("time", c.level.getGameTime());
                Map<String, Integer> items = new TreeMap<>();
                for (int i = 0; i < c.player.getInventory().getContainerSize(); i++) {
                    ItemStack s = c.player.getInventory().getItem(i);
                    if (!s.isEmpty()) items.merge(BuiltInRegistries.ITEM.getKey(s.getItem()).toString(), s.getCount(), Integer::sum);
                }
                m.put("items", items);
                Map<String, Integer> near = new TreeMap<>();
                for (Entity e : c.level.entitiesForRendering()) near.merge(BuiltInRegistries.ENTITY_TYPE.getKey(e.getType()).toString(), 1, Integer::sum);
                m.put("near", near);
            }
            return new Gson().toJson(m);
        });
    }
}
