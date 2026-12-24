package com.bpla.threat.shelter;

import com.bpla.threat.BplaConfig;
import com.bpla.threat.BplaThreat;
import com.bpla.threat.tcc.TccCamp;
import com.bpla.threat.tcc.TccRaids;
import net.minecraft.core.BlockPos;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.tags.StructureTags;
import net.minecraft.util.Mth;
import net.minecraft.util.RandomSource;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.entity.ai.village.poi.PoiManager;
import net.minecraft.world.entity.ai.village.poi.PoiRecord;
import net.minecraft.world.entity.ai.village.poi.PoiTypes;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Rotation;
import net.minecraft.world.level.block.entity.BellBlockEntity;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.chunk.LevelChunk;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

/**
 * Укрытия в деревнях. Когда рядом с игроком загружается поселение (колокол + жители, в том числе деревни из модов),
 * один раз решается, будут ли там укрытия: большое убежище у площади и погреба возле домов. Место ищется так, чтобы копать
 * только природный грунт. Работает и в уже исследованном мире.
 */
public final class VillageShelters {
    private VillageShelters() {
    }

    /** Деревня одна, если колокола ближе этого расстояния. */
    private static final int SAME_VILLAGE = 80;
    private static ShelterData data;

    public static void load(MinecraftServer server) {
        data = ShelterData.get(server);
        for (ShelterKind k : ShelterKind.values()) ShelterBlueprint.of(k).states("oak");      // чертежи читаем заранее, а не посреди игры
        if (!data.shelters.isEmpty()) BplaThreat.LOG.info("Укрытия в деревнях: {}", data.shelters.size());
    }

    public static void clear() {
        data = null;
        check = null;
        lastCheck = null;
        ShelterEvacuation.reset();
    }

    public static List<Shelter> all() {
        return data == null ? List.of() : data.shelters;
    }

    private static String dim(Level level) {
        return level.dimension().identifier().toString();
    }

    // ======================================================================
    // Запросы
    // ======================================================================

    /** Укрытия, чей вход не дальше r по горизонтали (с запасом на размер постройки). */
    public static List<Shelter> near(Level level, double x, double y, double z, double r) {
        if (data == null || data.shelters.isEmpty()) return List.of();
        String dim = dim(level);
        List<Shelter> out = null;
        for (Shelter s : data.shelters) {
            double dx = s.entrance.getX() - x, dz = s.entrance.getZ() - z;
            if (dx * dx + dz * dz > r * r || Math.abs(s.entrance.getY() - y) > r + 16 || !s.dim.equals(dim)) continue;
            if (out == null) out = new ArrayList<>(2);
            out.add(s);
        }
        return out == null ? List.of() : out;
    }

    /** Стоит внизу, в зале или погребе: дроны его не видят, взрывы сюда не достают. */
    public static boolean inside(Entity e) {
        return of(e.level(), e.position(), true) != null;
    }

    static Shelter of(Level level, Vec3 p, boolean onlySafe) {
        for (Shelter s : near(level, p.x, p.y, p.z, 32)) {
            byte w = s.where(p.x, p.y, p.z);
            if (w == ShelterBlueprint.SAFE || !onlySafe && w == ShelterBlueprint.STAIR) return s;
        }
        return null;
    }

    /** Этот блок — часть деревенского укрытия (его табличку не считаем отдельным укрытием). */
    public static boolean owns(Level level, BlockPos p) {
        for (Shelter s : near(level, p.getX(), p.getY(), p.getZ(), 32))
            if (s.code(p.getX(), p.getY(), p.getZ()) != ShelterBlueprint.KEEP) return true;
        return false;
    }

    /** Ближайший вход в пределах range. */
    public static BlockPos nearestEntrance(Level level, Vec3 from, double range) {
        Shelter s = nearest(level, from, range);
        return s == null ? null : s.entrance;
    }

    public static Shelter nearest(Level level, Vec3 from, double range) {
        Shelter best = null;
        double bd = range * range;
        for (Shelter s : near(level, from.x, from.y, from.z, range)) {
            double d = Vec3.atCenterOf(s.entrance).distanceToSqr(from);
            if (d < bd) {
                bd = d;
                best = s;
            }
        }
        return best;
    }

