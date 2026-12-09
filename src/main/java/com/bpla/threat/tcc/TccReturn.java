package com.bpla.threat.tcc;

import com.bpla.threat.BplaThreat;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.phys.Vec3;

/** Возвращение забранных жителей домой. */
public final class TccReturn {
    private TccReturn() {
    }

    static boolean bringBack(ServerLevel level, TccStore.Taken t) {
        BlockPos h = t.home();
        // приходит пешком с края деревни
        double a = level.getRandom().nextDouble() * Math.PI * 2;
        int x = Mth.floor(h.getX() + Math.cos(a) * 20), z = Mth.floor(h.getZ() + Math.sin(a) * 20);
        if (!level.isLoaded(new BlockPos(x, 0, z))) {
            x = h.getX();
            z = h.getZ();
        }
        int y = level.getHeight(Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, x, z);
        Entity e = TccRaids.spawnFromTag(level, t.tag(), new Vec3(x + 0.5, y, z + 0.5));
        if (e == null) return true;
        if (e instanceof net.minecraft.world.entity.Mob m) m.getNavigation().moveTo(h.getX() + 0.5, h.getY(), h.getZ() + 0.5, 0.6);
        BplaThreat.LOG.info("[TCC] villager returned near {}", h.toShortString());
        return true;
    }
}
