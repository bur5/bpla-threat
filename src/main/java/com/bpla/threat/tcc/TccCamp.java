package com.bpla.threat.tcc;

import com.bpla.threat.Achievements;
import com.bpla.threat.BplaConfig;
import com.bpla.threat.BplaStats;
import com.bpla.threat.BplaThreat;
import com.bpla.threat.ModSounds;
import com.bpla.threat.ThreatManager;
import com.bpla.threat.entity.BusEntity;
import com.bpla.threat.entity.TccEntity;
import com.bpla.threat.maidan.MaidanData;
import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import net.minecraft.ChatFormatting;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Holder;
import net.minecraft.core.component.DataComponents;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.NbtOps;
import net.minecraft.nbt.Tag;
import net.minecraft.network.chat.Component;
import net.minecraft.network.protocol.game.ClientboundSetActionBarTextPacket;
import net.minecraft.network.protocol.game.ClientboundSoundPacket;
import net.minecraft.resources.Identifier;
import net.minecraft.resources.RegistryOps;
import net.minecraft.resources.ResourceKey;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerBossEvent;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.sounds.SoundSource;
import net.minecraft.world.BossEvent;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.damagesource.DamageType;
import net.minecraft.world.effect.MobEffectInstance;
import net.minecraft.world.effect.MobEffects;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.item.component.DyedItemColor;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.BedBlock;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.entity.SignBlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.Vec3;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;

/**
 * Учебный центр (этап 2). Привезённый игрок: вещи — в шкафчик (склад штаба), форма и повестка,
 * ВЛК («ПРИДАТНИЙ»), распорядок, охрана с обзором (ночью и пригнувшись видят хуже). Пойманного — на гауптвахту.
 * Побег: (1) ножницы из ремзоны + слабое место в заборе; (2) спрятаться в бусе, который уезжает по расписанию;
 * (3) лаз под водой в водопропуске канала → река; (4) подкуп чергового на КПП изумрудами.
 * Через 2 игровых дня (последней ночью) — тревога и удар по лагерю: кто внутри — погибает («Не встиг»).
 */
public final class TccCamp {
    private TccCamp() {
    }

    static final class CampPlayer {
        UUID id;
        String homeDim = "minecraft:overworld";
        double hx, hy = 100, hz;
        long deadline, arrived;
        String prevMode = "survival";
        ListTag locker = new ListTag();
        boolean vlk, recaptured;
        long jailUntil, alertUntil, bribedUntil, warned;
        boolean arrivedInCamp;
        long warnUntil, lastWarn = -100000;               // окрик охраны: сколько ждут, когда был прошлый
        boolean revive;                    // погиб в учебке до удара: очнётся в санчастині, срок тот же
    }

    private static final Map<UUID, CampPlayer> PLAYERS = new HashMap<>();
    /** Удар по учебке случился, пока игрока не было в сети: вещи и прежний режим ждут его возвращения. */
    private static final Map<UUID, CampPlayer> MISSED = new HashMap<>();
    private static final List<Object[]> RETURNS = new ArrayList<>();          // {UUID, ListTag, Long at}
    private static long strikeAt = -1;
    private static int strikeStage;                                          // 0 нет, 1 тревога, 2 удары, 3 гибель
    private static long strikeT0;
    private static int activeWeak = -1;
    private static ServerBossEvent bar;
    private static final Map<UUID, ServerBossEvent> BARS = new HashMap<>();
    private static final List<BlockPos> LIGHTS = new ArrayList<>();
    private static final Map<BlockPos, BlockState> CUT = new HashMap<>();

    // ======================================================================
    // Запросы
    // ======================================================================

    public static boolean isCampLevel(Level level) {
        return CampWorld.isCamp(level);
    }

    public static boolean isInCamp(Player p) {
        return PLAYERS.containsKey(p.getUUID());
    }

    private static long now(MinecraftServer s) {
        return s.overworld().getGameTime();
    }

    /** Охрана преследует того, кого «засекли». */
    public static boolean canHunt(TccEntity t, ServerPlayer p) {
        if (t.role() == TccEntity.PATROL) return Wanted.huntedBy(t, p);
        if (!CampWorld.isCamp(t.level())) return false;
        CampPlayer cp = PLAYERS.get(p.getUUID());
        int r = t.role();
        return cp != null && (r == TccEntity.GUARD || r == TccEntity.DUTY) && cp.alertUntil > now(p.level().getServer())
                && cp.jailUntil <= now(p.level().getServer()) && t.distanceToSqr(p) < 40 * 40;
    }

    /** Охранник догнал — на гауптвахту. */
    public static void onHitPlayer(TccEntity t, ServerPlayer p) {
        if (t.role() == TccEntity.PATROL) {
            Wanted.onPatrolHit(t, p);
            return;
        }
        if (!CampWorld.isCamp(t.level())) return;
        CampPlayer cp = PLAYERS.get(p.getUUID());
        if (cp == null || cp.jailUntil > now(p.level().getServer())) return;
        TccSpeech.say(t, "jail", p);
        jail(p, cp);
        t.setTarget(null);
    }

    /** Ударил кого-то из персонала — тревога. */
    public static void onPlayerHitTcc(TccEntity t, ServerPlayer p) {
        if (!CampWorld.isCamp(t.level())) return;
        CampPlayer cp = PLAYERS.get(p.getUUID());
        if (cp != null) alert(p, cp, t, "hit");
    }

    // ======================================================================
    // Прибытие
    // ======================================================================

    /** Бус облавы уехал с игроком внутри: везём в учебку. */
    public static void receive(ServerPlayer p, Vec3 busEnd, BlockPos home) {
        // беглеца, задержанного облавой, — как пойманного патрулём: срок 1 сутки
        receive(p, p.level().dimension().identifier().toString(), Vec3.atBottomCenterOf(home), Wanted.isWanted(p.getUUID()));
    }

    public static void receive(ServerPlayer p, String homeDim, Vec3 home, boolean recapture) {
        MinecraftServer server = p.level().getServer();
        ServerLevel camp = CampWorld.level(server);
        if (camp == null) {
            p.sendSystemMessage(Component.literal("Учебка недоступна (немає виміру bpla_threat:training_camp)."));
            return;
        }
        if (!CampWorld.isBuilt()) {
            if (!CampWorld.isBuilding()) CampWorld.build(server, null);
            CampWorld.finishNow(server);
        }
        p.stopRiding();
        p.removeEffect(MobEffects.INVISIBILITY);                 // в бусе облавы был невидим
        Wanted.stop(p.getUUID());
        CampPlayer cp = PLAYERS.getOrDefault(p.getUUID(), new CampPlayer());
        cp.id = p.getUUID();
        cp.homeDim = homeDim;
        cp.hx = home.x;
        cp.hy = home.y;
        cp.hz = home.z;
        cp.recaptured = recapture;
        long t = now(server);
        cp.arrived = t;
        double days = recapture ? BplaConfig.get().campRecaptureDays : BplaConfig.get().campDays;
        long d = t + (long) (days * 24000);
        d += Math.floorMod(18000 - Math.floorMod(camp.getOverworldClockTime() + (d - t), 24000L), 24000L);   // последняя ночь — к полуночи
        cp.deadline = d;
        cp.vlk = false;
        cp.jailUntil = 0;
        cp.alertUntil = 0;
        if (!PLAYERS.containsKey(p.getUUID())) cp.prevMode = p.gameMode.getGameModeForPlayer().getName();
        PLAYERS.put(p.getUUID(), cp);
        // вещи — в шкафчик, выдаём форму и повестку
        stashInventory(p, cp);
        dress(p);
        if (p.gameMode.getGameModeForPlayer() != GameType.SPECTATOR) p.setGameMode(GameType.ADVENTURE);
        // в измерение учебки, к дороге перед КПП; бус везёт во двор
        Vec3 start = CampWorld.w(149.5, CampWorld.ground, 262.5);
        p.teleportTo(camp, start.x, start.y, start.z, java.util.Set.of(), 180f, 0f, true);
        CampBuses.arrive(camp, p);
        if (strikeAt < 0 || PLAYERS.size() == 1) startSession(camp);
        strikeAt = PLAYERS.values().stream().mapToLong(c -> c.deadline).min().orElse(cp.deadline);
        BplaThreat.LOG.info("[CAMP] player {} brought to camp, deadline in {} ticks", p.getName().getString(), cp.deadline - t);
    }

