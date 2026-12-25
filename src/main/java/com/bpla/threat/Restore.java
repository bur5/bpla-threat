package com.bpla.threat;

import com.bpla.threat.entity.BusEntity;
import com.bpla.threat.entity.DroneEntity;
import com.bpla.threat.entity.MissileEntity;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.registries.Registries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.NbtAccounter;
import net.minecraft.nbt.NbtIo;
import net.minecraft.nbt.NbtUtils;
import net.minecraft.resources.Identifier;
import net.minecraft.resources.ResourceKey;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.util.ProblemReporter;
import net.minecraft.world.Clearable;
import net.minecraft.world.Container;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.EntitySpawnReason;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.ExperienceOrb;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.entity.projectile.Projectile;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.BaseFireBlock;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.BlockStateProperties;
import net.minecraft.world.level.storage.LevelResource;
import net.minecraft.world.level.storage.TagValueInput;
import net.minecraft.world.level.storage.TagValueOutput;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;
import net.minecraft.world.phys.shapes.VoxelShape;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

/**
 * Восстановление после атак. Перед взрывом дрона/ракеты запоминаются все блоки вокруг (с содержимым:
 * сундуки, таблички, машины из модов — всё, что блок хранит), а также мобы, животные, рамки, картины и стойки.
 * Из взорванного ничего не выпадает (чтобы не было дюпа). Через restoreDelaySeconds после отбоя всё разрушенное
 * возвращается на место снизу вверх, огонь на этих местах гаснет, погибшие мобы появляются снова.
 * Работает с любыми блоками из модов: сохраняется само состояние блока и данные его блок-сущности.
 */
public final class Restore {
    private Restore() {
    }

    private record Saved(BlockState state, CompoundTag be) {
    }

    /** Измерение → (позиция → исходный блок). Хранится самое раннее состояние (до первого взрыва). */
    private static final Map<ResourceKey<Level>, Map<Long, Saved>> BLOCKS = new HashMap<>();
    /** Измерение → (UUID → сохранённая сущность). */
    private static final Map<ResourceKey<Level>, Map<UUID, CompoundTag>> ENTITIES = new HashMap<>();
    private static long lastExplosionTick = -1;
    private static boolean restoring;
    private static final String SPILLED = "bpla_spilled";

    public static int pendingBlocks() {
        int n = 0;
        for (Map<Long, Saved> m : BLOCKS.values()) n += m.size();
        return n;
    }

    public static int pendingEntities() {
        int n = 0;
        for (Map<UUID, CompoundTag> m : ENTITIES.values()) n += m.size();
        return n;
    }

    private static boolean keepsEntity(Entity e, BplaConfig cfg) {
        if (e instanceof Player || e instanceof DroneEntity || e instanceof MissileEntity) return false;
        if (e instanceof ItemEntity || e instanceof ExperienceOrb || e instanceof Projectile) return false;
        if (!e.isAlive() || e.isPassenger()) return false;
        if (e instanceof Mob) return cfg.restoreMobs;
        // рамки, картины, стойки для брони, вагонетки/лодки и прочие «вещи»
        return true;
    }

