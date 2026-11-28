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
        // стартовый чанк — в центре площади: игра достраивает постройку на 8 чанков вокруг старта,
        // остальное доставляет MaidanFar при загрузке дальних чанков
        int cx = ctx.chunkPos().getMiddleBlockX(), cz = ctx.chunkPos().getMiddleBlockZ();
        int x0 = cx - sx / 2, z0 = cz - sz / 2;
        int bw = MaidanData.get().beltWidth;
        int[] hs = new int[16];
        int i = 0;
        for (int a = 0; a < 4; a++) {
            for (int b = 0; b < 4; b++) {
                int x = x0 + bw + (sx - 2 * bw) * (1 + 2 * a) / 8, z = z0 + bw + (sz - 2 * bw) * (1 + 2 * b) / 8;
                hs[i++] = ctx.chunkGenerator().getFirstOccupiedHeight(x, z, Heightmap.Types.WORLD_SURFACE_WG,
                        ctx.heightAccessor(), ctx.randomState());
            }
        }
        Arrays.sort(hs);
        if (hs[13] - hs[2] > 22) return Optional.empty();          // слишком горный рельеф
        int seaLevel = ctx.chunkGenerator().getSeaLevel();
        int ground = (hs[7] + hs[8]) / 2 + 1;                       // медиана, уровень ходьбы
        if (ground <= seaLevel) return Optional.empty();
        int originY = ground - MaidanData.get().ground;
        if (originY < ctx.heightAccessor().getMinY() + 1) return Optional.empty();
        BlockPos origin = new BlockPos(x0, originY, z0);
        return Optional.of(new GenerationStub(new BlockPos(cx, ground, cz),
                builder -> builder.addPiece(new MaidanPiece(origin, rot))));
    }

    @Override
    public StructureType<?> type() {
        return ModStructures.MAIDAN_TYPE;
    }
}
