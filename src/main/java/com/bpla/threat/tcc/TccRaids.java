package com.bpla.threat.tcc;

import com.bpla.threat.Achievements;
import com.bpla.threat.BplaConfig;
import com.bpla.threat.BplaStats;
import com.bpla.threat.BplaThreat;
import com.bpla.threat.ModDiscs;
import com.bpla.threat.ModEntities;
import com.bpla.threat.ThreatManager;
import com.bpla.threat.entity.BusEntity;
import com.bpla.threat.entity.ProtesterEntity;
import com.bpla.threat.entity.TccEntity;
import net.minecraft.ChatFormatting;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.component.DataComponents;
import net.minecraft.core.particles.DustParticleOptions;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.network.chat.Component;
import net.minecraft.network.protocol.game.ClientboundSetActionBarTextPacket;
import net.minecraft.network.protocol.game.ClientboundSoundPacket;
import net.minecraft.resources.Identifier;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerBossEvent;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.sounds.SoundSource;
import net.minecraft.util.Mth;
import net.minecraft.util.ProblemReporter;
import net.minecraft.world.BossEvent;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.effect.MobEffectInstance;
import net.minecraft.world.effect.MobEffects;
import net.minecraft.world.entity.AgeableMob;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.EntitySpawnReason;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.Leashable;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.entity.ai.memory.MemoryModuleType;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.entity.npc.villager.AbstractVillager;
import net.minecraft.world.entity.npc.villager.Villager;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.item.component.ItemLore;
import net.minecraft.world.level.block.BellBlock;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.level.storage.TagValueInput;
import net.minecraft.world.level.storage.TagValueOutput;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;

/**
 * Облавы ТЦК: в поселение (ванильная деревня, деревни и города из модов — по числу жителей) приезжает бус,
 * из него выходят 5–8 работников ТЦК. Они ловят взрослых жителей, ведут на поводке к бусу,
 * пытаются задержать игрока. Через 5 минут или после 3–4 пойманных уезжают; если всех победить — облава отбита.
 */
public final class TccRaids {
    private TccRaids() {
    }

    public enum Phase {ARRIVING, ACTIVE, RETREAT, LEAVING}

    static final class Raid {
        final long id;
        final ServerLevel level;
        final Vec3 center;
        final List<Vec3> route;
        UUID bus;
        final List<UUID> members = new ArrayList<>();
        int toSpawn, spawned, boarded, quota, taken, spawnTimer;
        Phase phase = Phase.ARRIVING;
        long phaseStart, retreatAt;
        long nextGrabAt;                                   // общий темп облавы: между задержаниями — пауза
        final ServerBossEvent bar;
        final List<TccStore.Taken> villagersTaken = new ArrayList<>();
        final List<UUID> playersInBus = new ArrayList<>();
        final Set<UUID> participants = new HashSet<>();
        final Set<UUID> angryAt = new HashSet<>();
        final Set<UUID> resisters = new HashSet<>();
        final Map<UUID, UUID> claims = new HashMap<>();
        final Map<UUID, Integer> punches = new HashMap<>();
        final Map<UUID, Check> checks = new HashMap<>();             // проверка документов: игрок → кто проверяет
        final Set<UUID> cleared = new HashSet<>();                    // документы в порядке — в эту облаву не трогают
        final Set<UUID> hiders = new HashSet<>();                     // жители, что прячутся по домам
        long lastPlayerNear;
        boolean forced;

        Raid(long id, ServerLevel level, Vec3 center, List<Vec3> route) {
            this.id = id;
            this.level = level;
            this.center = center;
            this.route = route;
            this.bar = new ServerBossEvent(UUID.randomUUID(), Component.translatable("bpla.tcc.bar.arriving"),
                    BossEvent.BossBarColor.RED, BossEvent.BossBarOverlay.NOTCHED_10);
            this.bar.setProgress(1f);
        }
    }

    /** Задержанный игрок: кто ведёт и сколько раз игрок ударил конвоира. */
    static final class Detention {
        final UUID captor;
        final long raidId;
        int hits;
        int ticks;

        Detention(UUID captor, long raidId) {
            this.captor = captor;
            this.raidId = raidId;
        }
    }

    /** Проверка документов: работник подошёл к игроку и требует документы. */
    static final class Check {
        final UUID tcc;
        final long start;

        Check(UUID tcc, long start) {
            this.tcc = tcc;
            this.start = start;
        }
    }

    /** «Облава» патруля, который ловит беглеца из учебки. */
    public static final long PATROL_RAID = -2;

    private static Raid raid;
    private static final Map<UUID, Detention> DETAINED = new HashMap<>();

    // ======================================================================
    // Запросы от сущностей
    // ======================================================================

    /** Жители в бусе текущей облавы (в мире их уже нет) — для сохранения на случай падения сервера. */
    static List<TccStore.Taken> heldVillagers() {
        return raid == null ? List.of() : raid.villagersTaken;
    }

    /** Для автотеста: облава с одним жителем в бусе (null — убрать). */
    static void testHold(ServerLevel level, TccStore.Taken t) {
        raid = level == null ? null : new Raid(1, level, Vec3.atCenterOf(t.home()), List.of());
        if (raid != null) raid.villagersTaken.add(t);
    }

    public static boolean isActive(long id) {
        return raid != null && raid.id == id;
    }

    public static boolean anyRaid() {
        return raid != null;
    }

    private static Raid of(Entity e) {
        return e instanceof TccEntity t && raid != null && t.raidId == raid.id ? raid : null;
    }

    public static boolean raidPhaseActive(TccEntity t) {
        Raid r = of(t);
        return r != null && r.phase == Phase.ACTIVE;
    }

    public static boolean shouldReturn(TccEntity t) {
        Raid r = of(t);
        return r != null && (r.phase == Phase.RETREAT || r.phase == Phase.LEAVING);
    }

    private static BusEntity bus(Raid r) {
        if (r == null || r.bus == null) return null;
        return r.level.getEntity(r.bus) instanceof BusEntity b ? b : null;
    }

    public static Vec3 doorOf(TccEntity t) {
        BusEntity b = bus(of(t));
        return b == null ? null : b.door();
    }

    /** Житель поселения: ванильные жители (кроме странствующего торговца) и типы из конфига. */
    public static boolean isResident(Entity e) {
        if (!(e instanceof Mob m) || !m.isAlive()) return false;
        if (e instanceof AbstractVillager && !(e instanceof Villager)) return false;   // странствующий торговец
        if (e instanceof Villager) return true;
        Identifier id = BuiltInRegistries.ENTITY_TYPE.getKey(e.getType());
        return id != null && BplaConfig.get().tccSettlementEntities.contains(id.toString());
    }

    private static boolean adult(Mob m) {
        return !(m instanceof AgeableMob a) || !a.isBaby();
    }

    public static boolean canHunt(TccEntity t, ServerPlayer p) {
        if (p.isCreative() || p.isSpectator() || DETAINED.containsKey(p.getUUID())) return false;
        Raid r = of(t);
        if (r == null) return TccCamp.canHunt(t, p);
        if (r.phase != Phase.ACTIVE || r.playersInBus.contains(p.getUUID())) return false;
        if (p.position().distanceToSqr(r.center) > 72 * 72) return false;
        return r.angryAt.contains(p.getUUID());               // остальных сначала проверяют (DocCheckGoal)
    }

