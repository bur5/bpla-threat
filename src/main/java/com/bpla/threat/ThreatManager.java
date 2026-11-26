package com.bpla.threat;

import com.bpla.threat.entity.DroneEntity;
import net.minecraft.ChatFormatting;
import net.minecraft.core.BlockPos;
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

import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;

/** Тревога «Угроза БПЛА»: сирена → атака → отбой. Плюс мониторинг в чате и ложные тревоги. */
public class ThreatManager {
    public enum Phase { NONE, WARNING, ACTIVE }

    private static Phase phase = Phase.NONE;
    private static int ticksLeft = 0;
    private static int totalTicks = 1;
    private static int cooldownTicks = 0;
    private static ServerBossEvent bossBar;

    private static boolean falseAlarm;
    /** Откуда идёт налёт (угол в радианах; 0 = восток, π/2 = юг). */
    private static double bearing;
    private static int alertDrones, alertDown, alertJammed;
    private static final Set<UUID> diedDuringAlert = new HashSet<>();
    private static int monitorTimer;

    public static Phase phase() {
        return phase;
    }

    public static boolean isFalseAlarm() {
        return falseAlarm;
    }

    public static boolean isAlert() {
        return phase != Phase.NONE;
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

    // ================= Направления =================

    /** Ключ направления «с севера» и т.п. по углу. */
    public static Component direction(double angle) {
        double dx = Math.cos(angle), dz = Math.sin(angle);
        double compass = Math.toDegrees(Math.atan2(dx, -dz)); // 0 = север, 90 = восток
        int i = Math.floorMod((int) Math.round(compass / 45.0), 8);
        String[] k = {"n", "ne", "e", "se", "s", "sw", "w", "nw"};
        return Component.translatable("bpla.dir." + k[i]);
    }

    private static Component randomTargetName(MinecraftServer server) {
        List<ServerPlayer> ps = server.getPlayerList().getPlayers();
        if (ps.isEmpty()) return Component.translatable("bpla.monitor.unknown");
        return ps.get(ThreadLocalRandom.current().nextInt(ps.size())).getDisplayName();
    }

    // ================= Запуск / отбой =================

    /**
     * @param durationSeconds длительность атаки; <=0 — случайная из конфига
     * @param forceFalse      null — решить случайно (для случайных тревог), true/false — принудительно
     */
    public static boolean start(MinecraftServer server, int durationSeconds, Boolean forceFalse) {
        if (phase != Phase.NONE) return false;
        BplaConfig cfg = BplaConfig.get();
        ThreadLocalRandom r = ThreadLocalRandom.current();
        if (durationSeconds <= 0) {
            durationSeconds = r.nextInt(cfg.minDurationSeconds, Math.max(cfg.minDurationSeconds, cfg.maxDurationSeconds) + 1);
        }
        falseAlarm = forceFalse != null ? forceFalse : r.nextDouble() < cfg.falseAlarmChance;
        if (falseAlarm) durationSeconds = r.nextInt(40, 91);
        bearing = r.nextDouble(Math.PI * 2);
        alertDrones = alertDown = alertJammed = 0;
        diedDuringAlert.clear();
        monitorTimer = 0;

        phase = Phase.WARNING;
        ticksLeft = cfg.warningSeconds * 20;
        totalTicks = durationSeconds * 20;

        bossBar = new ServerBossEvent(UUID.randomUUID(),
                Component.translatable("bpla.alert.bossbar").withStyle(ChatFormatting.RED, ChatFormatting.BOLD),
                BossEvent.BossBarColor.RED, BossEvent.BossBarOverlay.NOTCHED_10);
        bossBar.setProgress(1.0f);

        for (ServerPlayer p : server.getPlayerList().getPlayers()) {
            bossBar.addPlayer(p);
            title(p, Component.translatable("bpla.alert.title").withStyle(ChatFormatting.RED, ChatFormatting.BOLD),
                    Component.translatable("bpla.alert.subtitle").withStyle(ChatFormatting.YELLOW));
            sound(p, ModSounds.ALERT_SIREN);
            Achievements.award(p, "root");
        }
        broadcast(server, Component.translatable("bpla.alert.chat", cfg.warningSeconds).withStyle(ChatFormatting.RED));
        monitor(server, Component.translatable("bpla.monitor.group", direction(bearing), randomTargetName(server)));
        BplaStats.onAlertStarted(server);
        return true;
    }

    public static boolean stop(MinecraftServer server) {
        if (phase == Phase.NONE) return false;
        boolean wasActive = phase == Phase.ACTIVE;
        phase = Phase.NONE;
        ticksLeft = 0;
        cooldownTicks = BplaConfig.get().randomCooldownSeconds * 20;
        if (bossBar != null) bossBar.removeAllPlayers();
        bossBar = null;

        for (ServerLevel level : server.getAllLevels()) convertDronesBack(level);

        for (ServerPlayer p : server.getPlayerList().getPlayers()) {
            title(p, Component.translatable("bpla.clear.title").withStyle(ChatFormatting.GREEN, ChatFormatting.BOLD),
                    Component.translatable("bpla.clear.subtitle").withStyle(ChatFormatting.GRAY));
            sound(p, ModSounds.ALERT_CLEAR);
            if (wasActive && !diedDuringAlert.contains(p.getUUID())) {
                if (falseAlarm) {
                    Achievements.award(p, "false_alarm");
                    BplaStats.player(p).falseAlarms++;
                } else {
                    Achievements.award(p, "first_alert");
                    BplaStats.player(p).alerts++;
                }
                BplaStats.markDirty();
            }
        }
        if (falseAlarm) {
            monitor(server, Component.translatable("bpla.monitor.false"));
        } else if (alertDrones > 0) {
            monitor(server, Component.translatable("bpla.monitor.summary", alertDown, alertDrones, alertJammed));
        }
        broadcast(server, Component.translatable("bpla.clear.chat").withStyle(ChatFormatting.GREEN));
        return true;
    }

    // ================= События =================

    public static void onDroneDown(ServerLevel level, boolean byAA, boolean jammed) {
        if (phase != Phase.ACTIVE) return;
        alertDown++;
        if (jammed) alertJammed++;
        MinecraftServer server = level.getServer();
        if (server != null && server.getTickCount() % 3 == 0) { // не спамим при залпе
            monitor(server, Component.translatable(jammed ? "bpla.monitor.jammed" : byAA ? "bpla.monitor.down_aa" : "bpla.monitor.down"));
        }
    }

    public static void onPlayerDeath(ServerPlayer p) {
        if (phase != Phase.NONE) diedDuringAlert.add(p.getUUID());
    }

    // ================= Тик =================

    public static void tick(MinecraftServer server) {
        BplaConfig cfg = BplaConfig.get();
        int now = server.getTickCount();

        switch (phase) {
            case NONE -> {
                if (cooldownTicks > 0) cooldownTicks--;
                if (cfg.randomEnabled && cooldownTicks <= 0
                        && server.getPlayerList().getPlayerCount() >= cfg.minPlayersOnline
                        && ThreadLocalRandom.current().nextDouble() < cfg.randomAlertsPerHour / 72000.0) {
                    start(server, 0, null);
                }
                if (now % 100 == 0) {
                    for (ServerLevel level : server.getAllLevels()) convertDronesBack(level);
                }
            }
            case WARNING -> {
                if (now % 20 == 0) addAllPlayers(server);
                if (--ticksLeft <= 0) {
                    phase = Phase.ACTIVE;
                    ticksLeft = totalTicks;
                    if (!falseAlarm) for (ServerLevel level : server.getAllLevels()) convertCreepers(level);
                }
            }
            case ACTIVE -> {
                if (now % 20 == 0) {
                    addAllPlayers(server);
                    if (!falseAlarm) for (ServerLevel level : server.getAllLevels()) convertCreepers(level);
                    if (bossBar != null) bossBar.setProgress(Mth.clamp(ticksLeft / (float) totalTicks, 0f, 1f));
                }
                if (!falseAlarm && cfg.extraDrones && now % Math.max(20, cfg.extraDroneIntervalSeconds * 20) == 0) {
                    spawnRaidDrones(server, cfg);
                }
                if (++monitorTimer >= cfg.monitorIntervalSeconds * 20) {
                    monitorTimer = 0;
                    monitorStatus(server);
                }
                if (--ticksLeft <= 0) stop(server);
            }
        }
    }

    private static void monitorStatus(MinecraftServer server) {
        if (falseAlarm) {
            monitor(server, Component.translatable("bpla.monitor.searching"));
            return;
        }
        int inAir = 0;
        for (ServerLevel level : server.getAllLevels()) inAir += level.getEntities(ModEntities.DRONE, DroneEntity::isAlive).size();
        if (inAir > 0) {
            monitor(server, Component.translatable("bpla.monitor.status", inAir, direction(bearing), randomTargetName(server)));
        } else {
            monitor(server, Component.translatable("bpla.monitor.quiet"));
        }
    }

    // ================= Превращения =================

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

    /** Дрон появился в мире (превращение, налёт или команда). */
    public static void onDroneAppeared() {
        if (phase == Phase.ACTIVE) alertDrones++;
        BplaStats.global().drones++;
    }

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

    /** Налёт: дроны прилетают с направления, которое объявил мониторинг. */
    private static void spawnRaidDrones(MinecraftServer server, BplaConfig cfg) {
        ThreadLocalRandom r = ThreadLocalRandom.current();
        for (ServerPlayer p : server.getPlayerList().getPlayers()) {
            if (p.isCreative() || p.isSpectator() || !p.isAlive()) continue;
            ServerLevel level = (ServerLevel) p.level();
            if (level.getDifficulty() == Difficulty.PEACEFUL || level != server.overworld()) continue;
            if (r.nextDouble() > cfg.extraDroneChance) continue;

            int near = level.getEntities(ModEntities.DRONE, d -> d.distanceToSqr(p) < 96 * 96).size();
            if (near >= cfg.maxDronesNearPlayer) continue;

            double angle = bearing + r.nextDouble(-0.5, 0.5);
            double dist = r.nextDouble(cfg.raidSpawnDistanceMin, Math.max(cfg.raidSpawnDistanceMin + 1, cfg.raidSpawnDistanceMax));
            double x = p.getX() + Math.cos(angle) * dist;
            double z = p.getZ() + Math.sin(angle) * dist;
            BlockPos bp = BlockPos.containing(x, p.getY(), z);
            if (!level.isLoaded(bp)) {
                // чанк дальше прогрузки — появится ближе, но с того же направления
                dist = 48;
                x = p.getX() + Math.cos(angle) * dist;
                z = p.getZ() + Math.sin(angle) * dist;
                bp = BlockPos.containing(x, p.getY(), z);
                if (!level.isLoaded(bp)) continue;
            }
            double y = level.getHeight(Heightmap.Types.MOTION_BLOCKING, bp.getX(), bp.getZ()) + cfg.cruiseHeight;

            DroneEntity d = new DroneEntity(ModEntities.DRONE, level);
            d.setPos(x, y, z);
            level.addFreshEntity(d);
        }
    }

    // ================= Уведомления =================

    private static void addAllPlayers(MinecraftServer server) {
        if (bossBar == null) return;
        for (ServerPlayer p : server.getPlayerList().getPlayers()) bossBar.addPlayer(p);
    }

    public static void title(ServerPlayer p, Component title, Component subtitle) {
        p.connection.send(new ClientboundSetTitlesAnimationPacket(10, 70, 20));
        p.connection.send(new ClientboundSetSubtitleTextPacket(subtitle));
        p.connection.send(new ClientboundSetTitleTextPacket(title));
    }

    public static void sound(ServerPlayer p, SoundEvent s) {
        p.level().playSound(null, p.getX(), p.getY(), p.getZ(), s, SoundSource.MASTER, 1.0f, 1.0f);
    }

    public static void broadcast(MinecraftServer server, Component c) {
        server.getPlayerList().broadcastSystemMessage(c, false);
    }

    /** Сообщение канала мониторинга. */
    public static void monitor(MinecraftServer server, Component text) {
        broadcast(server, Component.translatable("bpla.monitor.prefix").withStyle(ChatFormatting.GOLD)
                .append(Component.literal(" "))
                .append(text.copy().withStyle(ChatFormatting.WHITE)));
    }
}