    /** Дорога по поверхности от точки до входа (для артистов концерта); null — пройти нельзя или дальше 44 блоков. */
    public static List<BlockPos> road(ServerLevel level, Shelter s, BlockPos from) {
        return ShelterSite.route(level, s.entrance, from, 3, 2);
    }

    // ======================================================================
    // Поиск деревень и постройка
    // ======================================================================

    private static int turn;

    public static void tick(MinecraftServer server) {
        BplaConfig cfg = BplaConfig.get();
        if (data != null) tickCheck();
        if (data == null || !cfg.villageSheltersEnabled) return;
        int now = server.getTickCount();
        if (now % 40 == 7) {
            List<ServerPlayer> ps = server.getPlayerList().getPlayers();
            if (!ps.isEmpty()) discover(ps.get(Math.floorMod(turn++, ps.size())), cfg);
        }
        if (now % 20 == 13) work(server);
    }

    /** Ищем колокола в загруженных чанках вокруг игрока. */
    private static void discover(ServerPlayer p, BplaConfig cfg) {
        ServerLevel level = (ServerLevel) p.level();
        if (TccCamp.isCampLevel(level)) return;
        int cx = p.blockPosition().getX() >> 4, cz = p.blockPosition().getZ() >> 4, r = 8;
        boolean bell = false;
        for (int dx = -r; dx <= r; dx++)
            for (int dz = -r; dz <= r; dz++) {
                if (!level.hasChunk(cx + dx, cz + dz)) continue;
                LevelChunk chunk = level.getChunk(cx + dx, cz + dz);
                if (chunk.getBlockEntities().isEmpty()) continue;
                for (BlockEntity be : new ArrayList<>(chunk.getBlockEntities().values())) {
                    if (!(be instanceof BellBlockEntity)) continue;
                    bell = true;
                    if (known(level, be.getBlockPos()) == null && settlement(level, be.getBlockPos())) register(level, be.getBlockPos(), false);
                }
            }
        if (bell) return;
        // поселения из модов без колокола: много жителей рядом с игроком
        List<Mob> res = level.getEntitiesOfClass(Mob.class, p.getBoundingBox().inflate(48, 24, 48), TccRaids::isResident);
        if (res.size() < Math.max(6, cfg.tccMinVillagers)) return;
        double x = 0, y = 0, z = 0;
        for (Mob m : res) {
            x += m.getX();
            y += m.getY();
            z += m.getZ();
        }
        BlockPos c = BlockPos.containing(x / res.size(), y / res.size(), z / res.size());
        if (known(level, c) == null && loaded(level, c)) register(level, c, false);
    }

    private static ShelterData.Village known(ServerLevel level, BlockPos p) {
        String dim = dim(level);
        for (ShelterData.Village v : data.villages) {
            double dx = v.center.getX() - p.getX(), dz = v.center.getZ() - p.getZ();
            if (dx * dx + dz * dz < SAME_VILLAGE * SAME_VILLAGE && v.dim.equals(dim)) return v;
        }
        return null;
    }

    /** Настоящее поселение: жители рядом, и либо это сгенерированная деревня, либо жителей много. */
    private static boolean settlement(ServerLevel level, BlockPos bell) {
        if (!loaded(level, bell)) return false;
        int n = level.getEntitiesOfClass(Mob.class, new AABB(bell).inflate(64, 32, 64), TccRaids::isResident).size();
        return n >= 6 || n >= 3 && level.structureManager().getStructureWithPieceAt(bell, h -> true).isValid();
    }

    private static boolean loaded(ServerLevel level, BlockPos c) {
        for (int dx = -3; dx <= 3; dx++)
            for (int dz = -3; dz <= 3; dz++) if (!level.hasChunk((c.getX() >> 4) + dx, (c.getZ() >> 4) + dz)) return false;
        return true;
    }

    /** Решить судьбу деревни: сколько каких укрытий здесь будет. Одинаково для одного и того же мира. */
    static ShelterData.Village register(ServerLevel level, BlockPos center, boolean force) {
        BplaConfig cfg = BplaConfig.get();
        RandomSource r = RandomSource.create(level.getSeed() ^ center.asLong() * 0x9E3779B97F4A7C15L);
        ShelterData.Village v = new ShelterData.Village();
        v.dim = dim(level);
        v.center = center.immutable();
        if (force || r.nextDouble() < cfg.villageShelterChance) {
            v.big = r.nextDouble() < cfg.villageShelterBigChance ? 1 : 0;
            v.cellars = cfg.villageCellarsMax <= 0 ? 0 : 1 + r.nextInt(cfg.villageCellarsMax);
            v.pointer = v.big + v.cellars > 0;
        }
        data.villages.add(v);
        data.setDirty();
        BplaThreat.LOG.info("[SHELTER] деревня {}: {}", center.toShortString(), v.done() ? "без укрытий" : "убежищ " + v.big + ", погребов " + v.cellars);
        return v;
    }

