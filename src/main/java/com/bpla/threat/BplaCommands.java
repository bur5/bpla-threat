package com.bpla.threat;

import com.bpla.threat.entity.DroneEntity;
import com.bpla.threat.entity.ProtesterEntity;
import com.bpla.threat.maidan.MaidanData;
import com.bpla.threat.maidan.MaidanLife;
import com.bpla.threat.maidan.MaidanPlacer;
import com.mojang.brigadier.CommandDispatcher;
import com.mojang.brigadier.arguments.IntegerArgumentType;
import com.mojang.brigadier.arguments.StringArgumentType;
import net.minecraft.ChatFormatting;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.Commands;
import net.minecraft.core.BlockPos;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.util.RandomSource;
import net.minecraft.world.level.block.Rotation;
import net.minecraft.world.phys.Vec3;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/**
 * /bpla start [сек] | stop | status | false | ballistic [n] [iskander|kinzhal|oreshnik] | spawn | stats [игрок] | top | maidan | anthem | protester
 * | difficulty [easy|normal|hard] | concert [van|stage|next|stop|status] | tcc raid|stop|retreat|return|status | shelter [status|village|big|cellar|drill [сек]] | reload
 */
public class BplaCommands {

    /**
     * Проверка естественной генерации: находит ближайший Майдан, догружает все его чанки
     * и сверяет блоки с шаблоном в ближней (её ставит игра) и дальней (её достраивает мод) зонах.
     */
    private static int maidanCheck(CommandSourceStack src) {
        ServerLevel level = src.getLevel();
        var reg = level.registryAccess().lookupOrThrow(net.minecraft.core.registries.Registries.STRUCTURE);
        var holder = reg.getOrThrow(com.bpla.threat.maidan.ModStructures.MAIDAN_KEY);
        var found = level.getChunkSource().getGenerator().findNearestMapStructure(level,
                net.minecraft.core.HolderSet.direct(holder), BlockPos.containing(src.getPosition()), 100, false);
        if (found == null) {
            src.sendFailure(Component.literal("Майдан не найден"));
            return 0;
        }
        BlockPos at = found.getFirst();
        level.getChunk(at.getX() >> 4, at.getZ() >> 4); // догенерировать старт
        com.bpla.threat.maidan.MaidanFar.flush(level.getServer());
        com.bpla.threat.maidan.MaidanFar.Site site = null;
        for (var s : com.bpla.threat.maidan.MaidanFar.sites()) if (s.covers(at.getX() >> 4, at.getZ() >> 4)) site = s;
        if (site == null) {
            src.sendFailure(Component.literal("Майдан найден в " + at.toShortString() + ", но не зарегистрирован"));
            return 0;
        }
        var box = site.boxPublic();
        int n = 0;
        for (int cx = box.minX() >> 4; cx <= box.maxX() >> 4; cx++)
            for (int cz = box.minZ() >> 4; cz <= box.maxZ() >> 4; cz++) { level.getChunk(cx, cz); n++; }
        com.bpla.threat.maidan.MaidanFar.flush(level.getServer());
        int[] r = site.verify(level);
        String msg = String.format("MAIDAN_CHECK at %s chunks=%d near=%d/%d far=%d/%d", at.toShortString(), n, r[0], r[1], r[2], r[3]);
        BplaThreat.LOG.info(msg);
        src.sendSuccess(() -> Component.literal(msg), false);
        edgeProfile(level, box);
        return 1;
    }

