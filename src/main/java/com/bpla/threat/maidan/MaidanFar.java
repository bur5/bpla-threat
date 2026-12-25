package com.bpla.threat.maidan;

import com.bpla.threat.BplaThreat;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.Registries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.LongArrayTag;
import net.minecraft.nbt.NbtAccounter;
import net.minecraft.nbt.NbtIo;
import net.minecraft.resources.Identifier;
import net.minecraft.resources.ResourceKey;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.util.RandomSource;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Rotation;
import net.minecraft.world.level.chunk.LevelChunk;
import net.minecraft.world.level.levelgen.structure.BoundingBox;
import net.minecraft.world.level.storage.LevelResource;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.ConcurrentLinkedQueue;

/**
 * Майдан больше, чем игра достраивает от «стартового» чанка постройки (8 чанков во все стороны).
 * Здесь запоминаются все появившиеся Майданы, и куски в дальних чанках ставятся, когда эти чанки загружаются.
 */
public final class MaidanFar {
    private MaidanFar() {
    }

    /** Радиус, который игра покрывает сама (ChunkGenerator.createReferences). */
    public static final int VANILLA_RANGE = 8;

    public static final class Site {
        final ResourceKey<Level> dim;
        final BlockPos origin;
        final Rotation rot;
        final ChunkPos start;
        final Set<Long> done = new HashSet<>();

        Site(ResourceKey<Level> dim, BlockPos origin, Rotation rot) {
            this.dim = dim;
            this.origin = origin;
            this.rot = rot;
            BoundingBox b = MaidanPlacer.box(origin, rot);
            this.start = new ChunkPos((b.minX() + b.maxX()) / 2 >> 4, (b.minZ() + b.maxZ()) / 2 >> 4);
        }

        public ResourceKey<Level> level() {
            return dim;
        }

        /** Один и тот же (наименьший) достроенный дальний чанк — для автотеста; null, если таких ещё нет. */
        public int[] anyDone() {
            long best = Long.MAX_VALUE;
            for (long k : done) best = Math.min(best, k);
            if (done.isEmpty()) return null;
            ChunkPos c = ChunkPos.unpack(best);
            return new int[]{c.x(), c.z()};
        }

        BoundingBox box() {
            return MaidanPlacer.box(origin, rot);
        }

        public BoundingBox boxPublic() {
            return box();
        }

        public boolean coversPublic(int cx, int cz) {
            return covers(cx, cz);
        }

        /** Сверка с шаблоном: {совпало ближе, проверено ближе, совпало дальше, проверено дальше}. */
        public int[] verify(ServerLevel level) {
            MaidanData m = MaidanData.get();
            int[] r = new int[4];
            RandomSource rnd = RandomSource.create(42);
            for (int i = 0; i < 20000 && (r[1] < 1500 || r[3] < 1500); i++) {
                int tx = rnd.nextInt(m.w), ty = rnd.nextInt(m.h), tz = rnd.nextInt(m.d);
                if (m.beltAt(tx, tz) > 0) continue;
                int v = m.at(tx, ty, tz);
                if (v <= MaidanData.FILL_STONE || m.palette[v] == null) continue;
                BlockPos wp = MaidanPlacer.worldPos(origin, rot, tx, ty, tz);
                var expect = m.palette[v].rotate(rot);
                boolean ok = level.getBlockState(wp).getBlock() == expect.getBlock();
                boolean far = isFar(wp.getX() >> 4, wp.getZ() >> 4);
                r[far ? 3 : 1]++;
                if (ok) r[far ? 2 : 0]++;
            }
            return r;
        }

        public boolean isFar(int cx, int cz) {
            return Math.max(Math.abs(cx - start.x()), Math.abs(cz - start.z())) > VANILLA_RANGE;
        }

        public boolean covers(int cx, int cz) {
            BoundingBox b = box();
            return (cx << 4) <= b.maxX() && (cx << 4) + 15 >= b.minX() && (cz << 4) <= b.maxZ() && (cz << 4) + 15 >= b.minZ();
        }