    /** Поездка от дороги до двора КПП длится ~8 секунд; если прошло 30, а игрок не доехал, — бус потерялся. */
    private static final int ARRIVE_TIMEOUT = 600;

    /** Бус приехал во двор КПП. */
    static void onArrived(ServerPlayer p) {
        CampPlayer cp = PLAYERS.get(p.getUUID());
        if (cp == null) return;
        cp.arrivedInCamp = true;
        ThreatManager.title(p, Component.translatable("bpla.camp.title").withStyle(ChatFormatting.GOLD),
                Component.translatable("bpla.camp.sub", daysLeft(p.level().getServer(), cp)));
        p.sendSystemMessage(Component.translatable("bpla.camp.stash").withStyle(ChatFormatting.GRAY));
        p.sendSystemMessage(Component.translatable(cp.recaptured ? "bpla.camp.recaptured" : "bpla.camp.intro").withStyle(ChatFormatting.YELLOW));
    }

    private static Component daysLeft(MinecraftServer s, CampPlayer cp) {
        long left = Math.max(0, cp.deadline - now(s));
        return Component.translatable("bpla.camp.left", left / 24000, (left % 24000) / 1000);
    }

    private static void startSession(ServerLevel camp) {
        chooseWeakSpot(camp);
        restockShears(camp);
        // забранные из деревень жители — тоже здесь: стоят в строю на плацу (последний ряд)
        for (Entity e : camp.getEntitiesOfClass(net.minecraft.world.entity.npc.villager.Villager.class, CampWorld.bounds(), v -> v.entityTags().contains("bpla_camp_villager"))) e.discard();
        JsonArray form = CampWorld.layout().getAsJsonArray("formation");
        int i = form.size() - 1;
        for (TccStore.Taken tk : TccStore.sample(6)) {
            CompoundTag tag = tk.tag().copy();
            tag.putBoolean("NoAI", true);
            tag.putBoolean("PersistenceRequired", true);
            Entity e = TccRaids.spawnFromTag(camp, tag, CampWorld.wv(form.get(i--).getAsJsonArray()));
            if (e != null) {
                e.addTag("bpla_camp_villager");
                e.setYRot(180f);
            }
        }
        BplaThreat.LOG.info("[CAMP] session started, weak spot {}", activeWeak);
    }

    // ======================================================================
    // Вещи: шкафчик, форма, повестка, возврат
    // ======================================================================

    private static RegistryOps<Tag> ops(ServerLevel level) {
        return RegistryOps.create(NbtOps.INSTANCE, level.registryAccess());
    }

    private static void stashInventory(ServerPlayer p, CampPlayer cp) {
        var inv = p.getInventory();
        RegistryOps<Tag> ops = ops((ServerLevel) p.level());
        int n = 0;
        for (int i = 0; i < inv.getContainerSize(); i++) {
            ItemStack s = inv.getItem(i);
            if (s.isEmpty()) continue;
            Tag tag = ItemStack.CODEC.encodeStart(ops, s).result().orElse(null);
            if (tag == null) {                                       // предмет из мода не записывается — оставляем игроку, а не стираем
                BplaThreat.LOG.warn("[CAMP] cannot stash {}", s);
                continue;
            }
            cp.locker.add(tag);
            n++;
            inv.setItem(i, ItemStack.EMPTY);
        }
        BplaThreat.LOG.info("[CAMP] stashed {} stacks", n);
    }

    private static List<ItemStack> unpack(ServerLevel level, ListTag list) {
        List<ItemStack> out = new ArrayList<>();
        RegistryOps<Tag> ops = ops(level);
        for (Tag t : list) ItemStack.CODEC.parse(ops, t).result().ifPresent(out::add);
        return out;
    }

    private static void give(ServerPlayer p, List<ItemStack> items) {
        for (ItemStack s : items) {
            if (!p.getInventory().add(s)) {
                ItemEntity ie = new ItemEntity(p.level(), p.getX(), p.getY(), p.getZ(), s);
                p.level().addFreshEntity(ie);
            }
        }
    }

    private static ItemStack dyed(net.minecraft.world.item.Item item, int rgb) {
        ItemStack s = new ItemStack(item);
        s.set(DataComponents.DYED_COLOR, new DyedItemColor(rgb));
        return s;
    }

    private static void dress(ServerPlayer p) {
        wear(p, EquipmentSlot.HEAD, dyed(Items.LEATHER_HELMET, 0x5B6B3A));
        wear(p, EquipmentSlot.CHEST, dyed(Items.LEATHER_CHESTPLATE, 0x66704A));
        wear(p, EquipmentSlot.LEGS, dyed(Items.LEATHER_LEGGINGS, 0x5B6B3A));
        wear(p, EquipmentSlot.FEET, dyed(Items.LEATHER_BOOTS, 0x2B2B2B));
        p.getInventory().add(TccRaids.summons(p.getName().getString()));
        p.getInventory().add(new ItemStack(Items.BREAD, 3));
    }

    /** Форму — только в пустой слот: с keepInventory после смерти на игроке остаётся его собственная броня. */
    private static void wear(ServerPlayer p, EquipmentSlot slot, ItemStack s) {
        if (p.getItemBySlot(slot).isEmpty()) p.setItemSlot(slot, s);
    }

    /** ПКМ по шкафчику на складе штаба — забрать свои вещи. */
    private static boolean tryLocker(ServerPlayer p, BlockPos pos) {
        if (!CampWorld.inZone("lockers", Vec3.atCenterOf(pos))) return false;
        CampPlayer cp = PLAYERS.get(p.getUUID());
        if (cp == null) return false;
        if (cp.locker.isEmpty()) {
            p.connection.send(new ClientboundSetActionBarTextPacket(Component.translatable("bpla.camp.locker_empty").withStyle(ChatFormatting.GRAY)));
            return true;
        }
        give(p, unpack((ServerLevel) p.level(), cp.locker));
        cp.locker = new ListTag();
        p.level().playSound(null, pos, SoundEvents.IRON_DOOR_OPEN, SoundSource.BLOCKS, 0.8f, 1.3f);
        p.sendSystemMessage(Component.translatable("bpla.camp.locker_taken").withStyle(ChatFormatting.GREEN));
        return true;
    }

    // ======================================================================
    // Слабое место в заборе, ножницы
    // ======================================================================

    private static BlockState templateState(int tx, int ty, int tz) {
        MaidanData m = CampWorld.data();
        if (tx < 0 || ty < 0 || tz < 0 || tx >= m.w || ty >= m.h || tz >= m.d) return null;
        int v = m.at(tx, ty, tz);
        if (v <= MaidanData.FILL_STONE) return v == MaidanData.AIR ? Blocks.AIR.defaultBlockState() : null;
        return m.palette[v];
    }

    static void restoreCell(ServerLevel level, JsonArray c) {
        BlockState st = templateState(c.get(0).getAsInt(), c.get(1).getAsInt(), c.get(2).getAsInt());
        if (st != null) level.setBlock(CampWorld.wb(c), st, 2);
    }

    private static Block block(String id, Block fallback) {
        Block b = BuiltInRegistries.BLOCK.getValue(Identifier.withDefaultNamespace(id));
        return b == Blocks.AIR ? fallback : b;
    }