    /** Одно действие за раз: найти место и построить. */
    private static void work(MinecraftServer server) {
        for (ShelterData.Village v : data.villages) {
            if (v.done()) continue;
            ServerLevel level = level(server, v.dim);
            if (level == null || level.getGameTime() < v.nextTry || !loaded(level, v.center)) continue;
            boolean near = false;
            for (ServerPlayer p : level.players()) if (p.position().distanceToSqr(Vec3.atCenterOf(v.center)) < 200 * 200) near = true;
            if (!near) continue;
            step(level, v);
            return;
        }
    }

    static ServerLevel level(MinecraftServer server, String dim) {
        for (ServerLevel l : server.getAllLevels()) if (dim(l).equals(dim)) return l;
        return null;
    }

    private static void step(ServerLevel level, ShelterData.Village v) {
        long t0 = System.nanoTime();
        String what;
        if (v.big > 0) {
            Shelter s = findBig(level, v.center, 40);
            what = "убежище";
            if (s != null) {
                v.big--;
                add(level, s);
            } else retry(level, v, () -> {                            // некуда — вместо него ещё один погреб
                v.big = 0;
                v.cellars = Math.max(v.cellars, 1) + 1;
            });
        } else if (v.cellars > 0) {
            Shelter s = findCellar(level, v.center);
            what = "погреб";
            if (s != null) {
                v.cellars--;
                add(level, s);
            } else retry(level, v, () -> v.cellars = 0);
        } else {
            what = "указатель";
            v.pointer = false;
            pointer(level, v.center);
        }
        data.setDirty();
        double ms = (System.nanoTime() - t0) / 1e6;
        if (BplaConfig.get().debug || ms > 40) BplaThreat.LOG.info("[SHELTER] {} у {}: {} мс", what, v.center.toShortString(), String.format("%.1f", ms));
    }

    /** Не нашлось места: попробовать ещё раз позже (могли мешать люди или незагруженные чанки), потом отступить. */
    private static void retry(ServerLevel level, ShelterData.Village v, Runnable giveUp) {
        if (++v.tries >= 3) {
            v.tries = 0;
            giveUp.run();
        } else v.nextTry = level.getGameTime() + 600;
    }

    private static void add(ServerLevel level, Shelter s) {
        ShelterBuilder.build(level, s);
        data.shelters.add(s);
        data.setDirty();
        BplaThreat.LOG.info("[SHELTER] построено: {} ({}), вход смотрит на {}", s, s.wood, s.rot.rotate(net.minecraft.core.Direction.NORTH).getName());
    }

    // ---------------------------------------------------------------- поиск места

    private record Spot(BlockPos at, Rotation rot, double score) {
    }

    /** Убежище — как можно ближе к колоколу, лучше у тропинки. */
    private static Shelter findBig(ServerLevel level, BlockPos center, int radius) {
        return best(level, ShelterKind.BIG, center, 5, radius, 2, 0);
    }

    /** Погреб — у дома (кровати), подальше от уже построенных укрытий. */
    private static Shelter findCellar(ServerLevel level, BlockPos center) {
        List<BlockPos> beds = new ArrayList<>(level.getPoiManager().getInRange(h -> h.is(PoiTypes.HOME), center, 64, PoiManager.Occupancy.ANY)
                .map(PoiRecord::getPos).toList());
        RandomSource r = RandomSource.create(level.getSeed() ^ center.asLong() + data.shelters.size() * 31L);
        for (int i = beds.size() - 1; i > 0; i--) Collections.swap(beds, i, r.nextInt(i + 1));
        int tried = 0;
        for (BlockPos bed : beds) {
            if (tried >= 6) break;
            boolean close = false;
            for (Shelter s : near(level, bed.getX(), bed.getY(), bed.getZ(), 24)) if (s.kind == ShelterKind.CELLAR) close = true;
            if (close) continue;
            tried++;
            Shelter s = best(level, ShelterKind.CELLAR, bed, 5, 16, 1, 9);
            if (s != null) return s;
        }
        return beds.isEmpty() ? best(level, ShelterKind.CELLAR, center, 8, 32, 2, 16) : null;
    }

