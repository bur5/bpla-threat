package com.bpla.threat;

import com.bpla.threat.shelter.VillageShelters;
import net.minecraft.ChatFormatting;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.network.chat.Component;
import net.minecraft.network.protocol.game.ClientboundSetActionBarTextPacket;
import net.minecraft.network.protocol.game.ClientboundSetSubtitleTextPacket;
import net.minecraft.network.protocol.game.ClientboundSetTitleTextPacket;
import net.minecraft.network.protocol.game.ClientboundSetTitlesAnimationPacket;
import net.minecraft.resources.ResourceKey;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.ai.memory.MemoryModuleType;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.entity.SignBlockEntity;
import net.minecraft.world.level.block.entity.SignTextSlot;
import net.minecraft.world.level.chunk.LevelChunk;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.phys.Vec3;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Iterator;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

/**
 * Укрытия: табличка со словом «Укрытие» (или «Укриття», «Shelter»...).
 * Во время тревоги — стрелка и расстояние до ближайшего укрытия: сначала крупно посреди экрана, потом над хотбаром.
 * Жители по сирене прячутся по домам (как при звоне колокола), а если рядом деревенское укрытие — бегут туда
 * (см. пакет shelter: убежища и погреба, которые мод ставит в деревнях).
 */
public final class ShelterManager {
    private ShelterManager() {
    }

    private static final Map<ResourceKey<Level>, Set<Long>> SHELTERS = new HashMap<>();
    /** Кто уже получил «в укрытии» за эту тревогу. */
    private static final Set<UUID> COUNTED = new HashSet<>();
    private static boolean wasAlert;

    private static final String[] ARROWS = {"⬆", "⬈", "➡", "⬊", "⬇", "⬋", "⬅", "⬉"};

    /**
     * Первые 10 секунд тревоги строчку над панелью закрывает чат — сообщения о самой тревоге. А стрелка к укрытию нужнее всего
     * именно тогда: до дронов 15 секунд, до ракет и того меньше. Поэтому сначала она идёт крупно, подзаголовком под «УГРОЗА БПЛА»
     * (сама надпись через 4 секунды гаснет), и только потом спускается на обычное место.
     */
    private static final int BIG_HINT = 200, BIG_TITLE = 80;
    private static int announcedAt = -BIG_HINT;
    /** Кому после объявления тревоги показали другую большую надпись («Задержан»…): её подсказкой не затираем. */
    private static final Set<UUID> OTHER_TITLE = new HashSet<>();

    public static void reset() {
        SHELTERS.clear();
        COUNTED.clear();
        announcedAt = -BIG_HINT;
        OTHER_TITLE.clear();
    }

    /** Тревога объявлена: большая надпись и сообщения в чат только что ушли игрокам. */
    static void announced(MinecraftServer server) {
        announcedAt = server.getTickCount();
        OTHER_TITLE.clear();
        BplaConfig cfg = BplaConfig.get();
        for (ServerPlayer p : server.getPlayerList().getPlayers()) {
            scanSigns((ServerLevel) p.level(), p.blockPosition(), cfg);
            hint(p, cfg, 0);
        }
    }

    static void otherTitle(ServerPlayer p) {
        OTHER_TITLE.add(p.getUUID());
    }

    public static boolean anyAlert() {
        return ThreatManager.isAlert() || BallisticManager.isActive();
    }

    public static void tick(MinecraftServer server) {
        boolean alert = anyAlert();
        if (!alert) {
            if (wasAlert) COUNTED.clear();
            wasAlert = false;
            return;
        }
        wasAlert = true;
        int now = server.getTickCount();
        BplaConfig cfg = BplaConfig.get();

        if (now % 100 == 0) {
            for (ServerPlayer p : server.getPlayerList().getPlayers()) scanSigns((ServerLevel) p.level(), p.blockPosition(), cfg);
        }
        if (cfg.villagersHide && now % 100 == 50) hideVillagers(server);
        int since = now - announcedAt;
        if (now % (since < BIG_HINT ? 5 : 10) != 0) return;
        for (ServerPlayer p : server.getPlayerList().getPlayers()) hint(p, cfg, since);
    }

    /** Подсказка игроку: «вы в укрытии», стрелка к ближайшему или «укрытий рядом нет». */
    private static void hint(ServerPlayer p, BplaConfig cfg, int since) {
        if (p.isSpectator()) return;
        ServerLevel level = (ServerLevel) p.level();
        BlockPos nearest = nearestShelter(level, p.position(), cfg.shelterSearchRadius);
        boolean covered = roofed(level, p);
        if (VillageShelters.inside(p) || nearest != null && covered && Vec3.atCenterOf(nearest).distanceTo(p.position()) <= cfg.shelterRadius) {
            show(p, Component.translatable("bpla.shelter.inside").withStyle(ChatFormatting.GREEN), since);
            if (COUNTED.add(p.getUUID())) {
                BplaStats.player(p).shelter++;
                Achievements.award(p, "shelter");
            }
        } else if (nearest != null) {
            Vec3 d = Vec3.atCenterOf(nearest).subtract(p.position());
            float target = (float) (Mth.atan2(d.z, d.x) * Mth.RAD_TO_DEG) - 90f;
            float diff = Mth.wrapDegrees(target - p.getYRot());
            int idx = Math.floorMod(Math.round(diff / 45f), 8);
            int dist = (int) Math.round(Math.sqrt(d.x * d.x + d.z * d.z));
            show(p, Component.translatable("bpla.shelter.arrow", ARROWS[idx], dist).withStyle(ChatFormatting.YELLOW), since);
        } else if (!covered) {
            actionBar(p, Component.translatable("bpla.shelter.none").withStyle(ChatFormatting.RED));
        }
    }