    private static void chooseWeakSpot(ServerLevel level) {
        JsonArray weak = CampWorld.layout().getAsJsonArray("weak");
        activeWeak = ThreadLocalRandom.current().nextInt(weak.size());
        Block rusty = block("exposed_copper_bars", Blocks.IRON_BARS);
        for (int i = 0; i < weak.size(); i++) {
            JsonObject w = weak.get(i).getAsJsonObject();
            for (String k : new String[]{"bars", "trail", "wire", "graffiti"}) for (JsonElement e : w.getAsJsonArray(k)) restoreCell(level, e.getAsJsonArray());
            if (i != activeWeak) continue;
            for (JsonElement e : w.getAsJsonArray("bars")) {
                BlockPos p = CampWorld.wb(e.getAsJsonArray());
                level.setBlock(p, rusty.withPropertiesOf(level.getBlockState(p)), 2);
            }
            for (JsonElement e : w.getAsJsonArray("wire")) level.setBlock(CampWorld.wb(e.getAsJsonArray()), Blocks.AIR.defaultBlockState(), 2);
            for (JsonElement e : w.getAsJsonArray("trail")) {
                BlockPos p = CampWorld.wb(e.getAsJsonArray());
                if (ThreadLocalRandom.current().nextInt(3) > 0) level.setBlock(p, Blocks.DIRT_PATH.defaultBlockState(), 2);
            }
            for (JsonElement e : w.getAsJsonArray("graffiti")) level.setBlock(CampWorld.wb(e.getAsJsonArray()), block("red_terracotta", Blocks.TERRACOTTA).defaultBlockState(), 2);
            JsonArray hint = w.getAsJsonArray("hint");
            String[] lines = new String[4];
            for (int k = 0; k < 4; k++) lines[k] = k < hint.size() ? hint.get(k).getAsString() : (k == 3 ? "— Д." : "");
            writeSign(level, CampWorld.wb(CampWorld.layout().getAsJsonArray("hint_sign")), lines);
        }
        CUT.clear();
    }

    /** Ножницы в ящике ремзоны — к каждому заезду (сундук мог опустеть в прошлый раз). */
    private static void restockShears(ServerLevel camp) {
        JsonArray a = CampWorld.layout().getAsJsonArray("shears_chest");
        if (a == null) return;
        BlockPos pos = CampWorld.wb(a);
        camp.getChunk(pos);
        if (!(camp.getBlockEntity(pos) instanceof net.minecraft.world.Container c)) return;
        for (int i = 0; i < c.getContainerSize(); i++) if (c.getItem(i).is(Items.SHEARS)) return;
        for (int i = 0; i < c.getContainerSize(); i++) {
            if (c.getItem(i).isEmpty()) {
                c.setItem(i, new ItemStack(Items.SHEARS));
                c.setChanged();
                return;
            }
        }
    }

    private static void writeSign(ServerLevel level, BlockPos pos, String[] lines) {
        if (!(level.getBlockEntity(pos) instanceof SignBlockEntity sign)) return;
        net.minecraft.nbt.ListTag msgs = new net.minecraft.nbt.ListTag();
        for (String l : lines) msgs.add(net.minecraft.nbt.StringTag.valueOf(l));
        CompoundTag face = new CompoundTag();
        face.put("messages", msgs);
        face.putString("color", "black");
        face.putBoolean("has_glowing_text", false);
        CompoundTag t = new CompoundTag();
        t.put("front_text", face);
        t.put("back_text", face.copy());
        t.putBoolean("is_waxed", true);
        sign.loadCustomOnly(net.minecraft.world.level.storage.TagValueInput.create(net.minecraft.util.ProblemReporter.DISCARDING, level.registryAccess(), t));
        sign.setChanged();
        level.sendBlockUpdated(pos, level.getBlockState(pos), level.getBlockState(pos), 3);
    }

    /** Ножницы по рыжим прутьям активного слабого места: прорезать лаз (вся высота решётки в этом столбце). */
    private static boolean tryCut(ServerPlayer p, BlockPos pos, ItemStack held) {
        if (activeWeak < 0 || !held.is(Items.SHEARS)) return false;
        JsonObject w = CampWorld.layout().getAsJsonArray("weak").get(activeWeak).getAsJsonObject();
        boolean hit = false;
        for (JsonElement e : w.getAsJsonArray("bars")) if (CampWorld.wb(e.getAsJsonArray()).equals(pos)) hit = true;
        if (!hit) {
            if (p.level().getBlockState(pos).is(Blocks.IRON_BARS))
                p.connection.send(new ClientboundSetActionBarTextPacket(Component.translatable("bpla.camp.bars_strong").withStyle(ChatFormatting.GRAY)));
            return p.level().getBlockState(pos).is(Blocks.IRON_BARS);
        }
        ServerLevel level = (ServerLevel) p.level();
        for (JsonElement e : w.getAsJsonArray("bars")) {
            BlockPos q = CampWorld.wb(e.getAsJsonArray());
            if (q.getX() == pos.getX() && q.getZ() == pos.getZ()) {
                CUT.put(q, level.getBlockState(q));
                level.setBlock(q, Blocks.AIR.defaultBlockState(), 3);
            }
        }
        level.playSound(null, pos, SoundEvents.SHEEP_SHEAR, SoundSource.PLAYERS, 1f, 0.6f);
        level.playSound(null, pos, SoundEvents.SHEEP_SHEAR, SoundSource.PLAYERS, 0.8f, 1.3f);
        held.hurtAndBreak(4, p, EquipmentSlot.MAINHAND);
        // шум: охрана рядом может услышать
        CampPlayer cp = PLAYERS.get(p.getUUID());
        if (cp != null) {
            for (TccEntity g : level.getEntitiesOfClass(TccEntity.class, p.getBoundingBox().inflate(CampAI.night(level) ? 8 : 14), x -> x.role() == TccEntity.GUARD)) {
                if (ThreadLocalRandom.current().nextDouble() < 0.5) {
                    alert(p, cp, g, "noise");
                    break;
                }
            }
        }
        return true;
    }

    // ======================================================================
    // Подкуп чергового
    // ======================================================================

    private static boolean tryBribe(ServerPlayer p, TccEntity t, ItemStack held) {
        if (t.role() != TccEntity.DUTY || !held.is(Items.EMERALD)) return false;
        CampPlayer cp = PLAYERS.get(p.getUUID());
        if (cp == null) return false;
        int n = held.getCount();
        if (n < 5) {
            p.sendSystemMessage(Component.translatable("bpla.camp.bribe_few").withStyle(ChatFormatting.GRAY));
            return true;
        }
        held.shrink(n);
        double chance = Math.min(0.85, 0.2 + n * 0.03);          // 10 → 50%, 20 → 80%
        ServerLevel level = (ServerLevel) p.level();
        if (ThreadLocalRandom.current().nextDouble() < chance) {
            cp.bribedUntil = now(level.getServer()) + 600;
            CampBuses.openGates(level, 25);
            p.sendSystemMessage(Component.translatable("bpla.camp.bribe_ok").withStyle(ChatFormatting.GREEN));
            BplaThreat.LOG.info("[CAMP] bribe ok ({} emeralds)", n);
        } else {
            p.sendSystemMessage(Component.translatable("bpla.camp.bribe_fail").withStyle(ChatFormatting.RED));
            alert(p, cp, t, "bribe");
            BplaThreat.LOG.info("[CAMP] bribe failed ({} emeralds)", n);
        }
        return true;
    }

    // ======================================================================
    // Взаимодействия (из событий Fabric)
    // ======================================================================

    public static InteractionResult onUseBlock(Player player, Level level, InteractionHand hand, BlockHitResult hit) {
        if (!(player instanceof ServerPlayer p) || !CampWorld.isCamp(level)) return InteractionResult.PASS;
        BlockPos pos = hit.getBlockPos();
        BlockState st = level.getBlockState(pos);
        if (st.getBlock() instanceof BedBlock) {
            p.connection.send(new ClientboundSetActionBarTextPacket(Component.translatable("bpla.camp.no_sleep").withStyle(ChatFormatting.GRAY)));
            return InteractionResult.FAIL;
        }
        if (hand == InteractionHand.MAIN_HAND && tryCut(p, pos, p.getItemInHand(hand))) return InteractionResult.SUCCESS;
        if (hand == InteractionHand.MAIN_HAND && isLockerBlock(st) && tryLocker(p, pos)) return InteractionResult.SUCCESS;
        return InteractionResult.PASS;
    }

    /** Шкафчик: корпус (светло-серый бетон) или его дверца (железный люк). */
    private static boolean isLockerBlock(BlockState st) {
        String id = BuiltInRegistries.BLOCK.getKey(st.getBlock()).getPath();
        return "light_gray_concrete".equals(id) || "iron_trapdoor".equals(id);
    }

