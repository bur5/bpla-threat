package com.bpla.threat.concert;

import com.bpla.threat.Achievements;
import com.bpla.threat.BplaConfig;
import com.bpla.threat.BplaThreat;
import com.bpla.threat.ModDiscs;
import com.bpla.threat.ModEntities;
import com.bpla.threat.entity.BusEntity;
import com.bpla.threat.entity.PerformerEntity;
import com.bpla.threat.entity.ProtesterEntity;
import com.bpla.threat.shelter.ShelterEvacuation;
import com.bpla.threat.tcc.BusRoute;
import com.bpla.threat.tcc.CampWorld;
import com.bpla.threat.tcc.TccRaids;
import net.minecraft.ChatFormatting;
import net.minecraft.core.BlockPos;
import net.minecraft.core.particles.DustParticleOptions;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.network.chat.Component;
import net.minecraft.network.protocol.game.ClientboundSetActionBarTextPacket;
import net.minecraft.network.protocol.game.ClientboundSoundPacket;
import net.minecraft.network.protocol.game.ClientboundStopSoundPacket;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerBossEvent;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.sounds.SoundSource;
import net.minecraft.util.Mth;
import net.minecraft.world.BossEvent;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.ai.memory.MemoryModuleType;
import net.minecraft.world.entity.ai.memory.WalkTarget;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.entity.npc.villager.Villager;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;

/**
 * Гастрольный концерт: дива (собственный образ, см. tools/gen_performers.py) и 4 танцора.
 * Откуда берётся: после победы над облавой ТЦК (шанс), вечером на сцене Майдана (раз в N дней, если игрок рядом),
 * редкая встреча в мире (фургон заезжает к игроку), команда /bpla concert.
 * Ход: фургон приезжает (или артисты выходят на сцену) → расстановка → сет-лист из 2–3 номеров под треки (танцы в такт,
 * свет, конфетти, искры, зрители смотрят и подпрыгивают), между номерами поклон и пауза; много зрителей — ещё один
 * номер на бис → финал с подарками → уезжают.
 * Тревога посреди концерта: музыка обрывается, дива уводит публику в ближайшее укрытие ({@link Refuge}) и поёт прерванный
 * номер там; укрытия рядом нет — артисты пережидают и продолжают после отбоя.
 */
public final class Concert {
    private Concert() {
    }

    public enum Phase {ARRIVING, SETUP, SHOW, BREAK, EVACUATE, PAUSE, FINALE, LEAVING}

    /** Пауза между номерами, тиков. */
    private static final int BREAK_TICKS = 110;

    /**
     * Имя дивы — одна строка перевода во всех трёх языках (assets/bpla_threat/lang/*.json, ключ ниже).
     * Чтобы переименовать диву, достаточно поменять значение этого ключа в uk_ua/ru_ru/en_us — код трогать не нужно.
     */
    public static final String DIVA_NAME_KEY = "bpla.concert.name.0";

    public static Component divaName() {
        return Component.translatable(DIVA_NAME_KEY);
    }

    static final class Show {
        long id;
        ServerLevel level;
        String reason;
        boolean van;
        UUID vanId;
        List<Vec3> route;
        Vec3 stage, audienceDir;
        float faceYaw;
        int look;
        UUID diva;
        final List<UUID> dancers = new ArrayList<>();
        Phase phase;
        long phaseStart, showStart;
        final List<ConcertTracks.Track> setlist = new ArrayList<>();
        int number;                                                   // какой номер сет-листа идёт (с нуля)
        boolean encore;                                               // на бис уже звали
        ConcertTracks.Track track;
        int showTicks;
        final Set<UUID> hearing = new HashSet<>();                    // кому отправлена музыка этого номера
        final java.util.Map<UUID, Vec3> guests = new java.util.LinkedHashMap<>();   // жители, которых позвали к сцене, и их места
        boolean startedInAlarm, ignoreAlarm;
        Refuge refuge;                                                // концерт ушёл в укрытие
        Vec3 outside;                                                 // где была сцена до этого
        int led;                                                      // сколько зрителей дива повела за собой
        int move = -1;
        ServerBossEvent bar;
        final List<BlockPos> lights = new ArrayList<>();
        final Set<UUID> seen = new HashSet<>();
        final List<ProtesterEntity> crowd = new ArrayList<>();
    }

    private static Show show;
    private static Object[] pending;                   // {level, pos, at, reason}
    private static long lastMaidanDay = -100, lastRandomDay = -100;

    public static boolean isActive(long id) {
        return show != null && show.id == id;
    }

    public static boolean active() {
        return show != null;
    }

    public static String status() {
        if (show == null) return pending != null ? "Концерт ожидается" : "Концерта нет";
        return String.format("Концерт: %s, фаза %s, номер %d из %d%s, трек %s, зрителей %d, повод %s%s",
                show.stage == null ? "?" : BlockPos.containing(show.stage).toShortString(), show.phase, show.number + 1, show.setlist.size(),
                show.encore ? " (бис)" : "", show.track == null ? "-" : show.track.n(), show.stage == null ? 0 : spectators(show), show.reason,
                show.refuge == null ? "" : ", в укрытии (" + show.refuge.name + ")");
    }

    // ======================================================================
    // Запуск
    // ======================================================================

