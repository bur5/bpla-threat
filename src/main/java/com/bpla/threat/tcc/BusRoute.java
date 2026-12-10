package com.bpla.threat.tcc;

import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.tags.BlockTags;
import net.minecraft.util.Mth;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.phys.Vec3;

import java.util.ArrayList;
import java.util.List;

/**
 * Маршрут буса: из 24 направлений от центра поселения выбирается самое ровное, без воды и домов,
 * с бонусом за дороги (тропинки, гравий, булыжник). Бус въезжает с расстояния ~56 блоков и паркуется
 * на ровном месте в 12–24 блоках от центра.
 */
public final class BusRoute {
    private BusRoute() {
    }

    private static final int FAR = 56, NEAR = 8;

    private static boolean road(BlockState s) {
        return s.is(Blocks.DIRT_PATH) || s.is(Blocks.GRAVEL) || s.is(Blocks.COBBLESTONE) || s.is(Blocks.STONE_BRICKS)
                || s.is(Blocks.SMOOTH_SANDSTONE) || s.is(Blocks.SANDSTONE) || s.is(Blocks.PACKED_MUD) || s.is(Blocks.ANDESITE)
                || s.is(Blocks.POLISHED_ANDESITE) || s.is(Blocks.MUD_BRICKS) || s.is(Blocks.STONE) || s.is(Blocks.SMOOTH_STONE);
    }

    private static int ground(ServerLevel level, int x, int z) {
        return level.getHeight(Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, x, z);
    }

    public static List<Vec3> plan(ServerLevel level, Vec3 c) {
        double bestCost = Double.MAX_VALUE;
        List<Vec3> best = null;
        int bestPark = 0;
        for (int a = 0; a < 24; a++) {
            double ang = a * Math.PI * 2 / 24;
            double dx = Math.cos(ang), dz = Math.sin(ang);
            List<Vec3> pts = new ArrayList<>();
            List<Integer> ys = new ArrayList<>();
            double cost = 0;
            boolean ok = true;
            int prev = Integer.MIN_VALUE, roads = 0;
            for (int d = NEAR; d <= FAR; d++) {
                int x = Mth.floor(c.x + dx * d), z = Mth.floor(c.z + dz * d);
                if (!level.isLoaded(new BlockPos(x, 0, z))) {
                    ok = false;
                    break;
                }
                int y = ground(level, x, z);
                BlockState top = level.getBlockState(new BlockPos(x, y - 1, z));
                if (!top.getFluidState().isEmpty()) cost += 40;
                if (top.is(BlockTags.LEAVES) || top.is(BlockTags.LOGS)) cost += 10;
                if (road(top)) roads++;
                if (prev != Integer.MIN_VALUE) {
                    int dy = Math.abs(y - prev);
                    cost += dy * 2 + (dy > 1 ? (dy - 1) * 14 : 0);
                }
                // ширина буса: по бокам тоже ровно
                for (int s = -1; s <= 1; s += 2) {
                    int sx = Mth.floor(c.x + dx * d - dz * 1.3 * s), sz = Mth.floor(c.z + dz * d + dx * 1.3 * s);
                    int sy = ground(level, sx, sz);
                    int ddy = Math.abs(sy - y);
                    cost += ddy > 1 ? ddy * 6 : ddy;
                }
                prev = y;
                pts.add(new Vec3(c.x + dx * d, y, c.z + dz * d));
                ys.add(y);
            }
            if (!ok) continue;
            cost -= roads * 1.5;
            if (Math.abs(ys.get(ys.size() - 1) - c.y) > 14) cost += 200;
            // парковка: первое ровное место в 12–24 блоках от центра
            int park = -1;
            for (int i = 12 - NEAR; i <= 24 - NEAR && i + 3 < ys.size(); i++) {
                boolean flat = true;
                for (int k = Math.max(0, i - 3); k <= i + 3; k++) if (Math.abs(ys.get(k) - ys.get(i)) > 1) flat = false;
                if (flat) {
                    park = i;
                    break;
                }
            }
            if (park < 0) {
                park = 14 - NEAR;
                cost += 60;
            }
            if (cost < bestCost) {
                bestCost = cost;
                best = pts;
                bestPark = park;
            }
        }
        if (best == null) return null;
        // от дальней точки к парковке, высоты сглажены (бус не «скачет» по блокам)
        List<Vec3> route = new ArrayList<>();
        for (int i = best.size() - 1; i >= bestPark; i--) {
            double sum = 0;
            int n = 0;
            for (int k = Math.max(bestPark, i - 3); k <= Math.min(best.size() - 1, i + 3); k++) {
                sum += best.get(k).y;
                n++;
            }
            Vec3 p = best.get(i);
            double y = Math.max(sum / n, p.y - 0.35);
            route.add(new Vec3(p.x, y, p.z));
        }
        return route;
    }
}