    public static InteractionResult onUseEntity(Player player, Level level, InteractionHand hand, Entity e) {
        if (!(player instanceof ServerPlayer p) || !CampWorld.isCamp(level) || hand != InteractionHand.MAIN_HAND) return InteractionResult.PASS;
        if (e instanceof TccEntity t && tryBribe(p, t, p.getItemInHand(hand))) return InteractionResult.SUCCESS;
        if (e instanceof TccEntity t && talk(p, t)) return InteractionResult.SUCCESS;
        if (e instanceof BusEntity bus && PLAYERS.containsKey(p.getUUID())) {
            ServerLevel sl = (ServerLevel) level;
            if (!CampBuses.boardable(sl, bus)) {
                p.connection.send(new ClientboundSetActionBarTextPacket(Component.translatable("bpla.camp.bus_closed").withStyle(ChatFormatting.GRAY)));
                return InteractionResult.SUCCESS;
            }
            TccEntity seen = seenBy(sl, p, 12);
            if (seen != null) {
                alert(p, PLAYERS.get(p.getUUID()), seen, "bus");
                return InteractionResult.SUCCESS;
            }
            CampBuses.hide(sl, bus, p);
            return InteractionResult.SUCCESS;
        }
        return InteractionResult.PASS;
    }

    /** ПКМ по человеку учебки: новобранцы делятся слухами (в т.ч. где слабое место забора), остальные — по роли. */
    private static boolean talk(ServerPlayer p, TccEntity t) {
        String set = switch (t.role()) {
            case TccEntity.RECRUIT -> "rumor";
            case TccEntity.COOK -> "cook";
            case TccEntity.DOCTOR -> "doctor";
            case TccEntity.OFFICER -> "officer";
            case TccEntity.DRIVER -> "driver";
            case TccEntity.DUTY -> "duty";
            case TccEntity.GUARD -> "guard";
            case TccEntity.TOWER -> "tower";
            default -> null;
        };
        if (set == null) return false;
        if (t.getTarget() != null) return true;
        Component line = TccSpeech.line(set);
        if ("rumor".equals(set) && activeWeak >= 0 && ThreadLocalRandom.current().nextDouble() < 0.35) {
            JsonArray hint = CampWorld.layout().getAsJsonArray("weak").get(activeWeak).getAsJsonObject().getAsJsonArray("hint");
            StringBuilder sb = new StringBuilder();
            for (JsonElement h : hint) sb.append(sb.length() > 0 ? " " : "").append(h.getAsString());
            line = Component.translatable("bpla.say.rumor_weak", sb.toString());
        }
        t.getLookControl().setLookAt(p, 30f, 30f);
        t.getNavigation().stop();
        TccSpeech.say(t, set, p, line);
        return true;
    }

    // ======================================================================
    // Охрана: обзор, тревога, гауптвахта
    // ======================================================================

    /** Кто из охраны видит игрока (с учётом ночи, приседания и прожекторов). */
    private static TccEntity seenBy(ServerLevel level, ServerPlayer p, double baseRange) {
        boolean night = CampAI.night(level);
        boolean lit = night && inBeam(p);
        double k = (night && !lit ? 0.5 : 1.0) * (p.isShiftKeyDown() ? 0.55 : 1.0);
        for (TccEntity g : level.getEntitiesOfClass(TccEntity.class, p.getBoundingBox().inflate(36), x -> x.isAlive())) {
            int r = g.role();
            double range;
            if (r == TccEntity.TOWER) range = (lit ? 34 : 26) * k;
            else if (r == TccEntity.GUARD || r == TccEntity.DUTY) range = baseRange * k;
            else if (r == TccEntity.OFFICER) range = baseRange * 0.6 * k;
            else continue;
            if (g.distanceToSqr(p) > range * range) continue;
            // смотрит ли в сторону игрока (вышки и охрана — 240°, остальные — 160°)
            Vec3 look = Vec3.directionFromRotation(0, g.getYHeadRot());
            Vec3 to = p.position().subtract(g.position()).normalize();
            double dot = look.x * to.x + look.z * to.z;
            if (dot < (r == TccEntity.TOWER || r == TccEntity.GUARD ? -0.5 : 0.17)) continue;
            if (g.hasLineOfSight(p)) return g;
        }
        return null;
    }

    /** Окрик: «Стій! Назад!» — 3,5 секунды, чтобы уйти из запретной зоны (ночью — под крышу/в казарму). */
    private static void warn(ServerPlayer p, CampPlayer cp, TccEntity g, boolean zone) {
        long t = now(p.level().getServer());
        cp.warnUntil = t + 70;
        cp.lastWarn = t;
        TccSpeech.say(g, zone ? "warn" : "warn_night", p);
        g.getLookControl().setLookAt(p, 30f, 30f);
        p.level().playSound(null, g.getX(), g.getY() + 1.6, g.getZ(), SoundEvents.NOTE_BLOCK_FLUTE.value(), SoundSource.HOSTILE, 1.6f, 1.9f);   // свисток
        p.connection.send(new ClientboundSetActionBarTextPacket(Component.translatable(zone ? "bpla.camp.warned" : "bpla.camp.warned_night").withStyle(ChatFormatting.GOLD)));
        BplaThreat.LOG.info("[CAMP] {} warned by a guard ({})", p.getName().getString(), zone ? "zone" : "night");
    }

    private static TccEntity nearestGuard(ServerLevel level, ServerPlayer p, double r) {
        TccEntity best = null;
        double bd = r * r;
        for (TccEntity g : level.getEntitiesOfClass(TccEntity.class, p.getBoundingBox().inflate(r), x -> x.role() == TccEntity.GUARD && x.isAlive())) {
            double d = g.distanceToSqr(p);
            if (d < bd) {
                bd = d;
                best = g;
            }
        }
        return best;
    }

    private static void alert(ServerPlayer p, CampPlayer cp, TccEntity by, String why) {
        ServerLevel level = (ServerLevel) p.level();
        long t = now(level.getServer());
        if (cp.jailUntil > t) return;
        boolean fresh = cp.alertUntil < t;
        cp.alertUntil = t + 400;
        cp.warnUntil = 0;
        // ближайшие охранники бегут к игроку (вартовий на вышке — зовёт)
        int n = 0;
        for (TccEntity g : level.getEntitiesOfClass(TccEntity.class, p.getBoundingBox().inflate(40), x -> x.role() == TccEntity.GUARD && x.isAlive())) {
            if (n++ >= 3) break;
            g.setTarget(p);
        }
        if (fresh) {
            p.connection.send(new ClientboundSetActionBarTextPacket(Component.translatable("bpla.camp.spotted." + why).withStyle(ChatFormatting.RED)));
            level.playSound(null, by.getX(), by.getY() + 1.5, by.getZ(), SoundEvents.NOTE_BLOCK_BELL.value(), SoundSource.HOSTILE, 2f, 1.8f);
            BplaThreat.LOG.info("[CAMP] {} spotted ({})", p.getName().getString(), why);
        }
    }

    private static void jail(ServerPlayer p, CampPlayer cp) {
        ServerLevel level = (ServerLevel) p.level();
        JsonArray cells = CampWorld.layout().getAsJsonArray("cells");
        if (cells == null || cells.isEmpty()) return;
        JsonArray c = cells.get(ThreadLocalRandom.current().nextInt(cells.size())).getAsJsonArray();
        Vec3 at = CampWorld.wv(c);
        if (CampBuses.isHidden(p)) CampBuses.unhide(p);
        p.stopRiding();
        p.teleportTo(at.x, at.y, at.z);
        long t = now(level.getServer());
        cp.jailUntil = t + BplaConfig.get().campJailSeconds * 20L;
        cp.alertUntil = 0;
        for (TccEntity g : level.getEntitiesOfClass(TccEntity.class, p.getBoundingBox().inflate(64), x -> x.getTarget() == p)) g.setTarget(null);
        ThreatManager.title(p, Component.translatable("bpla.camp.jail.title").withStyle(ChatFormatting.RED),
                Component.translatable("bpla.camp.jail.sub", BplaConfig.get().campJailSeconds));
        level.playSound(null, p.getX(), p.getY(), p.getZ(), SoundEvents.IRON_DOOR_CLOSE, SoundSource.BLOCKS, 1f, 0.8f);
        BplaThreat.LOG.info("[CAMP] {} jailed", p.getName().getString());
    }

