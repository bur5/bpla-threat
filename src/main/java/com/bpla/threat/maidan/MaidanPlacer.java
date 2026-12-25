package com.bpla.threat.maidan;

import com.bpla.threat.BplaConfig;
import com.bpla.threat.ModEntities;
import com.bpla.threat.entity.ProtesterEntity;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.Registries;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.Identifier;
import net.minecraft.resources.ResourceKey;
import net.minecraft.util.RandomSource;
import net.minecraft.world.item.DyeColor;
import net.minecraft.world.level.WorldGenLevel;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.Rotation;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.entity.RandomizableContainerBlockEntity;
import net.minecraft.world.level.block.entity.SignBlockEntity;
import net.minecraft.world.level.block.entity.SignText;
import net.minecraft.world.level.block.entity.SignTextSlot;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.levelgen.structure.BoundingBox;

import java.util.ArrayList;
import java.util.List;

/** Ставит Майдан в мир — только в пределах переданного box (одного чанка при генерации или всего сразу командой). */
public final class MaidanPlacer {
    private MaidanPlacer() {
    }

    /** Размер по X/Z в мире с учётом поворота. */
    public static int sizeX(Rotation r) {
        MaidanData m = MaidanData.get();
        return (r == Rotation.CLOCKWISE_90 || r == Rotation.COUNTERCLOCKWISE_90) ? m.d : m.w;
    }

    public static int sizeZ(Rotation r) {
        MaidanData m = MaidanData.get();
        return (r == Rotation.CLOCKWISE_90 || r == Rotation.COUNTERCLOCKWISE_90) ? m.w : m.d;
    }

    /** Мировой бокс сцены. origin — угол сцены (min x, y дна сцены, min z). */
    public static BoundingBox box(BlockPos origin, Rotation r) {
        MaidanData m = MaidanData.get();
        return new BoundingBox(origin.getX(), origin.getY(), origin.getZ(),
                origin.getX() + sizeX(r) - 1, origin.getY() + m.h - 1, origin.getZ() + sizeZ(r) - 1);
    }

    /** Шаблон (tx, tz) → смещение в мире. */
    public static int[] toWorld(int tx, int tz, Rotation r) {
        if (r == Rotation.NONE) return new int[]{tx, tz};     // учебка стоит без поворота: ради неё большой шаблон посреди игры не загружаем
        MaidanData m = MaidanData.get();
        return switch (r) {
            case NONE -> new int[]{tx, tz};
            case CLOCKWISE_90 -> new int[]{m.d - 1 - tz, tx};
            case CLOCKWISE_180 -> new int[]{m.w - 1 - tx, m.d - 1 - tz};
            case COUNTERCLOCKWISE_90 -> new int[]{tz, m.w - 1 - tx};
        };
    }

    /** Смещение в мире → шаблон (tx, tz). */
    private static int[] toTemplate(int lx, int lz, Rotation r) {
        if (r == Rotation.NONE) return new int[]{lx, lz};
        MaidanData m = MaidanData.get();
        return switch (r) {
            case NONE -> new int[]{lx, lz};
            case CLOCKWISE_90 -> new int[]{lz, m.d - 1 - lx};
            case CLOCKWISE_180 -> new int[]{m.w - 1 - lx, m.d - 1 - lz};
            case COUNTERCLOCKWISE_90 -> new int[]{m.w - 1 - lz, lx};
        };
    }

    public static BlockPos worldPos(BlockPos origin, Rotation r, int tx, int ty, int tz) {
        int[] o = toWorld(tx, tz, r);
        return new BlockPos(origin.getX() + o[0], origin.getY() + ty, origin.getZ() + o[1]);
    }