    /** facing — откуда смотрит публика (null — к ближайшему игроку). */
    public static String start(ServerLevel level, Vec3 at, boolean van, String reason, Vec3 audience) {
        if (show != null) return "already";
        if (ConcertTracks.TRACKS.isEmpty()) return "no tracks";
        if (CampWorld.isCamp(level)) return "camp";
        ThreadLocalRandom rnd = ThreadLocalRandom.current();
        Show s = new Show();
        s.id = level.getGameTime() * 17 + rnd.nextInt(1000) + 1;
        s.level = level;
        s.reason = reason;
        s.look = 0;                                                     // один образ дивы (присланный скин)
        planSetlist(s);
        s.startedInAlarm = com.bpla.threat.ShelterManager.anyAlert() || ShelterEvacuation.drillNear(level, at, ALARM_NEAR);
        s.bar = new ServerBossEvent(UUID.randomUUID(), Component.translatable("bpla.concert.bar.arriving", divaName()),
                BossEvent.BossBarColor.PINK, BossEvent.BossBarOverlay.PROGRESS);
        if (van) {
            List<Vec3> route = BusRoute.plan(level, at);
            if (route != null) {
                s.van = true;
                s.route = route;
                BusEntity bus = new BusEntity(ModEntities.BUS, level);
                bus.setVariant(BusEntity.VARIANT_TOUR);
                bus.concertId = s.id;
                Vec3 p0 = route.get(0);
                bus.setPos(p0.x, p0.y, p0.z);
                bus.drive(route, 0.3);
                level.addFreshEntity(bus);
                s.vanId = bus.getUUID();
                s.phase = Phase.ARRIVING;
                s.phaseStart = level.getGameTime();
                show = s;
                announce(s, Component.translatable("bpla.concert.arriving", divaName()));
                BplaThreat.LOG.info("[CONCERT] van coming to {} ({}), look {}", BlockPos.containing(at).toShortString(), reason, s.look);
                return "ok";
            }
        }
        // выход прямо на сцену (Майдан, команда, или фургону не проехать)
        Vec3 dir = audience == null ? null : new Vec3(audience.x - at.x, 0, audience.z - at.z);
        if (dir == null || dir.lengthSqr() < 1e-3) {
            ServerPlayer p = nearest(level, at, 64);
            dir = p == null ? new Vec3(0, 0, 1) : new Vec3(p.getX() - at.x, 0, p.getZ() - at.z);
            if (dir.lengthSqr() < 1e-3) dir = new Vec3(0, 0, 1);
        }
        show = s;
        layout(s, at, dir.normalize());
        spawnTroupe(s, at, true);
        setPhase(s, Phase.SETUP);
        announce(s, Component.translatable("bpla.concert.onstage", divaName()));
        BplaThreat.LOG.info("[CONCERT] on stage at {} ({}), look {}", BlockPos.containing(at).toShortString(), reason, s.look);
        return "ok";
    }

    /** Сет-лист: от concertSongsMin до concertSongsMax номеров, один и тот же трек не звучит дважды подряд. */
    private static void planSetlist(Show s) {
        BplaConfig c = BplaConfig.get();
        int lo = Mth.clamp(c.concertSongsMin, 1, 12), hi = Mth.clamp(c.concertSongsMax, lo, 12);
        int n = ConcertTracks.TRACKS.size() < 2 ? 1 : ThreadLocalRandom.current().nextInt(lo, hi + 1);   // единственный трек по кругу не крутим
        while (s.setlist.size() < n) s.setlist.add(nextTrack(s));
        s.track = s.setlist.get(0);
    }

    /** Трек, который в этом концерте звучал реже других (и не только что). */
    private static ConcertTracks.Track nextTrack(Show s) {
        List<ConcertTracks.Track> all = new ArrayList<>(ConcertTracks.TRACKS);
        java.util.Collections.shuffle(all);
        ConcertTracks.Track last = s.setlist.isEmpty() ? null : s.setlist.get(s.setlist.size() - 1);
        if (all.size() > 1) all.remove(last);
        all.sort(java.util.Comparator.comparingInt(t -> java.util.Collections.frequency(s.setlist, t)));
        return all.get(0);
    }

    /** После победы над облавой — с шансом через 30 секунд в ту же деревню приедет концерт. */
    public static void onRaidVictory(ServerLevel level, Vec3 center) {
        BplaConfig c = BplaConfig.get();
        if (!c.concertEnabled || show != null || pending != null) return;
        if (ThreadLocalRandom.current().nextDouble() >= c.concertAfterVictoryChance) return;
        pending = new Object[]{level, center, level.getGameTime() + 600, "victory"};
        BplaThreat.LOG.info("[CONCERT] scheduled after raid victory");
    }

    /** Фургон доехал: в начале — артисты выходят и строятся у правого борта; в конце — исчезает. */
    public static void onVanArrived(ServerLevel level, BusEntity bus) {
        Show s = show;
        if (s == null || !bus.getUUID().equals(s.vanId)) return;
        if (s.phase == Phase.ARRIVING) {
            Vec3 f = bus.forward();
            Vec3 right = new Vec3(-f.z, 0, f.x);
            Vec3 stage = bus.position().add(right.scale(4.5)).add(f.scale(-0.6));
            layout(s, stage, right);
            spawnTroupe(s, bus.door(), false);
            setPhase(s, Phase.SETUP);
            level.playSound(null, bus.getX(), bus.getY(), bus.getZ(), SoundEvents.NOTE_BLOCK_CHIME.value(), SoundSource.RECORDS, 2f, 1.2f);
            BplaThreat.LOG.info("[CONCERT] van parked, troupe out");
        } else if (s.phase == Phase.LEAVING) {
            bus.discard();
            finish("left");
        }
    }

    private static void layout(Show s, Vec3 stage, Vec3 audienceDir) {
        s.stage = stage;
        s.audienceDir = audienceDir;
        s.faceYaw = (float) (Mth.atan2(audienceDir.z, audienceDir.x) * Mth.RAD_TO_DEG) - 90f;
    }

    /** Места: дива впереди по центру, танцоры полукругом за ней (по двое с каждой стороны). */
    private static Vec3 spotFor(Show s, int idx) {
        Vec3 side = new Vec3(-s.audienceDir.z, 0, s.audienceDir.x);
        Vec3 p = idx < 0 ? s.stage : s.stage.add(s.audienceDir.scale(-1.6 + (idx % 2 == 0 ? 0.0 : 0.4)))
                .add(side.scale(idx == 0 ? -2.0 : idx == 1 ? 2.0 : idx == 2 ? -3.8 : 3.8));
        return ground(s.level, p, s.stage.y);
    }

    private static Vec3 ground(ServerLevel level, Vec3 p, double nearY) {
        int x = Mth.floor(p.x), z = Mth.floor(p.z);
        int y = Mth.floor(nearY);
        // ищем пол рядом с высотой сцены (на Майдане над сценой может быть навес)
        for (int dy = 0; dy <= 4; dy++) {
            for (int sgn : new int[]{1, -1}) {
                int yy = y + sgn * dy;
                BlockPos b = new BlockPos(x, yy, z);
                if (level.getBlockState(b).isAir() && level.getBlockState(b.above()).isAir() && !level.getBlockState(b.below()).isAir())
                    return new Vec3(x + 0.5, yy, z + 0.5);
            }
        }
        return new Vec3(x + 0.5, level.getHeight(Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, x, z), z + 0.5);
    }