    private static void release(ServerPlayer p) {
        JsonArray doors = CampWorld.layout().getAsJsonArray("barracks_doors");
        Vec3 d = CampWorld.wv(doors.get(0).getAsJsonArray()).add(0, 0, 3);
        p.teleportTo(d.x, d.y, d.z);
        p.sendSystemMessage(Component.translatable("bpla.camp.jail.free").withStyle(ChatFormatting.GRAY));
    }

    private static boolean inBeam(ServerPlayer p) {
        for (BlockPos l : LIGHTS) if (l.distToCenterSqr(p.position()) < 5 * 5) return true;
        return false;
    }

    /** Прожекторы вышек ночью: «пятно» света (световой блок) скользит по территории. */
    private static final BlockPos[] BEAM = new BlockPos[16];

    /** Прожекторы: пятно света бродит по лагерю. Свет переставляется, только если пятно сдвинулось и рядом есть игрок
     *  (каждая перестановка — пересчёт освещения; раньше это было 7 раз в полсекунды независимо ни от чего). */
    private static void tickSearchlights(ServerLevel level) {
        long t = level.getGameTime();
        boolean night = CampAI.night(level);
        JsonArray towers = CampWorld.layout().getAsJsonArray("towers");
        Vec3 c = CampWorld.w(150, CampWorld.ground, 120);
        for (int i = 0; i < towers.size() && i < BEAM.length; i++) {
            Vec3 tw = CampWorld.wv(towers.get(i).getAsJsonArray());
            BlockPos lp = null;
            boolean near = false;
            for (ServerPlayer p : level.players()) if (p.position().distanceToSqr(tw) < 72 * 72) near = true;
            if (night && near) {
                Vec3 in = c.subtract(tw).multiply(1, 0, 1).normalize();
                double a = Math.sin(t / 60.0 + i * 1.7) * 0.9;                  // качание ±50°
                double cs = Math.cos(a), sn = Math.sin(a);
                Vec3 dir = new Vec3(in.x * cs - in.z * sn, 0, in.x * sn + in.z * cs);
                double dist = 14 + 8 * Math.sin(t / 37.0 + i);
                Vec3 pt = tw.add(dir.scale(dist));
                int y = level.getHeight(Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, (int) Math.floor(pt.x), (int) Math.floor(pt.z));
                lp = BlockPos.containing(pt.x, y, pt.z);
                if (!level.getBlockState(lp).isAir() && !level.getBlockState(lp).is(Blocks.LIGHT)) lp = null;
            }
            BlockPos old = BEAM[i];
            if (old != null && !old.equals(lp)) {
                if (level.getBlockState(old).is(Blocks.LIGHT)) level.setBlock(old, Blocks.AIR.defaultBlockState(), 3);
                LIGHTS.remove(old);
                BEAM[i] = null;
            }
            if (lp != null && !lp.equals(old)) {
                level.setBlock(lp, Blocks.LIGHT.defaultBlockState().setValue(net.minecraft.world.level.block.LightBlock.LEVEL, 13), 3);
                LIGHTS.add(lp);
                BEAM[i] = lp;
            }
            if (!night || !near || BEAM[i] == null) continue;
            lp = BEAM[i];
            if (t % 20 == 0) {
                Vec3 from = tw.add(0, 1, 0);
                for (int k = 2; k < 12; k += 2) {
                    Vec3 q = from.lerp(Vec3.atBottomCenterOf(lp), k / 12.0);
                    level.sendParticles(ParticleTypes.END_ROD, q.x, q.y, q.z, 1, 0.05, 0.05, 0.05, 0);
                }
            }
        }
    }

    // ======================================================================
    // Ход: побег, ВЛК, гауптвахта, обстрел
    // ======================================================================

    public static void tick(MinecraftServer server) {
        CampWorld.tick(server);
        Wanted.tick(server);
        tickMissed(server);
        tickReturns(server);
        ServerLevel camp = CampWorld.level(server);
        if (camp == null || !CampWorld.isBuilt()) return;
        long t = now(server);
        CampBuses.tick(camp);
        if (camp.players().isEmpty()) {                    // в учебке никого: ничего не грузим и не двигаем
            if (!LIGHTS.isEmpty()) {
                for (BlockPos l : LIGHTS) if (camp.getBlockState(l).is(Blocks.LIGHT)) camp.setBlock(l, Blocks.AIR.defaultBlockState(), 3);
                LIGHTS.clear();
                java.util.Arrays.fill(BEAM, null);
            }
        } else {
            if (server.getTickCount() % 10 == 0) tickSearchlights(camp);
            if (server.getTickCount() % 200 == 0) CampWorld.sweepMonsters(camp);
        }
        if (PLAYERS.isEmpty()) {
            strikeAt = -1;
            strikeStage = 0;
            if (bar != null) bar.removeAllPlayers();
            return;
        }
        Iterator<Map.Entry<UUID, CampPlayer>> it = PLAYERS.entrySet().iterator();
        List<ServerPlayer> escapedNow = new ArrayList<>();
        while (it.hasNext()) {
            CampPlayer cp = it.next().getValue();
            ServerPlayer p = server.getPlayerList().getPlayer(cp.id);
            if (p == null) continue;                                         // вышел из игры — ждём
            if (cp.revive || !p.isAlive()) continue;                          // погиб, ждёт возрождения в учебке
            if (!CampWorld.isCamp(p.level())) {
                if (cp.arrivedInCamp && !CampBuses.isHidden(p)) {             // ушёл командой/порталом — считаем побегом
                    escapedNow.add(p);
                }
                continue;
            }
            if (!cp.arrivedInCamp && t - cp.arrived > ARRIVE_TIMEOUT) {
                // бус не довёз: игрок вышел из игры посреди поездки или сервер перезапустили — ставим у КПП сами
                CampBuses.dropArrival(camp, p);
                Vec3 at = CampWorld.spot("arrive");
                p.teleportTo(at.x, at.y, at.z);
                onArrived(p);
            }
            if (cp.jailUntil > 0 && cp.jailUntil <= t) {
                cp.jailUntil = 0;
                release(p);
            }
            if (cp.arrivedInCamp && CampWorld.escaped(p.position()) && !CampBuses.isHidden(p)) {
                escapedNow.add(p);
                continue;
            }
            // ВЛК: прошёл коридор комиссии
            if (!cp.vlk && inBox(p.position(), CampWorld.layout().getAsJsonArray("vlk_stamp"))) {
                cp.vlk = true;
                ThreatManager.title(p, Component.translatable("bpla.camp.fit.title").withStyle(ChatFormatting.DARK_GREEN, ChatFormatting.BOLD),
                        Component.translatable("bpla.camp.fit.sub"));
                camp.playSound(null, p.getX(), p.getY(), p.getZ(), SoundEvents.ANVIL_LAND, SoundSource.BLOCKS, 0.7f, 1.6f);
            }
            // охрана: обзор каждые 10 тиков
            if (t % 10 == 0 && cp.arrivedInCamp && cp.jailUntil <= t && cp.bribedUntil <= t && !CampBuses.isHidden(p) && strikeStage < 2
                    && !p.isCreative() && !p.isSpectator() && p.getVehicle() == null) {
                String zone = CampWorld.restrictedAt(p.position());
                if (!cp.vlk && ("yard".equals(zone) || "strip".equals(zone) && CampWorld.inZone("yard", p.position()))) zone = null;   // новенький идёт к КПП
                boolean night = CampAI.night(camp) && camp.canSeeSky(p.blockPosition().above())
                        && !CampWorld.inZone("barracks", p.position()) && !CampWorld.inZone("smoking", p.position());
                boolean exposed = zone != null || night;
                if (exposed) {
                    TccEntity g = seenBy(camp, p, 18);
                    if (g != null) {
                        if (cp.alertUntil > t) alert(p, cp, g, zone != null ? "zone" : "night");      // уже гонятся
                        else if (cp.warnUntil > 0) {
                            // окрик уже был — ждём, послушается ли
                        } else if (t - cp.lastWarn > 2400) warn(p, cp, g, zone != null);           // сначала — окрик
                        else alert(p, cp, g, zone != null ? "zone" : "night");                    // второй раз за 2 мин — сразу тревога
                    } else if (t - cp.warned > 200 && zone != null) {
                        cp.warned = t;
                        p.connection.send(new ClientboundSetActionBarTextPacket(Component.translatable("bpla.camp.restricted").withStyle(ChatFormatting.GOLD)));
                    }
                }
                if (cp.warnUntil > 0 && t >= cp.warnUntil) {                   // время на «послушаться» вышло
                    cp.warnUntil = 0;
                    TccEntity g = exposed ? seenBy(camp, p, 22) : null;
                    if (g != null) alert(p, cp, g, zone != null ? "zone" : "night");
                    else {
                        p.connection.send(new ClientboundSetActionBarTextPacket(Component.translatable("bpla.camp.complied").withStyle(ChatFormatting.GRAY)));
                        TccEntity near = nearestGuard(camp, p, 24);
                        if (near != null) TccSpeech.say(near, "comply", p);
                    }
                }
                if (cp.alertUntil > 0 && cp.alertUntil < t) {               // потеряли из виду
                    cp.alertUntil = 0;
                    for (TccEntity g : camp.getEntitiesOfClass(TccEntity.class, p.getBoundingBox().inflate(64), x -> x.getTarget() == p)) g.setTarget(null);
                }
            }
        }
        for (ServerPlayer p : escapedNow) escaped(p, "fence");
        tickBar(server, camp, t);
        tickStrike(server, camp, t);
    }