    /** Данные блоков (еда в кострах и печах), картины и рамки, ванильные деревья — только в ядре (вне пояса). */
    private static void placeExtras(WorldGenLevel level, BoundingBox clip, BlockPos origin, Rotation rot, RandomSource random, MaidanData m) {
        for (MaidanData.BlockData b : m.blockData) {
            BlockPos wp = worldPos(origin, rot, b.x(), b.y(), b.z());
            if (!clip.isInside(wp)) continue;
            BlockEntity be = level.getBlockEntity(wp);
            if (be == null) continue;
            try {
                net.minecraft.nbt.CompoundTag t = net.minecraft.nbt.TagParser.parseCompoundFully(b.snbt());
                be.loadCustomOnly(net.minecraft.world.level.storage.TagValueInput.create(
                        net.minecraft.util.ProblemReporter.DISCARDING, level.registryAccess(), t));
                be.setChanged();
            } catch (Exception e) {
                com.bpla.threat.BplaThreat.LOG.warn("Майдан: данные блока {} не прочитаны: {}", b.snbt(), e.toString());
            }
        }
        var paintings = level.registryAccess().lookupOrThrow(Registries.PAINTING_VARIANT);
        for (MaidanData.Deco d : m.decos) {
            BlockPos wp = worldPos(origin, rot, d.x(), d.y(), d.z());
            if (!clip.isInside(wp)) continue;
            net.minecraft.core.Direction dir = rot.rotate(net.minecraft.core.Direction.from3DDataValue(d.facing()));
            net.minecraft.server.level.ServerLevel sl = level.getLevel();
            try {
                if (d.kind() == 4) {
                    // манекен (стойка для брони) в окрашенной кожаной одежде: id — цвет RRGGBB, rot — набор вещей
                    var st = new net.minecraft.world.entity.decoration.ArmorStand(sl, wp.getX() + 0.5, wp.getY(), wp.getZ() + 0.5);
                    st.setYRot(dir.toYRot());
                    st.setYBodyRot(dir.toYRot());
                    st.setYHeadRot(dir.toYRot());
                    String cid = d.id();
                    boolean helmet = cid.startsWith("h");          // каска самообороны
                    if (helmet) cid = cid.substring(1);
                    int rgb = Integer.parseInt(cid, 16);
                    var color = new net.minecraft.world.item.component.DyedItemColor(rgb);
                    net.minecraft.world.item.Item[] items = {net.minecraft.world.item.Items.LEATHER_HELMET, net.minecraft.world.item.Items.LEATHER_CHESTPLATE,
                            net.minecraft.world.item.Items.LEATHER_LEGGINGS, net.minecraft.world.item.Items.LEATHER_BOOTS};
                    net.minecraft.world.entity.EquipmentSlot[] slots = {net.minecraft.world.entity.EquipmentSlot.HEAD, net.minecraft.world.entity.EquipmentSlot.CHEST,
                            net.minecraft.world.entity.EquipmentSlot.LEGS, net.minecraft.world.entity.EquipmentSlot.FEET};
                    for (int k = 0; k < 4; k++) {
                        if ((d.rot() >> k & 1) == 0) continue;
                        var stack = new net.minecraft.world.item.ItemStack(items[k]);
                        stack.set(net.minecraft.core.component.DataComponents.DYED_COLOR, color);
                        st.setItemSlot(slots[k], stack);
                    }
                    if (helmet) st.setItemSlot(net.minecraft.world.entity.EquipmentSlot.HEAD, new net.minecraft.world.item.ItemStack(net.minecraft.world.item.Items.IRON_HELMET));
                    level.addFreshEntity(st);
                } else if (d.kind() == 1) {
                    var holder = paintings.get(ResourceKey.create(Registries.PAINTING_VARIANT, Identifier.parse(d.id())));
                    if (holder.isEmpty()) continue;
                    var pt = new net.minecraft.world.entity.decoration.painting.Painting(sl, wp, dir, holder.get());
                    level.addFreshEntity(pt);
                } else {
                    var item = net.minecraft.core.registries.BuiltInRegistries.ITEM.getValue(Identifier.parse(d.id()));
                    net.minecraft.world.entity.decoration.ItemFrame fr = new net.minecraft.world.entity.decoration.ItemFrame(sl, wp, dir);
                    fr.setItem(new net.minecraft.world.item.ItemStack(item), false);
                    fr.setRotation(d.rot());
                    level.addFreshEntity(fr);
                }
            } catch (Exception e) {
                com.bpla.threat.BplaThreat.LOG.warn("Майдан: сущность {} не поставлена: {}", d.id(), e.toString());
            }
        }
        for (MaidanData.Tree t : m.trees) {
            BlockPos wp = worldPos(origin, rot, t.x(), t.y(), t.z());
            if (!clip.isInside(wp)) continue;
            MaidanTrees.grow(level, wp, t.kind(), random);
        }
    }

