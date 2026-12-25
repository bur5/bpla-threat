package com.bpla.threat;

import com.bpla.threat.entity.DroneEntity;

import com.bpla.threat.entity.MissileEntity;
import net.minecraft.ChatFormatting;
import net.minecraft.core.BlockPos;
import net.minecraft.network.chat.Component;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerBossEvent;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.util.Mth;
import net.minecraft.world.BossEvent;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.phys.Vec3;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;

/** Угроза баллистики: своя сирена, 20 секунд на укрытие, ракеты падают почти вертикально. */
public final class BallisticManager {
    private BallisticManager() {
    }

    private enum Phase { NONE, WARNING, INCOMING }

    private static Phase phase = Phase.NONE;
    private static int ticksLeft, totalTicks, missilesPending, missilesInFlight, impacts, forcedType = -1;
    private static double bearing;
    private static ServerBossEvent bossBar;
    private static int cooldownTicks;
    /** Кто был рядом с прилётом: проверим через 3 секунды, жив ли. */
    private static final Map<UUID, Integer> SURVIVE_CHECK = new HashMap<>();
    private static final Set<UUID> DIED = new HashSet<>();
    /** Отложенные действия (звук прилёта и запуск ракеты), чтобы взрыв совпал с ударом в записи. */
    private record Task(int at, Runnable run) {
    }

    private static final List<Task> TASKS = new ArrayList<>();

    public static boolean isActive() {
        return phase != Phase.NONE;
    }

    public static void reset() {
        phase = Phase.NONE;
        if (bossBar != null) bossBar.removeAllPlayers();
        bossBar = null;
        SURVIVE_CHECK.clear();
        TASKS.clear();
    }

    public static boolean start(MinecraftServer server, int count) {
        return start(server, count, -1);
    }

    /** @param type -1 — случайные типы по весам, иначе 0 «Искандер», 1 «Кинжал», 2 «Орешник». */
    public static boolean start(MinecraftServer server, int count, int type) {
        if (phase != Phase.NONE) return false;
        forcedType = type;
        BplaConfig cfg = BplaConfig.get();
        ThreadLocalRandom r = ThreadLocalRandom.current();
        if (count <= 0) count = r.nextInt(cfg.ballisticMissilesMin, Math.max(cfg.ballisticMissilesMin, cfg.ballisticMissilesMax) + 1);
        missilesPending = count;
        missilesInFlight = 0;
        impacts = 0;
        bearing = r.nextDouble(Math.PI * 2);
        DIED.clear();
        phase = Phase.WARNING;
        ticksLeft = totalTicks = cfg.ballisticWarningSeconds * 20;

        bossBar = new ServerBossEvent(UUID.randomUUID(),
                Component.translatable("bpla.ballistic.bossbar").withStyle(ChatFormatting.DARK_PURPLE, ChatFormatting.BOLD),
                BossEvent.BossBarColor.PURPLE, BossEvent.BossBarOverlay.PROGRESS);
        for (ServerPlayer p : server.getPlayerList().getPlayers()) {
            bossBar.addPlayer(p);
            ThreatManager.title(p, Component.translatable("bpla.ballistic.title").withStyle(ChatFormatting.DARK_RED, ChatFormatting.BOLD),
                    Component.translatable("bpla.ballistic.subtitle", cfg.ballisticWarningSeconds).withStyle(ChatFormatting.YELLOW));
            ThreatManager.stopSound(p, ModSounds.ALERT_SIREN);
            ThreatManager.sound(p, ModSounds.BALLISTIC_SIREN);
            Achievements.award(p, "root");
        }
        ThreatManager.monitor(server, Component.translatable("bpla.monitor.ballistic", ThreatManager.direction(bearing), cfg.ballisticWarningSeconds)
                .withStyle(ChatFormatting.RED));
        ShelterManager.announced(server);
        BplaStats.global().missiles += count;
        BplaThreat.LOG.info("[BAL] тревога баллистики: {} ракет, сирена отправлена {} игрокам", count, server.getPlayerList().getPlayerCount());
        return true;
    }

