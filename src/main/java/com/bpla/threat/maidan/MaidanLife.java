package com.bpla.threat.maidan;

import com.bpla.threat.Achievements;
import com.bpla.threat.BplaConfig;
import com.bpla.threat.ModSounds;
import com.bpla.threat.entity.ProtesterEntity;
import net.minecraft.ChatFormatting;
import net.minecraft.network.chat.Component;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundSource;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;

/** Выкрики толпы (чередуются украинский/русский) и гимн хором «голосом жителей». */
public final class MaidanLife {
    private MaidanLife() {
    }

    /** Кричалка: призыв и (необязательно) ответ толпы. */
    private record Chant(String call, String answer) {
    }

    private static final Chant[] UA = {
            new Chant("Слава Україні!", "Героям слава!"),
            new Chant("Схід і Захід — разом!", null),
            new Chant("Разом — ми сила!", "Разом — ми сила!"),
            new Chant("Банду геть!", "Банду геть!"),
            new Chant("Україна — це Європа!", null),
            new Chant("Ми не підемо!", "Не підемо!"),
            new Chant("Міліція з народом!", null),
            new Chant("Ганьба!", "Ганьба!"),
    };
    private static final Chant[] RU = {
            new Chant("Слава Украине!", "Героям слава!"),
            new Chant("Восток и Запад — вместе!", null),
            new Chant("Вместе мы — сила!", "Вместе мы — сила!"),
            new Chant("Украина — это Европа!", null),
            new Chant("Мы не уйдём!", "Не уйдём!"),
            new Chant("Милиция с народом!", null),
            new Chant("Позор!", "Позор!"),
    };
    private static boolean nextUa = true;

    /** Отложенные ответы толпы: тик → действие. */
    private static final List<Pending> PENDING = new ArrayList<>();

    private record Pending(int at, Runnable action) {
    }

    /** Длина дорожки гимна (инструментал + хор жителей), тиков. */
    private static final int ANTHEM_TICKS = 2574;
    private static List<ProtesterEntity> choir = new ArrayList<>();
    private static net.minecraft.world.phys.Vec3 anthemCenter;
    private static int anthemEnd = -1;

    private static final Map<UUID, Long> FOUND_MAIDAN = new HashMap<>();
    private static long lastAnthemTick = -1_000_000;
    private static int chantTimer;

    public static void reset() {
        PENDING.clear();
        FOUND_MAIDAN.clear();
    }

    public static void tick(MinecraftServer server) {
        int now = server.getTickCount();
        if (!PENDING.isEmpty()) {
            List<Pending> due = new ArrayList<>();
            PENDING.removeIf(p -> {
                if (p.at <= now) {
                    due.add(p);
                    return true;
                }
                return false;
            });
            due.forEach(p -> p.action.run());
        }
        if (now % 5 == 0) holdChoir(now);
        if (now % 20 != 0) return;

        BplaConfig cfg = BplaConfig.get();
        if (Boolean.getBoolean("bpla.quiet")) return;        // съёмка кадров: без кричалок и гимна
        for (ServerPlayer player : server.getPlayerList().getPlayers()) {
            ServerLevel level = (ServerLevel) player.level();
            List<ProtesterEntity> near = level.getEntitiesOfClass(ProtesterEntity.class, player.getBoundingBox().inflate(40, 20, 40),
                    ProtesterEntity::isAlive);
            if (near.isEmpty()) continue;

            // достижение «Майдан»
            if (now % 40 == 0 && level.structureManager().getStructureWithPieceAt(player.blockPosition(),
                    h -> h.is(ModStructures.MAIDAN_KEY)).isValid()) {
                Achievements.award(player, "maidan");
            }
            // гимн
            if (anthemEnd < 0 && near.size() >= 5 && level.isBrightOutside() && now - lastAnthemTick > cfg.anthemIntervalMinutes * 1200L
                    && ThreadLocalRandom.current().nextInt(30) == 0 && !com.bpla.threat.ShelterManager.anyAlert()) {
                startAnthem(server, level, near);
                continue;
            }
            // тихий фон толпы: один источник на игрока, в стороне скопления людей
            if (anthemEnd < 0 && near.size() >= 6) crowdAmbience(player, near, now);
            // выкрики (не во время гимна)
            if (anthemEnd < 0 && ++chantTimer >= Math.max(5, cfg.chantIntervalSeconds) && ThreadLocalRandom.current().nextInt(3) == 0) {
                chantTimer = 0;
                chant(server, level, near);
            }
        }
    }