    // ======================================================================
    // Проверка документов
    // ======================================================================

    private static boolean checkable(Raid r, ServerPlayer p) {
        return !(p.isCreative() || p.isSpectator() || !p.isAlive() || DETAINED.containsKey(p.getUUID()) || r.playersInBus.contains(p.getUUID())
                || r.cleared.contains(p.getUUID()) || r.angryAt.contains(p.getUUID()) || p.position().distanceToSqr(r.center) > 72 * 72);
    }

    /** Кого этот работник пойдёт проверять: ближайший игрок в 20 блоках, которого ещё не проверяет другой. */
    public static ServerPlayer checkCandidate(TccEntity t) {
        Raid r = of(t);
        if (r == null || r.phase != Phase.ACTIVE || !t.huntsPlayers || t.captive != null) return null;
        ServerPlayer best = null;
        double bd = 20 * 20;
        for (ServerPlayer p : r.level.players()) {
            if (!checkable(r, p)) continue;
            Check c = r.checks.get(p.getUUID());
            if (c != null && !c.tcc.equals(t.getUUID())) continue;
            double d = p.distanceToSqr(t);
            if (d < bd) {
                bd = d;
                best = p;
            }
        }
        return best;
    }

    public static boolean checkStillValid(TccEntity t, ServerPlayer p) {
        Raid r = of(t);
        if (r == null || r.phase != Phase.ACTIVE || !checkable(r, p)) return false;
        Check c = r.checks.get(p.getUUID());
        return c == null || c.tcc.equals(t.getUUID());
    }

    public static boolean checking(TccEntity t, ServerPlayer p) {
        Raid r = of(t);
        Check c = r == null ? null : r.checks.get(p.getUUID());
        return c != null && c.tcc.equals(t.getUUID());
    }

    /** Подошёл вплотную: «Документи!». Дальше — tickChecks: стоишь спокойно → решение, побежал → погоня. */
    public static void beginCheck(TccEntity t, ServerPlayer p) {
        Raid r = of(t);
        if (r == null || r.checks.containsKey(p.getUUID())) return;
        r.checks.put(p.getUUID(), new Check(t.getUUID(), r.level.getGameTime()));
        r.participants.add(p.getUUID());
        TccSpeech.say(t, Wanted.isWanted(p.getUUID()) ? "wanted" : "docs", p);
        r.level.playSound(null, t.getX(), t.getY(), t.getZ(), SoundEvents.VILLAGER_NO, SoundSource.HOSTILE, 0.6f, 0.7f);
        BplaThreat.LOG.info("[TCC] document check of {}", p.getName().getString());
    }

    private static void tickChecks(Raid r) {
        if (r.checks.isEmpty()) return;
        long now = r.level.getGameTime();
        Iterator<Map.Entry<UUID, Check>> it = r.checks.entrySet().iterator();
        while (it.hasNext()) {
            Map.Entry<UUID, Check> en = it.next();
            ServerPlayer p = r.level.getServer().getPlayerList().getPlayer(en.getKey());
            Check c = en.getValue();
            if (p == null || p.level() != r.level || !(r.level.getEntity(c.tcc) instanceof TccEntity t) || !t.isAlive()
                    || t.captive != null || DETAINED.containsKey(p.getUUID()) || p.isCreative() || p.isSpectator()) {
                it.remove();
                continue;
            }
            double d = p.distanceTo(t);
            boolean wanted = Wanted.isWanted(p.getUUID());
            if (d > 7.0 || p.isSprinting() && d > 2.8) {                       // побежал — «Стояти!», погоня
                it.remove();
                r.angryAt.add(p.getUUID());
                TccSpeech.say(t, "stop", p);
                t.setTarget(p);
                for (TccEntity o : r.level.getEntitiesOfClass(TccEntity.class, t.getBoundingBox().inflate(24), e -> e.isAlive() && e.raidId == r.id && e.captive == null))
                    if (o.getTarget() == null && (o.huntsPlayers || o.distanceToSqr(p) < 12 * 12)) o.setTarget(p);
                BplaThreat.LOG.info("[TCC] {} ran from the document check", p.getName().getString());
                continue;
            }
            long el = now - c.start;
            if (el % 10 == 0)
                p.connection.send(new ClientboundSetActionBarTextPacket(Component.translatable(wanted ? "bpla.tcc.check.wanted" : "bpla.tcc.check.bar")
                        .withStyle(ChatFormatting.GOLD)));
            if (el >= (wanted ? 40 : 80)) {                                  // решение
                it.remove();
                if (!wanted && ThreadLocalRandom.current().nextDouble() < 0.3) {
                    r.cleared.add(p.getUUID());
                    TccSpeech.say(t, "pass", p);
                    p.connection.send(new ClientboundSetActionBarTextPacket(Component.translatable("bpla.tcc.check.pass").withStyle(ChatFormatting.GREEN)));
                    BplaThreat.LOG.info("[TCC] {} passed the document check", p.getName().getString());
                } else {
                    TccSpeech.say(t, "detain", p);
                    detain(p, t, r.id);
                }
            }
        }
    }

    // ======================================================================
    // Жители: поймать, побить, взять на поводок, отвести
    // ======================================================================

    /** Сколько работников сейчас ведут жителя к бусу. */
    private static int escorting(Raid r) {
        int n = 0;
        for (UUID u : r.members)
            if (r.level.getEntity(u) instanceof TccEntity t && t.isAlive() && t.captive != null && !(r.level.getEntity(t.captive) instanceof Player)) n++;
        return n;
    }

    /** Сколько работников сейчас ловят (уже выбрали жителя). */
    private static int hunting(Raid r) {
        int n = 0;
        for (UUID u : r.claims.values()) if (r.level.getEntity(u) instanceof TccEntity t && t.isAlive() && t.captive == null) n++;
        return n;
    }

    public static Mob pickVillager(ServerLevel level, TccEntity t) {
        Raid r = of(t);
        if (r == null || r.phase != Phase.ACTIVE) return null;
        if (level.getGameTime() < t.nextCapture || level.getGameTime() < r.nextGrabAt) return null;   // передышка
        if (r.taken + escorting(r) + hunting(r) >= r.quota || hunting(r) >= 2) return null;            // норму не превышают, ловят по двое
        Mob best = null;
        double bd = Double.MAX_VALUE;
        for (Mob m : level.getEntitiesOfClass(Mob.class, t.getBoundingBox().inflate(28, 8, 28), TccRaids::isResident)) {
            if (!adult(m) || m.position().distanceToSqr(r.center) > 60 * 60) continue;
            if (m instanceof Leashable l && l.isLeashed()) continue;
            UUID who = r.claims.get(m.getUUID());
            if (who != null && !who.equals(t.getUUID()) && level.getEntity(who) instanceof TccEntity o && o.isAlive()) continue;
            double d = m.distanceToSqr(t);
            if (d < bd) {
                bd = d;
                best = m;
            }
        }
        return best;
    }

    public static void claim(Mob v, TccEntity t) {
        if (raid != null) raid.claims.put(v.getUUID(), t.getUUID());
    }