    /** Рельеф вокруг Майдана: карта высот (PNG) и статистика обрывов на переходном поясе. */
    private static void edgeProfile(ServerLevel level, net.minecraft.world.level.levelgen.structure.BoundingBox box) {
        int m = 40;
        int x0 = box.minX() - m, z0 = box.minZ() - m, w = box.getXSpan() + 2 * m, d = box.getZSpan() + 2 * m;
        int[][] h = new int[w][d];
        for (int i = 0; i < w; i++)
            for (int j = 0; j < d; j++) {
                level.getChunk((x0 + i) >> 4, (z0 + j) >> 4);
                h[i][j] = level.getHeight(net.minecraft.world.level.levelgen.Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, x0 + i, z0 + j);
            }
        int cliffs = 0, maxStep = 0, ring = 0;
        java.awt.image.BufferedImage img = new java.awt.image.BufferedImage(w, d, java.awt.image.BufferedImage.TYPE_INT_RGB);
        int lo = Integer.MAX_VALUE, hi = Integer.MIN_VALUE;
        for (int[] row : h) for (int v : row) { lo = Math.min(lo, v); hi = Math.max(hi, v); }
        for (int i = 0; i < w; i++)
            for (int j = 0; j < d; j++) {
                int v = h[i][j];
                int step = 0;
                if (i + 1 < w) step = Math.max(step, Math.abs(v - h[i + 1][j]));
                if (j + 1 < d) step = Math.max(step, Math.abs(v - h[i][j + 1]));
                // пояс: полоса шириной 30 блоков вокруг края коробки (внутри и снаружи)
                int dx = Math.max(box.minX() - (x0 + i), (x0 + i) - box.maxX()), dz = Math.max(box.minZ() - (z0 + j), (z0 + j) - box.maxZ());
                int dist = Math.max(dx, dz);
                boolean inRing = dist > -30 && dist < 10;
                if (inRing) { ring++; if (step > 3) cliffs++; maxStep = Math.max(maxStep, step); }
                int g = hi == lo ? 128 : 40 + (v - lo) * 200 / (hi - lo);
                int shade = i > 0 && j > 0 ? Math.max(-40, Math.min(40, (v - h[i - 1][j - 1]) * 12)) : 0;
                int c = Math.max(0, Math.min(255, g + shade));
                int rgb = step > 3 && inRing ? 0xff2020 : (c << 16) | (c << 8) | c;
                if (dist == 0) rgb = 0x2060ff;
                img.setRGB(i, j, rgb);
            }
        try {
            javax.imageio.ImageIO.write(img, "png", new java.io.File("maidan_edge.png"));
        } catch (Exception e) {
            BplaThreat.LOG.warn("edge png: " + e);
        }
        BplaThreat.LOG.info(String.format("MAIDAN_EDGE ring=%d cliffs(step>3)=%d maxStep=%d heights %d..%d", ring, cliffs, maxStep, lo, hi));
    }