    /** Перебор мест вокруг точки: сначала дешёвая оценка, потом проверка поверхности и глубины от лучших к худшим. */
    static Shelter best(ServerLevel level, ShelterKind kind, BlockPos c, int rMin, int rMax, int grid, double ideal) {
        ShelterBlueprint bp = ShelterBlueprint.of(kind);
        RandomSource rnd = RandomSource.create(level.getSeed() ^ c.asLong());
        List<Spot> spots = new ArrayList<>();
        for (int dx = -rMax; dx <= rMax; dx += grid)
            for (int dz = -rMax; dz <= rMax; dz += grid) {
                double d = Math.sqrt(dx * dx + dz * dz);
                if (d < rMin || d > rMax) continue;
                int x = c.getX() + dx, z = c.getZ() + dz;
                if (!level.hasChunk(x >> 4, z >> 4)) continue;
                int y = ShelterSite.height(level, x, z);
                if (Math.abs(y - c.getY()) > 12) continue;
                BlockPos at = new BlockPos(x, y, z);
                BlockState g = level.getBlockState(at.below());
                boolean path = ShelterSite.path(g);
                if (!path && !ShelterSite.natural(g)) continue;
                for (Rotation rot : Rotation.values())
                    spots.add(new Spot(at, rot, Math.abs(d - ideal) + rnd.nextDouble() * 5 - (path ? 6 : 0)));
            }
        spots.sort((a, b) -> Double.compare(a.score, b.score));
        int deep = 0, good = 0;
        Spot best = null, spare = null;                                       // spare — место есть, но к самому колоколу дороги нет
        double bestScore = Double.MAX_VALUE;
        for (Spot s : spots) {
            if (!allLoaded(level, bp, s.at)) continue;
            if (ShelterSite.surfaceProblem(level, bp, s.at, s.rot) != null) continue;
            if (occupied(level, s.at)) continue;
            // из подходящих берём самое ровное: смотрим первые несколько, дальше — только если они явно хуже
            double total = s.score + ShelterSite.roughness(level, bp, s.at, s.rot) * (kind == ShelterKind.BIG ? 0.5 : 0.8);
            if (total >= bestScore) {
                if (s.score > bestScore) break;
                continue;
            }
            if (++deep > 60) break;
            if (ShelterSite.depthProblem(level, bp, s.at, s.rot) != null) continue;
            if (ShelterSite.route(level, s.at, c, kind == ShelterKind.BIG ? 5 : rMin + 4, kind == ShelterKind.BIG ? 2 : 6) == null) {
                if (spare == null && ShelterSite.route(level, s.at, c, 14, 8) != null) spare = s;
                continue;
            }
            best = s;
            bestScore = total;
            if (++good >= 8) break;
        }
        if (best == null) best = spare;
        return best == null ? null : new Shelter(dim(level), kind, Shelter.originFor(bp, best.at, best.rot), best.rot, wood(level, best.at));
    }

    private static boolean allLoaded(ServerLevel level, ShelterBlueprint bp, BlockPos at) {
        int r = Math.max(bp.w, bp.d) + 1;
        for (int x = (at.getX() - r) >> 4; x <= (at.getX() + r) >> 4; x++)
            for (int z = (at.getZ() - r) >> 4; z <= (at.getZ() + r) >> 4; z++) if (!level.hasChunk(x, z)) return false;
        return true;
    }

    /** Здесь кто-то стоит: не строим под ногами у игрока и поверх жителей и скота. */
    private static boolean occupied(ServerLevel level, BlockPos at) {
        for (ServerPlayer p : level.players()) if (!p.isSpectator() && p.position().distanceToSqr(Vec3.atCenterOf(at)) < 16 * 16) return true;
        return !level.getEntitiesOfClass(LivingEntity.class, new AABB(at).inflate(5, 3, 5), e -> !(e instanceof ServerPlayer)).isEmpty();
    }