    public static void unclaim(Mob v, TccEntity t) {
        if (raid != null) raid.claims.remove(v.getUUID(), t.getUUID());
    }

    public static boolean claimedBy(Mob v, TccEntity t) {
        return raid != null && t.getUUID().equals(raid.claims.get(v.getUUID()));
    }

    /** Удар дубинкой: больно, но не до смерти. */
    public static void beat(ServerLevel level, TccEntity t, Mob v) {
        if (v.getHealth() > 8) v.hurtServer(level, level.damageSources().mobAttack(t), 2.0f);
        else level.playSound(null, v.getX(), v.getY(), v.getZ(), SoundEvents.VILLAGER_HURT, SoundSource.NEUTRAL, 1f, 1f);
        v.addEffect(new MobEffectInstance(MobEffects.SLOWNESS, 80, 2, false, true));      // побитый далеко не убежит
        Vec3 push = v.position().subtract(t.position()).normalize().scale(0.25);
        v.push(push.x, 0.1, push.z);
        if (raid != null && raid.resisters.contains(v.getUUID())) punch(level, v, t);
    }

    /** Взять на поводок. Сопротивляющийся может вырваться. */
    public static void grab(ServerLevel level, TccEntity t, Mob v) {
        Raid r = of(t);
        if (r == null || !(v instanceof Leashable leash)) return;
        ThreadLocalRandom rnd = ThreadLocalRandom.current();
        if (r.resisters.contains(v.getUUID()) && rnd.nextDouble() < 0.35) {
            punch(level, v, t);
            Vec3 k = t.position().subtract(v.position()).normalize();
            t.push(-k.x * 0.6, 0.15, -k.z * 0.6);
            level.sendParticles(ParticleTypes.ANGRY_VILLAGER, v.getX(), v.getEyeY() + 0.3, v.getZ(), 3, 0.3, 0.2, 0.3, 0);
            return;
        }
        leash.setLeashedTo(t, true);
        t.captive = v.getUUID();
        TccSpeech.say(t, "grab");
        r.nextGrabAt = level.getGameTime() + 240 + rnd.nextInt(240);           // следующий — не раньше чем через 12–24 сек.
        level.playSound(null, v.getX(), v.getY(), v.getZ(), SoundEvents.LEAD_TIED, SoundSource.NEUTRAL, 1f, 0.9f);
        if (v instanceof Villager vil) vil.getBrain().eraseMemory(MemoryModuleType.HEARD_BELL_TIME);
    }

    /** Житель даёт сдачи. Работник отвечает дубинкой; после нескольких ударов житель сдаётся. */
    private static void punch(ServerLevel level, Mob v, TccEntity t) {
        Swing.main(v);
        TccSpeech.say(t, "resist");
        v.getLookControl().setLookAt(t, 30f, 30f);
        t.hurtServer(level, level.damageSources().mobAttack(v), 0.8f + ThreadLocalRandom.current().nextFloat() * 0.7f);
        level.sendParticles(ParticleTypes.ANGRY_VILLAGER, v.getX(), v.getEyeY() + 0.3, v.getZ(), 1, 0.2, 0.1, 0.2, 0);
        Raid r = raid;
        if (r == null) return;
        int n = r.punches.merge(v.getUUID(), 1, Integer::sum);
        if (t.isAlive() && ThreadLocalRandom.current().nextInt(2) == 0) {                 // ответный удар
            Swing.main(t);
            if (v.getHealth() > 8) v.hurtServer(level, level.damageSources().mobAttack(t), 2.0f);
        }
        if (n >= 6) r.resisters.remove(v.getUUID());                                    // выдохся
    }

    public static boolean stillCaptive(ServerLevel level, TccEntity t, Entity c) {
        if (c instanceof ServerPlayer p) {
            Detention d = DETAINED.get(p.getUUID());
            return d != null && d.captor.equals(t.getUUID());
        }
        return c instanceof Leashable l && l.isLeashed() && l.getLeashHolder() == t;
    }

    /** Довели до двери буса. */
    public static void deliver(ServerLevel level, TccEntity t, Entity c) {
        Raid r = of(t);
        BusEntity bus = bus(r);
        if (r == null || bus == null) return;
        level.playSound(null, bus.getX(), bus.getY(), bus.getZ(), SoundEvents.PISTON_CONTRACT, SoundSource.NEUTRAL, 0.8f, 1.3f);
        if (c instanceof ServerPlayer p) {
            DETAINED.remove(p.getUUID());
            putInBus(r, bus, p);
            r.taken++;
            r.retreatAt = level.getGameTime() + 300;          // главная «добыча» — через 15 сек. уезжают
            Achievements.award(p, "tcc_bus");
            BplaStats.player(p).tccCaught++;
            ThreatManager.title(p, Component.translatable("bpla.tcc.bus.title").withStyle(ChatFormatting.RED),
                    Component.translatable("bpla.tcc.bus.sub"));
            BplaThreat.LOG.info("[TCC] player {} put into the bus", p.getName().getString());
        } else if (c instanceof Mob v) {
            t.nextCapture = level.getGameTime() + 500 + ThreadLocalRandom.current().nextInt(600);
            if (v instanceof Leashable l) l.removeLeash();
            CompoundTag tag = saveEntity(level, v);
            if (tag == null) return;                           // не записался (существо из мода) — отпускаем, а не стираем
            r.villagersTaken.add(new TccStore.Taken(level.dimension().identifier().toString(), tag, v.blockPosition(), 0));
            v.discard();
            TccStore.markDirty();
            r.taken++;
            r.claims.remove(v.getUUID());
            broadcast(r, Component.translatable("bpla.tcc.taken", r.taken, r.quota).withStyle(ChatFormatting.GOLD), 96);
            BplaThreat.LOG.info("[TCC] villager taken {}/{}", r.taken, r.quota);
            if (r.taken >= r.quota) r.retreatAt = level.getGameTime() + 100;
        }
        updateBar(r);
    }

    /** Работник сел в бус (конец облавы). */
    public static void board(ServerLevel level, TccEntity t) {
        Raid r = of(t);
        if (r == null) return;
        r.boarded++;
        t.discard();
    }

    public static void releaseCaptiveOf(ServerLevel level, TccEntity t) {
        if (t.captive == null) return;
        Entity c = level.getEntity(t.captive);
        if (c instanceof Leashable l && l.isLeashed() && l.getLeashHolder() == t) l.removeLeash();
        if (c instanceof ServerPlayer p && DETAINED.containsKey(p.getUUID())) release(p, false);
        t.captive = null;
    }

    // ======================================================================
    // Игрок: задержание, побег, бус
    // ======================================================================

    public static void onHitPlayer(TccEntity t, ServerPlayer p) {
        Raid r = of(t);
        if (r == null) {
            TccCamp.onHitPlayer(t, p);
            return;
        }
        r.participants.add(p.getUUID());
        ProtesterEntity.joinFight(r.level, p.position(), t);
        if (r.phase != Phase.ACTIVE || t.captive != null || p.isCreative() || p.isSpectator()) return;
        if (DETAINED.containsKey(p.getUUID()) || r.playersInBus.contains(p.getUUID())) return;
        if (ThreadLocalRandom.current().nextDouble() < TccEntity.captureChance(t)) detain(p, t, r.id);
    }