    private static void spawnTroupe(Show s, Vec3 at, boolean appear) {
        ServerLevel level = s.level;
        for (int i = -1; i < 4; i++) {
            PerformerEntity p = new PerformerEntity(ModEntities.PERFORMER, level);
            p.setup(i < 0 ? PerformerEntity.DIVA : PerformerEntity.DANCER, s.look, Math.max(0, i));
            p.concertId = s.id;
            p.spot = spotFor(s, i);
            p.faceYaw = s.faceYaw;
            Vec3 from = appear ? p.spot : ground(level, at.add(ThreadLocalRandom.current().nextDouble(-0.5, 0.5), 0, ThreadLocalRandom.current().nextDouble(-0.5, 0.5)), at.y);
            p.snapTo(from.x, from.y, from.z, s.faceYaw, 0f);
            level.addFreshEntity(p);
            if (appear) level.sendParticles(ParticleTypes.END_ROD, from.x, from.y + 1, from.z, 20, 0.4, 0.8, 0.4, 0.04);
            if (i < 0) s.diva = p.getUUID();
            else s.dancers.add(p.getUUID());
        }
        if (appear) level.playSound(null, s.stage.x, s.stage.y, s.stage.z, SoundEvents.FIREWORK_ROCKET_LARGE_BLAST, SoundSource.RECORDS, 2f, 1f);
    }

    private static List<PerformerEntity> troupe(Show s) {
        List<PerformerEntity> out = new ArrayList<>();
        if (s.level.getEntity(s.diva) instanceof PerformerEntity d && d.isAlive()) out.add(d);
        for (UUID u : s.dancers) if (s.level.getEntity(u) instanceof PerformerEntity d && d.isAlive()) out.add(d);
        return out;
    }

    private static PerformerEntity diva(Show s) {
        return s.level.getEntity(s.diva) instanceof PerformerEntity d && d.isAlive() ? d : null;
    }

    private static void setPhase(Show s, Phase p) {
        s.phase = p;
        s.phaseStart = s.level.getGameTime();
    }

    // ======================================================================
    // Ход концерта
    // ======================================================================

    public static void tick(MinecraftServer server) {
        if (show == null) {
            if (pending != null && pending[0] instanceof ServerLevel pl && pl.getGameTime() >= (Long) pending[2]) {
                if (com.bpla.threat.ShelterManager.anyAlert()) {             // едут не под тревогу, а после отбоя
                    pending[2] = pl.getGameTime() + 200;
                    return;
                }
                Object[] pd = pending;
                pending = null;
                start(pl, (Vec3) pd[1], true, (String) pd[3], null);
            }
            if (server.getTickCount() % 200 == 0) maybeStartNatural(server);
            return;
        }
        Show s = show;
        ServerLevel level = s.level;
        long now = level.getGameTime();
        long t = now - s.phaseStart;
        if (server.getTickCount() % 20 == 0) updateBar(s);
        if ((s.phase == Phase.SETUP || s.phase == Phase.SHOW || s.phase == Phase.BREAK) && s.refuge == null && !s.ignoreAlarm && alarm(s)) {
            interrupt(s);
            return;
        }
        switch (s.phase) {
            case ARRIVING -> {
                if (!(level.getEntity(s.vanId) instanceof BusEntity) || t > 20 * 90) stop("van lost");
            }
            case SETUP -> {
                List<PerformerEntity> tr = troupe(s);
                boolean ready = !tr.isEmpty();
                for (PerformerEntity p : tr) if (p.spot != null && p.position().distanceToSqr(p.spot.x, p.getY(), p.spot.z) > 1.0) ready = false;
                if (ready && t > 40 || t > 20 * 12) beginShow(s);
            }
            case SHOW -> tickShow(s, now);
            case BREAK -> tickBreak(s, t);
            case EVACUATE -> tickEvacuate(s, t);
            case PAUSE -> tickPause(s, t);
            case FINALE -> {
                if (t == 1) finale(s);
                if (t % 8 == 0 && t < 60) sparks(s, 3);
                if (t == 70) rest(s);
                // допели, а тревога ещё идёт — наверх рано: ждём отбоя вместе с публикой
                boolean wait = s.refuge != null && alarm(s) && t < 20 * 600;
                if (wait && t % 400 == 200) say(s, "bpla.say.diva_wait.", 2);
                if (t > 100 && !wait) beginLeaving(s);
            }
            case LEAVING -> {
                if (s.van) {
                    BusEntity bus = level.getEntity(s.vanId) instanceof BusEntity b ? b : null;
                    if (bus == null) {
                        finish("van gone");
                        return;
                    }
                    if (bus.arrived()) {
                        // ждём, пока все сядут в фургон (из укрытия — сначала наверх), потом уезжаем по маршруту обратно
                        List<PerformerEntity> tr = troupe(s);
                        for (PerformerEntity p : tr) {
                            p.spot = s.refuge == null ? bus.door() : s.refuge.wayOut(p, bus.door());
                            if (p.position().distanceToSqr(bus.door()) < 2.2 * 2.2 || t > 20 * (s.refuge == null ? 15 : 60)) p.discard();
                        }
                        if (troupe(s).isEmpty()) {
                            List<Vec3> back = new ArrayList<>();
                            back.add(bus.position());
                            for (int i = s.route.size() - 1; i >= 0; i--) back.add(s.route.get(i));
                            bus.drive(back, 0.36);
                            BplaThreat.LOG.info("[CONCERT] van leaving");
                        }
                    }
                    if (t > 20 * (s.refuge == null ? 80 : 125)) finish("timeout");
                } else {
                    if (t == 30) for (PerformerEntity p : troupe(s)) {
                        level.sendParticles(ParticleTypes.END_ROD, p.getX(), p.getY() + 1, p.getZ(), 16, 0.3, 0.8, 0.3, 0.05);
                        p.discard();
                    }
                    if (t > 40) finish("bowed");
                }
            }
        }
    }