    public static void onPlayerDeath(ServerPlayer p) {
        if (phase != Phase.NONE) DIED.add(p.getUUID());
        SURVIVE_CHECK.remove(p.getUUID());
    }

    public static void tick(MinecraftServer server) {
        BplaConfig cfg = BplaConfig.get();
        if (!TASKS.isEmpty()) {
            int now = server.getTickCount();
            List<Task> due = new ArrayList<>();
            TASKS.removeIf(t -> {
                if (t.at() <= now) {
                    due.add(t);
                    return true;
                }
                return false;
            });
            due.forEach(t -> t.run().run());
        }
        // проверка выживших после прилёта
        if (!SURVIVE_CHECK.isEmpty()) {
            SURVIVE_CHECK.replaceAll((k, v) -> v - 1);
            SURVIVE_CHECK.entrySet().removeIf(e -> {
                if (e.getValue() > 0) return false;
                ServerPlayer p = server.getPlayerList().getPlayer(e.getKey());
                if (p != null && p.isAlive() && !DIED.contains(p.getUUID())) {
                    BplaStats.player(p).ballistic++;
                    Achievements.award(p, "ballistic");
                }
                return true;
            });
        }

        switch (phase) {
            case NONE -> {
                if (cooldownTicks > 0) cooldownTicks--;
                else if (cfg.ballisticRandom && server.getPlayerList().getPlayerCount() >= cfg.minPlayersOnline
                        && ThreadLocalRandom.current().nextDouble() < cfg.ballisticPerHour / 72000.0) {
                    start(server, 0);
                }
            }
            case WARNING -> {
                if (bossBar != null) {
                    bossBar.setProgress(Mth.clamp(ticksLeft / (float) totalTicks, 0f, 1f));
                    if (server.getTickCount() % 20 == 0) for (ServerPlayer p : server.getPlayerList().getPlayers()) bossBar.addPlayer(p);
                }
                if (--ticksLeft <= 0) {
                    phase = Phase.INCOMING;
                    launchAll(server, cfg);
                    if (cfg.debug) BplaThreat.LOG.info("[BAL] пуск, ракет в полёте: {}", missilesInFlight);
                    ticksLeft = 20 * 20; // страховка: максимум 20 секунд на полёт
                }
            }
            case INCOMING -> {
                if (missilesInFlight <= 0 || --ticksLeft <= 0) finish(server);
            }
        }
    }

    private static void launchAll(MinecraftServer server, BplaConfig cfg) {
        ThreadLocalRandom r = ThreadLocalRandom.current();
        List<ServerPlayer> targets = new ArrayList<>();
        for (ServerPlayer p : server.getPlayerList().getPlayers()) {
            if (!p.isSpectator() && p.level() == server.overworld()) targets.add(p);
        }
        if (targets.isEmpty()) {
            missilesPending = 0;
            return;
        }
        ServerLevel level = server.overworld();
        int[] byType = new int[3];
        boolean oreshnik = false;
        for (int i = 0; i < missilesPending; i++) {
            ServerPlayer tp = targets.get(r.nextInt(targets.size()));
            Vec3 aim = chooseAim(level, tp, cfg, r);
            int t = forcedType >= 0 ? forcedType : pickType(cfg, r);
            if (forcedType < 0 && t == MissileEntity.ORESHNIK) {
                if (oreshnik) t = MissileEntity.ISKANDER; // не больше одного «Орешника» в случайном залпе
                oreshnik = true;
            }
            byType[t]++;
            // ракеты залпа приходят не одновременно: разброс 0–3 секунды
            int delay = i == 0 ? 0 : r.nextInt(0, 60);
            final int ft = t;
            missilesInFlight++;          // считаем сразу, чтобы отбой не прозвучал раньше последней ракеты залпа
            TASKS.add(new Task(server.getTickCount() + delay, () -> spawnMissile(level, aim, cfg, ft)));
        }
        // названия переводит игра у каждого игрока; раньше их переводил сервер — и на русском клиенте было «Пуски: Iskander ×2»
        net.minecraft.network.chat.MutableComponent types = Component.empty();
        for (int t = 0; t < 3; t++) if (byType[t] > 0) {
            if (!types.getSiblings().isEmpty()) types.append(", ");
            types.append(Component.translatable("bpla.missile." + MissileEntity.NAMES[t])).append(" ×" + byType[t]);
        }
        ThreatManager.monitor(server, Component.translatable("bpla.monitor.ballistic_types", types).withStyle(ChatFormatting.RED));
        missilesPending = 0;
    }