    private static boolean inBox(Vec3 p, JsonArray b) {
        if (b == null) return false;
        BlockPos a = CampWorld.wb(b.get(0).getAsInt(), b.get(1).getAsInt(), b.get(2).getAsInt());
        BlockPos c = CampWorld.wb(b.get(3).getAsInt(), b.get(4).getAsInt(), b.get(5).getAsInt());
        return p.x >= a.getX() && p.x < c.getX() + 1 && p.y >= a.getY() && p.y < c.getY() + 1 && p.z >= a.getZ() && p.z < c.getZ() + 1;
    }

    private static void tickBar(MinecraftServer server, ServerLevel camp, long t) {
        if (server.getTickCount() % 20 != 0) return;
        for (CampPlayer cp : PLAYERS.values()) {
            ServerPlayer p = server.getPlayerList().getPlayer(cp.id);
            ServerBossEvent b = BARS.computeIfAbsent(cp.id, k -> new ServerBossEvent(UUID.randomUUID(), Component.empty(),
                    BossEvent.BossBarColor.YELLOW, BossEvent.BossBarOverlay.PROGRESS));
            if (p == null || !CampWorld.isCamp(p.level())) {
                b.removeAllPlayers();
                continue;
            }
            long left = Math.max(0, cp.deadline - t);
            if (strikeStage >= 1) {
                b.setName(Component.translatable("bpla.camp.bar.alert").withStyle(ChatFormatting.RED));
                b.setColor(BossEvent.BossBarColor.RED);
            } else {
                String key = cp.jailUntil > t ? "bpla.camp.bar.jail" : "bpla.camp.bar";
                b.setName(Component.translatable(key, left / 24000, (left % 24000) / 1000));
                b.setColor(cp.jailUntil > t ? BossEvent.BossBarColor.RED : BossEvent.BossBarColor.YELLOW);
            }
            double total = (cp.recaptured ? BplaConfig.get().campRecaptureDays : BplaConfig.get().campDays) * 24000 + 24000;
            b.setProgress((float) Math.max(0, Math.min(1, left / total)));
            b.addPlayer(p);
        }
    }

    /** Последняя ночь: тревога, затем удар шахедов и ракет по учебке. Кто остался — погибает. */
    private static void tickStrike(MinecraftServer server, ServerLevel camp, long t) {
        if (strikeAt < 0) return;
        if (strikeStage == 0 && t >= strikeAt - 1200) {
            strikeStage = 1;
            strikeT0 = t;
            for (ServerPlayer p : campPlayers(server)) {
                p.connection.send(new ClientboundSoundPacket(BuiltInRegistries.SOUND_EVENT.wrapAsHolder(ModSounds.ALERT_SIREN), SoundSource.HOSTILE,
                        p.getX(), p.getY() + 8, p.getZ(), 1.5f, 1f, camp.getRandom().nextLong()));
                ThreatManager.title(p, Component.translatable("bpla.camp.alert.title").withStyle(ChatFormatting.RED),
                        Component.translatable("bpla.camp.alert.sub"));
            }
            BplaThreat.LOG.info("[CAMP] strike alert");
        }
        if (strikeStage == 1 && t >= strikeAt) {
            strikeStage = 2;
            strikeT0 = t;
            BplaThreat.LOG.info("[CAMP] strike");
        }
        if (strikeStage == 2) {
            long k = t - strikeT0;
            if (k % 25 == 0 && k <= 300) hit(camp, (int) (k / 25));
            if (k > 320) {
                strikeStage = 3;
                endStrike(server, camp);
                // лагерь отстраивается, сессия закончена
                for (ServerBossEvent b : BARS.values()) b.removeAllPlayers();
                strikeAt = -1;
                strikeStage = 0;
                CampAI.reset();
                CampWorld.build(server, () -> chooseWeakSpot(camp));
            }
        }
    }

    /** Удар закончен: кто в учебке — погибает; кого нет в сети — тех запоминаем, чтобы их вещи и режим игры не пропали. */
    static void endStrike(MinecraftServer server, ServerLevel camp) {
        for (CampPlayer cp : new ArrayList<>(PLAYERS.values())) {
            ServerPlayer p = server.getPlayerList().getPlayer(cp.id);
            if (p != null && CampWorld.isCamp(p.level())) killInStrike(camp, p, cp);
            else MISSED.put(cp.id, cp);
        }
        PLAYERS.clear();
    }

    /** Вернулся тот, кого не было во время удара: ещё в учебке — «не встиг», уже дома — просто отдаём вещи и режим. */
    private static void tickMissed(MinecraftServer server) {
        if (MISSED.isEmpty() || server.getTickCount() % 20 != 0) return;
        for (CampPlayer cp : new ArrayList<>(MISSED.values())) {
            ServerPlayer p = server.getPlayerList().getPlayer(cp.id);
            if (p == null || !p.isAlive()) continue;                       // не в сети или на экране смерти — ждём
            // первые секунды после входа, пока у игрока грузится мир, игра не даёт его ранить: на быстром компьютере
            // он погибал, а на медленном оставался жив с достижением «Не встиг»
            if (p.tickCount < 100) continue;
            MISSED.remove(cp.id);
            if (p.level() instanceof ServerLevel l && CampWorld.isCamp(l)) killInStrike(l, p, cp);
            else {
                returnLocker(cp);
                restoreMode(p, cp);
            }
        }
    }

    /** Вещи из шкафчика — в очередь на возврат: отдадут, как только игрок окажется живым и не в учебке. */
    private static void returnLocker(CampPlayer cp) {
        if (cp.locker.isEmpty()) return;
        RETURNS.add(new Object[]{cp.id, cp.locker, 0L});
        cp.locker = new ListTag();                                    // чтобы не отдать второй раз
    }

    private static List<ServerPlayer> campPlayers(MinecraftServer server) {
        List<ServerPlayer> out = new ArrayList<>();
        for (CampPlayer cp : PLAYERS.values()) {
            ServerPlayer p = server.getPlayerList().getPlayer(cp.id);
            if (p != null && CampWorld.isCamp(p.level())) out.add(p);
        }
        return out;
    }