        @Override
        public boolean equals(Object o) {
            return o instanceof Site s && s.dim.equals(dim) && s.origin.equals(origin) && s.rot == rot;
        }

        @Override
        public int hashCode() {
            return Objects.hash(dim, origin, rot);
        }
    }

    private static final List<Site> SITES = new ArrayList<>();
    private static final ConcurrentLinkedQueue<Site> NEW = new ConcurrentLinkedQueue<>();
    private static final ConcurrentLinkedQueue<long[]> LOADED = new ConcurrentLinkedQueue<>(); // {dimHash, chunkLong}
    private static final ArrayDeque<Object[]> WORK = new ArrayDeque<>();

    /** Вызывается из генерации ближнего чанка (поток генерации мира). */
    public static void register(ServerLevel level, BlockPos origin, Rotation rot, ChunkPos chunk, BlockPos pivot) {
        NEW.add(new Site(level.dimension(), origin, rot));
    }

    public static void onChunkLoad(ServerLevel level, LevelChunk chunk, boolean newChunk) {
        LOADED.add(new long[]{level.dimension().identifier().hashCode(), chunk.getPos().pack()});
    }

    public static List<Site> sites() {
        return SITES;
    }

    public static void tick(MinecraftServer server) {
        Site s;
        while ((s = NEW.poll()) != null) {
            if (SITES.contains(s)) continue;
            SITES.add(s);
            markDirty();
            if (com.bpla.threat.BplaConfig.get().debug) BplaThreat.LOG.info("[MAIDAN] новый Майдан в {} (поворот {}), старт-чанк {}", s.origin.toShortString(), s.rot, s.start);
            // дальние чанки, которые уже загружены, достраиваем сразу
            ServerLevel level = server.getLevel(s.dim);
            if (level == null) continue;
            BoundingBox b = s.box();
            for (int cx = b.minX() >> 4; cx <= b.maxX() >> 4; cx++)
                for (int cz = b.minZ() >> 4; cz <= b.maxZ() >> 4; cz++)
                    if (s.isFar(cx, cz) && level.hasChunk(cx, cz)) WORK.add(new Object[]{s, cx, cz});
        }
        long[] e;
        while ((e = LOADED.poll()) != null) {
            ChunkPos cp = ChunkPos.unpack(e[1]);
            for (Site site : SITES) {
                if (site.dim.identifier().hashCode() != (int) e[0]) continue;
                if (site.covers(cp.x(), cp.z()) && site.isFar(cp.x(), cp.z()) && !site.done.contains(e[1])) WORK.add(new Object[]{site, cp.x(), cp.z()});
            }
        }
        // не больше 2 чанков за тик, чтобы не было лагов
        for (int i = 0; i < 2 && !WORK.isEmpty(); i++) {
            Object[] w = WORK.poll();
            placeChunk(server, (Site) w[0], (int) w[1], (int) w[2]);
        }
    }

    /** Столько тиков игроки должны провести рядом с чанком (10 минут), чтобы считать его обжитым. */
    private static final long SETTLED = 12000;

    /** Достроить всё, что ждёт (для команды проверки). */
    public static void flush(MinecraftServer server) {
        tick(server);
        while (!WORK.isEmpty()) {
            Object[] w = WORK.poll();
            placeChunk(server, (Site) w[0], (int) w[1], (int) w[2]);
        }
    }

    private static void placeChunk(MinecraftServer server, Site s, int cx, int cz) {
        long key = ChunkPos.pack(cx, cz);
        if (s.done.contains(key)) return;
        ServerLevel level = server.getLevel(s.dim);
        if (level == null || !level.hasChunk(cx, cz)) return;
        s.done.add(key);
        markDirty();
        // в этом чанке уже живут (старый мир, в который добавили мод, или падение сервера сразу после достройки) —
        // не ставим кусок Майдана поверх чужих построек
        if (level.getChunk(cx, cz).getInhabitedTime() > SETTLED) {
            BplaThreat.LOG.info("[MAIDAN] чанк {} {} обжит — не трогаю", cx, cz);
            return;
        }
        BoundingBox clip = new BoundingBox(cx << 4, level.getMinY(), cz << 4, (cx << 4) + 15, level.getMaxY() - 1, (cz << 4) + 15);
        RandomSource r = RandomSource.create(key ^ s.origin.asLong());
        MaidanPlacer.place(level, clip, s.origin, s.rot, r, true);
    }