    /** Начать номер сет-листа (s.number): танцы, музыка, свет. */
    private static void beginShow(Show s) {
        setPhase(s, Phase.SHOW);
        s.track = s.setlist.get(s.number);
        s.showStart = s.level.getGameTime();
        s.showTicks = s.track.seconds() * 20;
        s.move = -1;
        for (PerformerEntity p : troupe(s)) {
            p.spot = null;
            p.getNavigation().stop();
            p.faceYaw = s.faceYaw;
            p.setDancing(true);
            p.setBeat(s.showStart, s.track.bpm());
        }
        // Музыка: каждому игроку рядом — позиционный звук у сцены (слышно метров на 60–70). Начать звук с середины Minecraft
        // не умеет, поэтому подошедшие позже услышат следующий номер. Из-под земли слышно хуже.
        s.hearing.clear();
        long seed = ThreadLocalRandom.current().nextLong();
        double range = s.refuge == null ? 96 : 40;
        for (ServerPlayer p : s.level.players()) {
            if (p.position().distanceToSqr(s.stage) > range * range) continue;
            p.connection.send(new ClientboundSoundPacket(BuiltInRegistries.SOUND_EVENT.wrapAsHolder(s.track.sound()), SoundSource.RECORDS,
                    s.stage.x, s.stage.y + 2, s.stage.z, s.refuge == null ? 4.5f : 2.0f, 1f, seed));
            s.hearing.add(p.getUUID());
        }
        PerformerEntity d = diva(s);
        // ночью — подсветка сцены (в укрытии свет свой)
        if (s.refuge == null && s.lights.isEmpty() && !s.level.isBrightOutside()) {
            Vec3 side = new Vec3(-s.audienceDir.z, 0, s.audienceDir.x);
            for (double k : new double[]{-3, 0, 3}) {
                BlockPos b = BlockPos.containing(s.stage.add(side.scale(k)).add(s.audienceDir.scale(1.5)).add(0, 2.5, 0));
                if (s.level.getBlockState(b).isAir()) {
                    s.level.setBlock(b, Blocks.LIGHT.defaultBlockState().setValue(net.minecraft.world.level.block.LightBlock.LEVEL, 15), 3);
                    s.lights.add(b);
                }
            }
            if (d != null) d.stageLights = s.lights.stream().flatMapToInt(b -> java.util.stream.IntStream.of(b.getX(), b.getY(), b.getZ())).toArray();
        }
        if (s.refuge != null) say(s, "bpla.say.diva_shelter.", 2);
        else if (s.number == 0) say(s, "bpla.say.diva_hello.", 2);
        crowdUp(s);
        callVillagers(s);
        BplaThreat.LOG.info("[CONCERT] number {}/{}{} starts{}: track {} ({} s, {} bpm), music for {} players", s.number + 1, s.setlist.size(),
                s.encore ? " (encore)" : "", s.refuge == null ? "" : " in shelter " + s.refuge.name, s.track.n(), s.track.seconds(), s.track.bpm(), s.hearing.size());
    }

    private static void say(Show s, String key, int variants) {
        PerformerEntity d = diva(s);
        if (d != null) d.say(Component.translatable(key + (1 + ThreadLocalRandom.current().nextInt(variants))));
    }

    private static void tickShow(Show s, long now) {
        ServerLevel level = s.level;
        long t = now - s.showStart;
        double tpb = s.track.ticksPerBeat();
        int beat = (int) Math.floor(t / tpb);
        boolean onBeat = Math.floor((t - 1) / tpb) != beat;
        ThreadLocalRandom rnd = ThreadLocalRandom.current();
        // смена движения каждые 4 такта (16 долей), у всех сразу
        int move = (beat / 16) % 4;
        if (beat >= 8 && beat / 16 == 0) move = 0;
        if (move != s.move) {
            s.move = move;
            for (PerformerEntity p : troupe(s)) p.setMove(move);
        }
        List<PerformerEntity> tr = troupe(s);
        double frac = (t % tpb) / tpb;
        for (PerformerEntity p : tr) {
            float yaw = s.faceYaw;
            if (p.role() == PerformerEntity.DANCER) {
                if (move == 2 && onBeat && beat % 2 == 0 && p.onGround()) p.setDeltaMovement(0, s.refuge == null ? 0.42 : 0.3, 0);   // прыжки (под потолком — ниже)
                if (move == 3 && beat % 8 == 7) yaw += (float) (360 * frac) * (p.index() % 2 == 0 ? 1 : -1); // пируэт
            } else if (onBeat && beat % 32 == 31 && p.onGround()) {
                p.setDeltaMovement(0, 0.3, 0);
            }
            p.faceYaw = yaw;
        }
        PerformerEntity d = diva(s);
        // эффекты
        if (d != null && t % 6 == 0) level.sendParticles(ParticleTypes.NOTE, d.getX(), d.getY() + 2.4, d.getZ(), 1, 0.4, 0.2, 0.4, 1.0);
        if (onBeat && beat % 2 == 0) confetti(s, 10);
        if (onBeat && beat % 16 == 15) sparks(s, 2);
        if (d != null && onBeat && beat % 24 == 12) d.say(Component.translatable("bpla.say.diva." + (1 + rnd.nextInt(6))));
        if (t % 10 == 0) audience(s, onBeat);
        if (t % 40 == 0) crowdUp(s);
        if (t % 10 == 5) callVillagers(s);
        if (t % 40 == 20) tellLate(s, t);
        if (t >= s.showTicks) endNumber(s, tr);
    }

    /** Номер кончился: поклон и дальше — следующий по сет-листу, на бис или финал. */
    private static void endNumber(Show s, List<PerformerEntity> tr) {
        BplaConfig c = BplaConfig.get();
        int people = spectators(s);
        boolean alarm = alarm(s);
        BplaThreat.LOG.info("[CONCERT] number {}/{} finished{}, spectators {}{}", s.number + 1, s.setlist.size(), s.refuge == null ? "" : " in shelter",
                people, alarm ? ", alarm" : "");
        for (PerformerEntity p : tr) p.setMove(4);                    // поклон
        boolean more = s.number + 1 < s.setlist.size() && people > 0;    // для пустой площади дальше не поют
        if (s.refuge != null && !alarm) more = false;                  // прерванный номер допели, отбой был — пора наверх
        else if (!more && people >= Math.max(1, c.concertEncoreAudience) && c.concertEncore && !s.encore) {
            s.encore = true;
            s.setlist.add(nextTrack(s));
            more = true;
            announce(s, Component.translatable("bpla.concert.encore", divaName()));
            BplaThreat.LOG.info("[CONCERT] encore: {} spectators", people);
        }
        if (more) s.number++;
        setPhase(s, more ? Phase.BREAK : Phase.FINALE);
    }

    /** Между номерами: поклон, аплодисменты, пара слов — и следующий номер. */
    private static void tickBreak(Show s, long t) {
        if (t % 12 == 6 && t < 50) applause(s);
        if (t == 45) {
            rest(s);
            say(s, s.encore ? "bpla.say.diva_encore." : "bpla.say.diva_next.", 2);
        }
        if (t % 10 == 5) callVillagers(s);
        if (t > BREAK_TICKS) beginShow(s);
    }

    /** Артисты переводят дух: стоят, не танцуют. */
    private static void rest(Show s) {
        for (PerformerEntity p : troupe(s)) {
            p.setDancing(false);
            p.setMove(0);
        }
    }

