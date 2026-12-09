package com.bpla.threat;

import net.minecraft.advancements.AdvancementHolder;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerPlayer;

/** Выдача достижений из вкладки «Воздушная тревога» (условие "done" выдаётся кодом). */
public final class Achievements {
    private Achievements() {
    }

    public static void award(ServerPlayer player, String name) {
        MinecraftServer server = player.level().getServer();
        if (server == null) return;
        String root = name.startsWith("tcc_") ? "tcc_root" : "root";
        give(server, player, root);
        if (!name.equals(root)) give(server, player, name);
    }

    private static void give(MinecraftServer server, ServerPlayer player, String name) {
        AdvancementHolder holder = server.getAdvancements().get(BplaThreat.id(name));
        if (holder != null) player.getAdvancements().award(holder, "done");
    }
}