    /**
     * Обёртка вокруг взрыва: снимок до, сравнение после.
     * @param radius радиус, в котором блоки могут пострадать (берётся с запасом)
     */
    public static void guard(ServerLevel level, Vec3 c, double radius, Runnable explosion) {
        BplaConfig cfg = BplaConfig.get();
        if (!cfg.restoreEnabled) {
            explosion.run();
            return;
        }
        var reg = level.registryAccess();
        int r = (int) Math.ceil(radius);
        BlockPos center = BlockPos.containing(c);
        Map<Long, Saved> before = new HashMap<>();
        Map<Long, BlockEntity> cleared = new HashMap<>();
        BlockPos.MutableBlockPos m = new BlockPos.MutableBlockPos();
        for (int dx = -r; dx <= r; dx++)
            for (int dy = -r; dy <= r; dy++)
                for (int dz = -r; dz <= r; dz++) {
                    if (dx * dx + dy * dy + dz * dz > r * r) continue;
                    m.set(center.getX() + dx, center.getY() + dy, center.getZ() + dz);
                    if (!level.isLoaded(m) || level.isOutsideBuildHeight(m)) continue;
                    BlockState st = level.getBlockState(m);
                    if (st.isAir()) continue;
                    CompoundTag tag = null;
                    BlockEntity be = st.hasBlockEntity() ? level.getBlockEntity(m) : null;
                    if (be != null) {
                        try {
                            tag = be.saveWithFullMetadata(reg);
                            // опустошаем контейнеры, чтобы содержимое не высыпалось при взрыве (оно вернётся вместе с блоком)
                            if (be instanceof Clearable cl) {
                                cl.clearContent();
                                cleared.put(m.asLong(), be);
                            }
                        } catch (Exception ex) {
                            tag = null;
                        }
                    }
                    before.put(m.asLong(), new Saved(st, tag));
                }
        // сущности
        AABB box = new AABB(c, c).inflate(r + 2);
        Map<UUID, CompoundTag> ents = new HashMap<>();
        for (Entity e : level.getEntities((Entity) null, box, e -> keepsEntity(e, cfg))) {
            try {
                TagValueOutput out = TagValueOutput.createWithContext(ProblemReporter.DISCARDING, reg);
                if (e.save(out)) ents.put(e.getUUID(), out.buildResult());
            } catch (Exception ex) {
                // некоторые сущности из модов не сохраняются — просто пропускаем
            }
        }

        explosion.run();

        // что изменилось
        Map<Long, Saved> lost = BLOCKS.computeIfAbsent(level.dimension(), k -> new HashMap<>());
        int changed = 0;
        List<Map.Entry<Long, Saved>> again = new ArrayList<>();
        for (Map.Entry<Long, Saved> en : before.entrySet()) {
            BlockPos p = BlockPos.of(en.getKey());
            BlockState now = level.getBlockState(p);
            Saved s = en.getValue();
            if (now == s.state()) {
                // блок уцелел — возвращаем содержимое контейнера
                BlockEntity be = cleared.get(en.getKey());
                if (be != null && s.be() != null && level.getBlockEntity(p) == be) {
                    try {
                        be.loadWithComponents(TagValueInput.create(ProblemReporter.DISCARDING, reg, s.be()));
                        be.setChanged();
                    } catch (Exception ignored) {
                    }
                }
            } else {
                // это место уже ждёт восстановления (второй удар подряд): вернётся первый блок, а вещи из нового — выпадут
                if (lost.putIfAbsent(en.getKey(), s) != null && s.be() != null) again.add(en);
                changed++;
            }
        }
        Map<UUID, CompoundTag> lostEnt = ENTITIES.computeIfAbsent(level.dimension(), k -> new HashMap<>());
        int dead = 0;
        for (Map.Entry<UUID, CompoundTag> en : ents.entrySet()) {
            Entity e = level.getEntity(en.getKey());
            if (e == null || e.isRemoved() || !e.isAlive()) {
                lostEnt.putIfAbsent(en.getKey(), en.getValue());
                dead++;
            }
        }
        // всё, что выпало при этом взрыве (обломки, содержимое, лут погибших), — убираем: оно вернётся при восстановлении
        for (Entity e : level.getEntities((Entity) null, box.inflate(3), e -> (e instanceof ItemEntity || e instanceof ExperienceOrb) && e.tickCount == 0 && !e.entityTags().contains(SPILLED))) {
            e.discard();
        }
        for (Map.Entry<Long, Saved> en : again) spill(level, BlockPos.of(en.getKey()), en.getValue());
        lastExplosionTick = level.getServer().getTickCount();
        nextPass = 0;
        if (changed > 0 || dead > 0) markDirty();
        if (cfg.debug && (changed > 0 || dead > 0)) {
            BplaThreat.LOG.info("[RESTORE] запомнено: блоков {}, сущностей {} (всего ждут: {} / {})", changed, dead, pendingBlocks(), pendingEntities());
        }
    }

    /** Высыпать содержимое сохранённого блока: сам он на место уже не вернётся, но вещи пропадать не должны. */
    private static void spill(ServerLevel level, BlockPos p, Saved s) {
        try {
            if (!(BlockEntity.loadStatic(p, s.state(), s.be(), level.registryAccess()) instanceof Container c)) return;
            BlockPos at = p;
            for (int k = 0; k < 8 && !level.getBlockState(at).getCollisionShape(level, at).isEmpty(); k++) at = at.above();
            int n = 0;
            for (int i = 0; i < c.getContainerSize(); i++) {
                ItemStack st = c.getItem(i);
                if (st.isEmpty()) continue;
                ItemEntity ie = new ItemEntity(level, at.getX() + 0.5, at.getY() + 0.3, at.getZ() + 0.5, st.copy());
                ie.addTag(SPILLED);                          // второй взрыв в тот же тик не должен убрать их как «обломки»
                level.addFreshEntity(ie);
                n++;
            }
            if (n > 0) BplaThreat.LOG.info("[RESTORE] место {} занято — вещи из контейнера выложены рядом ({})", p.toShortString(), n);
        } catch (Exception e) {
            BplaThreat.LOG.warn("[RESTORE] не удалось вернуть вещи из {}: {}", p.toShortString(), e.toString());
        }
    }