    public static void detain(ServerPlayer p, TccEntity t, long raidId) {
        DETAINED.put(p.getUUID(), new Detention(t.getUUID(), raidId));
        t.captive = p.getUUID();
        t.setTarget(null);
        for (TccEntity o : p.level().getEntitiesOfClass(TccEntity.class, p.getBoundingBox().inflate(24), e -> e.getTarget() == p)) o.setTarget(null);
        p.level().playSound(null, p.getX(), p.getY(), p.getZ(), SoundEvents.LEAD_TIED, SoundSource.HOSTILE, 1.2f, 0.8f);
        ThreatManager.title(p, Component.translatable("bpla.tcc.detained.title").withStyle(ChatFormatting.RED),
                Component.translatable("bpla.tcc.detained.sub", BplaConfig.get().tccEscapeHits, BplaConfig.get().tccEscapeDistance));
        BplaThreat.LOG.info("[TCC] player {} detained", p.getName().getString());
    }

    public static boolean isDetained(Player p) {
        return DETAINED.containsKey(p.getUUID());
    }

    public static void onPlayerHitTcc(TccEntity t, ServerPlayer p) {
        Raid r = of(t);
        if (r != null) {
            r.checks.remove(p.getUUID());
            if (r.angryAt.add(p.getUUID())) TccSpeech.say(t, "assault", p);
            r.participants.add(p.getUUID());
            r.angryAt.add(p.getUUID());
            // игрок дерётся — часть жителей рядом осмелела и тоже даёт отпор
            for (Mob m : r.level.getEntitiesOfClass(Mob.class, t.getBoundingBox().inflate(16, 6, 16), TccRaids::isResident)) {
                if (adult(m) && !r.resisters.contains(m.getUUID()) && ThreadLocalRandom.current().nextDouble() < 0.35) {
                    r.resisters.add(m.getUUID());
                    if (m instanceof Villager v) v.getBrain().eraseMemory(MemoryModuleType.HEARD_BELL_TIME);
                    r.level.sendParticles(ParticleTypes.ANGRY_VILLAGER, m.getX(), m.getEyeY() + 0.4, m.getZ(), 2, 0.3, 0.2, 0.3, 0);
                }
            }
        }
        ProtesterEntity.joinFight((ServerLevel) t.level(), t.position(), t);
        Detention d = DETAINED.get(p.getUUID());
        if (d != null && d.captor.equals(t.getUUID())) {
            d.hits++;
            int need = BplaConfig.get().tccEscapeHits;
            if (d.hits >= need) {
                release(p, true);
                t.addEffect(new MobEffectInstance(MobEffects.SLOWNESS, 60, 3));
            } else {
                p.connection.send(new ClientboundSetActionBarTextPacket(
                        Component.translatable("bpla.tcc.hits", need - d.hits).withStyle(ChatFormatting.YELLOW)));
            }
        }
        if (r == null) TccCamp.onPlayerHitTcc(t, p);
    }

    /** Отпустить задержанного; escaped — сам вырвался (ачивка «Ухилянт»). */
    public static void release(ServerPlayer p, boolean escaped) {
        Detention d = DETAINED.remove(p.getUUID());
        if (d == null) return;
        if (p.level() instanceof ServerLevel level && level.getEntity(d.captor) instanceof TccEntity t) {
            if (p.getUUID().equals(t.captive)) t.captive = null;
            if (escaped && t.isAlive()) t.setTarget(p);
        }
        p.removeEffect(MobEffects.SLOWNESS);
        if (escaped) {
            Achievements.award(p, "tcc_dodger");
            BplaStats.player(p).tccEscapes++;
            ThreatManager.title(p, Component.translatable("bpla.tcc.free.title").withStyle(ChatFormatting.GREEN),
                    Component.translatable("bpla.tcc.free.sub"));
            BplaThreat.LOG.info("[TCC] player {} escaped", p.getName().getString());
        }
    }

    private static void putInBus(Raid r, BusEntity bus, ServerPlayer p) {
        p.stopRiding();
        p.startRiding(bus, true, true);
        p.addEffect(new MobEffectInstance(MobEffects.INVISIBILITY, 100, 0, false, false));   // продлевает keepPlayersInBus
        if (!r.playersInBus.contains(p.getUUID())) r.playersInBus.add(p.getUUID());
    }

    public static boolean inBus(Player p) {
        return raid != null && raid.playersInBus.contains(p.getUUID());
    }

    private static void tickDetained(MinecraftServer server) {
        List<ServerPlayer> escaped = new ArrayList<>(), taken = new ArrayList<>();
        Iterator<Map.Entry<UUID, Detention>> it = DETAINED.entrySet().iterator();
        while (it.hasNext()) {
            Map.Entry<UUID, Detention> en = it.next();
            ServerPlayer p = server.getPlayerList().getPlayer(en.getKey());
            if (p == null || !p.isAlive()) {
                it.remove();
                continue;
            }
            ServerLevel level = (ServerLevel) p.level();
            if (!(level.getEntity(en.getValue().captor) instanceof TccEntity t) || !t.isAlive()) {
                it.remove();
                p.removeEffect(MobEffects.SLOWNESS);
                p.connection.send(new ClientboundSetActionBarTextPacket(Component.translatable("bpla.tcc.lost_captor").withStyle(ChatFormatting.GREEN)));
                continue;
            }
            double dist = p.distanceTo(t);
            if (en.getValue().raidId == PATROL_RAID && ++en.getValue().ticks > (CampWorld.isBuilding() ? 1400 : 200)) {   // патруль: не вырвался — увозят
                taken.add(p);
                continue;
            }
            if (dist > BplaConfig.get().tccEscapeDistance) {
                escaped.add(p);                               // отпустим после обхода
                continue;
            }
            if (p.tickCount % 10 == 0) {
                p.addEffect(new MobEffectInstance(MobEffects.SLOWNESS, 30, 1, false, false));
                p.connection.send(new ClientboundSetActionBarTextPacket(Component.translatable("bpla.tcc.detained.bar",
                        BplaConfig.get().tccEscapeHits - en.getValue().hits, (int) dist, BplaConfig.get().tccEscapeDistance).withStyle(ChatFormatting.RED)));
            }
            p.setSprinting(false);
            if (dist > 3.0 && p.tickCount % 2 == 0) {                  // конвоир тянет за собой
                Vec3 dir = t.position().subtract(p.position());
                Vec3 h = new Vec3(dir.x, 0, dir.z).normalize();
                double s = Math.min(0.32, 0.06 + (dist - 3.0) * 0.035);
                p.setDeltaMovement(p.getDeltaMovement().add(h.x * s, dir.y > 0.6 && p.onGround() ? 0.2 : 0, h.z * s));
                p.connection.send(new net.minecraft.network.protocol.game.ClientboundSetEntityMotionPacket(p));
            }
            if (p.tickCount % 3 == 0) {                                // «наручники»: верёвка от конвоира
                Vec3 a = t.position().add(0, 1.1, 0), b = p.position().add(0, 1.0, 0);
                for (int i = 1; i < 8; i++) {
                    Vec3 q = a.lerp(b, i / 8.0).add(0, -Math.sin(Math.PI * i / 8.0) * 0.25, 0);
                    level.sendParticles(new DustParticleOptions(0x5a4632, 0.7f), q.x, q.y, q.z, 1, 0, 0, 0, 0);
                }
            }
        }
        for (ServerPlayer p : escaped) release(p, true);
        for (ServerPlayer p : taken) {
            DETAINED.remove(p.getUUID());
            p.removeEffect(MobEffects.SLOWNESS);
            Wanted.captured(p);
        }
    }