    /**
     * Куда бить: 1) здания в радиусе ballisticBuildingRadius от игрока; 2) сам игрок (точка рядом с ним на поверхности);
     * 3) скопления мобов/животных; 4) просто земля. Засветившееся ПВО — иногда приоритетнее всего.
     */
    private static Vec3 chooseAim(ServerLevel level, ServerPlayer tp, BplaConfig cfg, ThreadLocalRandom r) {
        BlockPos aa = AirDefense.findActiveAirDefense(level, tp.position(), cfg.ballisticBuildingRadius);
        if (aa != null && r.nextDouble() < 0.3) return Vec3.atCenterOf(aa);
        int rad = Math.max(9, cfg.ballisticBuildingRadius);            // меньше 9 — nextDouble(8, rad) падал
        // 1. здания: случайные столбцы, верхний блок — часть постройки
        BlockPos best = null;
        int bestScore = 0;
        for (int i = 0; i < 160; i++) {
            int x = Mth.floor(tp.getX()) + r.nextInt(-rad, rad + 1);
            int z = Mth.floor(tp.getZ()) + r.nextInt(-rad, rad + 1);
            if ((x - tp.getX()) * (x - tp.getX()) + (z - tp.getZ()) * (z - tp.getZ()) > rad * rad) continue;
            if (!level.isLoaded(new BlockPos(x, 0, z))) continue;
            int y = level.getHeight(Heightmap.Types.MOTION_BLOCKING, x, z) - 1;
            BlockPos top = new BlockPos(x, y, z);
            if (!DroneEntity.isBuildingBlock(level, top, level.getBlockState(top))) continue;
            // предпочитаем крупные здания: считаем соседние столбцы-постройки
            int score = 1;
            for (int k = 0; k < 6; k++) {
                int nx = x + r.nextInt(-4, 5), nz = z + r.nextInt(-4, 5);
                BlockPos nt = new BlockPos(nx, level.getHeight(Heightmap.Types.MOTION_BLOCKING, nx, nz) - 1, nz);
                if (DroneEntity.isBuildingBlock(level, nt, level.getBlockState(nt))) score++;
            }
            if (score > bestScore) { bestScore = score; best = top; }
        }
        if (best != null) return Vec3.atCenterOf(best);
        // 2. игрок: точка рядом с ним на поверхности
        if (!tp.isCreative() && !tp.isSpectator()) {
            double a = r.nextDouble(Math.PI * 2), d = r.nextDouble(2, 12);
            double x = tp.getX() + Math.cos(a) * d, z = tp.getZ() + Math.sin(a) * d;
            return new Vec3(x, level.getHeight(Heightmap.Types.MOTION_BLOCKING, Mth.floor(x), Mth.floor(z)), z);
        }
        // 3. скопление мобов/животных: тот, у кого больше всего соседей
        var box = tp.getBoundingBox().inflate(rad, 48, rad);
        java.util.List<net.minecraft.world.entity.Mob> mobs = level.getEntitiesOfClass(net.minecraft.world.entity.Mob.class, box,
                m -> m.isAlive() && !(m instanceof DroneEntity));
        net.minecraft.world.entity.Mob center = null;
        int most = 0;
        for (int i = 0; i < Math.min(mobs.size(), 40); i++) {
            net.minecraft.world.entity.Mob m = mobs.get(r.nextInt(mobs.size()));
            int n = 0;
            for (net.minecraft.world.entity.Mob o : mobs) if (o.distanceToSqr(m) < 64) n++;
            if (n > most) { most = n; center = m; }
        }
        if (center != null) return new Vec3(center.getX(), level.getHeight(Heightmap.Types.MOTION_BLOCKING, center.getBlockX(), center.getBlockZ()), center.getZ());
        // 4. земля
        double a = r.nextDouble(Math.PI * 2), d = r.nextDouble(8, rad);
        double x = tp.getX() + Math.cos(a) * d, z = tp.getZ() + Math.sin(a) * d;
        return new Vec3(x, level.getHeight(Heightmap.Types.MOTION_BLOCKING, Mth.floor(x), Mth.floor(z)), z);
    }

