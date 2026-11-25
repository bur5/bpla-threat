package com.bpla.threat;

import com.bpla.threat.entity.DroneEntity;
import com.mojang.brigadier.CommandDispatcher;
import com.mojang.brigadier.arguments.IntegerArgumentType;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.Commands;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.phys.Vec3;

/**
 * /bpla start [секунды] — объявить тревогу
 * /bpla stop            — отбой
 * /bpla status          — текущее состояние
 * /bpla spawn           — заспавнить дрона над собой (для теста)
 * /bpla reload          — перечитать config/bpla_threat.json
 */
public class BplaCommands {

    /** Права админа (уровень 2, как у /gamemode). Если не компилируется — см. README. */
    private static boolean isAdmin(CommandSourceStack src) {
        return src.hasPermission(2);
    }

    public static void register(CommandDispatcher<CommandSourceStack> d) {
        d.register(Commands.literal("bpla")
                .requires(BplaCommands::isAdmin)
                .then(Commands.literal("start")
                        .executes(ctx -> start(ctx.getSource(), 0))
                        .then(Commands.argument("seconds", IntegerArgumentType.integer(10, 7200))
                                .executes(ctx -> start(ctx.getSource(), IntegerArgumentType.getInteger(ctx, "seconds")))))
                .then(Commands.literal("stop").executes(ctx -> {
                    boolean ok = ThreatManager.stop(ctx.getSource().getServer());
                    ctx.getSource().sendSuccess(() -> Component.literal(ok ? "Отбой объявлен." : "Тревоги сейчас нет."), true);
                    return ok ? 1 : 0;
                }))
                .then(Commands.literal("status").executes(ctx -> {
                    String s = switch (ThreatManager.phase()) {
                        case NONE -> "Тревоги нет.";
                        case WARNING -> "Сирена, дроны появятся через " + ThreatManager.secondsLeft() + " сек.";
                        case ACTIVE -> "Атака БПЛА, до отбоя " + ThreatManager.secondsLeft() + " сек.";
                    };
                    ctx.getSource().sendSuccess(() -> Component.literal(s), false);
                    return 1;
                }))
                .then(Commands.literal("spawn").executes(ctx -> {
                    ServerLevel level = ctx.getSource().getLevel();
                    Vec3 pos = ctx.getSource().getPosition();
                    DroneEntity drone = new DroneEntity(ModEntities.DRONE, level);
                    drone.setPos(pos.x, pos.y + 6, pos.z);
                    level.addFreshEntity(drone);
                    ctx.getSource().sendSuccess(() -> Component.literal("Дрон создан. Без активной тревоги он через ~5 сек. станет крипером."), false);
                    return 1;
                }))
                .then(Commands.literal("reload").executes(ctx -> {
                    BplaConfig.load();
                    ctx.getSource().sendSuccess(() -> Component.literal("Конфиг bpla_threat перезагружен."), true);
                    return 1;
                })));
    }

    private static int start(CommandSourceStack src, int seconds) {
        boolean ok = ThreatManager.start(src.getServer(), seconds);
        src.sendSuccess(() -> Component.literal(ok ? "Тревога объявлена." : "Тревога уже идёт."), true);
        return ok ? 1 : 0;
    }
}