    private static final Map<UUID, Integer> CROWD_NEXT = new HashMap<>();

    private static void crowdAmbience(ServerPlayer player, List<ProtesterEntity> near, int now) {
        Integer next = CROWD_NEXT.get(player.getUUID());
        if (next != null && now < next) return;
        CROWD_NEXT.put(player.getUUID(), now + 200 + ThreadLocalRandom.current().nextInt(200));
        double x = 0, y = 0, z = 0;
        for (ProtesterEntity p : near) { x += p.getX(); y += p.getY(); z += p.getZ(); }
        net.minecraft.world.phys.Vec3 c = new net.minecraft.world.phys.Vec3(x / near.size(), y / near.size(), z / near.size());
        net.minecraft.world.phys.Vec3 pp = player.position();
        double d = pp.distanceTo(c);
        net.minecraft.world.phys.Vec3 at = d < 10 ? c : pp.add(c.subtract(pp).normalize().scale(10));
        float vol = (float) Math.min(0.35, 0.08 + near.size() * 0.01);
        player.connection.send(new net.minecraft.network.protocol.game.ClientboundSoundPacket(
                net.minecraft.core.registries.BuiltInRegistries.SOUND_EVENT.wrapAsHolder(ModSounds.MAIDAN_CROWD), SoundSource.AMBIENT,
                at.x, at.y + 1, at.z, vol, 0.95f + ThreadLocalRandom.current().nextFloat() * 0.1f, ThreadLocalRandom.current().nextLong()));
    }

    private static Component speakerName(ProtesterEntity p) {
        return Component.translatable(switch (p.role()) {
            case ProtesterEntity.SELF_DEFENSE -> "bpla.protester.selfdefense";
            case ProtesterEntity.VOLUNTEER -> "bpla.protester.volunteer";
            case ProtesterEntity.TRADER -> "bpla.protester.trader";
            default -> "bpla.protester.regular";
        });
    }

    private static void say(ServerLevel level, ProtesterEntity speaker, Component name, String text, boolean crowd) {
        Component msg = Component.literal("<").append(name).append(Component.literal("> "))
                .withStyle(ChatFormatting.GRAY)
                .append(Component.literal(text).withStyle(crowd ? ChatFormatting.GOLD : ChatFormatting.YELLOW));
        for (ServerPlayer p : level.players()) {
            if (p.distanceToSqr(speaker) < 48 * 48) p.sendSystemMessage(msg);
        }
    }

    public static void chant(MinecraftServer server, ServerLevel level, List<ProtesterEntity> near) {
        ThreadLocalRandom r = ThreadLocalRandom.current();
        Chant c = (nextUa ? UA : RU)[r.nextInt(nextUa ? UA.length : RU.length)];
        if (BplaConfig.get().debug) com.bpla.threat.BplaThreat.LOG.info("[MAIDAN] выкрик: {} / {}", c.call(), c.answer());
        nextUa = !nextUa;
        ProtesterEntity speaker = near.get(r.nextInt(near.size()));
        say(level, speaker, speakerName(speaker), c.call(), false);
        speaker.playSound(ModSounds.PROTESTER_SHOUT, 1.5f, 1.0f + r.nextFloat() * 0.2f);
        if (c.answer() != null) {
            int at = server.getTickCount() + 25;
            PENDING.add(new Pending(at, () -> {
                if (!speaker.isAlive()) return;
                say(level, speaker, Component.translatable("bpla.protester.crowd"), c.answer(), true);
                for (ProtesterEntity p : near) {
                    if (p.isAlive() && p.distanceToSqr(speaker) < 24 * 24) p.playSound(ModSounds.PROTESTER_SHOUT, 1.0f, 0.9f + r.nextFloat() * 0.3f);
                }
            }));
        }
    }