    /** На этом месте уже стоит тот же контейнер с тем же содержимым (мир сохранился позже, чем наш список). */
    private static boolean sameContents(ServerLevel level, BlockPos p, Saved s) {
        BlockEntity be = level.getBlockEntity(p);
        return be != null && s.be().equals(be.saveWithFullMetadata(level.registryAccess()));
    }

    /**
     * Блок возвращается туда, где кто-то стоит. Раньше жителей, собак и коров, забредших в воронку, замуровывало, и они задыхались,
     * а вокруг игрока смыкалась земля. Теперь тот, кому есть куда шагнуть, отходит (игрок — сам, блок его подождёт),
     * а стоящего на дне воронки поднимает вместе с землёй.
     *
     * @return false — здесь игрок, блок вернём позже
     */
    private static boolean makeRoom(ServerLevel level, BlockPos p, BlockState state, Map<Long, Saved> pending) {
        VoxelShape shape = state.getCollisionShape(level, p);
        AABB solid = shape.isEmpty() ? null : shape.bounds().move(p);
        for (LivingEntity e : level.getEntitiesOfClass(LivingEntity.class, new AABB(p), x -> !x.isSpectator() && !(x instanceof BusEntity))) {
            boolean player = e instanceof Player;
            if (!player && (solid == null || e.isPassenger() || !e.getBoundingBox().intersects(solid))) continue;     // трава и цветы никому не мешают
            Vec3 aside = stepAside(level, e, pending);
            if (player && (solid == null || e.isPassenger() || aside != null)) return false;
            if (aside != null) e.teleportTo(aside.x, aside.y, aside.z);
            else lift(level, e, solid.maxY);
        }
        return true;
    }

    /** Свободная клетка рядом, на той же высоте, куда ничего не вернётся. На дне воронки таких нет. */
    private static Vec3 stepAside(ServerLevel level, LivingEntity e, Map<Long, Saved> pending) {
        for (Direction d : Direction.Plane.HORIZONTAL) {
            BlockPos c = e.blockPosition().relative(d);
            if (pending.containsKey(c.asLong()) || pending.containsKey(c.above().asLong())) continue;
            Vec3 to = new Vec3(c.getX() + 0.5, e.getY(), c.getZ() + 0.5);
            if (level.noCollision(e, e.getBoundingBox().move(to.subtract(e.position())))) return to;
        }
        return null;
    }

    /** Поставить на вернувшийся блок (или на первое свободное место над ним). */
    private static void lift(ServerLevel level, LivingEntity e, double top) {
        AABB box = e.getBoundingBox();
        for (int k = 0; k < 24; k++, top = Math.floor(top) + 1) {
            if (!level.noCollision(e, box.move(0, top - box.minY, 0))) continue;
            e.teleportTo(e.getX(), top, e.getZ());
            return;
        }
    }

    // ================= Восстановление =================

    /** Раньше этого тика не пробовать: прошлый проход ничего не вернул (чанки не загружены). */
    private static long nextPass;

    public static void tick(MinecraftServer server) {
        if (server.getTickCount() < nextPass) return;
        int before = pendingBlocks() + pendingEntities();
        if (before == 0) return;
        pass(server);
        // ничего не вернулось — оставшееся лежит в незагруженных чанках. Раньше список сортировался, а существа
        // разбирались из NBT каждый тик, пока кто-нибудь туда не придёт; теперь — раз в 2 секунды
        if (restoring && pendingBlocks() + pendingEntities() == before) nextPass = server.getTickCount() + 40;
    }