    // ======================================================================
    // Смерть работника: добыча, освобождение
    // ======================================================================

    public static void onTccDeath(ServerLevel level, TccEntity t, DamageSource source) {
        if (t.captive != null) {
            Entity c = level.getEntity(t.captive);
            if (c instanceof Leashable l && l.isLeashed() && l.getLeashHolder() == t) {
                l.removeLeash();
                if (source.getEntity() instanceof ServerPlayer p) liberated(p, 1);
            }
            if (c instanceof ServerPlayer p && DETAINED.containsKey(p.getUUID())) {
                boolean self = source.getEntity() == p;           // сам уложил конвоира — «Ухилянт»
                release(p, self);
                if (!self) p.connection.send(new ClientboundSetActionBarTextPacket(Component.translatable("bpla.tcc.lost_captor").withStyle(ChatFormatting.GREEN)));
            }
            t.captive = null;
        }
        if (raid != null) raid.claims.values().removeIf(u -> u.equals(t.getUUID()));
        if (t.role() == TccEntity.RECRUIT || t.role() == TccEntity.GUARD && TccCamp.isCampLevel(level)) return;
        ThreadLocalRandom r = ThreadLocalRandom.current();
        Player near = level.getNearestPlayer(t, 32);
        List<ItemStack> drops = new ArrayList<>();
        if (r.nextDouble() < (t.isCommander() ? 0.9 : 0.45)) drops.add(summons(near == null ? null : near.getName().getString()));
        if (t.role() != TccEntity.SWORD && r.nextDouble() < 0.4) drops.add(new ItemStack(Items.STICK));
        if (t.role() == TccEntity.SHIELD && r.nextDouble() < 0.15) drops.add(new ItemStack(Items.SHIELD));
        if (t.role() == TccEntity.SWORD && r.nextDouble() < 0.12) drops.add(new ItemStack(Items.IRON_SWORD));
        if (r.nextDouble() < (t.isCommander() ? 0.8 : 0.25)) drops.add(new ItemStack(Items.EMERALD, 1 + r.nextInt(t.isCommander() ? 4 : 2)));
        for (ItemStack s : drops) {
            ItemEntity ie = new ItemEntity(level, t.getX(), t.getY() + 0.5, t.getZ(), s);
            ie.setDefaultPickUpDelay();
            level.addFreshEntity(ie);
        }
        ModDiscs.maybeDrop(level, t.position(), t.isCommander() ? BplaConfig.get().discChanceTccCommander : BplaConfig.get().discChanceTcc);
    }

    /** Повестка: обычная бумага с названием и текстом. */
    public static ItemStack summons(String name) {
        ItemStack s = new ItemStack(Items.PAPER);
        s.set(DataComponents.CUSTOM_NAME, Component.translatable("bpla.tcc.summons").withStyle(st -> st.withItalic(false).withColor(ChatFormatting.WHITE)));
        List<Component> lines = new ArrayList<>();
        lines.add(Component.translatable("bpla.tcc.summons.l1").withStyle(ChatFormatting.GRAY));
        lines.add(name == null ? Component.translatable("bpla.tcc.summons.l2a").withStyle(ChatFormatting.GRAY)
                : Component.translatable("bpla.tcc.summons.l2", name).withStyle(ChatFormatting.GRAY));
        lines.add(Component.translatable("bpla.tcc.summons.l3").withStyle(ChatFormatting.GRAY));
        lines.add(Component.translatable("bpla.tcc.summons.l4").withStyle(ChatFormatting.DARK_GRAY, ChatFormatting.ITALIC));
        s.set(DataComponents.LORE, new ItemLore(lines));
        return s;
    }

    private static void liberated(ServerPlayer p, int n) {
        BplaStats.PlayerStats s = BplaStats.player(p);
        s.liberated += n;
        if (s.liberated >= 10) Achievements.award(p, "tcc_liberator");
    }

    // ======================================================================
    // Запуск облавы
    // ======================================================================

    /** Начать облаву около точки. forced — по команде (без проверок числа жителей). */
    public static String start(ServerLevel level, Vec3 near, boolean forced) {
        if (raid != null) return "already";
        List<Mob> residents = level.getEntitiesOfClass(Mob.class, new AABB(near, near).inflate(56, 20, 56), TccRaids::isResident);
        if (!forced && residents.size() < BplaConfig.get().tccMinVillagers) return "few";
        Vec3 c = near;
        if (!residents.isEmpty()) {
            double x = 0, y = 0, z = 0;
            for (Mob m : residents) {
                x += m.getX();
                y += m.getY();
                z += m.getZ();
            }
            c = new Vec3(x / residents.size(), y / residents.size(), z / residents.size());
        }
        List<Vec3> route = BusRoute.plan(level, c);
        if (route == null) return "route";
        ThreadLocalRandom rnd = ThreadLocalRandom.current();
        Raid r = new Raid(level.getGameTime() * 31 + rnd.nextInt(1000) + 1, level, c, route);
        BplaConfig cfg = BplaConfig.get();
        // max < min в конфиге раньше давал IllegalArgumentException и облава не начиналась
        r.toSpawn = rnd.nextInt(Math.max(1, cfg.tccMembersMin), Math.max(Math.max(1, cfg.tccMembersMin), cfg.tccMembersMax) + 1);
        r.quota = rnd.nextInt(Math.max(1, cfg.tccQuotaMin), Math.max(Math.max(1, cfg.tccQuotaMin), cfg.tccQuotaMax) + 1);
        r.phaseStart = level.getGameTime();
        r.lastPlayerNear = level.getGameTime();
        r.forced = forced;
        BusEntity bus = new BusEntity(ModEntities.BUS, level);
        Vec3 p0 = route.get(0);
        bus.setPos(p0.x, p0.y, p0.z);
        bus.raidId = r.id;
        bus.drive(route, cfg.tccBusSpeed);
        level.addFreshEntity(bus);
        r.bus = bus.getUUID();
        raid = r;
        // жители: ~25% дадут отпор, большинство остальных прячутся по домам
        for (Mob m : residents) {
            if (!adult(m)) continue;
            if (rnd.nextDouble() < cfg.tccResistChance) r.resisters.add(m.getUUID());
            else if (m instanceof Villager v && rnd.nextDouble() < 0.6) {
                v.getBrain().setMemory(MemoryModuleType.HEARD_BELL_TIME, level.getGameTime());
                r.hiders.add(v.getUUID());
            }
        }
        ringBell(level, BlockPos.containing(c));
        // сигнал и объявление
        long seed = rnd.nextLong();
        for (ServerPlayer p : level.players()) {
            if (p.position().distanceToSqr(c) > 160 * 160) continue;
            Vec3 dir = p0.subtract(p.position()).normalize().scale(12);
            p.connection.send(new ClientboundSoundPacket(SoundEvents.RAID_HORN, SoundSource.NEUTRAL,
                    p.getX() + dir.x, p.getY() + 2, p.getZ() + dir.z, 2.5f, 0.85f, seed));
            p.sendSystemMessage(Component.translatable("bpla.tcc.arriving").withStyle(ChatFormatting.RED, ChatFormatting.BOLD));
            r.bar.addPlayer(p);
            Achievements.award(p, "tcc_root");
        }
        if (!CampWorld.isBuilt() && !CampWorld.isBuilding()) CampWorld.build(level.getServer(), null);   // учебка — заранее
        BplaThreat.LOG.info("[TCC] raid started at {} residents={} members={} quota={} route={}", BlockPos.containing(c).toShortString(),
                residents.size(), r.toSpawn, r.quota, route.size());
        return "ok";
    }

