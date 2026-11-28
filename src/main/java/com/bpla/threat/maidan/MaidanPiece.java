package com.bpla.threat.maidan;

import net.minecraft.core.BlockPos;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.util.RandomSource;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.StructureManager;
import net.minecraft.world.level.WorldGenLevel;
import net.minecraft.world.level.block.Rotation;
import net.minecraft.world.level.chunk.ChunkGenerator;
import net.minecraft.world.level.levelgen.structure.BoundingBox;
import net.minecraft.world.level.levelgen.structure.StructurePiece;
import net.minecraft.world.level.levelgen.structure.pieces.StructurePieceSerializationContext;

/** Одна большая часть-сцена; при генерации каждого чанка ставит только свой кусок. */
public class MaidanPiece extends StructurePiece {
    private final BlockPos origin;
    private final Rotation rot;

    public MaidanPiece(BlockPos origin, Rotation rot) {
        super(ModStructures.MAIDAN_PIECE, 0, MaidanPlacer.box(origin, rot));
        this.origin = origin;
        this.rot = rot;
    }

    public MaidanPiece(StructurePieceSerializationContext ctx, CompoundTag tag) {
        super(ModStructures.MAIDAN_PIECE, tag);
        this.origin = new BlockPos(tag.getIntOr("OX", 0), tag.getIntOr("OY", 0), tag.getIntOr("OZ", 0));
        this.rot = Rotation.values()[Math.floorMod(tag.getIntOr("Rot", 0), 4)];
    }

    @Override
    protected void addAdditionalSaveData(StructurePieceSerializationContext ctx, CompoundTag tag) {
        tag.putInt("OX", origin.getX());
        tag.putInt("OY", origin.getY());
        tag.putInt("OZ", origin.getZ());
        tag.putInt("Rot", rot.ordinal());
    }

    @Override
    public void postProcess(WorldGenLevel level, StructureManager structureManager, ChunkGenerator generator,
                            RandomSource random, BoundingBox chunkBox, ChunkPos chunkPos, BlockPos pivot) {
        MaidanPlacer.place(level, chunkBox, origin, rot, random, true);
        MaidanFar.register(level.getLevel(), origin, rot, chunkPos, pivot);
    }
}