    private static int pickType(BplaConfig cfg, ThreadLocalRandom r) {
        java.util.List<Integer> w = cfg.ballisticTypeWeights;
        int total = 0;
        for (int i = 0; i < 3 && i < w.size(); i++) total += Math.max(0, w.get(i));
        if (total <= 0) return MissileEntity.ISKANDER;
        int x = r.nextInt(total);
        for (int i = 0; i < 3 && i < w.size(); i++) {
            x -= Math.max(0, w.get(i));
            if (x < 0) return i;
        }
        return MissileEntity.ISKANDER;
    }

    /** Записи по типам: индексы в ModSounds.BALLISTIC (3, 7, 10, 4, 1). */
    private static int pickRecording(int type, ThreadLocalRandom r) {
        return switch (type) {
            case MissileEntity.KINZHAL -> 3 + r.nextInt(2);
            case MissileEntity.ISKANDER -> r.nextInt(3);
            default -> r.nextInt(ModSounds.BALLISTIC.length);
        };
    }

    /** Ракета летит быстрее звука: её не слышно до удара. Звук — только после взрыва (см. onImpact). */
    public static void scheduleMissile(MinecraftServer server, ServerLevel level, Vec3 aim, BplaConfig cfg) {
        scheduleMissile(server, level, aim, cfg, MissileEntity.ISKANDER);
    }

    public static void scheduleMissile(MinecraftServer server, ServerLevel level, Vec3 aim, BplaConfig cfg, int type) {
        missilesInFlight++;
        spawnMissile(level, aim, cfg, type);
    }

    private static void spawnMissile(ServerLevel level, Vec3 aim, BplaConfig cfg, int type) {
        double alt = Math.min(level.getMaxY() - 4, aim.y + cfg.missileAltitude);
        // «Кинжал» заходит круче, «Искандер» — с небольшим наклоном
        double back = (alt - aim.y) * (type == MissileEntity.KINZHAL ? 0.06 : 0.14);
        Vec3 from = new Vec3(aim.x + Math.cos(bearing) * back, alt, aim.z + Math.sin(bearing) * back);
        MissileEntity m = new MissileEntity(ModEntities.MISSILE, level);
        m.setMissileType(type);
        m.launch(from, aim, cfg.missileSpeed * MissileEntity.speedFactor(type));
        level.addFreshEntity(m);
    }

    public static void onSplitChild() {
        missilesInFlight++;
    }

    /** «Орешник» разделился: корпус больше не летит, в воздухе — вспышка и хлопок. */
    public static void onSplit(ServerLevel level, Vec3 pos) {
        missilesInFlight = Math.max(0, missilesInFlight - 1);
        MinecraftServer server = level.getServer();
        if (server != null) ThreatManager.monitor(server, Component.translatable("bpla.monitor.oreshnik_split").withStyle(ChatFormatting.DARK_RED));
    }