    public static void register(CommandDispatcher<CommandSourceStack> d) {
        // статистика — всем игрокам
        d.register(Commands.literal("bpla")
                .then(Commands.literal("stats")
                        .executes(ctx -> stats(ctx.getSource(), null))
                        .then(Commands.argument("player", StringArgumentType.word())
                                .executes(ctx -> stats(ctx.getSource(), StringArgumentType.getString(ctx, "player")))))
                .then(Commands.literal("top").executes(ctx -> top(ctx.getSource())))
                .then(Commands.literal("status").executes(ctx -> {
                    String s = switch (ThreatManager.phase()) {
                        case NONE -> BallisticManager.isActive() ? "Угроза баллистики!" : "Тревоги нет.";
                        case WARNING -> "Сирена, дроны появятся через " + ThreatManager.secondsLeft() + " сек.";
                        case ACTIVE -> "Атака БПЛА, до отбоя " + ThreatManager.secondsLeft() + " сек.";
                    };
                    ctx.getSource().sendSuccess(() -> Component.literal(s), false);
                    if (Restore.pendingBlocks() + Restore.pendingEntities() > 0) {
                        String rs = "Ждут восстановления: блоков " + Restore.pendingBlocks() + ", существ " + Restore.pendingEntities()
                                + " (вернутся через " + BplaConfig.get().restoreDelaySeconds + " сек. после отбоя).";
                        ctx.getSource().sendSuccess(() -> Component.literal(rs).withStyle(ChatFormatting.GRAY), false);
                    }
                    long t = ctx.getSource().getServer().overworld().getGameTime();
                    BplaStats.Global g = BplaStats.global();
                    if (g.nextSmallWave > 0) {
                        String sch = String.format("Следующая малая волна: ~%.1f игр. дн., большая атака: ~%.1f игр. дн.",
                                Math.max(0, g.nextSmallWave - t) / 24000.0, Math.max(0, g.nextBigAttack - t) / 24000.0);
                        ctx.getSource().sendSuccess(() -> Component.literal(sch).withStyle(ChatFormatting.GRAY), false);
                    }
                    return 1;
                })));

        // управление — только OP (уровень 2), проверка на каждой подкоманде
        d.register(Commands.literal("bpla")
                .then(op("start")
                        .executes(ctx -> start(ctx.getSource(), 0, false, ThreatManager.Kind.BIG))
                        .then(Commands.literal("small").executes(ctx -> start(ctx.getSource(), 0, false, ThreatManager.Kind.SMALL)))
                        .then(Commands.literal("big").executes(ctx -> start(ctx.getSource(), 0, false, ThreatManager.Kind.BIG)))
                        .then(Commands.argument("seconds", IntegerArgumentType.integer(10, 7200))
                                .executes(ctx -> start(ctx.getSource(), IntegerArgumentType.getInteger(ctx, "seconds"), false, ThreatManager.Kind.BIG))))
                .then(op("restore").executes(ctx -> {
                    int b = Restore.pendingBlocks(), e = Restore.pendingEntities();
                    Restore.restoreNow();
                    ctx.getSource().sendSuccess(() -> Component.literal("Восстановление: блоков " + b + ", существ " + e + "."), true);
                    return 1;
                }))
                .then(op("false").executes(ctx -> start(ctx.getSource(), 0, true, ThreatManager.Kind.SMALL)))
                .then(op("stop").executes(ctx -> {
                    boolean ok = ThreatManager.stop(ctx.getSource().getServer());
                    ctx.getSource().sendSuccess(() -> Component.literal(ok ? "Отбой объявлен." : "Тревоги сейчас нет."), true);
                    return ok ? 1 : 0;
                }))
                .then(op("ballistic")
                        .executes(ctx -> ballistic(ctx.getSource(), 0, -1))
                        .then(Commands.argument("count", IntegerArgumentType.integer(1, 20))
                                .executes(ctx -> ballistic(ctx.getSource(), IntegerArgumentType.getInteger(ctx, "count"), -1))
                                .then(Commands.argument("type", com.mojang.brigadier.arguments.StringArgumentType.word())
                                        .suggests((c, b) -> net.minecraft.commands.SharedSuggestionProvider.suggest(
                                                java.util.List.of("iskander", "kinzhal", "oreshnik", "random"), b))
                                        .executes(ctx -> ballistic(ctx.getSource(), IntegerArgumentType.getInteger(ctx, "count"),
                                                missileType(com.mojang.brigadier.arguments.StringArgumentType.getString(ctx, "type")))))))
                .then(op("missile").executes(ctx -> missile(ctx.getSource(), 0))
                        .then(Commands.argument("type", com.mojang.brigadier.arguments.StringArgumentType.word())
                                .suggests((c, b) -> net.minecraft.commands.SharedSuggestionProvider.suggest(
                                        java.util.List.of("iskander", "kinzhal", "oreshnik"), b))
                                .executes(ctx -> missile(ctx.getSource(),
                                        Math.max(0, missileType(com.mojang.brigadier.arguments.StringArgumentType.getString(ctx, "type")))))))
                .then(op("spawn").executes(ctx -> {
                    ServerLevel level = ctx.getSource().getLevel();
                    Vec3 pos = ctx.getSource().getPosition();
                    DroneEntity drone = new DroneEntity(ModEntities.DRONE, level);
                    drone.setPos(pos.x, pos.y + 6, pos.z);
                    level.addFreshEntity(drone);
                    ctx.getSource().sendSuccess(() -> Component.literal("Дрон создан. Без активной тревоги он через ~5 сек. станет крипером."), false);
                    return 1;
                }))
                .then(op("protester").executes(ctx -> {
                    ServerLevel level = ctx.getSource().getLevel();
                    Vec3 pos = ctx.getSource().getPosition();
                    ProtesterEntity p = new ProtesterEntity(ModEntities.PROTESTER, level);
                    p.setPos(pos.x, pos.y, pos.z);
                    p.setPersistenceRequired();
                    BlockPos here = BlockPos.containing(pos);
                    p.setupMaidan(level.getRandom().nextInt(3), here, here);
                    level.addFreshEntity(p);
                    return 1;
                }))
                .then(op("maidan").executes(ctx -> placeMaidan(ctx.getSource())))
                .then(op("maidancheck").executes(ctx -> maidanCheck(ctx.getSource())))
                .then(op("anthem").executes(ctx -> {
                    int n = MaidanLife.anthemAt(ctx.getSource().getLevel(), ctx.getSource().getPosition());
                    ctx.getSource().sendSuccess(() -> Component.literal(n > 0 ? "Гимн поют " + Math.min(n, 12) + " голосов." : "Рядом нет протестующих."), false);
                    return n;
                }))
                .then(op("chant").executes(ctx -> {
                    int n = MaidanLife.chantAt(ctx.getSource().getLevel(), ctx.getSource().getPosition());
                    ctx.getSource().sendSuccess(() -> Component.literal(n > 0 ? "Выкрик." : "Рядом нет протестующих."), false);
                    return n;
                }))
                .then(op("tcc")
                        .then(Commands.literal("raid").executes(ctx -> {
                            String r = com.bpla.threat.tcc.TccRaids.start(ctx.getSource().getLevel(), ctx.getSource().getPosition(), true);
                            String msg = switch (r) {
                                case "ok" -> "Облава ТЦК началась: бус едет.";
                                case "already" -> "Облава уже идёт.";
                                case "route" -> "Не нашёл, откуда подъехать бусу (чанки вокруг не загружены).";
                                default -> "Не получилось: " + r;
                            };
                            BplaThreat.LOG.info("TCC_RAID " + r);
                            ctx.getSource().sendSuccess(() -> Component.literal(msg), true);
                            return "ok".equals(r) ? 1 : 0;
                        }))
                        .then(Commands.literal("stop").executes(ctx -> {
                            com.bpla.threat.tcc.TccRaids.abort("command");
                            ctx.getSource().sendSuccess(() -> Component.literal("Облава остановлена."), true);
                            return 1;
                        }))
                        .then(Commands.literal("retreat").executes(ctx -> {
                            com.bpla.threat.tcc.TccRaids.forceRetreat();
                            ctx.getSource().sendSuccess(() -> Component.literal("ТЦК уезжают."), true);
                            return 1;
                        }))
                        .then(Commands.literal("return").executes(ctx -> {
                            com.bpla.threat.tcc.TccStore.returnAllSoon(ctx.getSource().getServer());
                            ctx.getSource().sendSuccess(() -> Component.literal("Забранные жители скоро вернутся (когда рядом будет игрок)."), true);
                            return 1;
                        }))
                        .then(Commands.literal("golemtest").executes(ctx -> {
                            int n = com.bpla.threat.tcc.DebugTests.golemTest(ctx.getSource().getLevel(), ctx.getSource().getPosition());
                            ctx.getSource().sendSuccess(() -> Component.literal("Тест: " + n + " поединков «ТЦК против голема» в ряд на восток. Итоги — в чате."), true);
                            return 1;
                        }))
                        .then(Commands.literal("status").executes(ctx -> {
                            String st = com.bpla.threat.tcc.TccRaids.status();
                            BplaThreat.LOG.info("TCC_STATUS " + st);
                            ctx.getSource().sendSuccess(() -> Component.literal(st), false);
                            return 1;
                        })))
                .then(op("concert")
                        .executes(ctx -> concert(ctx.getSource(), true))
                        .then(Commands.literal("van").executes(ctx -> concert(ctx.getSource(), true)))
                        .then(Commands.literal("stage").executes(ctx -> concert(ctx.getSource(), false)))
                        .then(Commands.literal("next").executes(ctx -> {
                            boolean ok = com.bpla.threat.concert.Concert.next();
                            ctx.getSource().sendSuccess(() -> Component.literal(ok ? "Номер закончен, переходим к следующему." : "Сейчас никто не поёт."), true);
                            return ok ? 1 : 0;
                        }))
                        .then(Commands.literal("stop").executes(ctx -> {
                            com.bpla.threat.concert.Concert.stop("command");
                            ctx.getSource().sendSuccess(() -> Component.literal("Концерт остановлен."), true);
                            return 1;
                        }))
                        .then(Commands.literal("status").executes(ctx -> {
                            String st = com.bpla.threat.concert.Concert.status();
                            BplaThreat.LOG.info("CONCERT_STATUS " + st);
                            ctx.getSource().sendSuccess(() -> Component.literal(st), false);
                            return 1;
                        })))
                .then(op("shelter")
                        .executes(ctx -> shelterStatus(ctx.getSource()))
                        .then(Commands.literal("status").executes(ctx -> shelterStatus(ctx.getSource())))
                        .then(Commands.literal("village").executes(ctx -> {
                            ServerLevel level = ctx.getSource().getLevel();
                            BlockPos at = BlockPos.containing(ctx.getSource().getPosition());
                            BlockPos bell = com.bpla.threat.shelter.VillageShelters.nearestBell(level, at);
                            int n = com.bpla.threat.shelter.VillageShelters.buildVillage(level, bell == null ? at : bell);
                            BplaThreat.LOG.info("SHELTER_VILLAGE built=" + n);
                            ctx.getSource().sendSuccess(() -> Component.literal(n > 0 ? "Укрытий построено: " + n + ". Где они: /bpla shelter status"
                                    : "Здесь укрытия уже есть или не нашлось ровного свободного места."), true);
                            return Math.max(0, n);
                        }))
                        .then(Commands.literal("big").executes(ctx -> placeShelter(ctx.getSource(), com.bpla.threat.shelter.ShelterKind.BIG)))
                        .then(Commands.literal("cellar").executes(ctx -> placeShelter(ctx.getSource(), com.bpla.threat.shelter.ShelterKind.CELLAR)))
                        .then(Commands.literal("drill").executes(ctx -> shelterDrill(ctx.getSource(), 60))
                                .then(Commands.argument("seconds", IntegerArgumentType.integer(5, 600))
                                        .executes(ctx -> shelterDrill(ctx.getSource(), IntegerArgumentType.getInteger(ctx, "seconds")))))
                        .then(Commands.literal("blast").executes(ctx -> {
                            var s = com.bpla.threat.shelter.VillageShelters.nearest(ctx.getSource().getLevel(), shelterPos(ctx.getSource()), 64);
                            if (s == null) {
                                ctx.getSource().sendFailure(Component.literal("Рядом нет деревенского укрытия."));
                                return 0;
                            }
                            String r = com.bpla.threat.shelter.ShelterTests.blast(ctx.getSource().getLevel(), s);
                            ctx.getSource().sendSuccess(() -> Component.literal(r), true);
                            return 1;
                        }))
                        .then(Commands.literal("check").then(Commands.argument("villages", IntegerArgumentType.integer(1, 20)).executes(ctx -> {
                            com.bpla.threat.shelter.VillageShelters.startCheck(ctx.getSource().getLevel(), BlockPos.containing(ctx.getSource().getPosition()),
                                    IntegerArgumentType.getInteger(ctx, "villages"));
                            ctx.getSource().sendSuccess(() -> Component.literal("Проверка укрытий на настоящих деревнях началась, итог — в логе."), false);
                            return 1;
                        }))))
                .then(op("perf").then(Commands.argument("label", com.mojang.brigadier.arguments.StringArgumentType.word()).executes(ctx -> {
                    String st = Perf.report(ctx.getSource().getServer(), com.mojang.brigadier.arguments.StringArgumentType.getString(ctx, "label"));
                    BplaThreat.LOG.info(st);
                    ctx.getSource().sendSuccess(() -> Component.literal(st), false);
                    return 1;
                })))
                .then(op("camp")
                        .then(Commands.literal("build").executes(ctx -> {
                            com.bpla.threat.tcc.CampWorld.build(ctx.getSource().getServer(), null);
                            ctx.getSource().sendSuccess(() -> Component.literal("Учебка строится (несколько секунд)."), true);
                            return 1;
                        }))
                        .then(Commands.literal("go").executes(ctx -> {
                            ServerPlayer p = ctx.getSource().getPlayerOrException();
                            if (com.bpla.threat.tcc.TccCamp.isInCamp(p)) {
                                ctx.getSource().sendFailure(Component.literal("Ты уже в учебке."));
                                return 0;
                            }
                            com.bpla.threat.tcc.TccCamp.receive(p, p.level().dimension().identifier().toString(), p.position(), false);
                            return 1;
                        }))
                        .then(Commands.literal("escape").executes(ctx -> {
                            com.bpla.threat.tcc.TccCamp.escaped(ctx.getSource().getPlayerOrException(), "command");
                            return 1;
                        }))
                        .then(Commands.literal("strike").executes(ctx -> {
                            com.bpla.threat.tcc.TccCamp.forceStrike(ctx.getSource().getServer());
                            ctx.getSource().sendSuccess(() -> Component.literal("Тревога в учебке через минуту, затем удар."), true);
                            return 1;
                        }))
                        .then(Commands.literal("wanted").executes(ctx -> {
                            com.bpla.threat.tcc.Wanted.start(ctx.getSource().getPlayerOrException(), BplaConfig.get().wantedDays);
                            return 1;
                        }))
                        .then(Commands.literal("status").executes(ctx -> {
                            String st = com.bpla.threat.tcc.TccCamp.status(ctx.getSource().getServer());
                            BplaThreat.LOG.info("CAMP_STATUS " + st);
                            ctx.getSource().sendSuccess(() -> Component.literal(st), false);
                            return 1;
                        }))
                        .then(Commands.literal("place").executes(ctx -> {
                            // поставить шаблон учебки в текущем мире (для скриншотов и проверки)
                            ServerLevel level = ctx.getSource().getLevel();
                            BlockPos at = BlockPos.containing(ctx.getSource().getPosition());
                            var m = com.bpla.threat.tcc.CampWorld.data();
                            for (int cx = at.getX() >> 4; cx <= (at.getX() + m.w) >> 4; cx++)
                                for (int cz = at.getZ() >> 4; cz <= (at.getZ() + m.d) >> 4; cz++) {
                                    level.getChunk(cx, cz);
                                    var clip = new net.minecraft.world.level.levelgen.structure.BoundingBox(cx << 4, level.getMinY(), cz << 4, (cx << 4) + 15, level.getMaxY() - 1, (cz << 4) + 15);
                                    MaidanPlacer.place(level, clip, at.below(m.ground), net.minecraft.world.level.block.Rotation.NONE,
                                            level.getRandom(), false, m);
                                }
                            BplaThreat.LOG.info("CAMP_PLACED at " + at.toShortString());
                            ctx.getSource().sendSuccess(() -> Component.literal("Шаблон учебки поставлен от " + at.toShortString()), true);
                            return 1;
                        })))
                .then(difficultyCommand())
                .then(op("reload").executes(ctx -> {
                    BplaConfig was = BplaConfig.get();
                    BplaConfig.load();
                    ThreatManager.onConfigChanged(ctx.getSource().getServer(), was, BplaConfig.get());
                    ctx.getSource().sendSuccess(() -> Component.literal("Конфиг bpla_threat перезагружен."), true);
                    return 1;
                })));
    }