    /** Один удар: шахед (взрыв с огнём, гул) или ракета (с неба, мощнее) по зданию лагеря. */
    private static void hit(ServerLevel camp, int i) {
        ThreadLocalRandom r = ThreadLocalRandom.current();
        String[] targets = {"barracks", "hq", "canteen", "garage", "parade", "barracks", "guardhouse", "range", "barracks", "kpp_hall", "boiler", "sports", "hq"};
        List<int[]> zs = CampWorld.zone(targets[i % targets.length]);
        Vec3 p;
        if (zs.isEmpty()) p = CampWorld.w(150, CampWorld.ground, 120);
        else {
            int[] z = zs.get(r.nextInt(zs.size()));
            p = new Vec3(r.nextInt(z[0], z[3] + 1) + 0.5, 0, r.nextInt(z[2], z[5] + 1) + 0.5);
        }
        int y = camp.getHeight(Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, (int) p.x, (int) p.z);
        p = new Vec3(p.x, y, p.z);
        boolean missile = i % 3 == 2;
        if (missile) {
            var m = new com.bpla.threat.entity.MissileEntity(com.bpla.threat.ModEntities.MISSILE, camp);
            m.launch(p.add(r.nextDouble(-30, 30), 160, r.nextDouble(-30, 30)), p, BplaConfig.get().missileSpeed);
            camp.addFreshEntity(m);
        } else {
            final Vec3 at = p;
            camp.explode(null, at.x, at.y, at.z, 4.5f, true, Level.ExplosionInteraction.TNT);
            camp.sendParticles(ParticleTypes.EXPLOSION_EMITTER, at.x, at.y + 1, at.z, 2, 1.5, 1, 1.5, 0);
            for (ServerPlayer pl : camp.players()) {
                if (pl.position().distanceToSqr(at) < 160 * 160)
                    pl.connection.send(new ClientboundSoundPacket(BuiltInRegistries.SOUND_EVENT.wrapAsHolder(ModSounds.DRONE_BUZZ), SoundSource.HOSTILE,
                            at.x, at.y + 20, at.z, 3f, 1f, r.nextLong()));
            }
        }
    }

    private static void killInStrike(ServerLevel camp, ServerPlayer p, CampPlayer cp) {
        Holder<DamageType> type = camp.registryAccess().lookupOrThrow(Registries.DAMAGE_TYPE)
                .getOrThrow(ResourceKey.create(Registries.DAMAGE_TYPE, BplaThreat.id("camp_strike")));
        returnLocker(cp);                                            // вещи вернут сразу после возрождения
        restoreMode(p, cp);
        Achievements.award(p, "tcc_too_late");
        p.hurtServer(camp, new DamageSource(type), 10000f);
        if (p.isAlive()) {                                           // тотем или творческий режим: выжил — из пустого лагеря домой
            p.stopRiding();
            sendHome(p, cp);
        }
        BplaThreat.LOG.info("[CAMP] {} {} in the strike", p.getName().getString(), p.isAlive() ? "survived" : "died");
    }

    private static void restoreMode(ServerPlayer p, CampPlayer cp) {
        GameType g = GameType.byName(cp == null ? "survival" : cp.prevMode, GameType.SURVIVAL);
        if (p.gameMode.getGameModeForPlayer() != g) p.setGameMode(g);
    }

    /** Побег удался: домой, «У розшуку» на 3 дня; вещи из шкафчика привезут через сутки. */
    public static void escaped(ServerPlayer p, String route) {
        CampPlayer cp = PLAYERS.remove(p.getUUID());
        if (cp == null) return;
        MinecraftServer server = p.level().getServer();
        ServerBossEvent b = BARS.remove(p.getUUID());
        if (b != null) b.removeAllPlayers();
        if (CampBuses.isHidden(p)) CampBuses.unhide(p);
        p.stopRiding();
        p.removeEffect(MobEffects.INVISIBILITY);
        restoreMode(p, cp);
        boolean lastMoment = strikeStage >= 1;
        sendHome(p, cp);
        Achievements.award(p, "tcc_escape");
        if (lastMoment) Achievements.award(p, "tcc_last_moment");
        BplaStats.player(p).campEscapes++;
        ThreatManager.title(p, Component.translatable("bpla.camp.escaped.title").withStyle(ChatFormatting.GREEN),
                Component.translatable("bpla.camp.escaped.sub"));
        if (!cp.locker.isEmpty()) {
            RETURNS.add(new Object[]{p.getUUID(), cp.locker, now(server) + 24000L});
            p.sendSystemMessage(Component.translatable("bpla.camp.items_later").withStyle(ChatFormatting.GRAY));
        }
        Wanted.start(p, BplaConfig.get().wantedDays);
        BplaThreat.LOG.info("[CAMP] {} escaped via {}", p.getName().getString(), route);
    }

    /** Место в мире: измерение и точка. */
    record Spot(ServerLevel level, Vec3 at) {
    }

    private static void sendHome(ServerPlayer p, CampPlayer cp) {
        MinecraftServer server = p.level().getServer();
        ServerLevel home = server.getLevel(ResourceKey.create(Registries.DIMENSION, Identifier.parse(cp.homeDim)));
        Spot s = homeSpot(home == null ? server.overworld() : home, cp.hx, cp.hy, cp.hz);
        p.teleportTo(s.level(), s.at().x, s.at().y, s.at().z, java.util.Set.of(), p.getYRot(), 0f, true);
    }

    /**
     * Куда поставить вернувшегося игрока. Пока он сидел в учебке, чанк его дома выгрузился, а Level.getHeight для
     * незагруженного чанка отвечает «дно мира» — раньше беглец оказывался в бедроке и задыхался. Поэтому чанк
     * сначала загружаем. Под потолком (Незер) карта высот дала бы крышу из бедрока — там ищем место рядом с точкой поимки.
     */
    static Spot homeSpot(ServerLevel home, double x, double y, double z) {
        int bx = (int) Math.floor(x), bz = (int) Math.floor(z);
        home.getChunk(bx >> 4, bz >> 4);
        if (home.dimensionType().hasCeiling()) {
            BlockPos was = BlockPos.containing(x, y, z);
            for (int d = 0; d <= 40; d++) {
                if (standable(home, was.above(d))) return new Spot(home, new Vec3(x, was.getY() + d, z));
                if (standable(home, was.below(d))) return new Spot(home, new Vec3(x, was.getY() - d, z));
            }
        } else {
            int top = home.getHeight(Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, bx, bz);
            if (top > home.getMinY() + 1) return new Spot(home, new Vec3(x, top, z));
        }
        // стоять негде (пустота Края, лава): возвращаем в верхний мир
        ServerLevel ow = home.getServer().overworld();
        ow.getChunk(0, 0);
        return new Spot(ow, new Vec3(0.5, Math.max(ow.getMinY() + 1, ow.getHeight(Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, 0, 0)), 0.5));
    }

    /** Есть пол, а на уровне ног и головы — пусто. */
    private static boolean standable(ServerLevel level, BlockPos p) {
        if (level.isOutsideBuildHeight(p) || level.isOutsideBuildHeight(p.below())) return false;
        return level.getBlockState(p).isAir() && level.getBlockState(p.above()).isAir() && level.getBlockState(p.below()).isSolid();
    }

    /** Вещи после побега (через сутки) или после гибели (сразу при возрождении). */
    private static void tickReturns(MinecraftServer server) {
        if (RETURNS.isEmpty() || server.getTickCount() % 40 != 0) return;
        long t = now(server);
        Iterator<Object[]> it = RETURNS.iterator();
        while (it.hasNext()) {
            Object[] r = it.next();
            if ((Long) r[2] > t) continue;
            ServerPlayer p = server.getPlayerList().getPlayer((UUID) r[0]);
            if (p == null || !p.isAlive() || CampWorld.isCamp(p.level())) continue;
            give(p, unpack((ServerLevel) p.level(), (ListTag) r[1]));
            p.sendSystemMessage(Component.translatable("bpla.camp.items_back").withStyle(ChatFormatting.GREEN));
            it.remove();
        }
    }

    /** Снова пойман (патруль) — в учебку на 1 день. */
    public static void recapture(ServerPlayer p) {
        Wanted.stop(p.getUUID());
        ThreatManager.title(p, Component.translatable("bpla.camp.caught.title").withStyle(ChatFormatting.RED), Component.translatable("bpla.camp.caught.sub"));
        receive(p, p.level().dimension().identifier().toString(), p.position(), true);
    }

