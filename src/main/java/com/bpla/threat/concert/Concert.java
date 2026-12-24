package com.bpla.threat.concert;

import com.bpla.threat.Achievements;
import com.bpla.threat.BplaConfig;
import com.bpla.threat.BplaThreat;
import com.bpla.threat.ModDiscs;
import com.bpla.threat.ModEntities;
import com.bpla.threat.entity.BusEntity;
import com.bpla.threat.entity.PerformerEntity;
import com.bpla.threat.entity.ProtesterEntity;
import com.bpla.threat.tcc.BusRoute;
import com.bpla.threat.tcc.CampWorld;
import com.bpla.threat.tcc.TccRaids;
import net.minecraft.ChatFormatting;
import net.minecraft.core.BlockPos;
import net.minecraft.core.particles.DustParticleOptions;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.network.chat.Component;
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
 * Ход: фургон приезжает (или артисты выходят на сцену) → расстановка → номер под трек (танцы в такт, свет,
 * конфетти, искры, зрители смотрят и подпрыгивают) → финал с подарками → уезжают.
 */
public final class Concert {
    private Concert() {
    }

    public enum Phase {ARRIVING, SETUP, SHOW, FINALE, LEAVING}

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
        ConcertTracks.Track track;
        int showTicks;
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
        return String.format("Концерт: %s, фаза %s, трек %s, повод %s", show.stage == null ? "?" : BlockPos.containing(show.stage).toShortString(),
                show.phase, show.track == null ? "-" : show.track.n(), show.reason);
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
        s.track = ConcertTracks.TRACKS.get(rnd.nextInt(ConcertTracks.TRACKS.size()));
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
            case FINALE -> {
                if (t == 1) finale(s);
                if (t % 8 == 0 && t < 60) sparks(s, 3);
                if (t > 100) beginLeaving(s);
            }
            case LEAVING -> {
                if (s.van) {
                    BusEntity bus = level.getEntity(s.vanId) instanceof BusEntity b ? b : null;
                    if (bus == null) {
                        finish("van gone");
                        return;
                    }
                    if (bus.arrived()) {
                        // ждём, пока все сядут в фургон, потом уезжаем по маршруту обратно
                        List<PerformerEntity> tr = troupe(s);
                        for (PerformerEntity p : tr) {
                            p.spot = bus.door();
                            if (p.position().distanceToSqr(bus.door()) < 2.2 * 2.2 || t > 20 * 15) p.discard();
                        }
                        if (troupe(s).isEmpty()) {
                            List<Vec3> back = new ArrayList<>();
                            back.add(bus.position());
                            for (int i = s.route.size() - 1; i >= 0; i--) back.add(s.route.get(i));
                            bus.drive(back, 0.36);
                            BplaThreat.LOG.info("[CONCERT] van leaving");
                        }
                    }
                    if (t > 20 * 80) finish("timeout");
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

    private static void beginShow(Show s) {
        setPhase(s, Phase.SHOW);
        s.showStart = s.level.getGameTime();
        s.showTicks = s.track.seconds() * 20;
        for (PerformerEntity p : troupe(s)) {
            p.spot = null;
            p.getNavigation().stop();
            p.faceYaw = s.faceYaw;
            p.setDancing(true);
            p.setBeat(s.showStart, s.track.bpm());
        }
        // музыка: каждому игроку рядом — позиционный звук у сцены (слышно метров на 60–70)
        long seed = ThreadLocalRandom.current().nextLong();
        for (ServerPlayer p : s.level.players()) {
            if (p.position().distanceToSqr(s.stage) > 96 * 96) continue;
            p.connection.send(new ClientboundSoundPacket(BuiltInRegistries.SOUND_EVENT.wrapAsHolder(s.track.sound()), SoundSource.RECORDS,
                    s.stage.x, s.stage.y + 2, s.stage.z, 4.5f, 1f, seed));
        }
        // ночью — подсветка сцены
        if (!s.level.isBrightOutside()) {
            Vec3 side = new Vec3(-s.audienceDir.z, 0, s.audienceDir.x);
            for (double k : new double[]{-3, 0, 3}) {
                BlockPos b = BlockPos.containing(s.stage.add(side.scale(k)).add(s.audienceDir.scale(1.5)).add(0, 2.5, 0));
                if (s.level.getBlockState(b).isAir()) {
                    s.level.setBlock(b, Blocks.LIGHT.defaultBlockState().setValue(net.minecraft.world.level.block.LightBlock.LEVEL, 15), 3);
                    s.lights.add(b);
                }
            }
        }
        PerformerEntity d = diva(s);
        if (d != null) d.say(Component.translatable("bpla.say.diva_hello." + (1 + ThreadLocalRandom.current().nextInt(2))));
        crowdUp(s);
        BplaThreat.LOG.info("[CONCERT] show starts: track {} ({} s, {} bpm)", s.track.n(), s.track.seconds(), s.track.bpm());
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
                if (move == 2 && onBeat && beat % 2 == 0 && p.onGround()) p.setDeltaMovement(0, 0.42, 0);        // прыжки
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
        if (t >= s.showTicks) {
            setPhase(s, Phase.FINALE);
            for (PerformerEntity p : tr) p.setMove(4);                // поклон
        }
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
        for (PerformerEntity p : troupe(s)) {
            p.setDancing(false);
            p.setMove(0);
            if (s.van && s.level.getEntity(s.vanId) instanceof BusEntity bus) p.spot = bus.door();
        }
        s.bar.setName(Component.translatable("bpla.concert.bar.bye", divaName()));
    }

    private static void confetti(Show s, int n) {
        ThreadLocalRandom r = ThreadLocalRandom.current();
        int[] cols = {0xff4fa0, 0xffd23c, 0x4fb4ff, 0x7cff6a, 0xffffff, 0xc070ff};
        for (int i = 0; i < n; i++) {
            Vec3 c = s.stage.add(r.nextDouble(-5, 5), 3.5 + r.nextDouble(2), r.nextDouble(-5, 5));
            s.level.sendParticles(new DustParticleOptions(cols[r.nextInt(cols.length)], 1.2f), c.x, c.y, c.z, 3, 0.6, 0.3, 0.6, 0);
        }
    }

    private static void sparks(Show s, int bursts) {
        ThreadLocalRandom r = ThreadLocalRandom.current();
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
        AABB box = new AABB(s.stage, s.stage).inflate(22, 8, 22);
        for (Villager v : level.getEntitiesOfClass(Villager.class, box, Villager::isAlive)) {
            v.getLookControl().setLookAt(look.x, look.y, look.z);
            if (onBeat && v.onGround() && r.nextDouble() < 0.12) v.setDeltaMovement(v.getDeltaMovement().add(0, 0.38, 0));
            if (r.nextDouble() < 0.04) level.sendParticles(ParticleTypes.HAPPY_VILLAGER, v.getX(), v.getEyeY() + 0.5, v.getZ(), 2, 0.2, 0.2, 0.2, 0);
        }
        for (ProtesterEntity p : s.crowd) {
            if (!p.isAlive()) continue;
            if (onBeat && p.onGround() && r.nextDouble() < 0.1) p.setDeltaMovement(p.getDeltaMovement().add(0, 0.38, 0));
        }
        for (ServerPlayer p : level.players()) {
            if (p.position().distanceToSqr(s.stage) < 32 * 32) {
                s.bar.addPlayer(p);
                if (s.seen.add(p.getUUID())) Achievements.award(p, "concert");
            } else s.bar.removePlayer(p);
        }
    }

    /** Протестующие рядом (Майдан) собираются рядами перед сценой и смотрят на диву. */
    private static void crowdUp(Show s) {
        ServerLevel level = s.level;
        List<ProtesterEntity> near = level.getEntitiesOfClass(ProtesterEntity.class, new AABB(s.stage, s.stage).inflate(40, 12, 40),
                p -> p.isAlive() && !s.crowd.contains(p) && p.outdoor());
        if (near.isEmpty() && !s.crowd.isEmpty()) return;
        near.sort(java.util.Comparator.comparingDouble(p -> p.position().distanceToSqr(s.stage)));
        Vec3 side = new Vec3(-s.audienceDir.z, 0, s.audienceDir.x);
        Vec3 look = s.stage.add(0, 1.6, 0);
        for (ProtesterEntity p : near) {
            if (s.crowd.size() >= 54) break;
            int i = s.crowd.size();
            int row = i / 9, col = i % 9 - 4;
            Vec3 spot = s.stage.add(s.audienceDir.scale(5 + row * 2.0)).add(side.scale(col * 2.0 + (row % 2) * 0.8));
            int y = level.getHeight(Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, Mth.floor(spot.x), Mth.floor(spot.z));
            p.anthemSpot = new Vec3(Math.floor(spot.x) + 0.5, y, Math.floor(spot.z) + 0.5);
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
    }

    private static void updateBar(Show s) {
        Component name = divaName();
        if (s.phase == Phase.SHOW) {
            s.bar.setName(Component.translatable("bpla.concert.bar", name));
            s.bar.setProgress(Mth.clamp(1f - (s.level.getGameTime() - s.showStart) / (float) Math.max(1, s.showTicks), 0f, 1f));
        }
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
        s.bar.removeAllPlayers();
        if (s.track != null) {
            ClientboundStopSoundPacket stopPkt = new ClientboundStopSoundPacket(s.track.id(), SoundSource.RECORDS);
            for (ServerPlayer p : s.level.players()) if (s.stage == null || p.position().distanceToSqr(s.stage) < 128 * 128) p.connection.send(stopPkt);
        }
        BplaThreat.LOG.info("[CONCERT] finished: {}", why);
    }

    static Level level() {
        return show == null ? null : show.level;
    }
}
