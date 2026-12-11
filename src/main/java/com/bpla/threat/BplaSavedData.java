package com.bpla.threat;

import com.mojang.serialization.Codec;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.server.MinecraftServer;
import net.minecraft.world.level.saveddata.SavedData;
import net.minecraft.world.level.saveddata.SavedDataType;

import java.util.function.Supplier;

/**
 * Мост между данными мода и штатным механизмом сохранения мира (SavedData).
 * Сами данные живут в статических полях менеджеров (Restore, TccStore); этот объект лишь
 * помечается «грязным» при изменениях, и Minecraft записывает его при автосохранении мира
 * (по умолчанию раз в 5 минут), по /save-all и при остановке. Поэтому после падения сервера
 * теряется не всё с последней нормальной остановки, а только изменения с последнего автосохранения.
 *
 * Файлы лежат в папке мира data/ (рядом с ванильными), запись идёт через временный файл.
 */
public final class BplaSavedData extends SavedData {
    /** Что прочитано с диска (null — данных ещё не было). */
    private final CompoundTag loaded;
    /** Как собрать актуальное состояние для записи. */
    private final Supplier<CompoundTag> writer;

    private BplaSavedData(CompoundTag loaded, Supplier<CompoundTag> writer) {
        this.loaded = loaded;
        this.writer = writer;
    }

    /** Данные, прочитанные из файла мира, или null, если файла не было. */
    public CompoundTag loaded() {
        return loaded;
    }

    public static SavedDataType<BplaSavedData> type(String name, Supplier<CompoundTag> writer) {
        Codec<BplaSavedData> codec = CompoundTag.CODEC.xmap(t -> new BplaSavedData(t, writer), d -> d.writer.get());
        return new SavedDataType<>(BplaThreat.id(name), () -> new BplaSavedData(null, writer), codec, null);
    }

    /** Получить (или создать пустые) данные из хранилища мира. */
    public static BplaSavedData get(MinecraftServer server, SavedDataType<BplaSavedData> type) {
        return server.overworld().getDataStorage().computeIfAbsent(type);
    }
}
