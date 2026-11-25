package com.bpla.threat;

import com.bpla.threat.entity.DroneEntity;
import net.minecraft.ChatFormatting;
import net.minecraft.network.chat.Component;
import net.minecraft.network.protocol.game.ClientboundSetSubtitleTextPacket;
import net.minecraft.network.protocol.game.ClientboundSetTitleTextPacket;
import net.minecraft.network.protocol.game.ClientboundSetTitlesAnimationPacket;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerBossEvent;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundEvent;
import net.minecraft.sounds.SoundSource;
import net.minecraft.util.Mth;
import net.minecraft.world.BossEvent;
import net.minecraft.world.Difficulty;
import net.minecraft.world.entity.EntityTypes;
import net.minecraft.world.entity.monster.Creeper;
import net.minecraft.world.level.levelgen.Heightmap;

import java.util.List;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;

/** Состояние тревоги «Угроза БПЛА» на сервере. */
public class ThreatManager {
    public enum Phase { NONE, WARNING, ACTIVE }

    private static Phase phase = Phase.NONE;
    private static int ticksLeft = 0;
    private static int totalTicks = 1;
    private static int cooldownTicks = 0;
    private static ServerBossEvent bossBar;

    public static Phase phase() {
        return phase;
    }

    public static int secondsLeft() {
        return ticksLeft / 20;
    }

    public static void reset() {
        phase = Phase.NONE;
        ticksLeft = 0;
        if (bossBar != null) bossBar.removeAllPlayers();
        bossBar = null;
    }

    // ---------- Запуск / отбой ----------

    /** @param durationSeconds длительность самой атаки (без предупреждения); <=0 — случайная из конфига */
    public static boolean start(MinecraftServer server, int durationSeconds) {
        if (phase != Phase.NONE) return false;
        BplaConfig cfg = BplaConfig.get();
        if (durationSeconds <= 0) {
            durationSeconds = ThreadLocalRandom.current().nextInt(cfg.minDurationSeconds, Math.max(cfg.minDurationSeconds, cfg.maxDurationSeconds) + 1);
        }
        phase = Phase.WARNING;
        ticksLeft = cfg.warningSeconds * 20;
        totalTicks = durationSeconds * 20; // запоминаем длительность атаки

        bossBar = new ServerBossEvent(UUID.randomUUID(), Component.literal("⚠ УГРОЗА БПЛА ⚠").withStyle(ChatFormatting.RED, ChatFormatting.BOLD),
                BossEvent.BossBarColor.RED, BossEvent.BossBarOverlay.NOTCHED_10);
        bossBar.setProgress(1.0f);

        for (ServerPlayer p : server.getPlayerList().getPlayers()) {
            bossBar.addPlayer(p);
            title(p, Component.literal("⚠ УГРОЗА БПЛА ⚠").withStyle(ChatFormatting.RED, ChatFormatting.BOLD),
                    Component.literal("Немедленно укройтесь в помещении!").withStyle(ChatFormatting.YELLOW));
            sound(p, ModSounds.ALERT_SIREN);
        }
        server.getPlayerList().broadcastSystemMessage(
                Component.literal("[ТРЕВОГА] Угроза атаки БПЛА! Через " + cfg.warningSeconds
                        + " сек. дроны будут в воздухе. Уйдите под крышу или в укрытие.").withStyle(ChatFormatting.RED), false);
        return true;
    }

    public static boolean stop(MinecraftServer server) {
        if (phase == Phase.NONE) return false;
        phase = Phase.NONE;
        ticksLeft = 0;
        cooldownTicks = BplaConfig.get().randomCooldownSeconds * 20;
        if (bossBar != null) bossBar.removeAllPlayers();
        bossBar = null;

        for (ServerLevel level : server.getAllLevels()) convertDronesBack(level);

        for (ServerPlayer p : server.getPlayerList().getPlayers()) {
            title(p, Component.literal("Отбой угрозы БПЛА").withStyle(ChatFormatting.GREEN, ChatFormatting.BOLD),
                    Component.literal("Можно выходить").withStyle(ChatFormatting.GRAY));
            sound(p, ModSounds.ALERT_CLEAR);
        }
        server.getPlayerList().broadcastSystemMessage(
                Component.literal("[ОТБОЙ] Угроза БПЛА миновала.").withStyle(ChatFormatting.GREEN), false);
        return true;
    }

    // ---------- Тик сервера ----------