    private static void pass(MinecraftServer server) {
        BplaConfig cfg = BplaConfig.get();
        if (!restoring) {
            if (ThreatManager.isAlert() || BallisticManager.isActive()) return;
            if (server.getTickCount() - lastExplosionTick < cfg.restoreDelaySeconds * 20L) return;
            restoring = true;
            if (cfg.debug) BplaThreat.LOG.info("[RESTORE] начинаю: блоков {}, сущностей {}", pendingBlocks(), pendingEntities());
        }
        // новая атака — ждём следующего отбоя
        if (ThreatManager.isAlert() || BallisticManager.isActive()) {
            restoring = false;
            return;
        }
        int budget = Math.max(20, cfg.restoreBlocksPerTick);
        for (ServerLevel level : server.getAllLevels()) {
            Map<Long, Saved> map = BLOCKS.get(level.dimension());
            if (map == null || map.isEmpty()) continue;
            var reg = level.registryAccess();
            // снизу вверх: сначала опоры, потом то, что на них держится
            List<Long> keys = new ArrayList<>(map.keySet());
            keys.sort(Comparator.comparingInt(k -> BlockPos.getY(k)));
            for (Long k : keys) {
                if (budget <= 0) break;
                BlockPos p = BlockPos.of(k);
                if (!level.isLoaded(p)) continue;                      // чанк не загружен — вернём позже
                Saved s = map.get(k);
                BlockState cur = level.getBlockState(p);
                // вода и лава — свободное место, а затопленная ступенька или сундук — уже чья-то постройка
                boolean fluid = !cur.getFluidState().isEmpty() && !cur.hasProperty(BlockStateProperties.WATERLOGGED);
                boolean free = cur.isAir() || cur.getBlock() instanceof BaseFireBlock || cur.canBeReplaced() || fluid;
                if (free && !makeRoom(level, p, s.state(), map)) continue;
                map.remove(k);
                budget--;
                markDirty();
                if (!free) { // игрок уже что-то поставил сюда (или осыпался песок) — блок не трогаем, а вещи из сундука отдаём
                    if (s.be() != null && !sameContents(level, p, s)) spill(level, p, s);
                    continue;
                }
                level.setBlock(p, s.state(), 2 | 16);
                if (s.be() != null) {
                    BlockEntity be = level.getBlockEntity(p);
                    if (be != null) {
                        try {
                            be.loadWithComponents(TagValueInput.create(ProblemReporter.DISCARDING, reg, s.be()));
                            be.setChanged();
                        } catch (Exception ignored) {
                        }
                    }
                }
            }
            if (map.isEmpty()) {
                // блоки вернулись — гасим огонь и уведомляем соседей
                if (cfg.debug) BplaThreat.LOG.info("[RESTORE] блоки в {} восстановлены", level.dimension().identifier());
            }
        }
        if (budget <= 0 || pendingBlocks() > 0 && anyLoaded(server)) return;
        // сущности — после блоков (чтобы рамкам было на чём висеть)
        for (ServerLevel level : server.getAllLevels()) {
            Map<UUID, CompoundTag> map = ENTITIES.get(level.dimension());
            if (map == null || map.isEmpty()) continue;
            var reg = level.registryAccess();
            Iterator<Map.Entry<UUID, CompoundTag>> it = map.entrySet().iterator();
            while (it.hasNext()) {
                Map.Entry<UUID, CompoundTag> en = it.next();
                Entity existing = level.getEntity(en.getKey());
                markDirty();
                if (existing != null && existing.isAlive()) { it.remove(); continue; }
                if (existing != null) existing.discard();
                try {
                    Entity e = EntityType.loadEntityRecursive(TagValueInput.create(ProblemReporter.DISCARDING, reg, en.getValue()),
                            level, EntitySpawnReason.LOAD, x -> x);
                    if (e != null) {
                        if (!level.isLoaded(e.blockPosition())) continue;
                        if (e instanceof LivingEntity le) {
                            le.setHealth(le.getMaxHealth());
                            le.clearFire();
                        }
                        level.addFreshEntity(e);
                    }
                } catch (Exception ignored) {
                }
                it.remove();
            }
        }
        if (pendingBlocks() == 0 && pendingEntities() == 0) {
            restoring = false;
            if (cfg.debug) BplaThreat.LOG.info("[RESTORE] всё восстановлено");
        }
    }

    private static boolean anyLoaded(MinecraftServer server) {
        for (ServerLevel level : server.getAllLevels()) {
            Map<Long, Saved> map = BLOCKS.get(level.dimension());
            if (map == null) continue;
            for (Long k : map.keySet()) if (level.isLoaded(BlockPos.of(k))) return true;
        }
        return false;
    }

    /** В этом измерении погибших возвращать не нужно: место отстраивают заново вместе со всем, что там было (учебка после удара). */
    public static void forgetEntities(ResourceKey<Level> dim) {
        if (ENTITIES.remove(dim) != null) markDirty();
    }

    /** Вернуть всё сразу (команда /bpla restore). */
    public static void restoreNow() {
        lastExplosionTick = -1_000_000;
        nextPass = 0;
        restoring = pendingBlocks() + pendingEntities() > 0;           // нечего возвращать — иначе следующая воронка заросла бы в тот же миг
    }

    /** Здесь был блок, и он ещё вернётся. */
    public static boolean pending(ServerLevel level, BlockPos p) {
        Map<Long, Saved> map = BLOCKS.get(level.dimension());
        return map != null && map.containsKey(p.asLong());
    }

