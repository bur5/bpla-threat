package com.bpla.threat.shots;

import com.bpla.threat.BplaConfig;
import com.bpla.threat.Difficulty;
import com.bpla.threat.client.ConfigScreen;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.components.ContainerObjectSelectionList;
import net.minecraft.client.gui.components.CycleButton;
import net.minecraft.client.gui.components.EditBox;
import net.minecraft.client.gui.components.events.ContainerEventHandler;
import net.minecraft.client.gui.components.events.GuiEventListener;
import net.minecraft.client.gui.screens.Screen;

import java.nio.file.Files;

/** Экран настроек: пресеты, разделы, поиск, неверный ввод, сохранение в файл; с -Pmodmenu — ещё и кнопка в самом Mod Menu. */
@SuppressWarnings("UnstableApiUsage")
final class ConfigShots {
    private ConfigShots() {
    }

    private static void language(ClientGameTestContext ctx, String code) {
        ctx.runOnClient(c -> {
            c.options.languageCode = code;
            c.getLanguageManager().setSelected(code);
            c.reloadResourcePacks();
        });
        ctx.waitTicks(20);
        ctx.waitFor(c -> c.gui.overlay() == null, 20 * 60);
    }

    private static <T extends GuiEventListener> T find(ContainerEventHandler in, Class<T> type) {
        for (GuiEventListener e : in.children()) {
            if (type.isInstance(e)) return type.cast(e);
        }
        return null;
    }

    /** Прокрутить кнопку раздела вперёд на n. */
    private static void group(ClientGameTestContext ctx, int n) {
        ctx.runOnClient(c -> {
            CycleButton<?> b = find(c.gui.screen(), CycleButton.class);
            for (int i = 0; i < n; i++) b.mouseScrolled(b.getX() + 5, b.getY() + 5, 0, -1);
        });
        ctx.waitTicks(3);
    }

    private static void search(ClientGameTestContext ctx, String q) {
        ctx.runOnClient(c -> find(c.gui.screen(), EditBox.class).setValue(q));
        ctx.waitTicks(3);
    }

    /** Первое поле ввода в списке. */
    private static EditBox firstBox(Minecraft c) {
        for (GuiEventListener row : ((ContainerEventHandler) find(c.gui.screen(), ContainerObjectSelectionList.class)).children()) {
            EditBox b = find((ContainerEventHandler) row, EditBox.class);
            if (b != null) return b;
        }
        throw new IllegalStateException("нет поля ввода");
    }

    private static boolean canSave(Minecraft c) {
        for (GuiEventListener e : c.gui.screen().children())
            if (e instanceof Button b && b.getMessage().getString().equals(net.minecraft.client.resources.language.I18n.get("bpla.config.save"))) return b.active;
        throw new IllegalStateException("нет кнопки «Сохранить»");
    }

    static void run(ClientGameTestContext ctx) {
        BplaConfig before = BplaConfig.get().copy();
        try {
            language(ctx, "ru_ru");
            ctx.setScreen(() -> new ConfigScreen(null));
            ctx.waitTicks(5);
            ctx.takeScreenshot("config_normal");
            ctx.clickScreenButton("bpla.difficulty.hard");
            ctx.waitTicks(3);
            ctx.takeScreenshot("config_hard");
            String[] names = {"drones", "targets", "defense", "ballistic", "restore", "tcc", "concert", "shelter", "maidan", "other"};
            for (String n : names) {
                group(ctx, 1);
                ctx.takeScreenshot("config_" + n);
            }
            search(ctx, "квота");
            ctx.runOnClient(c -> firstBox(c).setValue("много"));
            ctx.waitTicks(3);
            ctx.takeScreenshot("config_bad");
            boolean blocked = ctx.computeOnClient(c -> !canSave(c));
            ctx.runOnClient(c -> firstBox(c).setValue("5"));
            boolean ok = ctx.computeOnClient(ConfigShots::canSave);
            ctx.waitTicks(3);
            ctx.takeScreenshot("config_custom");
            ctx.clickScreenButton("bpla.config.save");
            ctx.waitTicks(5);
            BplaConfig now = BplaConfig.get();
            String file = Files.readString(FabricLoader.getInstance().getConfigDir().resolve("bpla_threat.json"));
            System.out.println("[shots] CONFIG_SCREEN bad input blocks save=" + blocked + ", fixed=" + ok + ", quota=" + now.tccQuotaMin + ", big=" + now.bigAttackDaysMin
                    + ", preset=" + Difficulty.current(now) + ", in file=" + file.contains("\"tccQuotaMin\": 5") + " "
                    + (blocked && ok && now.tccQuotaMin == 5 && now.bigAttackDaysMin == 5 && file.contains("\"tccQuotaMin\": 5") ? "CONFIG_SCREEN_OK" : "CONFIG_SCREEN_FAIL"));
        } catch (Throwable t) {
            System.out.println("[shots] config screen failed " + t);
            t.printStackTrace(System.out);
        }
        BplaConfig.replace(before);
        ctx.setScreen(() -> null);
        remote(ctx);
        BplaConfig.replace(before);
        language(ctx, "en_us");
    }

