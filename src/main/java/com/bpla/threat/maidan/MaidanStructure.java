package com.bpla.threat.maidan;

import com.mojang.serialization.MapCodec;
import net.minecraft.core.BlockPos;
import net.minecraft.world.level.block.Rotation;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.level.levelgen.structure.Structure;
import net.minecraft.world.level.levelgen.structure.StructureType;

import java.util.Arrays;
import java.util.Optional;

/** Майдан как естественная постройка мира (редкая, на равнинах/лугах/в лесах). */
public class MaidanStructure extends Structure {
    public static final MapCodec<MaidanStructure> CODEC = simpleCodec(MaidanStructure::new);

    public MaidanStructure(StructureSettings settings) {
        super(settings);
    }

    @Override
    protected Optional<GenerationStub> findGenerationPoint(GenerationContext ctx) {
        Rotation rot = Rotation.getRandom(ctx.random());
        int sx = MaidanPlacer.sizeX(rot), sz = MaidanPlacer.sizeZ(rot);
        int x0 = ctx.chunkPos().getMinBlockX(), z0 = ctx.chunkPos().getMinBlockZ();
        int[] hs = new int[9];
        int i = 0;
        for (int a = 0; a < 3; a++) {
            for (int b = 0; b < 3; b++) {
                int x = x0 + sx * (1 + 2 * a) / 6, z = z0 + sz * (1 + 2 * b) / 6;
                hs[i++] = ctx.chunkGenerator().getFirstOccupiedHeight(x, z, Heightmap.Types.WORLD_SURFACE_WG,
                        ctx.heightAccessor(), ctx.randomState());
            }
        }
        Arrays.sort(hs);
        if (hs[8] - hs[0] > 14) return Optional.empty();           // слишком крутой рельеф
        int seaLevel = ctx.chunkGenerator().getSeaLevel();
        int ground = hs[4] + 1;                                     // медиана, уровень ходьбы
        if (ground <= seaLevel) return Optional.empty();
        int originY = ground - MaidanData.get().ground;
        BlockPos origin = new BlockPos(x0, originY, z0);
        return Optional.of(new GenerationStub(new BlockPos(x0 + sx / 2, ground, z0 + sz / 2),
                builder -> builder.addPiece(new MaidanPiece(origin, rot))));
    }

    @Override
    public StructureType<?> type() {
        return ModStructures.MAIDAN_TYPE;
    }
}