    /** Порода дерева — как в деревнях этого биома. */
    private static String wood(ServerLevel level, BlockPos p) {
        String b = level.getBiome(p).unwrapKey().map(k -> k.identifier().getPath()).orElse("");
        if (b.contains("desert") || b.contains("jungle")) return "jungle";
        if (b.contains("savanna") || b.contains("badlands")) return "acacia";
        if (b.contains("taiga") || b.contains("snow") || b.contains("grove") || b.contains("frozen")) return "spruce";
        if (b.contains("cherry")) return "cherry";
        if (b.contains("birch")) return "birch";
        if (b.contains("dark_forest")) return "dark_oak";
        return "oak";
    }

    /** Табличка-указатель у колокола: «УКРИТТЯ ➡ 24 м», с обратной стороны стрелка в другую сторону. */
    private static void pointer(ServerLevel level, BlockPos center) {
        Shelter target = null;
        for (Shelter s : near(level, center.getX(), center.getY(), center.getZ(), 72))
            if (target == null || s.kind == ShelterKind.BIG && target.kind != ShelterKind.BIG
                    || s.kind == target.kind && s.entrance.distSqr(center) < target.entrance.distSqr(center)) target = s;
        if (target == null) return;
        for (int r = 2; r <= 7; r++)
            for (int k = 0; k < 24; k++) {
                double a = k * Math.PI / 12;
                int x = center.getX() + (int) Math.round(Math.cos(a) * r), z = center.getZ() + (int) Math.round(Math.sin(a) * r);
                if (!level.hasChunk(x >> 4, z >> 4)) continue;
                BlockPos at = new BlockPos(x, ShelterSite.height(level, x, z), z);
                if (Math.abs(at.getY() - center.getY()) > 3 || !ShelterSite.natural(level.getBlockState(at.below()))
                        || !ShelterSite.light(level.getBlockState(at)) || !ShelterSite.light(level.getBlockState(at.above())) || owns(level, at)) continue;
                double dx = target.entrance.getX() - x, dz = target.entrance.getZ() - z;
                // лицевая сторона повёрнута так, что цель — справа от читающего
                int rot = Math.floorMod((int) Math.round(Math.toDegrees(Mth.atan2(dz, dx)) / 22.5), 16);
                BlockState st = com.bpla.threat.maidan.MaidanData.parseState("minecraft:" + target.wood + "_sign[rotation=" + rot + "]");
                level.setBlock(at, st, 3);
                String m = Math.round(Math.sqrt(dx * dx + dz * dz)) + " м";
                String[] front = {"", "УКРИТТЯ", m + " ➡", ""}, back = {"", "УКРИТТЯ", "⬅ " + m, ""};
                ShelterBuilder.sign(level, at, front, back, "red", true);
                return;
            }
    }

    // ======================================================================
    // Команды и проверки
    // ======================================================================

    /** Построить укрытие рядом с точкой прямо сейчас. */
    public static Shelter placeNear(ServerLevel level, ShelterKind kind, BlockPos at) {
        if (data == null) return null;
        Shelter s = best(level, kind, at, 0, 28, 1, 6);
        if (s != null) add(level, s);
        return s;
    }

    /** Все укрытия деревни сразу (без проверки шанса и ожидания игрока). Возвращает число построенных. */
    public static int buildVillage(ServerLevel level, BlockPos center) {
        if (data == null) return -1;
        ShelterData.Village v = known(level, center);
        if (v != null && !near(level, v.center.getX(), v.center.getY(), v.center.getZ(), 72).isEmpty() && v.done()) return 0;
        if (v != null) data.villages.remove(v);
        v = register(level, center, true);
        int before = data.shelters.size();
        for (int i = 0; i < 40 && !v.done(); i++) step(level, v);
        return data.shelters.size() - before;
    }

    /** Ближайший колокол в загруженных чанках. */
    public static BlockPos nearestBell(ServerLevel level, BlockPos from) {
        return level.getPoiManager().findClosest(h -> h.is(PoiTypes.MEETING), from, 96, PoiManager.Occupancy.ANY).orElse(null);
    }