    private static void applause(Show s) {
        List<Villager> v = villagers(s);
        if (v.isEmpty()) return;
        Villager one = v.get(ThreadLocalRandom.current().nextInt(v.size()));
        one.playSound(SoundEvents.VILLAGER_CELEBRATE, 1f, 0.9f + ThreadLocalRandom.current().nextFloat() * 0.3f);
        s.level.sendParticles(ParticleTypes.HEART, one.getX(), one.getEyeY() + 0.6, one.getZ(), 1, 0.2, 0.1, 0.2, 0);
    }

    /** Кто подошёл посреди номера, музыки не слышит — подскажем, когда следующий. */
    private static void tellLate(Show s, long t) {
        if (s.number + 1 >= s.setlist.size() || alarm(s)) return;
        int left = (int) ((s.showTicks - t + BREAK_TICKS) / 20);
        for (ServerPlayer p : s.level.players())
            if (!s.hearing.contains(p.getUUID()) && p.position().distanceToSqr(s.stage) < 48 * 48)
                p.connection.send(new ClientboundSetActionBarTextPacket(Component.translatable("bpla.concert.next_in", left).withStyle(ChatFormatting.LIGHT_PURPLE)));
    }

    // ======================================================================
    // Зрители
    // ======================================================================

    /** Жители у сцены (в укрытии — те, кто внизу вместе с дивой). */
    private static List<Villager> villagers(Show s) {
        AABB box = s.refuge == null ? new AABB(s.stage, s.stage).inflate(24, 8, 24) : new AABB(s.stage, s.stage).inflate(14, 3, 14);
        return s.level.getEntitiesOfClass(Villager.class, box, v -> v.isAlive() && (s.refuge == null ? !v.isSleeping() : s.refuge.inside(v)));
    }

    /** Сколько людей слушает: игроки, жители и протестующие. */
    private static int spectators(Show s) {
        int n = villagers(s).size();
        for (ServerPlayer p : s.level.players())
            if (p.isAlive() && p.position().distanceToSqr(s.stage) < 64 * 64 && (s.refuge == null || s.refuge.inside(p))) n++;
        for (ProtesterEntity p : s.crowd) if (p.isAlive() && p.position().distanceToSqr(s.stage) < 32 * 32) n++;
        return n;
    }

    /** Место зрителя номер i: ряды по девять человек перед сценой. */
    private static Vec3 seat(Show s, int i) {
        Vec3 side = new Vec3(-s.audienceDir.z, 0, s.audienceDir.x);
        int row = i / 9, col = i % 9 - 4;
        Vec3 spot = s.stage.add(s.audienceDir.scale(5 + row * 2.0)).add(side.scale(col * 2.0 + (row % 2) * 0.8));
        int y = s.level.getHeight(Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, Mth.floor(spot.x), Mth.floor(spot.z));
        return new Vec3(Math.floor(spot.x) + 0.5, y, Math.floor(spot.z) + 0.5);
    }

    /** Жители деревни бросают дела и собираются у сцены (спящих и занятых торговлей не трогаем). */
    private static void callVillagers(Show s) {
        if (s.refuge != null || !BplaConfig.get().concertVillagersCome || alarm(s)) return;
        if (s.guests.size() < 24 && s.level.getGameTime() % 60 < 10) {
            int seat = s.crowd.size() + s.guests.size();
            for (Villager v : s.level.getEntitiesOfClass(Villager.class, new AABB(s.stage, s.stage).inflate(40, 12, 40),
                    v -> v.isAlive() && !v.isSleeping() && !v.isLeashed() && !v.isPassenger() && !v.isTrading() && !s.guests.containsKey(v.getUUID()))) {
                Vec3 at = seat(s, seat++);
                for (int k = 0; k < 6 && Math.abs(at.y - s.stage.y) > 2; k++) at = seat(s, seat++);      // место на крыше дома не годится
                if (Math.abs(at.y - s.stage.y) > 2 || seat > 63) break;
                s.guests.put(v.getUUID(), at);
            }
        }
        for (var it = s.guests.entrySet().iterator(); it.hasNext(); ) {
            var en = it.next();
            if (!(s.level.getEntity(en.getKey()) instanceof Villager v) || !v.isAlive() || v.isSleeping() || v.isLeashed() || v.isPassenger()) {
                it.remove();
                continue;
            }
            boolean there = v.position().distanceToSqr(en.getValue()) < 2 * 2;
            v.getBrain().setMemory(MemoryModuleType.WALK_TARGET, there ? new WalkTarget(v.blockPosition(), 0.5f, 1) : new WalkTarget(en.getValue(), 0.65f, 1));
        }
    }

    private static void releaseVillagers(Show s) {
        for (UUID u : s.guests.keySet())
            if (s.level.getEntity(u) instanceof Villager v) v.getBrain().eraseMemory(MemoryModuleType.WALK_TARGET);
        s.guests.clear();
    }

    // ======================================================================
    // Тревога посреди концерта
    // ======================================================================

    /** Учебная тревога (/bpla shelter drill) тоже считается, если она рядом со сценой. */
    private static final double ALARM_NEAR = 96;

    private static boolean alarm(Show s) {
        return com.bpla.threat.ShelterManager.anyAlert()
                || ShelterEvacuation.drillNear(s.level, s.outside != null ? s.outside : s.stage, ALARM_NEAR);
    }