    private static void show(ServerPlayer p, Component c, int since) {
        if (since >= BIG_HINT || OTHER_TITLE.contains(p.getUUID())) {
            actionBar(p, c);
            return;
        }
        boolean alone = since >= BIG_TITLE;                              // большая надпись отвисела — остаётся одна подсказка
        if (alone) p.connection.send(new ClientboundSetTitlesAnimationPacket(0, 20, 10));
        p.connection.send(new ClientboundSetSubtitleTextPacket(c));
        if (alone) p.connection.send(new ClientboundSetTitleTextPacket(Component.empty()));
    }

    private static boolean roofed(ServerLevel level, ServerPlayer p) {
        int top = level.getHeight(Heightmap.Types.MOTION_BLOCKING, Mth.floor(p.getX()), Mth.floor(p.getZ()));
        return top > Mth.floor(p.getEyeY());
    }

    private static void actionBar(ServerPlayer p, Component c) {
        p.connection.send(new ClientboundSetActionBarTextPacket(c));
    }

    public static boolean isShelterSign(SignBlockEntity sign) {
        StringBuilder sb = new StringBuilder();
        for (SignTextSlot slot : SignTextSlot.values()) {
            for (Component line : sign.getText(slot).getMessages(false)) sb.append(line.getString()).append(' ');
        }
        String text = sb.toString().toLowerCase(Locale.ROOT);
        if (text.contains("➡") || text.contains("⬅")) return false;        // указатель «укрытие там», а не само укрытие
        for (String k : BplaConfig.get().shelterKeywords) if (!k.isBlank() && text.contains(k.toLowerCase(Locale.ROOT))) return true;
        return false;
    }

    /** Ищем таблички-укрытия в чанках вокруг игрока. */
    private static void scanSigns(ServerLevel level, BlockPos center, BplaConfig cfg) {
        Set<Long> set = SHELTERS.computeIfAbsent(level.dimension(), k -> new HashSet<>());
        int r = Math.min(10, cfg.shelterSearchRadius / 16 + 1);
        int cx0 = center.getX() >> 4, cz0 = center.getZ() >> 4;
        for (int dx = -r; dx <= r; dx++) {
            for (int dz = -r; dz <= r; dz++) {
                if (!level.hasChunk(cx0 + dx, cz0 + dz)) continue;
                LevelChunk chunk = level.getChunk(cx0 + dx, cz0 + dz);
                for (BlockEntity be : new ArrayList<>(chunk.getBlockEntities().values())) {
                    if (be instanceof SignBlockEntity sign) {
                        if (isShelterSign(sign) && !VillageShelters.owns(level, be.getBlockPos())) set.add(be.getBlockPos().asLong());
                        else set.remove(be.getBlockPos().asLong());
                    }
                }
            }
        }
    }

    /** Табличка «Укрытие» рядом с точкой — ищем сразу, не дожидаясь обхода вокруг игроков (один раз, когда тревога прерывает концерт). */
    public static BlockPos findSign(ServerLevel level, Vec3 from, int range) {
        BlockPos best = null;
        double bd = range * (double) range;
        int cx0 = Mth.floor(from.x) >> 4, cz0 = Mth.floor(from.z) >> 4, r = range / 16 + 1;
        for (int dx = -r; dx <= r; dx++) {
            for (int dz = -r; dz <= r; dz++) {
                if (!level.hasChunk(cx0 + dx, cz0 + dz)) continue;
                for (BlockEntity be : new ArrayList<>(level.getChunk(cx0 + dx, cz0 + dz).getBlockEntities().values())) {
                    if (!(be instanceof SignBlockEntity sign)) continue;
                    double d = Vec3.atCenterOf(be.getBlockPos()).distanceToSqr(from);
                    if (d >= bd || !isShelterSign(sign) || VillageShelters.owns(level, be.getBlockPos())) continue;
                    bd = d;
                    best = be.getBlockPos();
                }
            }
        }
        return best;
    }

    /** Ближайшее укрытие: табличка или вход в деревенское убежище/погреб. */
    public static BlockPos nearestShelter(ServerLevel level, Vec3 from, double range) {
        BlockPos best = VillageShelters.nearestEntrance(level, from, range);
        double bd = best == null ? range * range : Vec3.atCenterOf(best).distanceToSqr(from);
        Set<Long> set = SHELTERS.get(level.dimension());
        if (set == null || set.isEmpty()) return best;
        Iterator<Long> it = set.iterator();
        while (it.hasNext()) {
            BlockPos p = BlockPos.of(it.next());
            if (level.isLoaded(p) && !(level.getBlockEntity(p) instanceof SignBlockEntity)) {
                it.remove(); // табличку сломали
                continue;
            }
            double d = Vec3.atCenterOf(p).distanceToSqr(from);
            if (d < bd) {
                bd = d;
                best = p;
            }
        }
        return best;
    }

    /** Жители «слышат колокол» — прячутся по домам, пока идёт тревога. */
    private static void hideVillagers(MinecraftServer server) {
        for (ServerPlayer p : server.getPlayerList().getPlayers()) {
            ServerLevel level = (ServerLevel) p.level();
            List<LivingEntity> villagers = level.getEntitiesOfClass(LivingEntity.class, p.getBoundingBox().inflate(96, 48, 96),
                    e -> BuiltInRegistries.ENTITY_TYPE.getKey(e.getType()).getPath().equals("villager"));
            for (LivingEntity v : villagers) {
                v.getBrain().setMemory(MemoryModuleType.HEARD_BELL_TIME, level.getGameTime());
            }
        }
    }
}
