package com.bpla.threat.shelter;

import com.bpla.threat.BplaThreat;
import com.mojang.serialization.Codec;
import net.minecraft.core.BlockPos;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.server.MinecraftServer;
import net.minecraft.world.level.saveddata.SavedData;
import net.minecraft.world.level.saveddata.SavedDataType;

import java.util.ArrayList;
import java.util.List;

/** Какие деревни уже осмотрены и где стоят укрытия. Хранится в данных мира: пишется при каждом автосохранении. */
public final class ShelterData extends SavedData {
    /** Деревня, для которой уже решено, быть ли укрытиям. */
    static final class Village {
        String dim;
        BlockPos center;
        int big, cellars;             // сколько ещё поставить
        int tries;
        long nextTry;
        boolean pointer;              // указатель у колокола ещё не поставлен

        boolean done() {
            return big <= 0 && cellars <= 0 && !pointer;
        }

        CompoundTag save() {
            CompoundTag t = new CompoundTag();
            t.putString("dim", dim);
            t.putInt("x", center.getX());
            t.putInt("y", center.getY());
            t.putInt("z", center.getZ());
            t.putInt("big", big);
            t.putInt("cellars", cellars);
            t.putInt("tries", tries);
            t.putBoolean("pointer", pointer);
            return t;
        }

        static Village load(CompoundTag t) {
            Village v = new Village();
            v.dim = t.getStringOr("dim", "minecraft:overworld");
            v.center = new BlockPos(t.getIntOr("x", 0), t.getIntOr("y", 0), t.getIntOr("z", 0));
            v.big = t.getIntOr("big", 0);
            v.cellars = t.getIntOr("cellars", 0);
            v.tries = t.getIntOr("tries", 0);
            v.pointer = t.getBooleanOr("pointer", false);
            return v;
        }
    }

    final List<Village> villages = new ArrayList<>();
    final List<Shelter> shelters = new ArrayList<>();

    private static final Codec<ShelterData> CODEC = CompoundTag.CODEC.xmap(ShelterData::read, ShelterData::write);
    private static final SavedDataType<ShelterData> TYPE = new SavedDataType<>(BplaThreat.id("village_shelters"), ShelterData::new, CODEC, null);

    static ShelterData get(MinecraftServer server) {
        return server.overworld().getDataStorage().computeIfAbsent(TYPE);
    }

    private static ShelterData read(CompoundTag root) {
        ShelterData d = new ShelterData();
        for (var tag : root.getListOrEmpty("villages")) if (tag instanceof CompoundTag t) d.villages.add(Village.load(t));
        for (var tag : root.getListOrEmpty("shelters")) if (tag instanceof CompoundTag t) d.shelters.add(Shelter.load(t));
        return d;
    }

    private CompoundTag write() {
        ListTag v = new ListTag(), s = new ListTag();
        for (Village x : villages) v.add(x.save());
        for (Shelter x : shelters) s.add(x.save());
        CompoundTag root = new CompoundTag();
        root.put("villages", v);
        root.put("shelters", s);
        return root;
    }
}
