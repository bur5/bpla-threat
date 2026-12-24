package com.bpla.threat.shelter;

import com.bpla.threat.BplaThreat;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.StringTag;
import net.minecraft.nbt.TagParser;
import net.minecraft.resources.Identifier;
import net.minecraft.resources.ResourceKey;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.util.ProblemReporter;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.entity.monster.Enemy;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.entity.RandomizableContainerBlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.storage.TagValueInput;
import net.minecraft.world.phys.AABB;

/** Ставит укрытие в мир по чертежу. */
final class ShelterBuilder {
    private ShelterBuilder() {
    }

    /** Без обновления соседей: песок не осыпается, пока постройка не закончена. */
    private static final int FLAGS = 2 | 16;

    static Block block(String id) {
        return BuiltInRegistries.BLOCK.getValue(Identifier.withDefaultNamespace(id));
    }

    static void build(ServerLevel level, Shelter s) {
        ShelterBlueprint bp = s.blueprint();
        BlockState[] states = bp.states(s.wood);
        BlockState air = Blocks.AIR.defaultBlockState();
        // верхний слой и земля — как вокруг входа
        String g = BuiltInRegistries.BLOCK.getKey(level.getBlockState(s.entrance.below()).getBlock()).getPath();
        BlockState top, soil;
        switch (g) {
            case "sand", "sandstone" -> {
                top = Blocks.SAND.defaultBlockState();
                soil = Blocks.SANDSTONE.defaultBlockState();
            }
            case "red_sand", "red_sandstone" -> {
                top = Blocks.RED_SAND.defaultBlockState();
                soil = Blocks.RED_SANDSTONE.defaultBlockState();
            }
            case "podzol", "snow_block", "mycelium" -> {
                top = block(g).defaultBlockState();
                soil = Blocks.DIRT.defaultBlockState();
            }
            default -> {
                top = Blocks.GRASS_BLOCK.defaultBlockState();
                soil = Blocks.DIRT.defaultBlockState();
            }
        }
        BlockState path = g.contains("sand") ? null : block("dirt_path").defaultBlockState();
        boolean snowy = snowAround(level, s);
        // чудовища из пещер не должны остаться внутри
        BlockPos far = s.world(bp.w - 1, bp.h - 1, bp.d - 1), near = s.world(0, 0, 0);
        for (Mob m : level.getEntitiesOfClass(Mob.class, new AABB(near.getX(), near.getY(), near.getZ(), far.getX(), far.getY(), far.getZ()).inflate(1), e -> e instanceof Enemy))
            m.discard();

        BlockPos.MutableBlockPos p = new BlockPos.MutableBlockPos();
        for (int y = 0; y < bp.h; y++)
            for (int z = 0; z < bp.d; z++)
                for (int x = 0; x < bp.w; x++) {
                    byte c = bp.code(x, y, z);
                    if (c == ShelterBlueprint.KEEP) continue;
                    BlockPos w = s.world(x, y, z);
                    BlockState cur = level.getBlockState(w);
                    BlockState put = null;
                    switch (c) {
                        case ShelterBlueprint.SAFE, ShelterBlueprint.STAIR, ShelterBlueprint.CLEAR -> put = air;
                        case ShelterBlueprint.TOP -> put = ShelterSite.light(cur) ? top : null;
                        case ShelterBlueprint.SOIL -> put = ShelterSite.light(cur) ? soil : null;
                        case ShelterBlueprint.PATH -> {
                            boolean dirt = ShelterSite.light(cur) || cur.is(Blocks.GRASS_BLOCK) || cur.is(Blocks.DIRT) || cur.is(Blocks.PODZOL) || cur.is(Blocks.COARSE_DIRT);
                            put = dirt ? (path != null ? path : ShelterSite.light(cur) ? top : null) : null;
                        }
                        default -> put = bp.state(states, x, y, z).rotate(s.rot);
                    }
                    if (put != null && put != cur) level.setBlock(w, put, FLAGS);
                }
        // под стенами на склоне — подсыпка, чтобы ничего не висело
        for (int x = 0; x < bp.w; x++)
            for (int z = 0; z < bp.d; z++) {
                if (bp.surface[x * bp.d + z] == 0 || bp.low[x * bp.d + z] > bp.ground) continue;      // табличка на стене — не опора
                BlockPos w = s.world(x, bp.low[x * bp.d + z], z);
                for (int k = 1; k <= 5; k++) {
                    p.set(w.getX(), w.getY() - k, w.getZ());
                    if (!ShelterSite.light(level.getBlockState(p))) break;
                    level.setBlock(p, soil, FLAGS);
                }
            }
        for (ShelterBlueprint.Chest ch : bp.chests)
            if (level.getBlockEntity(s.world(ch.pos)) instanceof RandomizableContainerBlockEntity rc) {
                rc.setLootTable(ResourceKey.create(Registries.LOOT_TABLE, Identifier.parse(ch.loot)));
                rc.setLootTableSeed(level.getRandom().nextLong());
            }
        for (ShelterBlueprint.SignText t : bp.signs) sign(level, s.world(t.pos), t.lines, t.lines, t.color, t.glow);
        for (ShelterBlueprint.Data d : bp.data) {
            BlockEntity be = level.getBlockEntity(s.world(d.pos));
            if (be == null) continue;
            try {
                be.loadCustomOnly(TagValueInput.create(ProblemReporter.DISCARDING, level.registryAccess(), TagParser.parseCompoundFully(d.snbt)));
                be.setChanged();
            } catch (Exception e) {
                BplaThreat.LOG.warn("Укрытие: данные блока {} не прочитаны: {}", d.snbt, e.toString());
            }
        }
        for (ShelterBlueprint.Paint t : bp.paints) paint(level, s, t);
        if (snowy) snow(level, s);
        for (int[] v : bp.vents) vent(level, s.world(v));
    }

