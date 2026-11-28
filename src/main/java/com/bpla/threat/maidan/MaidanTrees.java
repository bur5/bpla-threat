package com.bpla.threat.maidan;

import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.Registries;
import net.minecraft.data.worldgen.features.TreeFeatures;
import net.minecraft.resources.ResourceKey;
import net.minecraft.util.RandomSource;
import net.minecraft.world.level.WorldGenLevel;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.levelgen.feature.Feature;

/** Ванильные деревья Майдана: выращиваются штатными древесными объектами генерации мира (как из саженца). */
public final class MaidanTrees {
    private MaidanTrees() {
    }

    @SuppressWarnings("unchecked")
    private static final ResourceKey<Feature>[] KINDS = new ResourceKey[]{
            TreeFeatures.OAK, TreeFeatures.SPRUCE, TreeFeatures.BIRCH, TreeFeatures.FANCY_OAK};

    public static void grow(WorldGenLevel level, BlockPos pos, int kind, RandomSource random) {
        try {
            var reg = level.registryAccess().lookupOrThrow(Registries.FEATURE);
            var holder = reg.get(KINDS[Math.max(0, Math.min(KINDS.length - 1, kind))]);
            if (holder.isEmpty()) return;
            var gen = level.getLevel().getChunkSource().getGenerator();
            boolean ok = false;
            for (int i = 0; i < 4 && !ok; i++) ok = holder.get().value().place(level, gen, random, pos);
            if (!ok) level.setBlock(pos, (kind == 1 ? Blocks.SPRUCE_SAPLING : kind == 2 ? Blocks.BIRCH_SAPLING : Blocks.OAK_SAPLING).defaultBlockState(), 2);
        } catch (Exception e) {
            com.bpla.threat.BplaThreat.LOG.warn("Майдан: дерево не выросло: {}", e.toString());
        }
    }
}
