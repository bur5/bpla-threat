package com.bpla.threat.maidan;

import com.bpla.threat.BplaThreat;
import net.minecraft.core.Registry;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.ResourceKey;
import net.minecraft.world.level.levelgen.structure.Structure;
import net.minecraft.world.level.levelgen.structure.StructureType;
import net.minecraft.world.level.levelgen.structure.pieces.StructurePieceType;

public final class ModStructures {
    private ModStructures() {
    }

    public static final StructureType<MaidanStructure> MAIDAN_TYPE = Registry.register(
            BuiltInRegistries.STRUCTURE_TYPE, BplaThreat.id("maidan"), () -> MaidanStructure.CODEC);

    public static final StructurePieceType MAIDAN_PIECE = Registry.register(
            BuiltInRegistries.STRUCTURE_PIECE, BplaThreat.id("maidan_piece"), (StructurePieceType) MaidanPiece::new);

    public static final ResourceKey<Structure> MAIDAN_KEY = ResourceKey.create(Registries.STRUCTURE, BplaThreat.id("maidan"));

    public static void init() {
    }
}
