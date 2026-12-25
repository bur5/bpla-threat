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

    public enum Kind { SMALL, BIG }

    private static Kind kind = Kind.BIG;
    /** Сколько ещё тревог осталось в текущей большой атаке и когда следующая. */
    private static int bigAlertsLeft;
    private static long bigNextAlertTick = -1;
    /** Атака «созрела», но ждёт ночи. */
    private static boolean smallWaiting, bigWaiting;
    /** Дроны волны, которые ещё предстоит выпустить: {тик, игрок-цель}. */
    private static final java.util.List<long[]> spawnQueue = new java.util.ArrayList<>();
    private static int activeTicks;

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
        // атака закрытого мира не должна продолжиться в следующем (одиночная игра)
        bigAlertsLeft = 0;
        bigNextAlertTick = -1;
        smallWaiting = bigWaiting = false;
        cooldownTicks = 0;
        spawnQueue.clear();
        diedDuringAlert.clear();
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
        return start(server, durationSeconds, forceFalse, Kind.BIG);
    }

    public static boolean start(MinecraftServer server, int durationSeconds, Boolean forceFalse, Kind k) {
        if (phase != Phase.NONE) return false;
        kind = k;
        spawnQueue.clear();
        activeTicks = 0;
        BplaConfig cfg = BplaConfig.get();
        ThreadLocalRandom r = ThreadLocalRandom.current();
        if (durationSeconds <= 0) durationSeconds = cfg.alertMaxSeconds;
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
        monitor(server, Component.translatable(kind == Kind.BIG ? "bpla.monitor.group_big" : "bpla.monitor.group",
                direction(bearing), randomTargetName(server)));
        ShelterManager.announced(server);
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
        if (!BallisticManager.isActive()) stopSirens(server);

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
        spawnQueue.clear();
        afterStop(server, BplaConfig.get());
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

    public static void onDroneNet(ServerLevel level) {
        if (phase != Phase.ACTIVE) return;
        alertDown++;
        MinecraftServer server = level.getServer();
        if (server != null) monitor(server, Component.translatable("bpla.monitor.net"));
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
                if (cfg.randomEnabled && now % 20 == 0 && server.getPlayerList().getPlayerCount() >= cfg.minPlayersOnline
                        && !BallisticManager.isActive()) {
                    schedule(server, cfg);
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
                    activeTicks = 0;
                    if (!falseAlarm) {
                        if (kind == Kind.BIG) for (ServerLevel level : server.getAllLevels()) convertCreepers(level);
                        planWave(server, cfg);
                    }
                }
            }
            case ACTIVE -> {
                activeTicks++;
                if (now % 20 == 0) {
                    addAllPlayers(server);
                    if (!falseAlarm && kind == Kind.BIG) for (ServerLevel level : server.getAllLevels()) convertCreepers(level);
                    if (bossBar != null) bossBar.setProgress(Mth.clamp(ticksLeft / (float) totalTicks, 0f, 1f));
                }
                releaseQueued(server, cfg);
                if (now % 20 == 0 && activeTicks > cfg.alertMinSeconds * 20 && spawnQueue.isEmpty() && dronesInAir(server) == 0) {
                    stop(server);
                    return;
                }
                if (++monitorTimer >= cfg.monitorIntervalSeconds * 20) {
                    monitorTimer = 0;
                    monitorStatus(server);
                }
                if (--ticksLeft <= 0) stop(server);
            }
        }
    }

    // ================= Расписание =================

    private static long days(double min, double max) {
        return (long) (ThreadLocalRandom.current().nextDouble(min, Math.max(min + 0.01, max)) * 24000L);
    }

    private static void schedule(MinecraftServer server, BplaConfig cfg) {
        ServerLevel ow = server.overworld();
        long t = ow.getGameTime();
        boolean night = !ow.isBrightOutside();
        BplaStats.Global g = BplaStats.global();
        if (g.nextSmallWave <= 0) g.nextSmallWave = t + days(cfg.smallWaveDaysMin, cfg.smallWaveDaysMax);
        if (g.nextBigAttack <= 0) g.nextBigAttack = t + days(cfg.bigAttackDaysMin, cfg.bigAttackDaysMax);
        ThreadLocalRandom r = ThreadLocalRandom.current();

        // продолжение большой атаки: следующая тревога этой ночи
        if (bigAlertsLeft > 0 && bigNextAlertTick >= 0 && server.getTickCount() >= bigNextAlertTick) {
            if (night || r.nextDouble() > cfg.nightPreference) {
                bigAlertsLeft--;
                bigNextAlertTick = -1;
                start(server, 0, false, Kind.BIG);
            } else {
                bigAlertsLeft = 0; // рассвело — атака закончилась
            }
            return;
        }
        if (t >= g.nextBigAttack && !bigWaiting) {
            bigWaiting = true;
            if (!night && r.nextDouble() >= cfg.nightPreference) bigWaiting = false; // начнётся днём
            if (!bigWaiting) beginBig(server, cfg, t);
            return;
        }
        if (bigWaiting && night) {
            bigWaiting = false;
            beginBig(server, cfg, t);
            return;
        }
        if (t >= g.nextSmallWave && !smallWaiting) {
            smallWaiting = !night && r.nextDouble() < cfg.nightPreference;
            if (!smallWaiting) beginSmall(server, cfg, t);
            return;
        }
        if (smallWaiting && night) {
            smallWaiting = false;
            beginSmall(server, cfg, t);
        }
    }

    /**
     * Настройки сменились (пресет сложности, экран настроек, /bpla reload): уже назначенные атаки сдвигаются пропорционально,
     * чтобы «тяжело» почувствовалось сразу, а не после следующей большой атаки. Туда и обратно — вернётся как было.
     */
    public static void onConfigChanged(MinecraftServer server, BplaConfig was, BplaConfig now) {
        BplaStats.Global g = BplaStats.global();
        long t = server.overworld().getGameTime();
        g.nextSmallWave = rescale(g.nextSmallWave, t, was.smallWaveDaysMin + was.smallWaveDaysMax, now.smallWaveDaysMin + now.smallWaveDaysMax);
        g.nextBigAttack = rescale(g.nextBigAttack, t, was.bigAttackDaysMin + was.bigAttackDaysMax, now.bigAttackDaysMin + now.bigAttackDaysMax);
        BplaStats.markDirty();
    }

    private static long rescale(long at, long t, double was, double now) {
        return at <= t || was <= 0 || now <= 0 || was == now ? at : t + Math.max(1, Math.round((at - t) * now / was));
    }

    private static void beginBig(MinecraftServer server, BplaConfig cfg, long t) {
        BplaStats.global().nextBigAttack = t + days(cfg.bigAttackDaysMin, cfg.bigAttackDaysMax);
        bigAlertsLeft = ThreadLocalRandom.current().nextInt(cfg.bigAttackAlertsMin, Math.max(cfg.bigAttackAlertsMin, cfg.bigAttackAlertsMax) + 1) - 1;
        start(server, 0, false, Kind.BIG);
    }

    private static void beginSmall(MinecraftServer server, BplaConfig cfg, long t) {
        BplaStats.global().nextSmallWave = t + days(cfg.smallWaveDaysMin, cfg.smallWaveDaysMax);
        start(server, 0, ThreadLocalRandom.current().nextDouble() < cfg.falseAlarmChance, Kind.SMALL);
    }

    /** Состав волны: малая — 2–3 дрона на всех, большая — по 6–12 на каждого игрока, тремя группами. */
    private static void planWave(MinecraftServer server, BplaConfig cfg) {
        ThreadLocalRandom r = ThreadLocalRandom.current();
        List<ServerPlayer> ps = new java.util.ArrayList<>();
        for (ServerPlayer p : server.getPlayerList().getPlayers()) {
            if (!p.isSpectator() && p.level() == server.overworld()) ps.add(p);
        }
        if (ps.isEmpty()) return;
        long now = server.getTickCount();
        if (kind == Kind.SMALL) {
            int n = r.nextInt(cfg.smallWaveDronesMin, Math.max(cfg.smallWaveDronesMin, cfg.smallWaveDronesMax) + 1);
            for (int i = 0; i < n; i++) {
                ServerPlayer p = ps.get(r.nextInt(ps.size()));
                spawnQueue.add(new long[]{now + i * r.nextInt(40, 160), ps.indexOf(p)});
            }
        } else {
            for (int pi = 0; pi < ps.size(); pi++) {
                int n = r.nextInt(cfg.bigWaveDronesMin, Math.max(cfg.bigWaveDronesMin, cfg.bigWaveDronesMax) + 1);
                for (int i = 0; i < n; i++) {
                    int group = i % 3; // три группы с интервалом ~25 сек
                    spawnQueue.add(new long[]{now + group * 500L + r.nextInt(0, 120), pi});
                }
            }
        }
    }

    private static void releaseQueued(MinecraftServer server, BplaConfig cfg) {
        if (spawnQueue.isEmpty()) return;
        long now = server.getTickCount();
        List<ServerPlayer> ps = new java.util.ArrayList<>();
        for (ServerPlayer p : server.getPlayerList().getPlayers()) {
            if (!p.isSpectator() && p.level() == server.overworld()) ps.add(p);
        }
        java.util.Iterator<long[]> it = spawnQueue.iterator();
        while (it.hasNext()) {
            long[] q = it.next();
            if (q[0] > now) continue;
            it.remove();
            if (ps.isEmpty()) continue;
            spawnRaidDrone(ps.get((int) Math.min(q[1], ps.size() - 1)), cfg);
        }
    }

    private static int dronesInAir(MinecraftServer server) {
        int n = 0;
        for (ServerLevel level : server.getAllLevels()) n += level.getEntities(ModEntities.DRONE, DroneEntity::isAlive).size();
        return n;
    }

    /** После отбоя большой атаки — пауза и следующая тревога этой же ночи. */
    private static void afterStop(MinecraftServer server, BplaConfig cfg) {
        if (kind == Kind.BIG && bigAlertsLeft > 0) {
            bigNextAlertTick = server.getTickCount()
                    + ThreadLocalRandom.current().nextInt(cfg.bigAlertGapSecondsMin, Math.max(cfg.bigAlertGapSecondsMin, cfg.bigAlertGapSecondsMax) + 1) * 20L;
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

    /** Дрон налёта прилетает с направления, которое объявил мониторинг. */
    private static void spawnRaidDrone(ServerPlayer p, BplaConfig cfg) {
        ThreadLocalRandom r = ThreadLocalRandom.current();
        ServerLevel level = (ServerLevel) p.level();
        if (level.getDifficulty() == Difficulty.PEACEFUL) return;
        double angle = bearing + r.nextDouble(-0.5, 0.5);
        double dist = r.nextDouble(cfg.raidSpawnDistanceMin, Math.max(cfg.raidSpawnDistanceMin + 1, cfg.raidSpawnDistanceMax));
        double x = p.getX() + Math.cos(angle) * dist, z = p.getZ() + Math.sin(angle) * dist;
        BlockPos bp = BlockPos.containing(x, p.getY(), z);
        // мало «загружен»: за дальностью симуляции существа стоят на месте — дрон повис бы в небе и держал тревогу до конца её срока
        if (!level.isPositionEntityTicking(bp)) {
            dist = 48;
            x = p.getX() + Math.cos(angle) * dist;
            z = p.getZ() + Math.sin(angle) * dist;
            bp = BlockPos.containing(x, p.getY(), z);
            if (!level.isPositionEntityTicking(bp)) return;
        }
        double y = level.getHeight(Heightmap.Types.MOTION_BLOCKING, bp.getX(), bp.getZ()) + cfg.cruiseHeight;
        DroneEntity d = new DroneEntity(ModEntities.DRONE, level);
        d.setPos(x, y, z);
        d.setHomePlayer(p);
        level.addFreshEntity(d);
    }

    // ================= Уведомления =================

    private static void addAllPlayers(MinecraftServer server) {
        if (bossBar == null) return;
        for (ServerPlayer p : server.getPlayerList().getPlayers()) bossBar.addPlayer(p);
    }

    public static void title(ServerPlayer p, Component title, Component subtitle) {
        ShelterManager.otherTitle(p);
        p.connection.send(new ClientboundSetTitlesAnimationPacket(10, 70, 20));
        p.connection.send(new ClientboundSetSubtitleTextPacket(subtitle));
        p.connection.send(new ClientboundSetTitleTextPacket(title));
    }

    /** Звук «привязан» к игроку: сирена слышна, куда бы он ни бежал. */
    public static void sound(ServerPlayer p, SoundEvent s) {
        p.connection.send(new net.minecraft.network.protocol.game.ClientboundSoundEntityPacket(
                net.minecraft.core.registries.BuiltInRegistries.SOUND_EVENT.wrapAsHolder(s), SoundSource.MASTER, p, 1.0f, 1.0f,
                ThreadLocalRandom.current().nextLong()));
    }

    /** Оборвать звук у игрока (сирена при отбое не должна доигрывать). */
    public static void stopSound(ServerPlayer p, SoundEvent s) {
        p.connection.send(new net.minecraft.network.protocol.game.ClientboundStopSoundPacket(s.location(), SoundSource.MASTER));
    }

    /** Отбой: глушим все сирены у всех игроков. */
    public static void stopSirens(MinecraftServer server) {
        for (ServerPlayer p : server.getPlayerList().getPlayers()) {
            stopSound(p, ModSounds.ALERT_SIREN);
            stopSound(p, ModSounds.BALLISTIC_SIREN);
        }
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