    /** Колокол деревни (если есть) — звонит, жители бегут по домам. */
    private static void ringBell(ServerLevel level, BlockPos c) {
        BlockPos found = null;
        double bd = Double.MAX_VALUE;
        for (BlockPos q : BlockPos.betweenClosed(c.offset(-32, -6, -32), c.offset(32, 8, 32))) {
            if (!level.isLoaded(q)) continue;
            BlockState st = level.getBlockState(q);
            if (st.is(Blocks.BELL) && q.distSqr(c) < bd) {
                bd = q.distSqr(c);
                found = q.immutable();
            }
        }
        if (found == null) return;
        BlockState st = level.getBlockState(found);
        if (st.getBlock() instanceof BellBlock bell) {
            for (Direction d : Direction.Plane.HORIZONTAL) {
                if (bell.attemptToRing(level, found, d)) break;
            }
        }
    }

    // ======================================================================
    // Ход облавы
    // ======================================================================

    public static void onBusArrived(ServerLevel level, BusEntity bus) {
        Raid r = raid;
        if (r == null || !bus.getUUID().equals(r.bus)) return;
        if (r.phase == Phase.ARRIVING) {
            setPhase(r, Phase.ACTIVE);
            r.spawnTimer = 20;
            level.playSound(null, bus.getX(), bus.getY(), bus.getZ(), SoundEvents.NOTE_BLOCK_BASS.value(), SoundSource.NEUTRAL, 3f, 0.6f);
            BplaThreat.LOG.info("[TCC] bus parked at {}", bus.blockPosition().toShortString());
        } else if (r.phase == Phase.LEAVING) {
            if (waitsForCamp(r)) BplaThreat.LOG.info("[TCC] bus waits for the camp to be built");
            else finish(r, bus);
        }
    }

    /** Игрока уже привезли, а учебка ещё строится: бус ждёт на дороге. Иначе остаток достраивался бы за один такт и сервер замирал бы на секунды. */
    private static boolean waitsForCamp(Raid r) {
        return !r.playersInBus.isEmpty() && CampWorld.isBuilding();
    }

    private static void setPhase(Raid r, Phase p) {
        r.phase = p;
        r.phaseStart = r.level.getGameTime();
        updateBar(r);
    }

    private static void spawnMember(Raid r, BusEntity bus) {
        ServerLevel level = r.level;
        Vec3 door = bus.door();
        ThreadLocalRandom rnd = ThreadLocalRandom.current();
        Vec3 at = door.add(rnd.nextDouble(-0.6, 0.6), 0, rnd.nextDouble(-0.6, 0.6));
        int y = level.getHeight(Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, Mth.floor(at.x), Mth.floor(at.z));
        TccEntity t = new TccEntity(ModEntities.TCC, level);
        int role = r.spawned == 0 ? TccEntity.COMMANDER : rnd.nextDouble() < 0.6 ? TccEntity.SHIELD : TccEntity.SWORD;
        t.setRole(role);
        t.raidId = r.id;
        t.huntsPlayers = role == TccEntity.COMMANDER || r.spawned == 1 || r.spawned == 2 && rnd.nextBoolean();
        t.snapTo(at.x, y, at.z, bus.getYRot() - 90f, 0f);
        t.nextCapture = level.getGameTime() + 240 + rnd.nextInt(500);         // сначала расходятся по деревне (12–37 сек.)
        level.addFreshEntity(t);
        r.members.add(t.getUUID());
        r.spawned++;
        if (role == TccEntity.COMMANDER) TccSpeech.say(t, "arrive");
        level.playSound(null, at.x, at.y, at.z, SoundEvents.PISTON_EXTEND, SoundSource.NEUTRAL, 0.6f, 1.4f);
    }

    public static void tick(MinecraftServer server) {
        if (!DETAINED.isEmpty()) tickDetained(server);
        TccStore.tick(server);
        if (raid == null) {
            if (server.getTickCount() % 400 == 0) maybeStartNatural(server);
            return;
        }
        Raid r = raid;
        ServerLevel level = r.level;
        long now = level.getGameTime();
        BusEntity bus = bus(r);
        // игроки рядом: полоса босса, «покинутая» облава
        if (server.getTickCount() % 20 == 0) {
            boolean any = false;
            for (ServerPlayer p : level.players()) {
                boolean near = p.position().distanceToSqr(r.center) < 110 * 110;
                if (near) {
                    any = true;
                    r.bar.addPlayer(p);
                } else r.bar.removePlayer(p);
            }
            for (ServerPlayer p : new ArrayList<>(r.bar.getPlayers())) if (p.level() != level) r.bar.removePlayer(p);
            if (any) r.lastPlayerNear = now;
            else if (!r.forced && now - r.lastPlayerNear > 1200) {
                abort("no players");
                return;
            }
        }
        if (bus == null) {
            if (r.phase != Phase.LEAVING || now - r.phaseStart > 100) abort("bus lost");
            return;
        }
        keepPlayersInBus(r, bus);
        switch (r.phase) {
            case ARRIVING -> {
                if (now - r.phaseStart > 20 * 90) abort("bus stuck");
            }
            case ACTIVE -> {
                if (r.spawned < r.toSpawn && --r.spawnTimer <= 0) {
                    spawnMember(r, bus);
                    r.spawnTimer = 8;
                }
                if (now % 10 == 0) tickResisters(r);
                tickChecks(r);
                if (now % 200 == 0) keepHiding(r);
                if (now % 20 == 0) updateBar(r);
                int alive = alive(r);
                if (r.spawned >= r.toSpawn && alive == 0) victory(r, bus);
                else if (now - r.phaseStart > BplaConfig.get().tccRaidSeconds * 20L || r.retreatAt > 0 && now >= r.retreatAt) retreat(r);
            }
            case RETREAT -> {
                if (now % 20 == 0) updateBar(r);
                int alive = alive(r);
                if (alive == 0 || now - r.phaseStart > 20 * 45) {
                    if (alive == 0 && r.boarded == 0 && r.taken == 0) {
                        victory(r, bus);
                        return;
                    }
                    for (UUID u : r.members) if (level.getEntity(u) instanceof TccEntity t && t.isAlive()) {
                        // кто не успел дойти — «садится» в бус; жители на поводке рядом с бусом уезжают с ними
                        if (t.captive != null && level.getEntity(t.captive) instanceof Mob v && v.distanceToSqr(bus) < 14 * 14) {
                            deliver(level, t, v);
                        }
                        releaseCaptiveOf(level, t);
                        t.discard();
                    }
                    leave(r, bus);
                }
            }
            case LEAVING -> {
                if (now - r.phaseStart > 20 * 60 || bus.arrived() && !waitsForCamp(r)) finish(r, bus);
            }
        }
    }

