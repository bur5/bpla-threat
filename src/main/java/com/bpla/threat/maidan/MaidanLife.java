package com.bpla.threat.maidan;

import com.bpla.threat.Achievements;
import com.bpla.threat.BplaConfig;
import com.bpla.threat.ModSounds;
import com.bpla.threat.entity.ProtesterEntity;
import net.minecraft.ChatFormatting;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.network.chat.Component;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundSource;

import java.util.ArrayList;
import java.util.Comparator;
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

    // ---------- Гимн: первая строфа (мелодия Вербицкого, ми минор), полутона относительно си ----------
    // b4. b8 b8 a8 b8 c8 | d4. c8 b4 a4 | g4 b4 fis4 b4 | e4. fis8 g4 a4 |
    // b4. b8 b8 a8 b8 c8 | d4. c8 b4 a4 | g4 b4 fis4 b4 | e2.
    private static final int[][] ANTHEM = { // {полутон, длительность в восьмых}
            {0, 3}, {0, 1}, {0, 1}, {-2, 1}, {0, 1}, {1, 1},
            {3, 3}, {1, 1}, {0, 2}, {-2, 2},
            {-4, 2}, {0, 2}, {-5, 2}, {0, 2},
            {-7, 3}, {-5, 1}, {-4, 2}, {-2, 2},
            {0, 3}, {0, 1}, {0, 1}, {-2, 1}, {0, 1}, {1, 1},
            {3, 3}, {1, 1}, {0, 2}, {-2, 2},
            {-4, 2}, {0, 2}, {-5, 2}, {0, 2},
            {-7, 6},
    };
    private static final int EIGHTH_TICKS = 8; // ~75 ударов в минуту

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
        if (now % 20 != 0) return;

        BplaConfig cfg = BplaConfig.get();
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
            if (near.size() >= 5 && level.isBrightOutside() && now - lastAnthemTick > cfg.anthemIntervalMinutes * 1200L
                    && ThreadLocalRandom.current().nextInt(30) == 0 && !com.bpla.threat.ShelterManager.anyAlert()) {
                startAnthem(server, level, near);
                continue;
            }
            // выкрики
            if (++chantTimer >= Math.max(5, cfg.chantIntervalSeconds) && ThreadLocalRandom.current().nextInt(3) == 0) {
                chantTimer = 0;
                chant(server, level, near);
            }
        }
    }

    private static Component speakerName(ProtesterEntity p) {
        return Component.translatable(switch (p.role()) {
            case ProtesterEntity.SELF_DEFENSE -> "bpla.protester.selfdefense";
            case ProtesterEntity.VOLUNTEER -> "bpla.protester.volunteer";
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

    /** Толпа «поёт» гимн — каждая нота это «хм» жителя нужной высоты. */
    public static void startAnthem(MinecraftServer server, ServerLevel level, List<ProtesterEntity> near) {
        lastAnthemTick = server.getTickCount();
        ProtesterEntity center = near.get(0);
        List<ProtesterEntity> singers = new ArrayList<>(near);
        singers.sort(Comparator.comparingDouble(p -> p.distanceToSqr(center)));
        if (singers.size() > 12) singers = new ArrayList<>(singers.subList(0, 12));
        final List<ProtesterEntity> choir = singers;

        for (ServerPlayer p : level.players()) {
            if (p.distanceToSqr(center) < 64 * 64) {
                p.sendSystemMessage(Component.translatable("bpla.anthem.start").withStyle(ChatFormatting.AQUA, ChatFormatting.ITALIC));
                Achievements.award(p, "anthem");
            }
        }
        int t = server.getTickCount() + 20;
        ThreadLocalRandom r = ThreadLocalRandom.current();
        for (int[] note : ANTHEM) {
            float pitch = (float) Math.pow(2.0, note[0] / 12.0);
            for (int i = 0; i < choir.size(); i++) {
                ProtesterEntity s = choir.get(i);
                float detune = 1.0f + (r.nextFloat() - 0.5f) * 0.02f;
                int delay = i % 2;
                PENDING.add(new Pending(t + delay, () -> {
                    if (s.isAlive()) {
                        level.playSeededSound(null, s.getX(), s.getEyeY(), s.getZ(),
                                BuiltInRegistries.SOUND_EVENT.wrapAsHolder(ModSounds.PROTESTER_HUM), SoundSource.NEUTRAL,
                                1.2f, pitch * detune, r.nextLong());
                    }
                }));
            }
            t += note[1] * EIGHTH_TICKS;
        }
        // после гимна — «Слава Україні! — Героям слава!»
        int end = t + 10;
        if (BplaConfig.get().debug) com.bpla.threat.BplaThreat.LOG.info("[MAIDAN] гимн: {} голосов, {} нот, {} тиков", choir.size(), ANTHEM.length, end - server.getTickCount());
        PENDING.add(new Pending(end, () -> say(level, center, speakerName(center), "Слава Україні!", false)));
        PENDING.add(new Pending(end + 25, () -> say(level, center, Component.translatable("bpla.protester.crowd"), "Героям слава!", true)));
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