    /** Сирена: музыка обрывается; рядом есть укрытие — дива ведёт всех туда, нет — концерт встаёт на паузу до отбоя. */
    private static void interrupt(Show s) {
        BplaConfig c = BplaConfig.get();
        Refuge r = c.concertShelterEnabled ? Refuge.find(s.level, s.stage) : null;
        if (!c.concertShelterEnabled || r == null && s.startedInAlarm) {     // выключено, или OP сам начал концерт под сирену — поют как раньше
            s.ignoreAlarm = true;
            return;
        }
        boolean middle = s.phase == Phase.SHOW;
        List<Villager> people = villagers(s);
        silence(s);
        rest(s);
        clearLights(s);
        releaseCrowd(s);
        releaseVillagers(s);
        s.outside = s.stage;
        say(s, r != null ? "bpla.say.diva_alarm." : "bpla.say.diva_pause.", 2);
        if (r == null) {
            announce(s, Component.translatable("bpla.concert.paused", divaName()));
            setPhase(s, Phase.PAUSE);
            BplaThreat.LOG.info("[CONCERT] alarm, number {}/{} {}: no shelter within {} blocks, waiting for the all-clear", s.number + 1, s.setlist.size(),
                    middle ? "interrupted" : "not started", Refuge.REACH);
            return;
        }
        s.refuge = r;
        announce(s, Component.translatable("bpla.concert.to_shelter", divaName()));
        if (r.shelter != null) {
            ShelterEvacuation.concert(r.shelter);
            s.led = ShelterEvacuation.lead(s.level, people, r.shelter);
        }
        // места внутри: дива, потом танцоры, сколько поместится; остальные пережидают в фургоне
        int i = 0;
        for (PerformerEntity p : troupe(s)) {
            p.pace = 1.3;
            p.roadStep = 0;
            if (p.role() == PerformerEntity.DIVA) continue;
            if (i++ >= r.dancers.size()) {
                s.level.sendParticles(ParticleTypes.POOF, p.getX(), p.getY() + 1, p.getZ(), 8, 0.3, 0.5, 0.3, 0.02);
                p.discard();
            }
        }
        setPhase(s, Phase.EVACUATE);
        BplaThreat.LOG.info("[CONCERT] alarm, number {}/{} {}: moving to shelter {} at {}, {} spectators follow", s.number + 1, s.setlist.size(),
                middle ? "interrupted" : "not started", r.name, BlockPos.containing(r.diva).toShortString(), s.led);
    }

    /** Место артиста в укрытии: у дивы своё, у танцоров — по порядку. */
    private static Vec3 refugeSpot(Show s, PerformerEntity p) {
        if (p.role() == PerformerEntity.DIVA) return s.refuge.diva;
        int k = Math.max(0, s.dancers.indexOf(p.getUUID()));
        return s.refuge.dancers.get(Math.min(k, s.refuge.dancers.size() - 1));
    }

    private static void tickEvacuate(Show s, long t) {
        List<PerformerEntity> tr = troupe(s);
        if (tr.isEmpty()) {                                            // артистов выгрузило вместе с чанками: игроки ушли
            if (t > 100) stop("nobody around");
            return;
        }
        if (t % 5 != 0) return;
        if (t % 160 == 80) say(s, "bpla.say.diva_calm.", 2);
        if (t == 40 && s.refuge.shelter != null) s.led = Math.max(s.led, ShelterEvacuation.lead(s.level, nearOutside(s), s.refuge.shelter));   // отставшие
        boolean ready = true;
        for (PerformerEntity p : tr) {
            Vec3 own = refugeSpot(s, p);
            p.faceYaw = (float) (Mth.atan2(s.refuge.dir.z, s.refuge.dir.x) * Mth.RAD_TO_DEG) - 90f;
            p.spot = s.refuge.wayIn(p, own);
            if (p.position().distanceToSqr(own) < 1.0) continue;
            if (t < 20 * 30) {
                ready = false;
                continue;
            }
            // заблудились в чужом дворе — за полминуты не дошли: появляются на месте
            s.level.sendParticles(ParticleTypes.POOF, p.getX(), p.getY() + 1, p.getZ(), 10, 0.3, 0.5, 0.3, 0.02);
            BplaThreat.LOG.info("[CONCERT] performer {} did not reach the shelter in time (stopped at {}, place {}), moved inside",
                    p.role() == PerformerEntity.DIVA ? "diva" : p.index(), p.blockPosition().toShortString(), BlockPos.containing(own).toShortString());
            p.getNavigation().stop();
            p.snapTo(own.x, own.y, own.z, p.faceYaw, 0f);
        }
        int[] people = s.refuge.shelter == null ? new int[2] : ShelterEvacuation.countsAt(s.refuge.shelter);
        boolean gathered = people[1] == 0 || people[0] >= Math.ceil(s.led * 0.7) || t > 20 * 35;      // последних не ждём: спустятся под музыку
        if (!ready || !gathered || t < 60) return;
        layout(s, s.refuge.diva, s.refuge.dir);
        for (PerformerEntity p : tr) p.pace = 0.9;
        BplaThreat.LOG.info("[CONCERT] everyone is in the shelter after {} s: {} villagers inside, {} on the way", t / 20, people[0], people[1]);
        beginShow(s);
    }

    private static List<Villager> nearOutside(Show s) {
        return s.level.getEntitiesOfClass(Villager.class, new AABB(s.outside, s.outside).inflate(24, 8, 24), Villager::isAlive);
    }

    /** Укрытия рядом нет: артисты прячутся (в фургон или за кулисы) и после отбоя начинают прерванный номер заново. */
    private static void tickPause(Show s, long t) {
        BusEntity bus = s.van && s.level.getEntity(s.vanId) instanceof BusEntity b ? b : null;
        for (PerformerEntity p : troupe(s)) {
            p.spot = bus != null ? bus.door() : p.spot;
            if (bus != null ? p.position().distanceToSqr(bus.door()) > 2.2 * 2.2 && t < 20 * 10 : t < 30) continue;
            if (bus == null) s.level.sendParticles(ParticleTypes.END_ROD, p.getX(), p.getY() + 1, p.getZ(), 16, 0.3, 0.8, 0.3, 0.05);
            p.discard();
        }
        if (t > 20 * 600 || s.van && bus == null && t > 100) {
            stop("alarm too long");
            return;
        }
        if (t < 20 * 11 || alarm(s)) return;
        if (!s.level.isLoaded(BlockPos.containing(s.stage))) {
            stop("nobody around");
            return;
        }
        s.dancers.clear();
        spawnTroupe(s, bus != null ? bus.door() : s.stage, bus == null);
        setPhase(s, Phase.SETUP);
        announce(s, Component.translatable("bpla.concert.resumed", divaName()));
        BplaThreat.LOG.info("[CONCERT] all clear, number {}/{} starts again", s.number + 1, s.setlist.size());
    }

    /** Оборвать музыку у всех, кому её включили. */
    private static void silence(Show s) {
        if (s.track == null || s.hearing.isEmpty()) return;
        ClientboundStopSoundPacket stopPkt = new ClientboundStopSoundPacket(s.track.id(), SoundSource.RECORDS);
        for (UUID u : s.hearing) {
            ServerPlayer p = s.level.getServer().getPlayerList().getPlayer(u);
            if (p != null) p.connection.send(stopPkt);
        }
        s.hearing.clear();
    }

    /** Команда /bpla concert next: закончить номер сейчас и перейти к следующему (или к финалу). */
    public static boolean next() {
        Show s = show;
        if (s == null || s.phase != Phase.SHOW) return false;
        silence(s);
        s.showTicks = 0;
        return true;
    }