    private static int alive(Raid r) {
        int n = 0;
        for (UUID u : r.members) if (r.level.getEntity(u) instanceof TccEntity t && t.isAlive()) n++;
        return n;
    }

    private static void updateBar(Raid r) {
        switch (r.phase) {
            case ARRIVING -> r.bar.setName(Component.translatable("bpla.tcc.bar.arriving"));
            case ACTIVE -> {
                r.bar.setName(Component.translatable("bpla.tcc.bar", r.taken, r.quota));
                int total = Math.max(1, r.toSpawn);
                r.bar.setProgress(r.spawned < r.toSpawn ? 1f : Mth.clamp(alive(r) / (float) total, 0f, 1f));
            }
            case RETREAT -> r.bar.setName(Component.translatable("bpla.tcc.bar.retreat", r.taken));
            case LEAVING -> r.bar.setName(Component.translatable("bpla.tcc.bar.leaving", r.taken));
        }
    }

    /** Сопротивляющиеся жители бьют работников рядом; на поводке — пытаются вырваться. */
    /** Пока облава идёт, «прячущиеся» сидят по домам (в ванилле колокол действует недолго — напоминаем). */
    private static void keepHiding(Raid r) {
        long now = r.level.getGameTime();
        for (UUID u : r.hiders) {
            if (!(r.level.getEntity(u) instanceof Villager v) || !v.isAlive() || v.isLeashed()) continue;
            if (r.claims.containsKey(u)) continue;
            v.getBrain().setMemory(MemoryModuleType.HEARD_BELL_TIME, now);
        }
    }

    /** Житель сидит в доме (над головой крыша) — работник стучит в дверь. */
    public static boolean hidingIndoors(Mob v) {
        return raid != null && raid.hiders.contains(v.getUUID()) && !v.level().canSeeSky(v.blockPosition().above());
    }

    private static void tickResisters(Raid r) {
        ServerLevel level = r.level;
        ThreadLocalRandom rnd = ThreadLocalRandom.current();
        for (UUID u : new ArrayList<>(r.resisters)) {
            if (!(level.getEntity(u) instanceof Mob v) || !v.isAlive()) continue;
            TccEntity near = null;
            double bd = 64;
            for (TccEntity t : level.getEntitiesOfClass(TccEntity.class, v.getBoundingBox().inflate(8), e -> e.isAlive() && e.raidId == r.id)) {
                double d = t.distanceToSqr(v);
                if (d < bd) {
                    bd = d;
                    near = t;
                }
            }
            if (near == null) continue;
            boolean leashed = v instanceof Leashable l && l.isLeashed();
            if (bd < 2.8 * 2.8) {
                if (rnd.nextInt(5) == 0) {
                    punch(level, v, near);
                    if (leashed && ((Leashable) v).getLeashHolder() == near && rnd.nextDouble() < 0.2) {
                        ((Leashable) v).removeLeash();
                        near.captive = null;
                        level.playSound(null, v.getX(), v.getY(), v.getZ(), SoundEvents.LEAD_BREAK, SoundSource.NEUTRAL, 1f, 1f);
                    }
                }
            } else if (!leashed && rnd.nextInt(2) == 0) {
                v.getNavigation().moveTo(near, 0.75);
            }
        }
    }

    private static void keepPlayersInBus(Raid r, BusEntity bus) {
        Iterator<UUID> it = r.playersInBus.iterator();
        while (it.hasNext()) {
            ServerPlayer p = r.level.getServer().getPlayerList().getPlayer(it.next());
            if (p == null || !p.isAlive() || p.level() != r.level) {
                it.remove();
                continue;
            }
            if (p.getVehicle() != bus) p.startRiding(bus, true, true);
            if (p.tickCount % 40 == 0) {
                p.addEffect(new MobEffectInstance(MobEffects.INVISIBILITY, 100, 0, false, false));   // вышел из игры — не останется невидимкой
                p.connection.send(new ClientboundSetActionBarTextPacket(Component.translatable("bpla.tcc.in_bus").withStyle(ChatFormatting.GRAY)));
            }
        }
    }

    private static void retreat(Raid r) {
        setPhase(r, Phase.RETREAT);
        for (UUID u : r.members)
            if (r.level.getEntity(u) instanceof TccEntity t && t.isAlive() && t.isCommander()) TccSpeech.say(t, "leave");
        for (UUID u : r.members) if (r.level.getEntity(u) instanceof TccEntity t) t.setTarget(null);
        broadcast(r, Component.translatable("bpla.tcc.retreat").withStyle(ChatFormatting.GOLD), 110);
        BplaThreat.LOG.info("[TCC] retreat taken={}", r.taken);
    }

    private static void leave(Raid r, BusEntity bus) {
        setPhase(r, Phase.LEAVING);
        List<Vec3> back = new ArrayList<>();
        back.add(bus.position());
        for (int i = r.route.size() - 1; i >= 0; i--) back.add(r.route.get(i));
        bus.drive(back, BplaConfig.get().tccBusSpeed * 1.2);
        r.level.playSound(null, bus.getX(), bus.getY(), bus.getZ(), SoundEvents.NOTE_BLOCK_BASS.value(), SoundSource.NEUTRAL, 3f, 0.6f);
        BplaThreat.LOG.info("[TCC] bus leaving villagers={} players={}", r.villagersTaken.size(), r.playersInBus.size());
    }

    /** Победа жителей и игроков: все работники ТЦК побеждены. */
    private static void victory(Raid r, BusEntity bus) {
        ServerLevel level = r.level;
        com.bpla.threat.concert.Concert.onRaidVictory(level, r.center);      // с шансом — праздничный концерт
        ThreadLocalRandom rnd = ThreadLocalRandom.current();
        int freed = r.villagersTaken.size();
        // забранные жители выходят из буса
        for (TccStore.Taken tk : r.villagersTaken) spawnFromTag(level, tk.tag(), bus.door());
        r.villagersTaken.clear();
        for (UUID u : new ArrayList<>(r.playersInBus)) {
            ServerPlayer p = level.getServer().getPlayerList().getPlayer(u);
            if (p == null) continue;
            p.stopRiding();
            p.removeEffect(MobEffects.INVISIBILITY);
            Vec3 d = bus.door();
            p.teleportTo(d.x, d.y, d.z);
            p.sendSystemMessage(Component.translatable("bpla.tcc.freed_from_bus").withStyle(ChatFormatting.GREEN));
        }
        r.playersInBus.clear();
        Set<ServerPlayer> heroes = new HashSet<>();
        for (ServerPlayer p : level.players()) {
            if (p.position().distanceToSqr(r.center) < 80 * 80 || r.participants.contains(p.getUUID())) heroes.add(p);
        }
        for (ServerPlayer p : heroes) {
            p.addEffect(new MobEffectInstance(MobEffects.HERO_OF_THE_VILLAGE, 20 * 60 * 20, 0, false, false, true));
            ThreatManager.title(p, Component.translatable("bpla.tcc.victory.title").withStyle(ChatFormatting.GREEN),
                    Component.translatable("bpla.tcc.victory.sub"));
            if (!r.participants.contains(p.getUUID())) continue;        // награда — тем, кто дрался
            ItemStack em = new ItemStack(Items.EMERALD, 2 + rnd.nextInt(4));
            if (!p.getInventory().add(em)) level.addFreshEntity(new ItemEntity(level, p.getX(), p.getY(), p.getZ(), em));
            Achievements.award(p, "tcc_repelled");
            if (freed > 0) liberated(p, freed);
        }
        level.playSound(null, r.center.x, r.center.y, r.center.z, SoundEvents.VILLAGER_CELEBRATE, SoundSource.NEUTRAL, 2f, 1f);
        BplaThreat.LOG.info("[TCC] victory freed={} heroes={}", freed, heroes.size());
        r.taken = 0;
        leave(r, bus);
    }

