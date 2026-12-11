package com.bpla.threat;

import com.bpla.threat.entity.DroneEntity;
import com.bpla.threat.entity.MissileEntity;
import net.minecraft.core.BlockPos;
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
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.EntitySpawnReason;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.ExperienceOrb;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.entity.projectile.Projectile;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.BaseFireBlock;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.storage.LevelResource;
import net.minecraft.world.level.storage.TagValueInput;
import net.minecraft.world.level.storage.TagValueOutput;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;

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
                    BlockEntity be = level.getBlockEntity(m);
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
                lost.putIfAbsent(en.getKey(), s);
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
        for (Entity e : level.getEntities((Entity) null, box.inflate(3), e -> (e instanceof ItemEntity || e instanceof ExperienceOrb) && e.tickCount == 0)) {
            e.discard();
        }
        lastExplosionTick = level.getServer().getTickCount();
        if (changed > 0 || dead > 0) markDirty();
        if (cfg.debug && (changed > 0 || dead > 0)) {
            BplaThreat.LOG.info("[RESTORE] запомнено: блоков {}, сущностей {} (всего ждут: {} / {})", changed, dead, pendingBlocks(), pendingEntities());
        }
    }

    // ================= Восстановление =================

    public static void tick(MinecraftServer server) {
        BplaConfig cfg = BplaConfig.get();
        if (BLOCKS.isEmpty() && ENTITIES.isEmpty()) return;
        if (pendingBlocks() == 0 && pendingEntities() == 0) return;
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
                if (!level.isLoaded(p)) continue; // чанк не загружен — вернём позже
                Saved s = map.remove(k);
                budget--;
                markDirty();
                BlockState cur = level.getBlockState(p);
                boolean free = cur.isAir() || cur.getBlock() instanceof BaseFireBlock || cur.canBeReplaced() || !cur.getFluidState().isEmpty();
                if (!free) continue; // игрок уже что-то поставил сюда — не трогаем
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

    /** Вернуть всё сразу (команда /bpla restore). */
    public static void restoreNow() {
        lastExplosionTick = -1_000_000;
        restoring = true;
    }

    // ================= Сохранение между перезапусками =================
    // Данные пишутся штатным механизмом мира (BplaSavedData → data/bpla_threat/restore.dat) при каждом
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
        data = null;
    }
}
