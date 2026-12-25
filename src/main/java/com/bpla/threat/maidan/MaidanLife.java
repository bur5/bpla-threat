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
        // одиночная игра: иначе гимн из прошлого мира «звучит» в новом (выкрики и музыка молчат до 40 минут),
        // а список хора держит в памяти весь закрытый мир
        choir = new ArrayList<>();
        anthemCenter = null;
        anthemEnd = -1;
        lastAnthemTick = -1_000_000;
        chantTimer = 0;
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
            // выкрики (не во время гимна)
            if (anthemEnd < 0 && ++chantTimer >= Math.max(5, cfg.chantIntervalSeconds) && ThreadLocalRandom.current().nextInt(3) == 0) {
                chantTimer = 0;
                chant(server, level, near);
            }
        }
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
        choir = new ArrayList<>(level.getEntitiesOfClass(ProtesterEntity.class,
                new net.minecraft.world.phys.AABB(anthemCenter, anthemCenter).inflate(64, 24, 64), p -> p.isAlive() && p.outdoor()));
        formChoir(level);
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

    /** Где сцена: колонки сцены — нотные блоки; центр их скопления рядом с точкой сбора. */
    public static net.minecraft.world.phys.Vec3 findStage(ServerLevel level, net.minecraft.world.phys.Vec3 c) {
        net.minecraft.core.BlockPos b = net.minecraft.core.BlockPos.containing(c);
        double sx = 0, sy = 0, sz = 0;
        int n = 0;
        for (net.minecraft.core.BlockPos q : net.minecraft.core.BlockPos.betweenClosed(b.offset(-34, -4, -34), b.offset(34, 14, 34))) {
            if (level.getBlockState(q).is(net.minecraft.world.level.block.Blocks.NOTE_BLOCK)) { sx += q.getX(); sy += q.getY(); sz += q.getZ(); n++; }
        }
        return n >= 4 ? new net.minecraft.world.phys.Vec3(sx / n + 0.5, sy / n + 1, sz / n + 0.5) : null;
    }

    /** Строй перед сценой: ряды поперёк направления на сцену, шаг 2 блока; каждый идёт на своё место и смотрит на сцену. */
    private static void formChoir(ServerLevel level) {
        net.minecraft.world.phys.Vec3 stage = findStage(level, anthemCenter);
        if (stage == null) stage = anthemCenter.add(0, 3, 20);
        net.minecraft.world.phys.Vec3 dir = new net.minecraft.world.phys.Vec3(stage.x - anthemCenter.x, 0, stage.z - anthemCenter.z).normalize();
        net.minecraft.world.phys.Vec3 side = new net.minecraft.world.phys.Vec3(-dir.z, 0, dir.x);
        net.minecraft.world.phys.Vec3 look = new net.minecraft.world.phys.Vec3(stage.x, stage.y + 1.5, stage.z);
        choir.sort(java.util.Comparator.comparingDouble(p -> p.position().distanceToSqr(anthemCenter)));
        int i = 0;
        for (ProtesterEntity p : choir) {
            int row = i / 13, col = i % 13 - 6;
            i++;
            net.minecraft.world.phys.Vec3 s = anthemCenter.add(dir.scale(8 - row * 2.0)).add(side.scale(col * 2.0 + (row % 2)));
            int y = level.getHeight(net.minecraft.world.level.levelgen.Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, (int) Math.floor(s.x), (int) Math.floor(s.z));
            p.anthemSpot = new net.minecraft.world.phys.Vec3(Math.floor(s.x) + 0.5, y, Math.floor(s.z) + 0.5);
            p.anthemLook = look;
            p.getNavigation().stop();
        }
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
            for (ProtesterEntity p : choir) { p.anthemSpot = null; p.anthemLook = null; }
            choir.clear();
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