    private static com.mojang.brigadier.builder.LiteralArgumentBuilder<CommandSourceStack> op(String name) {
        return Commands.literal(name).requires(Commands.hasPermission(Commands.LEVEL_GAMEMASTERS));
    }

    /** /bpla difficulty — что сейчас; /bpla difficulty easy|normal|hard — поставить пресет (сохраняется в конфиге). */
    private static com.mojang.brigadier.builder.LiteralArgumentBuilder<CommandSourceStack> difficultyCommand() {
        var cmd = op("difficulty").executes(ctx -> difficulty(ctx.getSource(), null));
        for (Difficulty d : Difficulty.values()) cmd.then(Commands.literal(d.id).executes(ctx -> difficulty(ctx.getSource(), d)));
        return cmd;
    }

    private static int difficulty(CommandSourceStack src, Difficulty d) {
        if (d != null) {
            BplaConfig was = BplaConfig.get(), c = was.copy();
            d.apply(c);
            boolean saved = BplaConfig.replace(c);
            ThreatManager.onConfigChanged(src.getServer(), was, c);
            src.sendSuccess(() -> Component.translatable("bpla.difficulty.set", d.title()).withStyle(ChatFormatting.GOLD), true);
            if (!saved) src.sendFailure(Component.translatable("bpla.difficulty.not_saved"));
        }
        BplaConfig c = BplaConfig.get();
        Difficulty now = Difficulty.current(c);
        BplaThreat.LOG.info("DIFFICULTY {}{} small={}-{} big={}-{} ballistic={} raid={} quota={}-{} concert={} next_small={} next_big={}", d == null ? "" : "SET ",
                now == null ? "custom" : now.id, c.smallWaveDaysMin, c.smallWaveDaysMax, c.bigAttackDaysMin, c.bigAttackDaysMax, c.ballisticPerHour,
                c.tccRaidChancePerDay, c.tccQuotaMin, c.tccQuotaMax, c.concertAfterVictoryChance, BplaStats.global().nextSmallWave, BplaStats.global().nextBigAttack);
        if (d == null) src.sendSuccess(() -> Component.translatable("bpla.difficulty.now", Difficulty.title(now)).withStyle(ChatFormatting.GOLD), false);
        for (Component line : Difficulty.describe(c)) src.sendSuccess(() -> line.copy().withStyle(ChatFormatting.GRAY), false);
        return 1;
    }