    /** Отдельный сервер: на экране только сложность, кнопка отправляет серверу команду (игрок — оператор). */
    private static void remote(ClientGameTestContext ctx) {
        try (var server = ctx.worldBuilder().createServer(); var connection = server.connect()) {
            ctx.waitTicks(60);                                                // всех чанков не ждём: дальность у сервера меньше, чем у клиента
            server.runCommand("op @a");
            ctx.waitTicks(20);
            ctx.setScreen(() -> new ConfigScreen(null));
            ctx.waitTicks(5);
            ctx.takeScreenshot("config_remote");
            ctx.clickScreenButton("bpla.difficulty.hard");
            ctx.waitTicks(20);
            ctx.takeScreenshot("config_remote_chat");
            Difficulty now = Difficulty.current(BplaConfig.get());
            System.out.println("[shots] remote server: difficulty " + now + (now == Difficulty.HARD ? " CONFIG_REMOTE_OK" : " CONFIG_REMOTE_FAIL"));
        } catch (Throwable t) {
            System.out.println("[shots] remote config failed " + t);
            t.printStackTrace(System.out);
        }
    }

    /** Mod Menu установлен: наш экран открывается его кнопкой. Обращение через отражение — без Mod Menu этот класс тоже собирается. */
    static void modMenu(ClientGameTestContext ctx) {
        if (!FabricLoader.getInstance().isModLoaded("modmenu")) {
            System.out.println("[shots] MODMENU not installed");
            return;
        }
        try {
            language(ctx, "ru_ru");
            ctx.setScreen(() -> {
                try {
                    return (Screen) Class.forName("com.terraformersmc.modmenu.api.ModMenuApi").getMethod("createModsScreen", Screen.class).invoke(null, (Object) null);
                } catch (ReflectiveOperationException e) {
                    throw new IllegalStateException(e);
                }
            });
            ctx.waitTicks(10);
            ctx.runOnClient(c -> find(c.gui.screen(), EditBox.class).setValue("bpla"));
            ctx.waitTicks(20);
            ctx.takeScreenshot("modmenu_list");
            ctx.setScreen(() -> {
                try {
                    return (Screen) Class.forName("com.terraformersmc.modmenu.ModMenu").getMethod("getConfigScreen", String.class, Screen.class)
                            .invoke(null, "bpla_threat", Minecraft.getInstance().gui.screen());
                } catch (ReflectiveOperationException e) {
                    throw new IllegalStateException(e);
                }
            });
            ctx.waitTicks(5);
            ctx.takeScreenshot("modmenu_config");
            boolean ok = ctx.computeOnClient(c -> c.gui.screen() instanceof ConfigScreen);
            System.out.println("[shots] " + (ok ? "MODMENU_OK" : "MODMENU_FAIL"));
        } catch (Throwable t) {
            System.out.println("[shots] modmenu failed " + t);
            t.printStackTrace(System.out);
        }
        ctx.setScreen(() -> null);
    }
}
