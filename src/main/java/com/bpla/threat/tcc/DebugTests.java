package com.bpla.threat.tcc;

import com.bpla.threat.BplaThreat;
import com.bpla.threat.ModEntities;
import com.bpla.threat.entity.TccEntity;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.phys.Vec3;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;

/**
 * Проверочные сценарии для CI и для игрока (/bpla tcc golemtest): группа облавы (командир + 6) против 1 или 2
 * железных големов, по 3 прогона. Итог каждого — строка GOLEM_TEST в логе и в чате.
 */
public final class DebugTests {
    private DebugTests() {
    }

    private static final class Trial {
        final ServerLevel level;
        final int golems, idx;
        final List<UUID> tcc = new ArrayList<>(), gol = new ArrayList<>();
        final long start;

        Trial(ServerLevel level, int golems, int idx, long start) {
            this.level = level;
            this.golems = golems;
            this.idx = idx;
            this.start = start;
        }
    }

    private static final List<Trial> TRIALS = new ArrayList<>();

    public static int golemTest(ServerLevel level, Vec3 at) {
        ThreadLocalRandom r = ThreadLocalRandom.current();
        for (int i = 0; i < 6; i++) {
            int golems = i < 3 ? 1 : 2;
            Vec3 c = at.add(i * 36, 0, 0);
            Trial t = new Trial(level, golems, i, level.getGameTime());
            for (int k = 0; k < 7; k++) {
                TccEntity e = new TccEntity(ModEntities.TCC, level);
                e.setRole(k == 0 ? TccEntity.COMMANDER : r.nextDouble() < 0.6 ? TccEntity.SHIELD : TccEntity.SWORD);
                place(level, e, c.add(r.nextDouble(-3, 3), 0, r.nextDouble(-3, 3)));
                t.tcc.add(e.getUUID());
            }
            for (int k = 0; k < golems; k++) {
                CompoundTag tag = new CompoundTag();
                tag.putString("id", "minecraft:iron_golem");
                Vec3 g = c.add(k * 3 - 1.5, 0, 9);
                int y = level.getHeight(Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, Mth.floor(g.x), Mth.floor(g.z));
                Entity e = TccRaids.spawnFromTag(level, tag, new Vec3(g.x, y, g.z));
                if (e != null) t.gol.add(e.getUUID());
            }
            TRIALS.add(t);
        }
        BplaThreat.LOG.info("GOLEM_TEST started: 6 trials (3 × 1 golem, 3 × 2 golems), 7 TCC each");
        return TRIALS.size();
    }

    private static void place(ServerLevel level, Entity e, Vec3 at) {
        int y = level.getHeight(Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, Mth.floor(at.x), Mth.floor(at.z));
        e.snapTo(at.x, y, at.z, ThreadLocalRandom.current().nextFloat() * 360f, 0f);
        level.addFreshEntity(e);
    }

    private static int alive(ServerLevel level, List<UUID> ids) {
        int n = 0;
        for (UUID u : ids) if (level.getEntity(u) instanceof LivingEntity le && le.isAlive()) n++;
        return n;
    }

    public static void tick(MinecraftServer server) {
        if (TRIALS.isEmpty() || server.getTickCount() % 20 != 0) return;
        Iterator<Trial> it = TRIALS.iterator();
        while (it.hasNext()) {
            Trial t = it.next();
            int a = alive(t.level, t.tcc), g = alive(t.level, t.gol);
            long sec = (t.level.getGameTime() - t.start) / 20;
            if (a > 0 && g > 0 && sec < 90) continue;
            String winner = g == 0 ? "TCC" : a == 0 ? "GOLEM" : "TIMEOUT";
            String msg = String.format("GOLEM_TEST trial=%d golems=%d winner=%s tcc_left=%d/7 golems_left=%d/%d seconds=%d",
                    t.idx + 1, t.golems, winner, a, g, t.golems, sec);
            BplaThreat.LOG.info(msg);
            for (var p : t.level.players()) p.sendSystemMessage(net.minecraft.network.chat.Component.literal(msg));
            for (UUID u : t.tcc) if (t.level.getEntity(u) instanceof Entity e) e.discard();
            for (UUID u : t.gol) if (t.level.getEntity(u) instanceof Entity e) e.discard();
            it.remove();
        }
    }
}
