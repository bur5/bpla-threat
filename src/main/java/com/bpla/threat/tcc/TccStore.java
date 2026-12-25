package com.bpla.threat.tcc;

import com.bpla.threat.BplaConfig;
import com.bpla.threat.BplaThreat;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.Registries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.NbtAccounter;
import net.minecraft.nbt.NbtIo;
import net.minecraft.resources.Identifier;
import net.minecraft.resources.ResourceKey;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.storage.LevelResource;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ThreadLocalRandom;

/**
 * Долгая память облав (файл мира bpla_tcc.dat): забранные жители (вернутся через 2–4 игровых дня),
 * перерыв между облавами для каждого поселения (клетки 128×128 блоков).
 */
public final class TccStore {
    private TccStore() {
    }

    /** Забранный житель: полные данные сущности, откуда забрали и когда вернётся (время мира). */
    public record Taken(String dim, CompoundTag tag, BlockPos home, long returnAt) {
    }

    private static final List<Taken> TAKEN = new ArrayList<>();
    private static final Map<String, Long> COOLDOWN = new HashMap<>();
    /** returnAt жителя, которого облава не довезла из-за падения сервера: вернуть сразу и без перемен. */
    private static final long RESCUED = -1;
    /** Команда /bpla tcc return: вернуть без ожидания игрока рядом. */
    private static boolean forceNow;

    private static long now(MinecraftServer server) {
        return server.overworld().getGameTime();
    }

    private static String cell(Level level, BlockPos p) {
        return level.dimension().identifier() + "|" + (p.getX() >> 7) + "|" + (p.getZ() >> 7);
    }

    public static boolean onCooldown(ServerLevel level, BlockPos p) {
        Long until = COOLDOWN.get(cell(level, p));
        return until != null && until > now(level.getServer());
    }

    public static void cooldown(ServerLevel level, BlockPos p, double days) {
        long until = now(level.getServer()) + (long) (days * 24000);
        // соседние клетки тоже: поселение может лежать на границе
        for (int dx = -1; dx <= 1; dx++)
            for (int dz = -1; dz <= 1; dz++) COOLDOWN.put(cell(level, p.offset(dx * 64, 0, dz * 64)), until);
        markDirty();
    }

    public static void addTaken(MinecraftServer server, Taken t) {
        BplaConfig cfg = BplaConfig.get();
        // min == max (или max < min) в конфиге раньше давал IllegalArgumentException
        double days = ThreadLocalRandom.current().nextDouble(cfg.tccReturnDaysMin, Math.max(cfg.tccReturnDaysMin + 0.01, cfg.tccReturnDaysMax));
        TAKEN.add(new Taken(t.dim(), t.tag(), t.home(), now(server) + (long) (days * 24000)));
        markDirty();
    }

    /** Несколько забранных жителей (для строя на плацу учебки). */
    public static List<Taken> sample(int n) {
        List<Taken> out = new ArrayList<>(TAKEN);
        java.util.Collections.shuffle(out);
        return out.subList(0, Math.min(n, out.size()));
    }

    public static int takenCount() {
        return TAKEN.size();
    }

    /** Ускорить возвращение всех (команда для проверки). */
    public static void returnAllSoon(MinecraftServer server) {
        long n = now(server);
        TAKEN.replaceAll(t -> new Taken(t.dim(), t.tag(), t.home(), n));
        forceNow = true;
        markDirty();
    }

    public static void tick(MinecraftServer server) {
        checkChanged(server);
        if (TAKEN.isEmpty() || server.getTickCount() % 100 != 0) return;
        long n = now(server);
        Iterator<Taken> it = TAKEN.iterator();
        while (it.hasNext()) {
            Taken t = it.next();
            if (t.returnAt() > n) continue;
            ServerLevel level = server.getLevel(ResourceKey.create(Registries.DIMENSION, Identifier.parse(t.dim())));
            if (level == null) {
                it.remove();
                markDirty();
                continue;
            }
            if (!level.isLoaded(t.home())) continue;
            if (t.returnAt() == RESCUED) {
                BlockPos h = t.home();
                TccRaids.spawnFromTag(level, t.tag(), new net.minecraft.world.phys.Vec3(h.getX() + 0.5, h.getY(), h.getZ() + 0.5));
                it.remove();
                markDirty();
                BplaThreat.LOG.info("[TCC] житель из прерванной облавы вернулся в {}", h.toShortString());
                continue;
            }
            if (!forceNow && level.getNearestPlayer(t.home().getX(), t.home().getY(), t.home().getZ(), 96, false) == null) continue;
            if (TccReturn.bringBack(level, t)) {
                it.remove();
                markDirty();
            }
        }
        forceNow = false;
    }