    private static int start(CommandSourceStack src, int seconds, boolean falseAlarm, ThreatManager.Kind kind) {
        boolean ok = ThreatManager.start(src.getServer(), seconds, falseAlarm, kind);
        src.sendSuccess(() -> Component.literal(ok ? (falseAlarm ? "Ложная тревога объявлена." : "Тревога объявлена.") : "Тревога уже идёт."), true);
        return ok ? 1 : 0;
    }

    private static int missile(CommandSourceStack src, int type) {
        BallisticManager.scheduleMissile(src.getServer(), src.getLevel(), src.getPosition(), BplaConfig.get(), type);
        src.sendSuccess(() -> Component.literal("Ракета запущена."), false);
        return 1;
    }

    private static int missileType(String s) {
        return switch (s.toLowerCase(java.util.Locale.ROOT)) {
            case "iskander", "искандер", "1" -> 0;
            case "kinzhal", "кинжал", "2" -> 1;
            case "oreshnik", "орешник", "3" -> 2;
            default -> -1;
        };
    }

    private static int ballistic(CommandSourceStack src, int count, int type) {
        boolean ok = BallisticManager.start(src.getServer(), count, type);
        src.sendSuccess(() -> Component.literal(ok ? "Угроза баллистики объявлена." : "Уже идёт."), true);
        return ok ? 1 : 0;
    }