    private static void finish(Raid r, BusEntity bus) {
        ServerLevel level = r.level;
        Vec3 end = bus.position();
        int taken = r.villagersTaken.size();
        for (TccStore.Taken tk : r.villagersTaken) TccStore.addTaken(level.getServer(), tk);
        r.villagersTaken.clear();                              // уже в TccStore: сбой ниже не должен вернуть их второй раз
        for (UUID u : new ArrayList<>(r.playersInBus)) {
            ServerPlayer p = level.getServer().getPlayerList().getPlayer(u);
            if (p != null) TccCamp.receive(p, end, BlockPos.containing(r.center));
        }
        r.playersInBus.clear();
        bus.ejectPassengers();
        bus.discard();
        end(r);
        BplaThreat.LOG.info("[TCC] raid finished, villagers taken={}", taken);
    }

    private static void end(Raid r) {
        r.bar.removeAllPlayers();
        TccStore.cooldown(r.level, BlockPos.containing(r.center), BplaConfig.get().tccVillageCooldownDays);
        raid = null;
    }

    /** Прервать облаву без последствий (игроки ушли, бус застрял, команда /bpla tcc stop). */
    public static void abort(String why) {
        Raid r = raid;
        if (r == null) return;
        ServerLevel level = r.level;
        for (UUID u : r.members) if (level.getEntity(u) instanceof TccEntity t) {
            releaseCaptiveOf(level, t);
            t.discard();
        }
        BusEntity bus = bus(r);
        // буса нет — выпускаем там, где жителя сажали: r.center — среднее по высоте, это может быть внутри холма
        for (TccStore.Taken tk : r.villagersTaken)
            spawnFromTag(level, tk.tag(), bus != null ? bus.door() : Vec3.atBottomCenterOf(tk.home()));
        r.villagersTaken.clear();
        for (UUID u : new ArrayList<>(r.playersInBus)) {
            ServerPlayer p = level.getServer().getPlayerList().getPlayer(u);
            if (p == null) continue;
            p.stopRiding();
            p.removeEffect(MobEffects.INVISIBILITY);
        }
        if (bus != null) {
            bus.ejectPassengers();
            bus.discard();
        }
        for (UUID u : new ArrayList<>(DETAINED.keySet())) {
            Detention d = DETAINED.get(u);
            if (d != null && d.raidId == r.id) {
                ServerPlayer p = level.getServer().getPlayerList().getPlayer(u);
                if (p != null) release(p, false);
                else DETAINED.remove(u);
            }
        }
        end(r);
        BplaThreat.LOG.info("[TCC] raid aborted: {}", why);
    }

    public static void forceRetreat() {
        if (raid != null && raid.phase == Phase.ACTIVE) retreat(raid);
    }

    public static String status() {
        Raid r = raid;
        if (r == null) return "Облавы нет. Задержанных: " + DETAINED.size() + ". Ждут возвращения: " + TccStore.takenCount();
        return String.format("Облава #%d: %s, работников %d/%d живы %d, забрали %d/%d, в бусе игроков %d, центр %s",
                r.id, r.phase, r.spawned, r.toSpawn, alive(r), r.taken, r.quota, r.playersInBus.size(), BlockPos.containing(r.center).toShortString());
    }

    // ======================================================================
    // Естественные облавы
    // ======================================================================

    private static void maybeStartNatural(MinecraftServer server) {
        BplaConfig cfg = BplaConfig.get();
        if (!cfg.tccEnabled || cfg.tccRaidChancePerDay <= 0) return;
        double perCheck = 1 - Math.pow(1 - Math.min(0.99, cfg.tccRaidChancePerDay), 400.0 / 24000.0);
        ThreadLocalRandom rnd = ThreadLocalRandom.current();
        for (ServerLevel level : server.getAllLevels()) {
            if (TccCamp.isCampLevel(level)) continue;
            if (!level.isBrightOutside()) continue;           // облавы — днём
            for (ServerPlayer p : level.players()) {
                if (p.isSpectator() || TccCamp.isInCamp(p)) continue;
                List<Mob> res = level.getEntitiesOfClass(Mob.class, p.getBoundingBox().inflate(48, 16, 48), TccRaids::isResident);
                if (res.size() < cfg.tccMinVillagers) continue;
                if (TccStore.onCooldown(level, p.blockPosition())) continue;
                if (rnd.nextDouble() >= perCheck) continue;
                String s = start(level, p.position(), false);
                BplaThreat.LOG.info("[TCC] natural raid near {}: {}", p.getName().getString(), s);
                return;
            }
        }
    }

    // ======================================================================
    // Вспомогательное
    // ======================================================================

    private static void broadcast(Raid r, Component c, double range) {
        for (ServerPlayer p : r.level.players()) if (p.position().distanceToSqr(r.center) < range * range) p.sendSystemMessage(c);
    }

    static CompoundTag saveEntity(ServerLevel level, Entity e) {
        try {
            TagValueOutput out = TagValueOutput.createWithContext(ProblemReporter.DISCARDING, level.registryAccess());
            if (e.save(out)) return out.buildResult();
        } catch (Exception ex) {
            BplaThreat.LOG.warn("[TCC] cannot save entity: {}", ex.toString());
        }
        return null;
    }

    static Entity spawnFromTag(ServerLevel level, CompoundTag tag, Vec3 at) {
        try {
            CompoundTag t = tag.copy();
            t.remove("UUID");
            t.remove("leash");
            Entity e = EntityType.loadEntityRecursive(TagValueInput.create(ProblemReporter.DISCARDING, level.registryAccess(), t),
                    level, EntitySpawnReason.LOAD, x -> x);
            if (e == null) return null;
            e.snapTo(at.x, at.y, at.z, e.getYRot(), 0f);
            if (e instanceof LivingEntity le) le.setHealth(le.getMaxHealth());
            level.addFreshEntity(e);
            return e;
        } catch (Exception ex) {
            BplaThreat.LOG.warn("[TCC] cannot respawn entity: {}", ex.toString());
            return null;
        }
    }

    public static void onPlayerDeath(ServerPlayer p) {
        DETAINED.remove(p.getUUID());
        if (raid != null) raid.playersInBus.remove(p.getUUID());
    }

    public static void reset() {
        if (raid != null) abort("server stopping");
        raid = null;
        DETAINED.clear();
    }
}