    /** Финал: залп искр, «Дякую!», подарки зрителям рядом. */
    private static void finale(Show s) {
        ServerLevel level = s.level;
        ThreadLocalRandom rnd = ThreadLocalRandom.current();
        PerformerEntity d = diva(s);
        if (d != null) d.say(Component.translatable("bpla.say.diva_end." + (1 + rnd.nextInt(2))));
        sparks(s, 6);
        int gifts = 0;
        for (ServerPlayer p : level.players()) {
            if (p.position().distanceToSqr(s.stage) > 28 * 28 || p.isSpectator()) continue;
            List<ItemStack> g = new ArrayList<>();
            g.add(new ItemStack(Items.EMERALD, 2 + rnd.nextInt(4)));
            g.add(new ItemStack(rnd.nextBoolean() ? Items.POPPY : rnd.nextBoolean() ? Items.CORNFLOWER : Items.DANDELION, 1 + rnd.nextInt(2)));
            if (rnd.nextDouble() < 0.3) g.add(new ItemStack(Items.CAKE));
            if (rnd.nextDouble() < 0.2 && !ModDiscs.DISCS.isEmpty()) g.add(new ItemStack(ModDiscs.DISCS.get(rnd.nextInt(ModDiscs.DISCS.size()))));
            for (ItemStack st : g) {
                ItemEntity it = new ItemEntity(level, p.getX(), p.getY() + 0.5, p.getZ(), st);
                it.setPickUpDelay(10);
                level.addFreshEntity(it);
            }
            gifts++;
            p.sendSystemMessage(Component.translatable("bpla.concert.gift", divaName()).withStyle(ChatFormatting.LIGHT_PURPLE));
        }
        BplaThreat.LOG.info("[CONCERT] finale, gifts for {} players", gifts);
    }

    private static void beginLeaving(Show s) {
        setPhase(s, Phase.LEAVING);
        clearLights(s);
        releaseCrowd(s);
        releaseVillagers(s);
        ShelterEvacuation.concert(null);                               // публика свободна (во время тревоги жители и так остаются внизу)
        for (PerformerEntity p : troupe(s)) {
            p.setDancing(false);
            p.setMove(0);
            p.pace = 0.9;
            if (s.van && s.refuge == null && s.level.getEntity(s.vanId) instanceof BusEntity bus) p.spot = bus.door();
        }
        s.bar.setName(Component.translatable("bpla.concert.bar.bye", divaName()));
    }

    private static void confetti(Show s, int n) {
        ThreadLocalRandom r = ThreadLocalRandom.current();
        int[] cols = {0xff4fa0, 0xffd23c, 0x4fb4ff, 0x7cff6a, 0xffffff, 0xc070ff};
        for (int i = 0; i < n; i++) {
            double w = s.refuge == null ? 5 : 2.5, h = s.refuge == null ? 3.5 + r.nextDouble(2) : 2.3;
            Vec3 c = s.stage.add(r.nextDouble(-w, w), h, r.nextDouble(-w, w));
            s.level.sendParticles(new DustParticleOptions(cols[r.nextInt(cols.length)], 1.2f), c.x, c.y, c.z, 3, 0.6, 0.3, 0.6, 0);
        }
    }

    private static void sparks(Show s, int bursts) {
        ThreadLocalRandom r = ThreadLocalRandom.current();
        if (s.refuge != null) {                                        // под землёй — без салюта, только искорки над сценой
            s.level.sendParticles(ParticleTypes.END_ROD, s.stage.x, s.stage.y + 2.2, s.stage.z, 6 * bursts, 1.2, 0.2, 1.2, 0.02);
            return;
        }
        for (int i = 0; i < bursts; i++) {
            Vec3 c = s.stage.add(r.nextDouble(-6, 6), 7 + r.nextDouble(4), r.nextDouble(-6, 6));
            s.level.sendParticles(ParticleTypes.FIREWORK, c.x, c.y, c.z, 40, 0.2, 0.2, 0.2, 0.18);
            s.level.playSound(null, c.x, c.y, c.z, r.nextBoolean() ? SoundEvents.FIREWORK_ROCKET_BLAST : SoundEvents.FIREWORK_ROCKET_TWINKLE,
                    SoundSource.RECORDS, 2.5f, 0.9f + r.nextFloat() * 0.3f);
        }
    }

    /** Зрители: жители и протестующие рядом смотрят на диву и подпрыгивают в такт; игроки — достижение. */
    private static void audience(Show s, boolean onBeat) {
        ServerLevel level = s.level;
        ThreadLocalRandom r = ThreadLocalRandom.current();
        PerformerEntity d = diva(s);
        Vec3 look = d != null ? d.position().add(0, 1.6, 0) : s.stage.add(0, 1.6, 0);
        for (Villager v : villagers(s)) {
            v.getLookControl().setLookAt(look.x, look.y, look.z);
            if (onBeat && v.onGround() && r.nextDouble() < 0.12) v.setDeltaMovement(v.getDeltaMovement().add(0, 0.38, 0));
            if (r.nextDouble() < 0.04) level.sendParticles(ParticleTypes.HAPPY_VILLAGER, v.getX(), v.getEyeY() + 0.5, v.getZ(), 2, 0.2, 0.2, 0.2, 0);
        }
        for (ProtesterEntity p : s.crowd) {
            if (!p.isAlive()) continue;
            if (onBeat && p.onGround() && r.nextDouble() < 0.1) p.setDeltaMovement(p.getDeltaMovement().add(0, 0.38, 0));
        }
        for (ServerPlayer p : level.players()) {
            if (p.position().distanceToSqr(s.stage) < 32 * 32 && s.seen.add(p.getUUID())) Achievements.award(p, "concert");
        }
    }

    /** Протестующие рядом (Майдан) собираются рядами перед сценой и смотрят на диву. */
    private static void crowdUp(Show s) {
        if (s.refuge != null || alarm(s)) return;
        ServerLevel level = s.level;
        List<ProtesterEntity> near = level.getEntitiesOfClass(ProtesterEntity.class, new AABB(s.stage, s.stage).inflate(40, 12, 40),
                p -> p.isAlive() && !s.crowd.contains(p) && p.outdoor());
        if (near.isEmpty() && !s.crowd.isEmpty()) return;
        near.sort(java.util.Comparator.comparingDouble(p -> p.position().distanceToSqr(s.stage)));
        Vec3 look = s.stage.add(0, 1.6, 0);
        for (ProtesterEntity p : near) {
            if (s.crowd.size() >= 54) break;
            p.anthemSpot = seat(s, s.crowd.size());
            p.anthemLook = look;
            s.crowd.add(p);
        }
    }

