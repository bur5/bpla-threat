package com.bpla.threat.shots;

import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.network.Connection;
import net.minecraft.network.protocol.Packet;
import net.minecraft.network.protocol.game.ClientboundBundlePacket;
import net.minecraft.network.protocol.game.ClientboundSetActionBarTextPacket;
import net.minecraft.network.protocol.game.ClientboundSetSubtitleTextPacket;
import net.minecraft.network.protocol.game.ClientboundSetTitleTextPacket;
import net.minecraft.network.protocol.game.ClientboundSoundEntityPacket;
import net.minecraft.network.protocol.game.ClientboundSoundPacket;
import net.minecraft.network.protocol.game.ClientboundStopSoundPacket;
import net.minecraft.network.protocol.game.ClientboundSystemChatPacket;
import net.minecraft.world.phys.Vec3;

import java.lang.reflect.Field;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.ConcurrentLinkedQueue;

/**
 * Робот-игрок: общее для всех сценариев. Проверки (CHECK имя OK|FAIL), снимки и «уши» — всё, что сервер прислал клиенту:
 * звуки с координатами, надписи, чат. На машине CI нет звуковой карты, поэтому музыку проверяем по пакетам.
 */
@SuppressWarnings("UnstableApiUsage")
final class Robot {
    private Robot() {
    }

    interface Part {
        void run() throws Exception;
    }

    /** Что услышал и увидел клиент: SOUND id источник x y z громкость | ESOUND id | STOP id | TITLE (большая надпись) | SUB (под ней) | BAR (над панелью) | CHAT. */
    record Heard(long at, String kind, String text) {
    }

    static final ConcurrentLinkedQueue<Heard> HEARD = new ConcurrentLinkedQueue<>();
    private static final List<String> FAILED = new ArrayList<>();
    private static int checks;
    /** Между снимками окно маленькое: программная отрисовка на CI медленная. */
    private static final int IDLE_W = 480, IDLE_H = 270, SHOT_W = 1280, SHOT_H = 720;

    static Path dir() {
        return FabricLoader.getInstance().getGameDir();
    }

    static void say(String s) {
        System.out.println("[robot] " + s);
    }

    static void append(String file, String line) {
        try {
            Files.writeString(dir().resolve(file), line + "\n", StandardCharsets.UTF_8, StandardOpenOption.CREATE, StandardOpenOption.APPEND);
        } catch (Exception e) {
            say("не записано в " + file + ": " + e);
        }
    }

    static boolean check(String name, boolean ok, String details) {
        checks++;
        if (!ok) FAILED.add(name);
        String line = "CHECK " + name + (ok ? " OK " : " FAIL ") + details;
        say(line);
        append("robot_checks.txt", line);
        return ok;
    }

    /** Часть сценария: исключение — это проваленная проверка, остальные части идут дальше. */
    static void part(String name, Part body) {
        long t = System.nanoTime();
        try {
            body.run();
        } catch (Throwable e) {
            check(name, false, "сценарий оборвался: " + e);
            e.printStackTrace(System.out);
        }
        say("часть " + name + ": " + (System.nanoTime() - t) / 1_000_000_000L + " с");
    }

    /** Итог: проваленная проверка делает красным весь запуск. */
    static void finish() {
        say("ИТОГ: проверок " + checks + ", провалено " + FAILED.size() + " " + FAILED);
        if (!FAILED.isEmpty()) throw new AssertionError("робот: провалено " + FAILED);
    }

    static void language(ClientGameTestContext ctx, String code) {
        ctx.runOnClient(c -> {
            c.options.languageCode = code;
            c.getLanguageManager().setSelected(code);
            c.reloadResourcePacks();
        });
        ctx.waitTicks(20);
        ctx.waitFor(c -> c.gui.overlay() == null, 20 * 60);
    }

    static void idle(ClientGameTestContext ctx) {
        ctx.getInput().resizeWindow(IDLE_W, IDLE_H);
    }

    static void big(ClientGameTestContext ctx) {
        ctx.getInput().resizeWindow(SHOT_W, SHOT_H);
        ctx.waitTicks(2);
    }

    static void shot(ClientGameTestContext ctx, String name) {
        big(ctx);
        ctx.takeScreenshot(name);
        idle(ctx);
    }

    /** Перед снимком: старый чат и всплывающие плашки игры в кадре не нужны. */
    static void clearChat(ClientGameTestContext ctx) {
        ctx.runOnClient(c -> {
            c.gui.hud.getChat().clearMessages(false);
            c.gui.toastManager().clear();
        });
    }

    /** Набрать команду как игрок (не консоль): проверяются и права, и ответ в чат. */
    static void command(ClientGameTestContext ctx, String cmd) {
        say("игрок: /" + cmd);
        ctx.runOnClient(c -> c.player.connection.sendCommand(cmd));
    }

