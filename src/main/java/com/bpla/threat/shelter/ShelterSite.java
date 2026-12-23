package com.bpla.threat.shelter;

import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.LeavesBlock;
import net.minecraft.world.level.block.Rotation;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.levelgen.Heightmap;

import java.util.ArrayList;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

/** Проверка места: копаем только природный грунт, ничего построенного (жителями или игроком) не трогаем. */
final class ShelterSite {
    private ShelterSite() {
    }

    private static final Set<String> NATURAL = Set.of("dirt", "coarse_dirt", "grass_block", "podzol", "mycelium", "rooted_dirt", "mud", "clay",
            "gravel", "sand", "red_sand", "sandstone", "red_sandstone", "stone", "granite", "diorite", "andesite", "deepslate", "tuff", "calcite",
            "dripstone_block", "pointed_dripstone", "snow_block", "ice", "packed_ice", "moss_block", "pale_moss_block", "basalt", "smooth_basalt",
            "terracotta", "raw_iron_block", "raw_copper_block", "infested_stone", "infested_deepslate", "cinnabar", "sulfur", "glow_lichen",
            "white_terracotta", "orange_terracotta", "yellow_terracotta", "brown_terracotta", "red_terracotta", "light_gray_terracotta",
            "hanging_roots", "cave_vines", "cave_vines_plant", "moss_carpet", "small_dripleaf", "big_dripleaf", "big_dripleaf_stem", "cobweb");
    private static final String[] MOD_NATURAL = {"dirt", "soil", "sand", "gravel", "clay", "mud", "rock", "stone", "grass_block", "_ore"};
    private static final String[] MOD_BUILT = {"brick", "polished", "smooth", "slab", "stairs", "wall", "tile", "cobble", "chiseled", "cut_", "pillar", "plank", "lamp"};
    private static final Map<Block, Boolean> CACHE = new IdentityHashMap<>();

    static boolean natural(BlockState st) {
        return CACHE.computeIfAbsent(st.getBlock(), b -> {
            var id = BuiltInRegistries.BLOCK.getKey(b);
            String p = id.getPath();
            if (NATURAL.contains(p) || p.endsWith("_ore")) return true;
            if (id.getNamespace().equals("minecraft")) return false;
            for (String w : MOD_BUILT) if (p.contains(w)) return false;
            for (String w : MOD_NATURAL) if (p.contains(w)) return true;
            return false;
        });
    }

    /** Над землёй: воздух, трава, цветы, снег, листва — можно убрать. */
    static boolean light(BlockState st) {
        return st.getFluidState().isEmpty() && (st.isAir() || st.canBeReplaced() || st.getBlock() instanceof LeavesBlock || plant(st));
    }

    private static boolean plant(BlockState st) {
        String p = BuiltInRegistries.BLOCK.getKey(st.getBlock()).getPath();
        return p.endsWith("_tulip") || p.endsWith("sapling") || p.equals("dandelion") || p.equals("poppy") || p.equals("cornflower") || p.equals("allium")
                || p.equals("azure_bluet") || p.equals("oxeye_daisy") || p.equals("lily_of_the_valley") || p.equals("blue_orchid") || p.equals("dead_bush")
                || p.equals("sweet_berry_bush") || p.equals("sunflower") || p.equals("lilac") || p.equals("rose_bush") || p.equals("peony")
                || p.equals("cactus") || p.equals("cactus_flower") || p.equals("firefly_bush") || p.equals("wildflowers") || p.equals("pink_petals") || p.equals("brown_mushroom") || p.equals("red_mushroom");
    }

    static int height(ServerLevel level, int x, int z) {
        return level.getHeight(Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, x, z);
    }

    static boolean path(BlockState st) {
        String p = BuiltInRegistries.BLOCK.getKey(st.getBlock()).getPath();
        return p.equals("dirt_path");
    }

    /**
     * Дорога по поверхности: от входа «разливаемся» во все стороны (подъём не больше блока, спуск — до трёх), пока не дойдём
     * до цели. Возвращает точки от цели ко входу или null, если пройти нельзя: вход на уступе, вокруг вода или забор.
     */
    static List<BlockPos> route(ServerLevel level, BlockPos approach, BlockPos goal, int within, int dyMax) {
        final int r = 44, w = 2 * r + 1;
        boolean[] seen = new boolean[w * w];
        int[] qx = new int[w * w], qz = new int[w * w], qy = new int[w * w], from = new int[w * w];
        int head = 0, tail = 0;
        qx[0] = approach.getX();
        qz[0] = approach.getZ();
        qy[0] = approach.getY();
        from[0] = -1;
        tail++;
        seen[r * w + r] = true;
        BlockPos.MutableBlockPos p = new BlockPos.MutableBlockPos();
        while (head < tail) {
            int at = head++;
            int x = qx[at], z = qz[at], y = qy[at];
            int gx = x - goal.getX(), gz = z - goal.getZ();
            if (gx * gx + gz * gz <= within * within && Math.abs(y - goal.getY()) <= dyMax) {
                List<BlockPos> out = new ArrayList<>();
                for (int i = at; i >= 0; i = from[i]) out.add(new BlockPos(qx[i], qy[i], qz[i]));
                return out;
            }
            for (int k = 0; k < 4; k++) {
                int nx = x + (k == 0 ? 1 : k == 1 ? -1 : 0), nz = z + (k == 2 ? 1 : k == 3 ? -1 : 0);
                int ix = nx - approach.getX() + r, iz = nz - approach.getZ() + r;
                if (ix < 0 || iz < 0 || ix >= w || iz >= w || seen[ix * w + iz] || !level.hasChunk(nx >> 4, nz >> 4)) continue;
                int ny = height(level, nx, nz);
                if (y - ny > 1 || ny - y > 3) continue;                     // идут оттуда сюда: вверх — на блок, вниз — до трёх
                seen[ix * w + iz] = true;
                BlockState g = level.getBlockState(p.set(nx, ny - 1, nz));
                if (!g.getFluidState().isEmpty()) continue;
                String id = BuiltInRegistries.BLOCK.getKey(g.getBlock()).getPath();
                if (id.endsWith("_fence") || id.endsWith("_wall") || id.endsWith("_fence_gate")) continue;
                qx[tail] = nx;
                qz[tail] = nz;
                qy[tail] = ny;
                from[tail++] = at;
            }
        }
        return null;
    }

