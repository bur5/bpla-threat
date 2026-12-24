package com.bpla.threat.tcc;

import com.bpla.threat.BplaThreat;
import com.bpla.threat.Restore;
import com.bpla.threat.maidan.MaidanFar;
import com.google.gson.JsonElement;
import net.fabricmc.fabric.api.command.v2.CommandRegistrationCallback;
import net.minecraft.commands.Commands;
import net.minecraft.core.BlockPos;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.Container;
import net.minecraft.world.entity.EntityTypes;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.entity.npc.villager.Villager;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.BlockStateProperties;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;

import java.util.List;

/**
 * Автотесты ошибок из ревью 24 декабря (docs/review-2026-12-24.md). Работают только в CI: команда
 * /bpla_selftest появляется, только если в папке сервера лежит файл bpla_selftest.flag. Каждая проверка пишет в лог
 * строку «SELFTEST имя OK|FAIL …», итог сверяет ci/verify.sh.
 */
public final class SelfTest {
    private SelfTest() {
    }

    private static final BlockPos A = new BlockPos(4, 250, 4), B = new BlockPos(8, 250, 4), C = new BlockPos(12, 250, 4), V = new BlockPos(8, 251, 12);
    private static int step = -1;
    private static boolean waiting;
    private static long since;

    public static void register() {
        CommandRegistrationCallback.EVENT.register((d, reg, env) -> d.register(Commands.literal("bpla_selftest")
                .requires(Commands.hasPermission(Commands.LEVEL_GAMEMASTERS))
                .then(Commands.literal("run").executes(c -> {
                    run(c.getSource().getServer());
                    return 1;
                }))
                .then(Commands.literal("maidan_mark").executes(c -> maidan(c.getSource().getServer(), true)))
                .then(Commands.literal("maidan_verify").executes(c -> maidan(c.getSource().getServer(), false)))));
        net.fabricmc.fabric.api.event.lifecycle.v1.ServerTickEvents.END_SERVER_TICK.register(SelfTest::tick);
    }

    private static void result(String name, boolean ok, Object details) {
        BplaThreat.LOG.info("SELFTEST {} {} {}", name, ok ? "OK" : "FAIL", details);
    }

    private static void run(MinecraftServer server) {
        ServerLevel ow = server.overworld();
        try {
            home(server, ow);
            camp(server);
            ow.setChunkForced(0, 0, true);
            ow.getChunk(0, 0);
            waiting = true;                 // дальше — tick(): существа чанка подгружаются в другом потоке
        } catch (Exception e) {
            BplaThreat.LOG.error("SELFTEST exception FAIL", e);
        }
    }

    /** Побег: дом в чанке, который давно выгружен. raw — что ставил старый код (дно мира). */
    private static void home(MinecraftServer server, ServerLevel ow) {
        int x = 20000, z = 20000;
        int raw = Math.max(ow.getHeight(Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, x, z), ow.getMinY() + 1);
        TccCamp.Spot s = TccCamp.homeSpot(ow, x + 0.5, 70, z + 0.5);
        BlockPos p = BlockPos.containing(s.at());
        boolean ok = s.level() == ow && p.getY() > ow.getMinY() + 40 && !ow.getBlockState(p.below()).isAir() && !ow.getBlockState(p).isSolid();
        result("HOME_OVERWORLD", ok, "old_y=" + raw + " new_y=" + p.getY() + " floor=" + ow.getBlockState(p.below()));
        ServerLevel nether = server.getLevel(Level.NETHER);
        if (nether == null) return;
        TccCamp.Spot n = TccCamp.homeSpot(nether, 1000.5, 70, 1000.5);
        result("HOME_NETHER", n.level() != nether || n.at().y < 125, n.level().dimension().identifier() + " y=" + n.at().y);
    }

    /** Удар по учебке, когда игрока нет в сети: вещи остаются за ним и переживают сохранение. Ворота после «перезапуска». */
    private static void camp(MinecraftServer server) {
        ServerLevel camp = CampWorld.level(server);
        CampWorld.build(server, null);
        CampWorld.finishNow(server);
        java.util.UUID id = TccCamp.testPrisoner(5);
        TccCamp.endStrike(server, camp);
        CompoundTag root = new CompoundTag();
        TccCamp.save(root);
        TccCamp.load(server, root);
        int kept = TccCamp.testMissedItems(id);
        result("OFFLINE_ITEMS", kept == 1, "stacks=" + kept);

        CampBuses.openGates(camp, 25);
        int open = gateBars(camp);
        CampBuses.clear();                                  // так же память очищается при перезапуске
        CampBuses.reset(camp);
        int closed = gateBars(camp);
        result("GATES", open == 0 && closed > 0, "bars_open=" + open + " bars_after_restart=" + closed);
    }

    private static int gateBars(ServerLevel camp) {
        int n = 0;
        for (String g : new String[]{"inner", "outer"})
            for (JsonElement e : CampWorld.layout().getAsJsonObject("gates").getAsJsonArray(g))
                if (!camp.getBlockState(CampWorld.wb(e.getAsJsonArray())).isAir()) n++;
        return n;
    }

    private static void chest(ServerLevel l, BlockPos p, Item item, int n) {
        l.setBlock(p, Blocks.CHEST.defaultBlockState(), 3);
        if (l.getBlockEntity(p) instanceof Container c) c.setItem(0, new ItemStack(item, n));
    }

    private static void blow(ServerLevel l, BlockPos p) {
        Restore.guard(l, Vec3.atCenterOf(p), 1, () -> l.setBlock(p, Blocks.AIR.defaultBlockState(), 3));
    }