    public static String status(ServerLevel level, Vec3 from) {
        if (data == null) return "мир не загружен";
        Shelter s = nearest(level, from, 2000);
        int villages = 0, with = 0;
        for (ShelterData.Village v : data.villages) {
            villages++;
            if (!v.done() || level(level.getServer(), v.dim) != null && data.shelters.stream().anyMatch(x -> x.dim.equals(v.dim) && x.entrance.distSqr(v.center) < 80 * 80)) with++;
        }
        return "деревень осмотрено " + villages + ", с укрытиями " + with + ", укрытий " + data.shelters.size()
                + (s == null ? ", рядом нет" : ", ближайшее: " + s + " (" + Math.round(Math.sqrt(s.entrance.distToCenterSqr(from))) + " м)")
                + "; " + ShelterEvacuation.status();
    }

    /** Последняя деревня, найденная командой check (для автотеста). */
    public static Vec3 lastCheck;

    /**
     * Проверка на настоящих деревнях: находит ближайшие, генерирует их чанки, строит укрытия и сверяет с чертежом.
     * Идёт по шагам: кровати и колокола новых чанков игра учитывает только через несколько тиков.
     * Чанки лучшей деревни остаются загруженными.
     */
    private static final class Check {
        ServerLevel level;
        BlockPos from, at, best;
        int count, i, wait, villages, big, cellars, broken;
    }

    private static Check check;

    public static void startCheck(ServerLevel level, BlockPos from, int count) {
        check = new Check();
        check.level = level;
        check.from = from;
        check.count = count;
    }

    private static void force(ServerLevel level, BlockPos c, int r, boolean on) {
        for (int cx = (c.getX() >> 4) - r; cx <= (c.getX() >> 4) + r; cx++)
            for (int cz = (c.getZ() >> 4) - r; cz <= (c.getZ() >> 4) + r; cz++) {
                level.setChunkForced(cx, cz, on);
                if (on) level.getChunk(cx, cz);
            }
    }

    private static void tickCheck() {
        Check k = check;
        if (k == null || --k.wait > 0) return;
        if (k.at == null) {
            if (k.i >= k.count * 4 || k.villages >= k.count) {
                check = null;
                if (k.best != null) lastCheck = Vec3.atCenterOf(k.best);
                BplaThreat.LOG.info("SHELTER_CHECK_TOTAL villages={} big={} cellars={} missing={} best={}", k.villages, k.big, k.cellars, k.broken,
                        k.best == null ? "none" : k.best.toShortString());
                return;
            }
            double a = k.i * 2.4, r = 700 * Math.sqrt(k.i);
            k.i++;
            k.at = k.level.findNearestMapStructure(StructureTags.VILLAGE, k.from.offset((int) (Math.cos(a) * r), 0, (int) (Math.sin(a) * r)), 40, false);
            if (k.at == null || known(k.level, k.at) != null) {
                k.at = null;
                k.wait = 1;
                return;
            }
            force(k.level, k.at, 6, true);
            k.wait = 40;
            return;
        }
        BlockPos at = k.at;
        k.at = null;
        k.wait = 5;
        BlockPos bell = nearestBell(k.level, new BlockPos(at.getX(), ShelterSite.height(k.level, at.getX(), at.getZ()), at.getZ()));
        if (bell == null || known(k.level, bell) != null) {
            BplaThreat.LOG.info("SHELTER_CHECK skip {}: bell {}", at.toShortString(), bell);
            force(k.level, at, 6, false);
            return;
        }
        k.villages++;
        int from = data.shelters.size();
        long t0 = System.nanoTime();
        buildVillage(k.level, bell);
        long ms = (System.nanoTime() - t0) / 1000000;
        int b = 0, c = 0, miss = 0;
        for (Shelter s : data.shelters.subList(from, data.shelters.size())) {
            if (s.kind == ShelterKind.BIG) b++;
            else c++;
            miss += ShelterBuilder.missing(k.level, s);
        }
        k.big += b;
        k.cellars += c;
        k.broken += miss;
        int people = k.level.getEntitiesOfClass(Mob.class, new AABB(bell).inflate(64, 32, 64), TccRaids::isResident).size();
        BplaThreat.LOG.info("SHELTER_CHECK village {} biome={} people={} big={} cellars={} missing={} ms={}", bell.toShortString(),
                k.level.getBiome(bell).unwrapKey().map(x -> x.identifier().getPath()).orElse("?"), people, b, c, miss, ms);
        if (b > 0 && c > 0 && people >= 5 && k.best == null) k.best = bell;
        else force(k.level, at, 6, false);
    }
}
