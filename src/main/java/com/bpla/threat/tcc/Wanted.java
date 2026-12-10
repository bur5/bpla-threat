package com.bpla.threat.tcc;

import com.bpla.threat.Achievements;
import com.bpla.threat.BplaConfig;
import com.bpla.threat.BplaThreat;
import com.bpla.threat.ModEntities;
import com.bpla.threat.ThreatManager;
import com.bpla.threat.entity.TccEntity;
import net.minecraft.ChatFormatting;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.network.chat.Component;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerBossEvent;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.BossEvent;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.entity.ai.gossip.GossipType;
import net.minecraft.world.entity.npc.villager.Villager;
import net.minecraft.world.level.block.BellBlock;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.phys.Vec3;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;

/**
 * «У розшуку» (СЗЧ) после побега из учебки: 3 игровых дня. Патрули ТЦК по 2–3 человека появляются рядом
 * с игроком где угодно (в поселениях — чаще), жители поднимают цены и могут ударить в колокол.
 * Поймали (патруль задержал и не вырвался) — снова в учебку на 1 день. Продержался — «Вільна людина».
 */
public final class Wanted {
    private Wanted() {
    }

    private static final Map<UUID, Long> UNTIL = new HashMap<>();
    private static final Map<UUID, Long> NEXT = new HashMap<>();
    private static final Map<UUID, List<UUID>> PATROLS = new HashMap<>();
    private static final Map<UUID, ServerBossEvent> BARS = new HashMap<>();
    private static final Map<UUID, Long> BELL = new HashMap<>();

    public static int count() {
        return UNTIL.size();
    }

    public static boolean isWanted(UUID id) {
        return UNTIL.containsKey(id);
    }

    private static long now(MinecraftServer s) {
        return s.overworld().getGameTime();
    }

    public static void start(ServerPlayer p, double days) {
        long t = now(p.level().getServer());
        UNTIL.put(p.getUUID(), t + (long) (days * 24000));
        NEXT.put(p.getUUID(), t + 2400 + ThreadLocalRandom.current().nextInt(2400));
        p.sendSystemMessage(Component.translatable("bpla.wanted.start", (int) days).withStyle(ChatFormatting.GOLD));
    }

    public static void stop(UUID id) {
        UNTIL.remove(id);
        NEXT.remove(id);
        ServerBossEvent b = BARS.remove(id);
        if (b != null) b.removeAllPlayers();
    }

    public static boolean huntedBy(TccEntity t, ServerPlayer p) {
        return t.hunting != null && t.hunting.equals(p.getUUID()) && UNTIL.containsKey(p.getUUID()) && !p.isCreative() && !p.isSpectator();
    }

    /** Патрульный задержал беглеца — дальше обычное задержание (можно вырваться); не вырвался за 10 сек — в учебку. */
    public static void onPatrolHit(TccEntity t, ServerPlayer p) {
        if (!UNTIL.containsKey(p.getUUID()) || TccRaids.isDetained(p) || t.captive != null) return;
        TccRaids.detain(p, t, TccRaids.PATROL_RAID);
        TccSpeech.say(t, "caught", p);
    }

    public static void tick(MinecraftServer server) {
        if (UNTIL.isEmpty() || server.getTickCount() % 20 != 0) return;
        long t = now(server);
        Iterator<Map.Entry<UUID, Long>> it = UNTIL.entrySet().iterator();
        List<ServerPlayer> freed = new ArrayList<>();
        while (it.hasNext()) {
            Map.Entry<UUID, Long> en = it.next();
            ServerPlayer p = server.getPlayerList().getPlayer(en.getKey());
            if (p == null) continue;
            ServerBossEvent bar = BARS.computeIfAbsent(en.getKey(), k -> new ServerBossEvent(UUID.randomUUID(), Component.empty(),
                    BossEvent.BossBarColor.PURPLE, BossEvent.BossBarOverlay.NOTCHED_6));
            if (t >= en.getValue()) {
                freed.add(p);
                continue;
            }
            long left = en.getValue() - t;
            bar.setName(Component.translatable("bpla.wanted.bar", left / 24000, (left % 24000) / 1000));
            bar.setProgress((float) Math.min(1, left / (BplaConfig.get().wantedDays * 24000.0)));
            if (TccCamp.isInCamp(p)) {
                bar.removePlayer(p);
                continue;
            }
            bar.addPlayer(p);
            ServerLevel level = (ServerLevel) p.level();
            tickPatrols(level, p, t);
            if (server.getTickCount() % 200 == 0) tickVillagers(level, p, t);
        }
        for (ServerPlayer p : freed) {
            stop(p.getUUID());
            dismiss(server, p.getUUID());
            Achievements.award(p, "tcc_free_man");
            ThreatManager.title(p, Component.translatable("bpla.wanted.free.title").withStyle(ChatFormatting.GREEN),
                    Component.translatable("bpla.wanted.free.sub"));
        }
    }

    private static boolean inSettlement(ServerLevel level, ServerPlayer p) {
        return level.getEntitiesOfClass(Mob.class, p.getBoundingBox().inflate(40, 12, 40), TccRaids::isResident).size() >= 3;
    }