    /** Лежит ли вокруг снег: тогда и насыпь укрытия припорошена. */
    private static boolean snowAround(ServerLevel level, Shelter s) {
        int n = 0, all = 0;
        for (int dx = -8; dx <= 8; dx += 4)
            for (int dz = -8; dz <= 8; dz += 4) {
                int x = s.entrance.getX() + dx, z = s.entrance.getZ() + dz;
                all++;
                if (level.getBlockState(new BlockPos(x, ShelterSite.height(level, x, z), z)).is(Blocks.SNOW)) n++;
            }
        return n * 3 >= all;
    }

    private static void snow(ServerLevel level, Shelter s) {
        ShelterBlueprint bp = s.blueprint();
        BlockState grass = com.bpla.threat.maidan.MaidanData.parseState("minecraft:grass_block[snowy=true]");
        for (int x = 0; x < bp.w; x++)
            for (int z = 0; z < bp.d; z++) {
                if (bp.surface[x * bp.d + z] != 1) continue;
                BlockPos w = s.world(x, 0, z);
                BlockPos at = new BlockPos(w.getX(), ShelterSite.height(level, w.getX(), w.getZ()), w.getZ());
                if (!level.getBlockState(at).isAir() || !level.getBlockState(at.below()).is(Blocks.GRASS_BLOCK)) continue;
                level.setBlock(at.below(), grass, FLAGS);
                level.setBlock(at, Blocks.SNOW.defaultBlockState(), FLAGS);
            }
    }

    /** Надпись на стене — ванильный текстовый дисплей: видно издалека, взрывом не сносит. */
    private static void paint(ServerLevel level, Shelter s, ShelterBlueprint.Paint t) {
        double[] p = s.point(t.pos[0], t.pos[1], t.pos[2]);
        float yaw = s.rot.rotate(net.minecraft.core.Direction.NORTH).toYRot();
        String snbt = String.format(java.util.Locale.ROOT, "{id:\"minecraft:text_display\",Pos:[%.3fd,%.3fd,%.3fd],Rotation:[%.1ff,0f],"
                + "text:{text:\"%s\",color:\"white\",bold:true},background:0,brightness:{sky:15,block:12},"
                + "transformation:{left_rotation:[0f,0f,0f,1f],right_rotation:[0f,0f,0f,1f],translation:[0f,0f,0f],scale:[%.2ff,%.2ff,%.2ff]}}",
                p[0], p[1], p[2], yaw, t.text, t.scale, t.scale, t.scale);
        try {
            var e = net.minecraft.world.entity.EntityType.loadEntityRecursive(
                    TagValueInput.create(ProblemReporter.DISCARDING, level.registryAccess(), TagParser.parseCompoundFully(snbt)),
                    level, net.minecraft.world.entity.EntitySpawnReason.LOAD, x -> x);
            if (e != null) level.addFreshEntity(e);
        } catch (Exception ex) {
            BplaThreat.LOG.warn("Укрытие: надпись не создана: {}", ex.toString());
        }
    }

    /** Вентиляционный «грибок» над залом — если на поверхности природный грунт и свободно. */
    private static void vent(ServerLevel level, BlockPos from) {
        int y = ShelterSite.height(level, from.getX(), from.getZ());
        BlockPos at = new BlockPos(from.getX(), y, from.getZ());
        if (y <= from.getY() || !ShelterSite.natural(level.getBlockState(at.below()))) return;
        for (int dx = -1; dx <= 1; dx++)
            for (int dz = -1; dz <= 1; dz++)
                for (int dy = 0; dy <= 1; dy++) {
                    BlockState st = level.getBlockState(at.offset(dx, dy, dz));
                    if (!ShelterSite.light(st) && (dx == 0 && dz == 0 || !ShelterSite.natural(st))) return;
                }
        level.setBlock(at, block("andesite_wall").defaultBlockState(), FLAGS);
        level.setBlock(at.above(), block("smooth_stone_slab").defaultBlockState(), FLAGS);
    }

    static void sign(ServerLevel level, BlockPos at, String[] front, String[] back, String color, boolean glow) {
        BlockEntity be = level.getBlockEntity(at);
        if (be == null) return;
        CompoundTag t = new CompoundTag();
        t.put("front_text", face(front, color, glow));
        t.put("back_text", face(back, color, glow));
        t.putBoolean("is_waxed", true);
        be.loadCustomOnly(TagValueInput.create(ProblemReporter.DISCARDING, level.registryAccess(), t));
        be.setChanged();
        BlockState st = level.getBlockState(at);
        level.sendBlockUpdated(at, st, st, 2);
    }

    private static CompoundTag face(String[] lines, String color, boolean glow) {
        ListTag msgs = new ListTag();
        for (int i = 0; i < 4; i++) msgs.add(StringTag.valueOf(i < lines.length ? lines[i] : ""));
        CompoundTag f = new CompoundTag();
        f.put("messages", msgs);
        f.putString("color", color);
        f.putBoolean("has_glowing_text", glow);
        return f;
    }

    /** Сколько блоков постройки отсутствует или заменено. */
    static int missing(ServerLevel level, Shelter s) {
        ShelterBlueprint bp = s.blueprint();
        BlockState[] states = bp.states(s.wood);
        int n = 0;
        for (int y = 0; y < bp.h; y++)
            for (int z = 0; z < bp.d; z++)
                for (int x = 0; x < bp.w; x++)
                    if (bp.code(x, y, z) == ShelterBlueprint.BLOCK
                            && level.getBlockState(s.world(x, y, z)).getBlock() != bp.state(states, x, y, z).getBlock()) n++;
        return n;
    }
}