    private static int placeMaidan(CommandSourceStack src) {
        ServerLevel level = src.getLevel();
        BlockPos at = BlockPos.containing(src.getPosition());
        MaidanData m = MaidanData.get();
        BlockPos origin = new BlockPos(at.getX(), at.getY() - m.ground, at.getZ());
        MaidanPlacer.place(level, MaidanPlacer.box(origin, Rotation.NONE), origin, Rotation.NONE, RandomSource.create(), true);
        src.sendSuccess(() -> Component.literal("Майдан построен: от " + at.toShortString() + " на восток и юг ("
                + m.w + "x" + m.d + ")."), true);
        return 1;
    }

    private static int stats(CommandSourceStack src, String name) {
        BplaStats.PlayerStats s;
        String who;
        if (name == null) {
            ServerPlayer p = src.getPlayer();
            if (p == null) {
                src.sendFailure(Component.literal("Укажи игрока."));
                return 0;
            }
            s = BplaStats.player(p);
            who = p.getName().getString();
        } else {
            s = BplaStats.find(name);
            who = name;
        }
        if (s == null) {
            src.sendFailure(Component.literal("Нет статистики для " + name));
            return 0;
        }
        BplaStats.Global g = BplaStats.global();
        src.sendSuccess(() -> Component.translatable("bpla.stats.header", who).withStyle(ChatFormatting.GOLD), false);
        src.sendSuccess(() -> Component.translatable("bpla.stats.player", s.dronesShot, s.dronesShotAA, s.dronesJammed,
                s.alerts, s.falseAlarms, s.ballistic, s.shelter, s.deathsByDrone, s.volunteer), false);
        src.sendSuccess(() -> Component.translatable("bpla.stats.global", g.alerts, g.drones, g.dronesDown, g.dronesJammed,
                g.missiles, g.missilesIntercepted).withStyle(ChatFormatting.GRAY), false);
        return 1;
    }