    /** Гимн: со сцены звучит инструментал с хором жителей; толпа замирает и смотрит на сцену. */
    public static void startAnthem(MinecraftServer server, ServerLevel level, List<ProtesterEntity> near) {
        lastAnthemTick = server.getTickCount();
        ProtesterEntity first = near.get(0);
        net.minecraft.core.BlockPos rally = first.rally();
        anthemCenter = rally != null ? net.minecraft.world.phys.Vec3.atCenterOf(rally) : first.position();
        choir = new ArrayList<>(near);
        anthemEnd = server.getTickCount() + ANTHEM_TICKS;
        // Каждому игроку рядом с площадью — отдельно, в нескольких блоках от него в сторону сцены:
        // гимн звучит громко и ровно по всей площади, а не затихает в 20 блоках от точки сбора.
        long seed = ThreadLocalRandom.current().nextLong();
        for (net.minecraft.server.level.ServerPlayer sp : level.players()) {
            net.minecraft.world.phys.Vec3 pp = sp.position();
            double dist = pp.distanceTo(anthemCenter);
            if (dist > BplaConfig.get().anthemHearRange) continue;
            net.minecraft.world.phys.Vec3 at = dist < 6 ? anthemCenter : pp.add(anthemCenter.subtract(pp).normalize().scale(6));
            sp.connection.send(new net.minecraft.network.protocol.game.ClientboundSoundPacket(
                    net.minecraft.core.registries.BuiltInRegistries.SOUND_EVENT.wrapAsHolder(ModSounds.ANTHEM), SoundSource.RECORDS,
                    at.x, at.y + 2, at.z, 1.0f, 1.0f, seed));
        }
        for (ServerPlayer p : level.players()) {
            if (p.position().distanceTo(anthemCenter) < 96) {
                p.sendSystemMessage(Component.translatable("bpla.anthem.start").withStyle(ChatFormatting.AQUA, ChatFormatting.ITALIC));
                Achievements.award(p, "anthem");
            }
        }
        if (BplaConfig.get().debug) com.bpla.threat.BplaThreat.LOG.info("[MAIDAN] гимн: {} человек", choir.size());
        final ProtesterEntity speaker = first;
        PENDING.add(new Pending(anthemEnd + 10, () -> say(level, speaker, speakerName(speaker), "Слава Україні!", false)));
        PENDING.add(new Pending(anthemEnd + 35, () -> {
            say(level, speaker, Component.translatable("bpla.protester.crowd"), "Героям слава!", true);
            for (ProtesterEntity p : choir) if (p.isAlive()) p.playSound(ModSounds.PROTESTER_SHOUT, 1.0f, 0.95f);
        }));
    }

    /** Идёт ли сейчас гимн рядом с этой точкой (люди молчат). */
    public static boolean anthemNear(net.minecraft.world.phys.Vec3 pos) {
        return anthemEnd >= 0 && anthemCenter != null && pos.distanceToSqr(anthemCenter) < 160 * 160;
    }

    /** Во время гимна люди стоят и смотрят на сцену. */
    private static void holdChoir(int now) {
        if (anthemEnd < 0) return;
        if (now > anthemEnd) {
            anthemEnd = -1;
            choir.clear();
            return;
        }
        for (ProtesterEntity p : choir) {
            if (!p.isAlive()) continue;
            p.getNavigation().stop();
            p.getLookControl().setLookAt(anthemCenter.x, anthemCenter.y + 3, anthemCenter.z);
        }
    }

    private static List<ProtesterEntity> crowdAt(ServerLevel level, net.minecraft.world.phys.Vec3 pos) {
        return level.getEntitiesOfClass(ProtesterEntity.class, new net.minecraft.world.phys.AABB(pos, pos).inflate(40, 20, 40),
                ProtesterEntity::isAlive);
    }

    /** Для команды /bpla anthem: толпа рядом с точкой. */
    public static int anthemAt(ServerLevel level, net.minecraft.world.phys.Vec3 pos) {
        List<ProtesterEntity> near = crowdAt(level, pos);
        if (near.isEmpty() || level.getServer() == null) return 0;
        startAnthem(level.getServer(), level, near);
        return near.size();
    }

    /** Для команды /bpla chant. */
    public static int chantAt(ServerLevel level, net.minecraft.world.phys.Vec3 pos) {
        List<ProtesterEntity> near = crowdAt(level, pos);
        if (near.isEmpty() || level.getServer() == null) return 0;
        chant(level.getServer(), level, near);
        return near.size();
    }
}