    private static void tickPatrols(ServerLevel level, ServerPlayer p, long t) {
        List<UUID> mine = PATROLS.computeIfAbsent(p.getUUID(), k -> new ArrayList<>());
        mine.removeIf(u -> !(level.getEntity(u) instanceof TccEntity e) || !e.isAlive()
                || e.distanceToSqr(p) > 96 * 96 || level.getGameTime() - e.bornAt > 20 * 60 * 4);
        // старые патрули уходят (исчезают вдали)
        for (TccEntity e : level.getEntitiesOfClass(TccEntity.class, p.getBoundingBox().inflate(128), x -> x.role() == TccEntity.PATROL)) {
            if (!mine.contains(e.getUUID()) && p.getUUID().equals(e.hunting)) e.discard();
        }
        if (!mine.isEmpty() || TccRaids.anyRaid() || p.isCreative() || p.isSpectator()) return;
        long next = NEXT.getOrDefault(p.getUUID(), t);
        if (t < next) return;
        boolean village = inSettlement(level, p);
        ThreadLocalRandom r = ThreadLocalRandom.current();
        NEXT.put(p.getUUID(), t + (village ? 1600 : 3200) + r.nextInt(village ? 1600 : 3200));
        int n = 2 + (r.nextInt(3) == 0 ? 1 : 0);
        double a = r.nextDouble() * Math.PI * 2;
        for (int i = 0; i < n; i++) {
            double d = 22 + r.nextDouble() * 8;
            int x = (int) Math.floor(p.getX() + Math.cos(a) * d + r.nextInt(-2, 3));
            int z = (int) Math.floor(p.getZ() + Math.sin(a) * d + r.nextInt(-2, 3));
            if (!level.isLoaded(new BlockPos(x, 0, z))) continue;
            int y = level.getHeight(Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, x, z);
            BlockPos at = new BlockPos(x, y, z);
            if (!level.getBlockState(at.below()).getFluidState().isEmpty() || Math.abs(y - p.getY()) > 12) continue;
            TccEntity e = new TccEntity(ModEntities.TCC, level);
            e.setRole(TccEntity.PATROL);
            e.hunting = p.getUUID();
            e.snapTo(x + 0.5, y, z + 0.5, r.nextFloat() * 360, 0);
            level.addFreshEntity(e);
            mine.add(e.getUUID());
        }
        if (!mine.isEmpty()) {
            p.sendSystemMessage(Component.translatable("bpla.wanted.patrol").withStyle(ChatFormatting.RED));
            BplaThreat.LOG.info("[WANTED] patrol of {} near {}", mine.size(), p.getName().getString());
        }
    }

    /** Жители «узнают» беглеца: цены выше (сплетни), иногда бьют в колокол. */
    private static void tickVillagers(ServerLevel level, ServerPlayer p, long t) {
        List<Villager> vs = level.getEntitiesOfClass(Villager.class, p.getBoundingBox().inflate(32, 10, 32), Villager::isAlive);
        for (Villager v : vs) v.getGossips().add(p.getUUID(), GossipType.MINOR_NEGATIVE, 10);
        if (vs.size() >= 3 && t - BELL.getOrDefault(p.getUUID(), -100000L) > 24000 && ThreadLocalRandom.current().nextInt(3) == 0) {
            BlockPos c = p.blockPosition();
            for (BlockPos q : BlockPos.betweenClosed(c.offset(-32, -8, -32), c.offset(32, 8, 32))) {
                if (!level.getBlockState(q).is(Blocks.BELL)) continue;
                if (level.getBlockState(q).getBlock() instanceof BellBlock bell) {
                    for (Direction d : Direction.Plane.HORIZONTAL) if (bell.attemptToRing(level, q, d)) break;
                }
                BELL.put(p.getUUID(), t);
                p.sendSystemMessage(Component.translatable("bpla.wanted.bell").withStyle(ChatFormatting.GOLD));
                break;
            }
        }
    }

    private static void dismiss(MinecraftServer server, UUID id) {
        List<UUID> mine = PATROLS.remove(id);
        if (mine == null) return;
        for (ServerLevel l : server.getAllLevels()) for (UUID u : mine) if (l.getEntity(u) instanceof TccEntity e) e.discard();
    }

    static void save(CompoundTag c) {
        CompoundTag w = new CompoundTag();
        for (Map.Entry<UUID, Long> e : UNTIL.entrySet()) w.putLong(e.getKey().toString(), e.getValue());
        c.put("wanted", w);
    }

    static void load(CompoundTag c) {
        UNTIL.clear();
        NEXT.clear();
        PATROLS.clear();
        for (ServerBossEvent b : BARS.values()) b.removeAllPlayers();
        BARS.clear();
        CompoundTag w = c.getCompoundOrEmpty("wanted");
        for (String k : w.keySet()) UNTIL.put(UUID.fromString(k), w.getLongOr(k, 0L));
    }

    /** Патрульный забрал задержанного (не вырвался за 10 сек) — в учебку. */
    public static void captured(ServerPlayer p) {
        dismiss(p.level().getServer(), p.getUUID());
        TccCamp.recapture(p);
    }

    static Vec3 unused() {
        return Vec3.ZERO;
    }
}