    private static int top(CommandSourceStack src) {
        List<Map.Entry<String, BplaStats.PlayerStats>> list = new ArrayList<>(BplaStats.all().entrySet());
        list.sort((a, b) -> Integer.compare(b.getValue().totalDown(), a.getValue().totalDown()));
        src.sendSuccess(() -> Component.translatable("bpla.stats.top").withStyle(ChatFormatting.GOLD), false);
        for (int i = 0; i < Math.min(10, list.size()); i++) {
            BplaStats.PlayerStats s = list.get(i).getValue();
            int n = i + 1;
            src.sendSuccess(() -> Component.literal(n + ". " + s.name + " — " + s.totalDown()), false);
        }
        return 1;
    }

    /** С консоли (автотест) команды укрытий работают у деревни, найденной через /bpla shelter check. */
    private static Vec3 shelterPos(CommandSourceStack src) {
        Vec3 last = com.bpla.threat.shelter.VillageShelters.lastCheck;
        return src.getEntity() == null && last != null ? last : src.getPosition();
    }

    private static int shelterStatus(CommandSourceStack src) {
        String s = com.bpla.threat.shelter.VillageShelters.status(src.getLevel(), shelterPos(src));
        BplaThreat.LOG.info("SHELTER_STATUS " + s);
        if (src.getEntity() == null) com.bpla.threat.shelter.ShelterEvacuation.dump();
        src.sendSuccess(() -> Component.literal("Укрытия: " + s), false);
        return 1;
    }