    /**
     * Звук удара как в реальности: вспышка и воронка — сразу, грохот взрыва доходит до каждого игрока
     * с задержкой по скорости звука (343 блока/с), а следом — рёв полёта, который приходит уже после взрыва.
     */
    private static void impactSound(ServerLevel level, Vec3 pos, int type) {
        BplaConfig cfg = BplaConfig.get();
        ThreadLocalRandom r = ThreadLocalRandom.current();
        int v = pickRecording(type, r);
        int now = level.getServer().getTickCount();
        long seed = r.nextLong();
        float pitch = (type == MissileEntity.KINZHAL ? 1.04f : type == MissileEntity.WARHEAD ? 0.92f : 0.97f) + r.nextFloat() * 0.06f;
        int extra = type == MissileEntity.WARHEAD ? r.nextInt(0, 8) : 0;
        for (ServerPlayer p : level.players()) {
            double d = p.position().distanceTo(pos);
            if (d > cfg.missileSoundRange) continue;
            int delay = (int) Math.round(d / 343.0 * 20.0) + extra;
            // громкость: рядом — оглушает, вдали — глуше (звук ставим между игроком и взрывом, чтобы его было слышно далеко)
            Vec3 at = d < 40 ? pos : p.position().add(pos.subtract(p.position()).normalize().scale(40));
            float vol = (float) Math.max(0.25, 1.0 - d / cfg.missileSoundRange) * 3.0f;
            // оригинальная запись целиком: вспышка и воронка уже случились, звук догоняет
            TASKS.add(new Task(now + delay, () -> sendSound(p, ModSounds.BALLISTIC[v], at, vol, pitch, seed)));
        }
    }

    private static void sendSound(ServerPlayer p, net.minecraft.sounds.SoundEvent s, Vec3 at, float vol, float pitch, long seed) {
        if (p.hasDisconnected()) return;
        p.connection.send(new net.minecraft.network.protocol.game.ClientboundSoundPacket(
                net.minecraft.core.registries.BuiltInRegistries.SOUND_EVENT.wrapAsHolder(s), net.minecraft.sounds.SoundSource.HOSTILE,
                at.x, at.y, at.z, vol, pitch, seed));
    }

    public static void onImpact(ServerLevel level, Vec3 pos, int type) {
        missilesInFlight = Math.max(0, missilesInFlight - 1);
        impactSound(level, pos, type);
        if (BplaConfig.get().debug) BplaThreat.LOG.info("[BAL] прилёт в {}", BlockPos.containing(pos).toShortString());
        impacts++;
        for (ServerPlayer p : level.players()) {
            if (p.position().distanceTo(pos) < 64) SURVIVE_CHECK.put(p.getUUID(), 60);
        }
    }

    public static void onIntercept(ServerLevel level, Vec3 pos) {
        missilesInFlight = Math.max(0, missilesInFlight - 1);
        if (BplaConfig.get().debug) BplaThreat.LOG.info("[BAL] перехват в {}", BlockPos.containing(pos).toShortString());
        MinecraftServer server = level.getServer();
        if (server != null) ThreatManager.monitor(server, Component.translatable("bpla.monitor.missile_down").withStyle(ChatFormatting.GREEN));
    }

    private static void finish(MinecraftServer server) {
        if (BplaConfig.get().debug) BplaThreat.LOG.info("[BAL] завершено, прилётов: {}", impacts);
        phase = Phase.NONE;
        cooldownTicks = BplaConfig.get().randomCooldownSeconds * 20;
        if (bossBar != null) bossBar.removeAllPlayers();
        bossBar = null;
        ThreatManager.monitor(server, Component.translatable("bpla.monitor.ballistic_end", impacts));
        if (!ThreatManager.isAlert()) ThreatManager.stopSirens(server);
        for (ServerPlayer p : server.getPlayerList().getPlayers()) ThreatManager.sound(p, ModSounds.ALERT_CLEAR);
        ThreatManager.broadcast(server, Component.translatable("bpla.ballistic.clear").withStyle(ChatFormatting.GREEN));
    }
}