    // ================= Сохранение между перезапусками =================
    // Данные пишутся штатным механизмом мира (BplaSavedData, папка мира data/) при каждом
    // автосохранении, поэтому воронки переживают и падение сервера. Старый файл bpla_restore.dat
    // (до этой версии писался только при нормальной остановке) читается один раз и переименовывается.

    private static final net.minecraft.world.level.saveddata.SavedDataType<BplaSavedData> TYPE =
            BplaSavedData.type("restore", Restore::write);
    private static BplaSavedData data;

    /** Пометить данные изменёнными: их запишет ближайшее автосохранение мира. */
    static void markDirty() {
        if (data != null) data.setDirty();
    }

    private static Path legacyFile(MinecraftServer server) {
        return server.getWorldPath(LevelResource.ROOT).resolve("bpla_restore.dat");
    }

    /** Текущее состояние в NBT (вызывается при сохранении мира, в потоке сервера). */
    static CompoundTag write() {
        CompoundTag root = new CompoundTag();
        ListTag blocks = new ListTag();
        for (Map.Entry<ResourceKey<Level>, Map<Long, Saved>> d : BLOCKS.entrySet()) {
            for (Map.Entry<Long, Saved> en : d.getValue().entrySet()) {
                CompoundTag t = new CompoundTag();
                t.putString("dim", d.getKey().identifier().toString());
                t.putLong("pos", en.getKey());
                t.put("state", NbtUtils.writeBlockState(en.getValue().state()));
                if (en.getValue().be() != null) t.put("be", en.getValue().be());
                blocks.add(t);
            }
        }
        ListTag ents = new ListTag();
        for (Map.Entry<ResourceKey<Level>, Map<UUID, CompoundTag>> d : ENTITIES.entrySet()) {
            for (CompoundTag e : d.getValue().values()) {
                CompoundTag t = new CompoundTag();
                t.putString("dim", d.getKey().identifier().toString());
                t.put("e", e);
                ents.add(t);
            }
        }
        root.put("blocks", blocks);
        root.put("entities", ents);
        return root;
    }

    private static void read(MinecraftServer server, CompoundTag root) {
        var blockLookup = server.registryAccess().lookupOrThrow(Registries.BLOCK);
        for (var tag : root.getListOrEmpty("blocks")) {
            if (!(tag instanceof CompoundTag t)) continue;
            ResourceKey<Level> dim = ResourceKey.create(Registries.DIMENSION, Identifier.parse(t.getStringOr("dim", "minecraft:overworld")));
            BlockState st = NbtUtils.readBlockState(blockLookup, t.getCompoundOrEmpty("state"));
            CompoundTag be = t.contains("be") ? t.getCompoundOrEmpty("be") : null;
            BLOCKS.computeIfAbsent(dim, k -> new HashMap<>()).put(t.getLongOr("pos", 0L), new Saved(st, be));
        }
        for (var tag : root.getListOrEmpty("entities")) {
            if (!(tag instanceof CompoundTag t)) continue;
            ResourceKey<Level> dim = ResourceKey.create(Registries.DIMENSION, Identifier.parse(t.getStringOr("dim", "minecraft:overworld")));
            ENTITIES.computeIfAbsent(dim, k -> new LinkedHashMap<>()).put(UUID.randomUUID(), t.getCompoundOrEmpty("e"));
        }
    }

    /** Запуск сервера: данные из хранилища мира, а если их ещё нет — из старого файла. */
    public static void load(MinecraftServer server) {
        clear();
        lastExplosionTick = -1_000_000; // после перезапуска — восстановить при первой возможности
        try {
            data = BplaSavedData.get(server, TYPE);
            if (data.loaded() != null) {
                read(server, data.loaded());
            } else {
                Path f = legacyFile(server);
                if (Files.exists(f)) {
                    read(server, NbtIo.readCompressed(f, NbtAccounter.unlimitedHeap()));
                    data.setDirty();
                    Files.move(f, f.resolveSibling("bpla_restore.dat.migrated"), java.nio.file.StandardCopyOption.REPLACE_EXISTING);
                    BplaThreat.LOG.info("Восстановление: старый bpla_restore.dat перенесён в данные мира");
                }
            }
            if (pendingBlocks() + pendingEntities() > 0)
                BplaThreat.LOG.info("Восстановление: ждут {} блоков и {} сущностей", pendingBlocks(), pendingEntities());
        } catch (Exception e) {
            BplaThreat.LOG.warn("Не удалось прочитать данные восстановления: {}", e.toString());
        }
    }

    /** Остановка сервера: данные уже записаны вместе с миром — просто очищаем память. */
    public static void clear() {
        BLOCKS.clear();
        ENTITIES.clear();
        restoring = false;
        nextPass = 0;
        data = null;
    }
}