    private static int shelterDrill(CommandSourceStack src, int seconds) {
        com.bpla.threat.shelter.ShelterEvacuation.drill(src.getLevel(), shelterPos(src), seconds);
        src.sendSuccess(() -> Component.literal("Учебная тревога на " + seconds + " сек.: жители бегут в укрытия."), true);
        return 1;
    }

    private static int placeShelter(CommandSourceStack src, com.bpla.threat.shelter.ShelterKind kind) {
        var s = com.bpla.threat.shelter.VillageShelters.placeNear(src.getLevel(), kind, BlockPos.containing(src.getPosition()));
        if (s == null) {
            src.sendFailure(Component.literal("Рядом (28 блоков) нет ровного свободного места с природным грунтом."));
            return 0;
        }
        src.sendSuccess(() -> Component.literal("Построено " + s), true);
        return 1;
    }

    private static int concert(CommandSourceStack src, boolean van) {
        net.minecraft.world.phys.Vec3 at = src.getPosition();
        net.minecraft.world.entity.Entity e = src.getEntity();
        net.minecraft.world.phys.Vec3 stage = at;
        if (e != null) {                                   // сцена — в 7 блоках перед игроком, публика — игрок
            net.minecraft.world.phys.Vec3 look = e.getLookAngle().multiply(1, 0, 1);
            if (look.lengthSqr() > 1e-4) stage = at.add(look.normalize().scale(van ? 3 : 7));
            stage = new net.minecraft.world.phys.Vec3(stage.x, src.getLevel().getHeight(net.minecraft.world.level.levelgen.Heightmap.Types.MOTION_BLOCKING_NO_LEAVES,
                    (int) Math.floor(stage.x), (int) Math.floor(stage.z)), stage.z);
        }
        String r = com.bpla.threat.concert.Concert.start(src.getLevel(), stage, van, "command", at);
        BplaThreat.LOG.info("[CONCERT] command start: " + r);
        src.sendSuccess(() -> Component.literal(switch (r) {
            case "ok" -> van ? "Гастрольный фургон выехал. Статус: /bpla concert status" : "Концерт начинается!";
            case "already" -> "Концерт уже идёт (/bpla concert stop).";
            case "camp" -> "В лагере ТЦК концертов не бывает.";
            default -> "Не удалось: " + r;
        }), true);
        return "ok".equals(r) ? 1 : 0;
    }

}