    // ================= Сохранение =================
    // Штатный механизм мира (BplaSavedData в папке мира data/, пишется при каждом автосохранении), а не только
    // при нормальной остановке: после падения сервера забранные жители, перерывы облав и учебка не теряются.
    // Старый файл bpla_tcc.dat читается один раз и переименовывается в bpla_tcc.dat.migrated.

    private static final net.minecraft.world.level.saveddata.SavedDataType<com.bpla.threat.BplaSavedData> TYPE =
            com.bpla.threat.BplaSavedData.type("tcc", TccStore::write);
    private static com.bpla.threat.BplaSavedData data;
    /** Последнее записанное состояние — чтобы заметить изменения в учебке и розыске (их много и они разбросаны по коду). */
    private static CompoundTag lastSnapshot;

    static void markDirty() {
        if (data != null) data.setDirty();
    }

    /** Раз в 5 секунд: если состояние учебки/розыска поменялось — пометить данные к записи. */
    private static void checkChanged(MinecraftServer server) {
        if (data == null || server.getTickCount() % 100 != 50) return;
        CompoundTag now = write();
        if (!now.equals(lastSnapshot)) {
            lastSnapshot = now;
            data.setDirty();
        }
    }

    /**
     * Игрок выходит: его инвентарь игра пишет на диск сразу, а наши данные — только с автосохранением мира (раз в 5 минут).
     * Если сервер падал в этом промежутке, на диске оставался игрок с пустыми карманами в учебке, а о его шкафчике никто не помнил:
     * вещи пропадали навсегда. Поэтому пишем вместе с ним. (И наоборот: только что возвращённые вещи не выдадут второй раз.)
     */
    public static void onPlayerLeave(MinecraftServer server) {
        if (data == null || !data.isDirty() && write().equals(lastSnapshot)) return;
        lastSnapshot = write();
        data.setDirty();
        server.overworld().getDataStorage().scheduleSave();
    }

    private static Path legacyFile(MinecraftServer server) {
        return server.getWorldPath(LevelResource.ROOT).resolve("bpla_tcc.dat");
    }

    static CompoundTag write() {
        CompoundTag root = new CompoundTag();
        ListTag list = new ListTag();
        for (Taken t : TAKEN) {
            CompoundTag c = new CompoundTag();
            c.putString("dim", t.dim());
            c.put("e", t.tag());
            c.putLong("home", t.home().asLong());
            c.putLong("at", t.returnAt());
            list.add(c);
        }
        // жители, которые прямо сейчас сидят в бусе облавы: из мира их уже убрали. Если сервер упадёт, они вернутся как были
        for (Taken t : TccRaids.heldVillagers()) {
            CompoundTag c = new CompoundTag();
            c.putString("dim", t.dim());
            c.put("e", t.tag());
            c.putLong("home", t.home().asLong());
            c.putLong("at", RESCUED);
            list.add(c);
        }
        root.put("taken", list);
        CompoundTag cd = new CompoundTag();
        for (Map.Entry<String, Long> e : COOLDOWN.entrySet()) cd.putLong(e.getKey(), e.getValue());
        root.put("cooldown", cd);
        TccCamp.save(root);
        return root;
    }

    public static void load(MinecraftServer server) {
        TAKEN.clear();
        COOLDOWN.clear();
        lastSnapshot = null;
        CompoundTag root = new CompoundTag();
        try {
            data = com.bpla.threat.BplaSavedData.get(server, TYPE);
            if (data.loaded() != null) {
                root = data.loaded();
            } else {
                Path f = legacyFile(server);
                if (Files.exists(f)) {
                    root = NbtIo.readCompressed(f, NbtAccounter.unlimitedHeap());
                    data.setDirty();
                    Files.move(f, f.resolveSibling("bpla_tcc.dat.migrated"), java.nio.file.StandardCopyOption.REPLACE_EXISTING);
                    BplaThreat.LOG.info("[TCC] старый bpla_tcc.dat перенесён в данные мира");
                }
            }
            read(root);
        } catch (Exception e) {
            BplaThreat.LOG.warn("Не удалось прочитать данные ТЦК: {}", e.toString());
        }
        TccCamp.load(server, root);
    }

    static void read(CompoundTag root) {
        for (var tag : root.getListOrEmpty("taken")) {
            if (!(tag instanceof CompoundTag c)) continue;
            TAKEN.add(new Taken(c.getStringOr("dim", "minecraft:overworld"), c.getCompoundOrEmpty("e"),
                    BlockPos.of(c.getLongOr("home", 0L)), c.getLongOr("at", 0L)));
        }
        CompoundTag cd = root.getCompoundOrEmpty("cooldown");
        for (String k : cd.keySet()) COOLDOWN.put(k, cd.getLongOr(k, 0L));
    }

    /** Остановка сервера: данные уже записаны вместе с миром — очищаем память. */
    public static void clear() {
        CampWorld.clear();
        TAKEN.clear();
        COOLDOWN.clear();
        lastSnapshot = null;
        data = null;
    }
}