    public static void onPlayerDeath(ServerPlayer p) {
        CampPlayer cp = PLAYERS.get(p.getUUID());
        if (cp == null) return;
        if (CampWorld.isCamp(p.level()) && strikeStage < 2) {
            // смерть в учебке — не побег: очнётся в санчастині, отсчёт не сбрасывается
            cp.revive = true;
            cp.jailUntil = 0;
            cp.alertUntil = 0;
            if (CampBuses.isHidden(p)) CampBuses.unhide(p);
            BplaThreat.LOG.info("[CAMP] {} died in camp, will revive there", p.getName().getString());
            return;
        }
        PLAYERS.remove(p.getUUID());
        if (!cp.locker.isEmpty()) RETURNS.add(new Object[]{p.getUUID(), cp.locker, 0L});
        restoreMode(p, cp);
        ServerBossEvent b = BARS.remove(p.getUUID());
        if (b != null) b.removeAllPlayers();
    }

    /** Возрождение после смерти в учебке: обратно в лагерь (к КПП — если ВЛК ещё не пройдена, иначе к казарме). */
    public static void onRespawn(ServerPlayer p) {
        CampPlayer cp = PLAYERS.get(p.getUUID());
        if (cp == null || !cp.revive) return;
        cp.revive = false;
        MinecraftServer server = p.level().getServer();
        ServerLevel camp = CampWorld.level(server);
        if (camp == null || !CampWorld.isBuilt()) {
            PLAYERS.remove(p.getUUID());
            if (!cp.locker.isEmpty()) RETURNS.add(new Object[]{p.getUUID(), cp.locker, 0L});
            restoreMode(p, cp);
            return;
        }
        Vec3 at;
        float yaw = 180f;
        if (cp.vlk) {
            JsonArray doors = CampWorld.layout().getAsJsonArray("barracks_doors");
            at = CampWorld.wv(doors.get(0).getAsJsonArray()).add(0, 0, 3);
        } else {
            JsonArray a = CampWorld.layout().getAsJsonObject("spots").getAsJsonArray("arrive");
            at = CampWorld.wv(a);
        }
        dress(p);
        if (p.gameMode.getGameModeForPlayer() != GameType.SPECTATOR && p.gameMode.getGameModeForPlayer() != GameType.CREATIVE) p.setGameMode(GameType.ADVENTURE);
        p.teleportTo(camp, at.x, at.y, at.z, java.util.Set.of(), yaw, 0f, true);
        p.addEffect(new net.minecraft.world.effect.MobEffectInstance(MobEffects.SLOWNESS, 200, 1, false, false));
        cp.arrivedInCamp = true;
        ThreatManager.title(p, Component.translatable("bpla.camp.revived.title").withStyle(ChatFormatting.GRAY),
                Component.translatable("bpla.camp.revived.sub", daysLeft(server, cp)));
        BplaThreat.LOG.info("[CAMP] {} revived in camp", p.getName().getString());
    }

    // ======================================================================
    // Команды
    // ======================================================================

    public static String status(MinecraftServer server) {
        long t = now(server);
        return String.format("Учебка: построена=%s строится=%s, игроков %d, слабое место %d, обстрел через %s, этап %d, розшук %d",
                CampWorld.isBuilt(), CampWorld.isBuilding(), PLAYERS.size(), activeWeak, strikeAt < 0 ? "—" : (strikeAt - t) + " т.", strikeStage, Wanted.count());
    }

    public static void forceStrike(MinecraftServer server) {
        if (!PLAYERS.isEmpty()) strikeAt = now(server) + 1300;
    }

    // ======================================================================
    // Сохранение
    // ======================================================================

    /** Для автотеста: пленник не в сети, в шкафчике — один стак. */
    static UUID testPrisoner(int count) {
        CampPlayer cp = new CampPlayer();
        cp.id = UUID.randomUUID();
        cp.arrivedInCamp = true;
        CompoundTag item = new CompoundTag();
        item.putString("id", "minecraft:diamond");
        item.putInt("count", count);
        cp.locker.add(item);
        PLAYERS.put(cp.id, cp);
        return cp.id;
    }

    static int testMissedItems(UUID id) {
        CampPlayer cp = MISSED.remove(id);
        return cp == null ? -1 : cp.locker.size();
    }

    static void save(CompoundTag root) {
        CompoundTag c = new CompoundTag();
        c.putBoolean("built", CampWorld.isBuilt());
        c.putInt("gen", CampWorld.generation);
        c.putInt("weak", activeWeak);
        c.putLong("strike", strikeAt);
        c.put("players", writePlayers(PLAYERS));
        c.put("missed", writePlayers(MISSED));
        ListTag rs = new ListTag();
        for (Object[] r : RETURNS) {
            CompoundTag t = new CompoundTag();
            t.putString("id", r[0].toString());
            t.put("items", (ListTag) r[1]);
            t.putLong("at", (Long) r[2]);
            rs.add(t);
        }
        c.put("returns", rs);
        Wanted.save(c);
        root.put("camp", c);
    }

    private static ListTag writePlayers(Map<UUID, CampPlayer> from) {
        ListTag ps = new ListTag();
        for (CampPlayer cp : from.values()) {
            CompoundTag t = new CompoundTag();
            t.putString("id", cp.id.toString());
            t.putString("dim", cp.homeDim);
            t.putDouble("hx", cp.hx);
            t.putDouble("hy", cp.hy);
            t.putDouble("hz", cp.hz);
            t.putLong("deadline", cp.deadline);
            t.putLong("arrived", cp.arrived);
            t.putString("mode", cp.prevMode);
            t.put("locker", cp.locker);
            t.putBoolean("vlk", cp.vlk);
            t.putBoolean("re", cp.recaptured);
            t.putBoolean("in", cp.arrivedInCamp);
            t.putBoolean("rv", cp.revive);
            ps.add(t);
        }
        return ps;
    }

    private static void readPlayers(ListTag from, Map<UUID, CampPlayer> to) {
        to.clear();
        for (var e : from) {
            if (!(e instanceof CompoundTag t)) continue;
            CampPlayer cp = new CampPlayer();
            cp.id = UUID.fromString(t.getStringOr("id", UUID.randomUUID().toString()));
            cp.homeDim = t.getStringOr("dim", "minecraft:overworld");
            cp.hx = t.getDoubleOr("hx", 0);
            cp.hy = t.getDoubleOr("hy", 100);
            cp.hz = t.getDoubleOr("hz", 0);
            cp.deadline = t.getLongOr("deadline", 0L);
            cp.arrived = t.getLongOr("arrived", 0L);
            cp.prevMode = t.getStringOr("mode", "survival");
            cp.locker = t.getListOrEmpty("locker");
            cp.vlk = t.getBooleanOr("vlk", false);
            cp.recaptured = t.getBooleanOr("re", false);
            cp.arrivedInCamp = t.getBooleanOr("in", true);
            cp.revive = t.getBooleanOr("rv", false);
            to.put(cp.id, cp);
        }
    }

    static void load(MinecraftServer server, CompoundTag root) {
        RETURNS.clear();
        BARS.clear();
        LIGHTS.clear();
        java.util.Arrays.fill(BEAM, null);
        CampBuses.clear();
        CampAI.reset();
        strikeStage = 0;
        CompoundTag c = root.getCompoundOrEmpty("camp");
        CampWorld.setBuilt(c.getBooleanOr("built", false));
        CampWorld.generation = c.getIntOr("gen", 0);
        activeWeak = c.getIntOr("weak", -1);
        strikeAt = c.getLongOr("strike", -1L);
        readPlayers(c.getListOrEmpty("players"), PLAYERS);
        readPlayers(c.getListOrEmpty("missed"), MISSED);
        for (var e : c.getListOrEmpty("returns")) {
            if (!(e instanceof CompoundTag t)) continue;
            RETURNS.add(new Object[]{UUID.fromString(t.getStringOr("id", UUID.randomUUID().toString())), t.getListOrEmpty("items"), t.getLongOr("at", 0L)});
        }
        Wanted.load(c);
    }
}