    // ================= Сохранение =================
    // Штатный механизм мира (BplaSavedData), как у воронок и ТЦК. Раньше список писался только при нормальной
    // остановке: после падения сервера дальние чанки считались «не достроенными» и ставились заново — поверх
    // построек и сундуков игроков, а новый Майдан, наоборот, навсегда оставался обрезанным по краям.

    private static final net.minecraft.world.level.saveddata.SavedDataType<com.bpla.threat.BplaSavedData> TYPE =
            com.bpla.threat.BplaSavedData.type("maidans", MaidanFar::write);
    private static com.bpla.threat.BplaSavedData data;

    private static void markDirty() {
        if (data != null) data.setDirty();
    }

    private static Path legacyFile(MinecraftServer server) {
        return server.getWorldPath(LevelResource.ROOT).resolve("bpla_maidans.dat");
    }

    static CompoundTag write() {
        CompoundTag root = new CompoundTag();
        ListTag list = new ListTag();
        for (Site s : SITES) {
            CompoundTag t = new CompoundTag();
            t.putString("dim", s.dim.identifier().toString());
            t.putInt("x", s.origin.getX());
            t.putInt("y", s.origin.getY());
            t.putInt("z", s.origin.getZ());
            t.putInt("rot", s.rot.ordinal());
            long[] d = new long[s.done.size()];
            int i = 0;
            for (long v : s.done) d[i++] = v;
            t.put("done", new LongArrayTag(d));
            list.add(t);
        }
        root.put("sites", list);
        return root;
    }

    /** Остановка сервера: Майданы, о которых генератор сообщил в последний момент, — в список, чтобы попали в сохранение. */
    public static void beforeStop() {
        Site s;
        while ((s = NEW.poll()) != null) {
            if (SITES.contains(s)) continue;
            SITES.add(s);
            markDirty();
        }
    }

    /** Мир сохранён и закрыт — очищаем память. */
    public static void clear() {
        SITES.clear();
        WORK.clear();
        NEW.clear();
        LOADED.clear();
        data = null;
    }

    public static void load(MinecraftServer server) {
        SITES.clear();
        try {
            data = com.bpla.threat.BplaSavedData.get(server, TYPE);
            CompoundTag root = data.loaded();
            if (root == null) {
                Path f = legacyFile(server);
                if (!Files.exists(f)) return;
                root = NbtIo.readCompressed(f, NbtAccounter.unlimitedHeap());
                data.setDirty();
                Files.move(f, f.resolveSibling("bpla_maidans.dat.migrated"), java.nio.file.StandardCopyOption.REPLACE_EXISTING);
                BplaThreat.LOG.info("[MAIDAN] старый bpla_maidans.dat перенесён в данные мира");
            }
            int far = 0;
            for (var tag : root.getListOrEmpty("sites")) {
                if (!(tag instanceof CompoundTag t)) continue;
                ResourceKey<Level> dim = ResourceKey.create(Registries.DIMENSION, Identifier.parse(t.getStringOr("dim", "minecraft:overworld")));
                Site s = new Site(dim, new BlockPos(t.getIntOr("x", 0), t.getIntOr("y", 0), t.getIntOr("z", 0)),
                        Rotation.values()[Math.floorMod(t.getIntOr("rot", 0), 4)]);
                for (long v : t.getLongArray("done").orElse(new long[0])) s.done.add(v);
                far += s.done.size();
                SITES.add(s);
            }
            if (!SITES.isEmpty()) BplaThreat.LOG.info("[MAIDAN] известно Майданов: {}, дальних чанков достроено: {}", SITES.size(), far);
        } catch (Exception e) {
            BplaThreat.LOG.warn("Не удалось прочитать список Майданов: {}", e.toString());
        }
    }
}