    /** Наблюдатель в точку eye, взгляд на to; ждём, пока дорисуются чанки. */
    static void camera(ClientGameTestContext ctx, TestSingleplayerContext sp, Vec3 eye, Vec3 to) {
        aim(ctx, sp, eye, to);
        render(ctx, sp);
        clearChat(ctx);                                                      // ответы на команды съёмки в кадре не нужны
    }

    /** То же, но не ждать чанки: место уже на экране, а сцена движется. */
    static void aim(ClientGameTestContext ctx, TestSingleplayerContext sp, Vec3 eye, Vec3 to) {
        Vec3 d = to.subtract(eye);
        double yaw = Math.toDegrees(Math.atan2(-d.x, d.z)), pitch = -Math.toDegrees(Math.atan2(d.y, Math.hypot(d.x, d.z)));
        sp.getServer().runCommand(String.format(Locale.ROOT, "tp @a %.2f %.2f %.2f %.1f %.1f", eye.x, eye.y - 1.62, eye.z, yaw, pitch));
        ctx.waitTicks(10);
    }

    static void render(ClientGameTestContext ctx, TestSingleplayerContext sp) {
        try {
            sp.getConnection().waitForChunksRender(false, 400);
        } catch (Throwable t) {
            say("чанки не дорисованы: " + t);
        }
        ctx.waitTicks(4);
    }

    // ---------------------------------------------------------------- уши

    /** Слушать пакеты от сервера. Вызывать после каждого входа в мир. */
    static void listen(ClientGameTestContext ctx) throws ReflectiveOperationException {
        ctx.runOnClient(c -> {
            Connection con = c.getConnection().getConnection();
            Field f = Connection.class.getDeclaredField("channel");
            f.setAccessible(true);
            Channel ch = (Channel) f.get(con);
            String at = ch.pipeline().context(con).name();
            if (ch.pipeline().get("bpla_robot") != null) return;
            ch.pipeline().addBefore(at, "bpla_robot", new ChannelInboundHandlerAdapter() {
                @Override
                public void channelRead(ChannelHandlerContext context, Object msg) throws Exception {
                    try {
                        hear(msg);
                    } catch (Throwable t) {
                        say("пакет не разобран: " + t);
                    }
                    super.channelRead(context, msg);
                }
            });
        });
    }

    private static void hear(Object msg) {
        if (msg instanceof ClientboundBundlePacket b) {
            for (Packet<?> p : b.subPackets()) hear(p);
        } else if (msg instanceof ClientboundSoundPacket s) {
            note("SOUND", String.format(Locale.ROOT, "%s %s %.1f %.1f %.1f %.2f", s.getSound().value().location(), s.getSource(), s.getX(), s.getY(), s.getZ(), s.getVolume()));
        } else if (msg instanceof ClientboundSoundEntityPacket s) {
            note("ESOUND", s.getSound().value().location() + " " + s.getSource());
        } else if (msg instanceof ClientboundStopSoundPacket s) {
            note("STOP", s.getName() + " " + s.getSource());
        } else if (msg instanceof ClientboundSetTitleTextPacket t) {
            note("TITLE", t.text().getString());
        } else if (msg instanceof ClientboundSetSubtitleTextPacket t) {
            note("SUB", t.text().getString());
        } else if (msg instanceof ClientboundSetActionBarTextPacket t) {
            note("BAR", t.text().getString());
        } else if (msg instanceof ClientboundSystemChatPacket t) {
            note(t.overlay() ? "BAR" : "CHAT", t.content().getString());
        }
    }

    private static void note(String kind, String text) {
        Heard h = new Heard(System.currentTimeMillis(), kind, text.replace('\n', ' ').replace('\t', ' '));
        HEARD.add(h);
        append("robot_events.tsv", h.at + "\t" + h.kind + "\t" + h.text);
    }

    static boolean heard(long since, String kind, String part) {
        for (Heard h : HEARD) if (h.at >= since && h.kind.equals(kind) && h.text.contains(part)) return true;
        return false;
    }

    /** Последнее такое сообщение с момента since; null — не было. */
    static String last(long since, String kind, String part) {
        String s = null;
        for (Heard h : HEARD) if (h.at >= since && h.kind.equals(kind) && h.text.contains(part)) s = h.text;
        return s;
    }

    /** Сколько строк чата видит игрок в самом мелком окне (сообщения с момента since). */
    static int chatLines(ClientGameTestContext ctx, long since) {
        return ctx.computeOnClient(c -> {
            int n = 0;
            for (Heard h : HEARD) if (h.at >= since && h.kind.equals("CHAT")) n += c.font.split(net.minecraft.network.chat.Component.literal(h.text), 320).size();
            return n;
        });
    }

    /** Непереведённые надписи: вместо текста игрок увидел бы ключ «bpla.что-то». */
    static List<String> rawKeys() {
        List<String> out = new ArrayList<>();
        for (Heard h : HEARD)
            if (List.of("CHAT", "TITLE", "SUB", "BAR").contains(h.kind) && h.text.matches(".*\\bbpla\\.[a-z_]+\\.[a-z0-9_.]+.*") && !out.contains(h.text)) out.add(h.text);
        return out;
    }
}
