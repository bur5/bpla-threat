package com.bpla.threat.tcc;

import com.bpla.threat.entity.TccEntity;
import net.minecraft.ChatFormatting;
import net.minecraft.core.BlockPos;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.network.chat.Component;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.util.Mth;
import net.minecraft.world.effect.MobEffects;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.phys.Vec3;

/** Учебный центр (этап 2). Пока: увезённого игрока высаживают за деревней. */
public final class TccCamp {
    private TccCamp() {
    }

    public static boolean isCampLevel(Level level) {
        return false;
    }

    public static boolean isInCamp(Player p) {
        return false;
    }

    public static boolean canHunt(TccEntity t, ServerPlayer p) {
        return false;
    }

    public static void onHitPlayer(TccEntity t, ServerPlayer p) {
    }

    public static void onPlayerHitTcc(TccEntity t, ServerPlayer p) {
    }

    /** Бус уехал с игроком внутри. */
    public static void receive(ServerPlayer p, Vec3 busEnd, BlockPos home) {
        p.stopRiding();
        p.removeEffect(MobEffects.INVISIBILITY);
        ServerLevel level = (ServerLevel) p.level();
        int y = level.getHeight(Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, Mth.floor(busEnd.x), Mth.floor(busEnd.z));
        p.teleportTo(busEnd.x, y, busEnd.z);
        p.sendSystemMessage(Component.translatable("bpla.tcc.dropped").withStyle(ChatFormatting.GRAY, ChatFormatting.ITALIC));
    }

    public static void tick(MinecraftServer server) {
    }

    static void save(CompoundTag root) {
    }

    static void load(MinecraftServer server, CompoundTag root) {
    }
}