    /** Насколько неровно под постройкой и перед входом (0 — идеально ровно). */
    static int roughness(ServerLevel level, ShelterBlueprint bp, BlockPos approach, Rotation rot) {
        BlockPos origin = Shelter.originFor(bp, approach, rot);
        int sum = 0;
        for (int x = 0; x < bp.w; x++)
            for (int z = 0; z < bp.d; z++) {
                if (bp.surface[x * bp.d + z] == 0) continue;
                int[] o = Shelter.turn(bp, x, z, rot);
                sum += Math.abs(height(level, origin.getX() + o[0], origin.getZ() + o[1]) - approach.getY());
            }
        for (int k = 1; k <= 4; k++) {                                       // площадка перед входом
            int[] a = Shelter.turn(bp, bp.approach[0], bp.approach[2], rot), b = Shelter.turn(bp, bp.approach[0], bp.approach[2] + 1, rot);
            int dy = Math.abs(height(level, approach.getX() + (a[0] - b[0]) * k, approach.getZ() + (a[1] - b[1]) * k) - approach.getY());
            sum += dy * dy * 2;
        }
        return sum;
    }

    /** Подходит ли место. approach — где стоит входящий. Возвращает null, если можно строить, иначе — почему нельзя. */
    static String surfaceProblem(ServerLevel level, ShelterBlueprint bp, BlockPos approach, Rotation rot) {
        BlockPos origin = Shelter.originFor(bp, approach, rot);
        if (origin.getY() <= level.getMinY() + 1) return "глубина";
        int ref = approach.getY();
        BlockPos.MutableBlockPos p = new BlockPos.MutableBlockPos();
        for (int x = 0; x < bp.w; x++)
            for (int z = 0; z < bp.d; z++) {
                int lowest = bp.low[x * bp.d + z];
                if (lowest < 0) continue;
                byte sf = bp.surface[x * bp.d + z];
                int[] o = Shelter.turn(bp, x, z, rot);
                int wx = origin.getX() + o[0], wz = origin.getZ() + o[1];
                int s = height(level, wx, wz);
                if (sf == 0) {                                        // только под землёй: нужен запас грунта сверху
                    if (s < ref - 2 || s > ref + 12) return "рельеф";
                    continue;
                }
                int dy = s - ref;
                if (sf == 2 ? Math.abs(dy) > 1 : dy < -2 || dy > 1) return "рельеф";
                BlockState ground = level.getBlockState(p.set(wx, s - 1, wz));
                if (!ground.getFluidState().isEmpty()) return "вода";
                if (!natural(ground) && !(sf == 2 && path(ground))) return "занято";
                for (int y = s; y < ref + 5; y++) if (!light(level.getBlockState(p.set(wx, y, wz)))) return "занято";
            }
        // вокруг постройки — свободная полоса в один блок, чтобы не подпирать дома и не закрывать двери
        for (int x = -1; x <= bp.w; x++)
            for (int z = -1; z <= bp.d; z++) {
                if (x >= 0 && z >= 0 && x < bp.w && z < bp.d && bp.surface[x * bp.d + z] != 0) continue;
                boolean edge = false;
                for (int k = 0; k < 9 && !edge; k++) {
                    int nx = x + k % 3 - 1, nz = z + k / 3 - 1;
                    edge = nx >= 0 && nz >= 0 && nx < bp.w && nz < bp.d && bp.surface[nx * bp.d + nz] != 0;
                }
                if (!edge) continue;
                int[] o = Shelter.turn(bp, x, z, rot);
                for (int y = ref; y <= ref + 1; y++) {
                    BlockState st = level.getBlockState(p.set(origin.getX() + o[0], y, origin.getZ() + o[1]));
                    if (!light(st) && !natural(st)) return "впритык";
                }
            }
        return null;
    }

    /** Под землёй — только сплошной природный грунт: ни подвалов, ни воды, ни пещер, ни прокопанных ходов. */
    static String depthProblem(ServerLevel level, ShelterBlueprint bp, BlockPos approach, Rotation rot) {
        BlockPos origin = Shelter.originFor(bp, approach, rot);
        BlockPos.MutableBlockPos p = new BlockPos.MutableBlockPos();
        for (int x = 0; x < bp.w; x++)
            for (int z = 0; z < bp.d; z++) {
                int[] o = Shelter.turn(bp, x, z, rot);
                int top = height(level, origin.getX() + o[0], origin.getZ() + o[1]);
                for (int y = 0; y < bp.ground - 1; y++) {
                    if (bp.code(x, y, z) == ShelterBlueprint.KEEP) continue;
                    BlockState st = level.getBlockState(p.set(origin.getX() + o[0], origin.getY() + y, origin.getZ() + o[1]));
                    if (st.isAir()) {
                        // выше местной поверхности — просто склон; ниже — пещера или чей-то ход: не трогаем
                        if (origin.getY() + y < top) return "пустота";
                        continue;
                    }
                    if (!st.getFluidState().isEmpty()) return "вода";
                    if (!natural(st)) return "под землёй занято";
                }
            }
        return null;
    }
}