    private static void releaseCrowd(Show s) {
        for (ProtesterEntity p : s.crowd) {
            p.anthemSpot = null;
            p.anthemLook = null;
        }
        s.crowd.clear();
    }

    private static void clearLights(Show s) {
        for (BlockPos b : s.lights) if (s.level.getBlockState(b).is(Blocks.LIGHT)) s.level.setBlock(b, Blocks.AIR.defaultBlockState(), 3);
        s.lights.clear();
        PerformerEntity d = diva(s);
        if (d != null) d.stageLights = new int[0];
    }

    private static void updateBar(Show s) {
        Component name = divaName();
        if (s.phase == Phase.SHOW) {
            Component what = s.encore ? Component.translatable("bpla.concert.bar.encore", name)
                    : s.setlist.size() == 1 ? Component.translatable("bpla.concert.bar", name)
                    : Component.translatable("bpla.concert.bar.number", name, s.number + 1, s.setlist.size());
            s.bar.setName(s.refuge == null ? what : Component.translatable("bpla.concert.bar.shelter", what));
            s.bar.setProgress(Mth.clamp(1f - (s.level.getGameTime() - s.showStart) / (float) Math.max(1, s.showTicks), 0f, 1f));
        } else if (s.phase == Phase.EVACUATE || s.phase == Phase.PAUSE) {
            s.bar.setName(Component.translatable(s.phase == Phase.PAUSE ? "bpla.concert.bar.paused" : "bpla.concert.bar.to_shelter", name));
            s.bar.setProgress(1f);
        }
        // кто вышел с сервера, возродился или ушёл в другое измерение — полоса ему больше не нужна
        for (ServerPlayer p : new ArrayList<>(s.bar.getPlayers())) if (p.hasDisconnected() || p.isRemoved() || p.level() != s.level) s.bar.removePlayer(p);
        Vec3 c = s.stage != null ? s.stage : s.level.getEntity(s.vanId) instanceof BusEntity b ? b.position() : null;
        if (c == null) return;
        for (ServerPlayer p : s.level.players()) {
            if (p.position().distanceToSqr(c) < 64 * 64) s.bar.addPlayer(p);
            else s.bar.removePlayer(p);
        }
    }

    private static void announce(Show s, Component msg) {
        for (ServerPlayer p : s.level.players()) {
            Vec3 c = s.stage != null ? s.stage : p.position();
            if (s.stage == null || p.position().distanceToSqr(c) < 96 * 96)
                p.sendSystemMessage(msg.copy().withStyle(ChatFormatting.LIGHT_PURPLE, ChatFormatting.BOLD));
        }
    }

    private static ServerPlayer nearest(ServerLevel level, Vec3 at, double r) {
        ServerPlayer best = null;
        double bd = r * r;
        for (ServerPlayer p : level.players()) {
            double d = p.position().distanceToSqr(at);
            if (d < bd && !p.isSpectator()) {
                bd = d;
                best = p;
            }
        }
        return best;
    }

    // ======================================================================
    // Естественный запуск: вечер на Майдане, редкая встреча
    // ======================================================================

    private static void maybeStartNatural(MinecraftServer server) {
        BplaConfig c = BplaConfig.get();
        // во время воздушной тревоги или баллистики дива сама не приезжает (вручную /bpla concert — можно)
        if (!c.concertEnabled || TccRaids.anyRaid() || com.bpla.threat.ShelterManager.anyAlert()) return;
        ServerLevel level = server.overworld();
        long day = level.getOverworldClockTime() / 24000L;
        long time = Math.floorMod(level.getOverworldClockTime(), 24000L);
        ThreadLocalRandom rnd = ThreadLocalRandom.current();
        // Майдан: вечером, если игрок рядом со сценой
        if (time >= 11800 && time <= 13200 && day - lastMaidanDay >= c.concertMaidanDays) {
            for (ServerPlayer p : level.players()) {
                if (p.isSpectator()) continue;
                List<ProtesterEntity> pr = level.getEntitiesOfClass(ProtesterEntity.class, p.getBoundingBox().inflate(48, 16, 48), ProtesterEntity::isAlive);
                if (pr.size() < 10) continue;
                BlockPos rally = pr.get(0).rally();
                Vec3 center = rally != null ? Vec3.atCenterOf(rally) : pr.get(0).position();
                Vec3 stage = com.bpla.threat.maidan.MaidanLife.findStage(level, center);
                if (stage == null) continue;
                lastMaidanDay = day;
                start(level, stage, false, "maidan", center);
                return;
            }
        }
        // редкая встреча: раз в сутки бросаем жребий за каждого игрока под открытым небом
        if (day != lastRandomDay && time > 1000 && time < 11000) {
            lastRandomDay = day;
            for (ServerPlayer p : level.players()) {
                if (p.isSpectator() || !level.canSeeSky(p.blockPosition().above())) continue;
                if (rnd.nextDouble() >= c.concertRandomChancePerDay) continue;
                if (!level.getEntitiesOfClass(ProtesterEntity.class, p.getBoundingBox().inflate(64), e -> true).isEmpty()) continue;  // не на Майдане
                Vec3 look = p.getLookAngle();
                Vec3 at = p.position().add(new Vec3(look.x, 0, look.z).normalize().scale(14));
                if (start(level, at, true, "encounter", p.position()).equals("ok")) return;
            }
        }
    }

    // ======================================================================
    // Остановка
    // ======================================================================

    /** Сброс между мирами (одиночная игра: иначе счётчики дней из прошлого мира блокируют концерты в новом). */
    public static void reset() {
        stop("reset");
        lastMaidanDay = -100;
        lastRandomDay = -100;
    }

    public static void stop(String why) {
        Show s = show;
        pending = null;
        if (s == null) return;
        for (PerformerEntity p : troupe(s)) p.discard();
        if (s.level.getEntity(s.vanId) instanceof Entity e) e.discard();
        finish(why);
    }

    private static void finish(String why) {
        Show s = show;
        if (s == null) return;
        show = null;
        clearLights(s);
        releaseCrowd(s);
        releaseVillagers(s);
        ShelterEvacuation.concert(null);
        s.bar.removeAllPlayers();
        silence(s);
        BplaThreat.LOG.info("[CONCERT] finished: {}", why);
    }

    static Level level() {
        return show == null ? null : show.level;
    }
}