    private static int items(ServerLevel l, BlockPos p, Item item) {
        int n = 0;
        for (ItemEntity e : l.getEntitiesOfClass(ItemEntity.class, new AABB(p).inflate(1.9, 6, 1.9))) if (e.getItem().is(item)) n += e.getItem().getCount();
        return n;
    }

    private static void restoreStart(ServerLevel l) {
        for (int x = 0; x < 16; x++) for (int z = 0; z < 16; z++) l.setBlock(new BlockPos(x, 249, z), Blocks.STONE.defaultBlockState(), 3);
        // A: на месте сундука игрок поставил камень
        chest(l, A, Items.DIAMOND, 5);
        blow(l, A);
        l.setBlock(A, Blocks.STONE.defaultBlockState(), 3);
        // B: сундук взорвали, игрок поставил новый, его взорвали тоже
        chest(l, B, Items.GOLD_INGOT, 3);
        blow(l, B);
        chest(l, B, Items.EMERALD, 7);
        blow(l, B);
        // C: на месте взорванного камня — затопленная плита игрока
        l.setBlock(C, Blocks.COBBLESTONE.defaultBlockState(), 3);
        blow(l, C);
        l.setBlock(C, Blocks.STONE_SLAB.defaultBlockState().setValue(BlockStateProperties.WATERLOGGED, true), 3);
        Restore.restoreNow();
    }

    /** Житель сидит в бусе, сервер «падает»: из сохранённых данных он должен вернуться, и без перемен. */
    private static void heldVillagers(ServerLevel l) {
        Villager v = new Villager(EntityTypes.VILLAGER, l);
        v.snapTo(V.getX() + 0.5, 250, V.getZ() + 0.5, 0f, 0f);
        CompoundTag tag = TccRaids.saveEntity(l, v);
        TccRaids.testHold(l, new TccStore.Taken(l.dimension().identifier().toString(), tag, V, 0));
        CompoundTag root = TccStore.write();
        TccRaids.testHold(null, null);
        ListTag list = root.getListOrEmpty("taken");
        result("HELD_SAVED", list.size() == 1, "saved=" + list.size());
        TccStore.read(root);
    }

    private static void tick(MinecraftServer server) {
        ServerLevel l = server.overworld();
        if (waiting && l.areEntitiesLoaded(net.minecraft.world.level.ChunkPos.pack(0, 0)) && l.isPositionEntityTicking(A)) {
            waiting = false;
            restoreStart(l);
            heldVillagers(l);
            step = 0;
            since = System.nanoTime();
        }
        // и тики, и настоящее время: отставший сервер прогоняет 160 тиков за доли секунды
        if (step < 0 || ++step < 160 || System.nanoTime() - since < 10_000_000_000L) return;
        step = -1;
        result("RESTORE_SPILL", l.getBlockState(A).is(Blocks.STONE) && items(l, A, Items.DIAMOND) == 5,
                "block=" + l.getBlockState(A) + " diamonds=" + items(l, A, Items.DIAMOND));
        result("RESTORE_SECOND_HIT", items(l, B, Items.EMERALD) == 7, "emeralds=" + items(l, B, Items.EMERALD));
        int gold = l.getBlockEntity(B) instanceof Container c ? c.getItem(0).is(Items.GOLD_INGOT) ? c.getItem(0).getCount() : 0 : -1;
        result("RESTORE_FIRST_CHEST", gold == 3, "gold=" + gold);
        BlockState slab = l.getBlockState(C);
        result("RESTORE_WATERLOGGED", slab.is(Blocks.STONE_SLAB), slab);
        List<Villager> vs = l.getEntitiesOfClass(Villager.class, new AABB(V).inflate(7), Villager::isAlive);
        boolean same = vs.size() == 1 && TccReturn.tags().stream().noneMatch(vs.get(0).entityTags()::contains);
        result("HELD_RETURNED", same, "villagers=" + vs.size());
        BplaThreat.LOG.info("SELFTEST_DONE");
    }

    /**
     * Майдан и падение сервера. mark: в достроенный модом дальний чанк ставим алмазный блок («постройка игрока»);
     * verify (после kill -9 и нового запуска): блок на месте — чанк не поставили заново поверх него.
     */
    private static int maidan(MinecraftServer server, boolean mark) {
        MaidanFar.flush(server);
        for (MaidanFar.Site s : MaidanFar.sites()) {
            int[] c = s.anyDone();
            if (c == null) continue;
            ServerLevel l = server.getLevel(s.level());
            l.getChunk(c[0], c[1]);
            MaidanFar.flush(server);
            int x = (c[0] << 4) + 8, z = (c[1] << 4) + 8;
            if (mark) {
                BlockPos p = new BlockPos(x, l.getHeight(Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, x, z) - 1, z);
                l.setBlock(p, Blocks.DIAMOND_BLOCK.defaultBlockState(), 3);
                BplaThreat.LOG.info("SELFTEST_MARKED {} chunk {} {}", p.toShortString(), c[0], c[1]);
                return 1;
            }
            boolean found = false;
            for (int y = l.getMinY(); y < l.getMaxY(); y++) if (l.getBlockState(new BlockPos(x, y, z)).is(Blocks.DIAMOND_BLOCK)) found = true;
            result("MAIDAN_CRASH", found, "sites=" + MaidanFar.sites().size() + " chunk " + c[0] + " " + c[1]);
            return 1;
        }
        result("MAIDAN_CRASH", false, (mark ? "mark" : "verify") + ": no far chunks, sites=" + MaidanFar.sites().size());
        return 0;
    }
}