    public static void tick(MinecraftServer server) {
        BplaConfig cfg = BplaConfig.get();
        int now = server.getTickCount();

        switch (phase) {
            case NONE -> {
                if (cooldownTicks > 0) cooldownTicks--;
                // случайная тревога
                if (cfg.randomEnabled && cooldownTicks <= 0
                        && server.getPlayerList().getPlayerCount() >= cfg.minPlayersOnline
                        && ThreadLocalRandom.current().nextDouble() < cfg.randomAlertsPerHour / 72000.0) {
                    start(server, 0);
                }
                // после рестарта / ручного удаления состояния — вернуть дронов в криперов
                if (now % 100 == 0) {
                    for (ServerLevel level : server.getAllLevels()) convertDronesBack(level);
                }
            }
            case WARNING -> {
                if (now % 20 == 0) addAllPlayers(server);
                if (--ticksLeft <= 0) {
                    phase = Phase.ACTIVE;
                    ticksLeft = totalTicks;
                    for (ServerLevel level : server.getAllLevels()) convertCreepers(level);
                }
            }
            case ACTIVE -> {
                if (now % 20 == 0) {
                    addAllPlayers(server);
                    for (ServerLevel level : server.getAllLevels()) convertCreepers(level);
                    if (bossBar != null) bossBar.setProgress(Mth.clamp(ticksLeft / (float) totalTicks, 0f, 1f));
                }
                if (cfg.extraDrones && now % Math.max(20, cfg.extraDroneIntervalSeconds * 20) == 0) {
                    spawnExtraDrones(server, cfg);
                }
                if (--ticksLeft <= 0) stop(server);
            }
        }
    }

    // ---------- Превращения ----------

    /** Криперы под открытым небом становятся дронами. В пещерах и под крышей — остаются криперами. */
    private static void convertCreepers(ServerLevel level) {
        List<? extends Creeper> creepers = level.getEntities(EntityTypes.CREEPER, c -> c.isAlive() && DroneEntity.isExposed(level, c));
        for (Creeper c : creepers) {
            DroneEntity d = new DroneEntity(ModEntities.DRONE, level);
            d.setPos(c.getX(), c.getY() + 1.5, c.getZ());
            d.setYRot(c.getYRot());
            copyCommon(c, d);
            c.discard();
            level.addFreshEntity(d);
        }
    }

    /** Дроны опускаются на землю и снова становятся криперами (кроме уже подожжённых). */
    private static void convertDronesBack(ServerLevel level) {
        List<? extends DroneEntity> drones = level.getEntities(ModEntities.DRONE, d -> d.isAlive() && !d.isIgnited());
        for (DroneEntity d : drones) {
            Creeper c = new Creeper(EntityTypes.CREEPER, level);
            int y = level.getHeight(Heightmap.Types.MOTION_BLOCKING, Mth.floor(d.getX()), Mth.floor(d.getZ()));
            c.setPos(d.getX(), Math.min(d.getY(), y), d.getZ());
            c.setYRot(d.getYRot());
            copyCommon(d, c);
            d.discard();
            level.addFreshEntity(c);
        }
    }

    private static void copyCommon(Creeper from, Creeper to) {
        to.setHealth(Math.min(from.getHealth(), to.getMaxHealth()));
        if (from.hasCustomName()) to.setCustomName(from.getCustomName());
        if (from.isPersistenceRequired()) to.setPersistenceRequired();
    }

    /** Налёт: дополнительные дроны около игроков, которые стоят под открытым небом. */
    private static void spawnExtraDrones(MinecraftServer server, BplaConfig cfg) {
        ThreadLocalRandom r = ThreadLocalRandom.current();
        for (ServerPlayer p : server.getPlayerList().getPlayers()) {
            if (p.isCreative() || p.isSpectator() || !p.isAlive()) continue;
            ServerLevel level = (ServerLevel) p.level();
            if (level.getDifficulty() == Difficulty.PEACEFUL) continue;
            if (level != server.overworld()) continue;
            if (r.nextDouble() > cfg.extraDroneChance) continue;

            int near = level.getEntities(ModEntities.DRONE, d -> d.distanceToSqr(p) < 64 * 64).size();
            if (near >= cfg.maxDronesNearPlayer) continue;

            double angle = r.nextDouble(Math.PI * 2);
            double dist = r.nextDouble(40, 56);
            double x = p.getX() + Math.cos(angle) * dist;
            double z = p.getZ() + Math.sin(angle) * dist;
            net.minecraft.core.BlockPos bp = net.minecraft.core.BlockPos.containing(x, p.getY(), z);
            if (!level.isLoaded(bp)) continue;
            double y = level.getHeight(Heightmap.Types.MOTION_BLOCKING, bp.getX(), bp.getZ()) + cfg.cruiseHeight;

            DroneEntity d = new DroneEntity(ModEntities.DRONE, level);
            d.setPos(x, y, z);
            level.addFreshEntity(d);
        }
    }

    // ---------- Уведомления ----------

    private static void addAllPlayers(MinecraftServer server) {
        if (bossBar == null) return;
        for (ServerPlayer p : server.getPlayerList().getPlayers()) bossBar.addPlayer(p);
    }

    private static void title(ServerPlayer p, Component title, Component subtitle) {
        p.connection.send(new ClientboundSetTitlesAnimationPacket(10, 70, 20));
        p.connection.send(new ClientboundSetSubtitleTextPacket(subtitle));
        p.connection.send(new ClientboundSetTitleTextPacket(title));
    }

    private static void sound(ServerPlayer p, SoundEvent s) {
        p.level().playSound(null, p.getX(), p.getY(), p.getZ(), s, SoundSource.MASTER, 1.0f, 1.0f);
    }
}