    public static void place(WorldGenLevel level, BoundingBox clip, BlockPos origin, Rotation rot, RandomSource random, boolean spawnPeople) {
        place(level, clip, origin, rot, random, spawnPeople, MaidanData.get());
    }

    public static void place(WorldGenLevel level, BoundingBox clip, BlockPos origin, Rotation rot, RandomSource random, boolean spawnPeople, MaidanData m) {
        BoundingBox full = rot == Rotation.NONE
                ? new BoundingBox(origin.getX(), origin.getY(), origin.getZ(), origin.getX() + m.w - 1, origin.getY() + m.h - 1, origin.getZ() + m.d - 1)
                : box(origin, rot);
        int x0 = Math.max(clip.minX(), full.minX()), x1 = Math.min(clip.maxX(), full.maxX());
        int z0 = Math.max(clip.minZ(), full.minZ()), z1 = Math.min(clip.maxZ(), full.maxZ());
        if (x0 > x1 || z0 > z1) return;

        BlockState[] rotated = new BlockState[m.palette.length];
        for (int i = 0; i < rotated.length; i++) rotated[i] = m.palette[i] == null ? null : m.palette[i].rotate(rot);
        BlockState air = Blocks.AIR.defaultBlockState();
        BlockState dirt = Blocks.DIRT.defaultBlockState();
        BlockState stone = Blocks.STONE.defaultBlockState();
        boolean snow = BplaConfig.get().maidanSnow;
        BlockPos.MutableBlockPos p = new BlockPos.MutableBlockPos();
        int minY = level.getMinY();

        // естественная высота рельефа (до постройки) — по генератору мира, одинаково для любого порядка генерации чанков
        net.minecraft.server.level.ServerLevel sl = level.getLevel();
        net.minecraft.world.level.chunk.ChunkGenerator gen = sl.getChunkSource().getGenerator();
        net.minecraft.world.level.levelgen.RandomState rs = sl.getChunkSource().randomState();
        int base = origin.getY() + m.ground - 1;                 // мировой Y верхнего блока мостовой Крещатика
        BlockState grass = Blocks.GRASS_BLOCK.defaultBlockState();
        BlockState stoneBricks = Blocks.STONE_BRICKS.defaultBlockState();

        for (int wx = x0; wx <= x1; wx++) {
            for (int wz = z0; wz <= z1; wz++) {
                int[] t = toTemplate(wx - origin.getX(), wz - origin.getZ(), rot);
                int tx = t[0], tz = t[1];
                int belt = m.beltAt(tx, tz);
                int shift = 0;
                if (belt > 0 && m.beltWidth > 0) {
                    // переходный пояс: поверхность плавно идёт от уровня Майдана к естественному рельефу
                    int nat = gen.getBaseHeight(wx, wz, net.minecraft.world.level.levelgen.Heightmap.Types.OCEAN_FLOOR_WG, level, rs) - 1;
                    // уровень, от которого начинается пояс: верхний твёрдый блок шаблона в этой колонке (продолжение края площади)
                    int tTop = m.ground - 1;
                    for (int ty = m.h - 1; ty >= 0; ty--) {
                        int v = m.at(tx, ty, tz);
                        if (v > MaidanData.FILL_STONE && m.palette[v] != null && m.palette[v].isSolid()) { tTop = ty; break; }
                    }
                    int colBase = origin.getY() + tTop;
                    double k = belt / (double) (m.beltWidth + 1);
                    double sm = k * k * (3 - 2 * k);
                    int hTop = (int) Math.round(colBase + (nat - colBase) * sm);
                    // уклон круче 1:3 — террасы по 3 блока с подпорными стенками из каменного кирпича (без земляных обрывов)
                    boolean steep = Math.abs(nat - colBase) * 3 > m.beltWidth;
                    if (steep) hTop = colBase + Math.round((hTop - colBase) / 3.0f) * 3;
                    shift = hTop - colBase;
                    // срезаем то, что выше новой поверхности (холм, деревья)
                    for (int wy = hTop + 1; wy <= Math.max(nat, hTop) + 10 && wy < level.getMaxY(); wy++) {
                        p.set(wx, wy, wz);
                        if (!level.getBlockState(p).isAir()) level.setBlock(p, air, 2);
                    }
                    // досыпаем до новой поверхности; у террас верхние 3 блока под газоном — кирпичная подпорная стенка
                    for (int wy = hTop - 1; wy > Math.min(nat, hTop - 4) && wy > minY; wy--) {
                        p.set(wx, wy, wz);
                        BlockState cur = level.getBlockState(p);
                        boolean wallPart = steep && hTop - wy <= 3;
                        if (wallPart) level.setBlock(p, (wx + wy + wz) % 7 == 0 ? Blocks.MOSSY_STONE_BRICKS.defaultBlockState() : stoneBricks, 2);
                        else if (wy > nat && (cur.isAir() || cur.canBeReplaced() || !cur.getFluidState().isEmpty()))
                            level.setBlock(p, (hTop - wy) > 3 ? stone : dirt, 2);
                    }
                    p.set(wx, hTop, wz);
                    level.setBlock(p, grass, 2);
                    if (snow && hTop + 1 < level.getMaxY()) {
                        p.set(wx, hTop + 1, wz);
                        if (level.getBlockState(p).isAir() && random.nextFloat() < 0.8f) level.setBlock(p, Blocks.SNOW.defaultBlockState(), 2);
                    }
                }
                int topSolid = -1;
                boolean treeCol = m.treeZone.get(tx * m.d + tz);
                for (int ty = 0; ty < m.h; ty++) {
                    int v = m.at(tx, ty, tz);
                    if (v == MaidanData.KEEP) continue;
                    int wy = origin.getY() + ty + shift;
                    if (wy < minY || wy >= level.getMaxY()) continue;
                    p.set(wx, wy, wz);
                    BlockState target;
                    if (v == MaidanData.AIR) {
                        // дерево из соседнего чанка уже выросло — не стираем его листву и ствол
                        if (treeCol && ty >= m.ground - 2) {
                            BlockState cur = level.getBlockState(p);
                            if (cur.is(net.minecraft.tags.BlockTags.LEAVES) || cur.is(net.minecraft.tags.BlockTags.LOGS)) continue;
                        }
                        target = air;
                    } else if (v == MaidanData.FILL_DIRT || v == MaidanData.FILL_STONE) {
                        BlockState cur = level.getBlockState(p);
                        if (!(cur.isAir() || cur.canBeReplaced() || !cur.getFluidState().isEmpty())) continue;
                        target = v == MaidanData.FILL_DIRT ? dirt : stone;
                    } else {
                        target = rotated[v];
                        if (target.isSolid()) topSolid = wy;
                    }
                    level.setBlock(p, target, 2);
                }
                if (belt > 0) continue;
                // фундамент под сценой: досыпаем до земли, чтобы ничего не висело
                for (int wy = origin.getY() - 1, k = 0; wy > minY && k < 24; wy--, k++) {
                    p.set(wx, wy, wz);
                    BlockState cur = level.getBlockState(p);
                    if (!(cur.isAir() || cur.canBeReplaced() || !cur.getFluidState().isEmpty())) break;
                    level.setBlock(p, stone, 2);
                }
                // холм выше сцены — срезаем
                for (int wy = origin.getY() + m.h, k = 0; wy < level.getMaxY() && k < 40; wy++, k++) {
                    p.set(wx, wy, wz);
                    if (level.getBlockState(p).isAir()) continue;
                    level.setBlock(p, air, 2);
                }
            }
        }

        // сундуки с лутом
        for (MaidanData.Chest c : m.chests) {
            BlockPos wp = worldPos(origin, rot, c.x(), c.y(), c.z());
            if (!clip.isInside(wp)) continue;
            BlockEntity be = level.getBlockEntity(wp);
            if (be instanceof RandomizableContainerBlockEntity rc) {
                rc.setLootTable(ResourceKey.create(Registries.LOOT_TABLE, Identifier.parse(c.loot())));
                rc.setLootTableSeed(random.nextLong());
            }
        }
        // таблички
        for (MaidanData.Sign s : m.signs) {
            BlockPos wp = worldPos(origin, rot, s.x(), s.y(), s.z());
            if (!clip.isInside(wp)) continue;
            if (level.getBlockEntity(wp) instanceof SignBlockEntity sign) {
                List<Component> lines = new ArrayList<>();
                for (String l : s.lines()) lines.add(Component.literal(l));
                // при генерации мира у таблички ещё нет уровня (setText упал бы) — записываем текст через данные блока
                net.minecraft.nbt.ListTag msgs = new net.minecraft.nbt.ListTag();
                for (String l : s.lines()) msgs.add(net.minecraft.nbt.StringTag.valueOf(l));
                net.minecraft.nbt.CompoundTag face = new net.minecraft.nbt.CompoundTag();
                face.put("messages", msgs);
                face.putString("color", "black");
                face.putBoolean("has_glowing_text", false);
                net.minecraft.nbt.CompoundTag t = new net.minecraft.nbt.CompoundTag();
                t.put("front_text", face);
                t.put("back_text", face.copy());
                t.putBoolean("is_waxed", true);
                sign.loadCustomOnly(net.minecraft.world.level.storage.TagValueInput.create(
                        net.minecraft.util.ProblemReporter.DISCARDING, level.registryAccess(), t));
            }
        }
        placeExtras(level, clip, origin, rot, random, m);
        // люди
        if (spawnPeople) {
            BlockPos rally = worldPos(origin, rot, m.rally[0], m.rally[1], m.rally[2]);
            for (MaidanData.Spawn s : m.spawns) {
                BlockPos wp = worldPos(origin, rot, s.x(), s.y(), s.z());
                if (!clip.isInside(wp)) continue;
                ProtesterEntity pe = new ProtesterEntity(ModEntities.PROTESTER, level.getLevel());
                pe.setPos(wp.getX() + 0.5, wp.getY(), wp.getZ() + 0.5);
                pe.setYRot(random.nextFloat() * 360f);
                pe.setPersistenceRequired();
                int[] f = m.fires.get(Math.min(s.fire(), m.fires.size() - 1));
                pe.setupMaidan(s.role(), rally, worldPos(origin, rot, f[0], f[1], f[2]));
                level.addFreshEntityWithPassengers(pe);
            }
        }
        // Постройка, которая появляется прямо в мире (учебка, дальний Майдан), ломает траву и цветы над заменённой землёй. Раньше всё это
        // оставалось лежать: в учебке — тысячи предметов, и сервер тормозил, когда туда попадал игрок
        if (level instanceof net.minecraft.server.level.ServerLevel live) {
            for (net.minecraft.world.entity.Entity e : live.getEntities((net.minecraft.world.entity.Entity) null, net.minecraft.world.phys.AABB.of(clip).inflate(2),
                    e -> e instanceof net.minecraft.world.entity.item.ItemEntity && e.tickCount == 0)) e.discard();
        }
    }
}
