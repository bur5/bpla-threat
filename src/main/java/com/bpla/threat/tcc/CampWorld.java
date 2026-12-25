package com.bpla.threat.tcc;

import com.bpla.threat.BplaThreat;
import com.bpla.threat.ModEntities;
import com.bpla.threat.entity.BusEntity;
import com.bpla.threat.entity.TccEntity;
import com.bpla.threat.maidan.MaidanData;
import com.bpla.threat.maidan.MaidanPlacer;
import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.ResourceKey;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerChunkCache;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.TicketType;
import net.minecraft.util.RandomSource;
import net.minecraft.util.Util;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.decoration.ArmorStand;
import net.minecraft.world.entity.decoration.HangingEntity;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Rotation;
import net.minecraft.world.level.levelgen.structure.BoundingBox;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;

import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;

/**
 * Учебный центр: своё измерение (плоская земля, лес), шаблон training_camp.bin и метки training_camp.json.
 * Строится постепенно (по нескольку чанков за тик), после обстрела — отстраивается заново.
 */
public final class CampWorld {
    private CampWorld() {
    }

    public static final ResourceKey<Level> KEY = ResourceKey.create(Registries.DIMENSION, BplaThreat.id("training_camp"));
    /** Угол шаблона в мире измерения: земля шаблона (G) совпадает с верхом травы (y=44). */
    public static final int OX = -150, OZ = -124;
    private static JsonObject layout;
    private static MaidanData data;
    public static int ground, oy;

    /** Чертёж читается с полсекунды, поэтому в фоне: иначе начало первой облавы дёргало бы сервер. */
    private static CompletableFuture<MaidanData> blueprint;
    /** Ход постройки: список чанков (cx, cz), сколько уже готово; null — чертёж ещё читается. */
    private static List<long[]> queue;
    private static int done;
    private static boolean building, built;
    /** Номер постройки: люди и бусы прошлых построек сами исчезают. */
    public static int generation;
    private static Runnable after;

    public static JsonObject layout() {
        if (layout == null) {
            try (InputStream in = CampWorld.class.getResourceAsStream("/bpla_threat/training_camp.json")) {
                layout = JsonParser.parseReader(new InputStreamReader(in, StandardCharsets.UTF_8)).getAsJsonObject();
            } catch (Exception e) {
                throw new RuntimeException("training_camp.json", e);
            }
            ground = layout.get("ground").getAsInt();
            oy = 45 - ground;
        }
        return layout;
    }

    public static MaidanData data() {
        if (data == null) data = MaidanData.load("/bpla_threat/training_camp.bin");
        return data;
    }

    public static ServerLevel level(MinecraftServer server) {
        return server.getLevel(KEY);
    }

    public static boolean isCamp(Level level) {
        return level != null && level.dimension() == KEY;
    }

    public static boolean isBuilt() {
        return built;
    }

    public static void setBuilt(boolean b) {
        built = b;
    }

    // ---------------- координаты ----------------
    public static BlockPos origin() {
        layout();
        return new BlockPos(OX, oy, OZ);
    }

    /** Точка шаблона → мир. */
    public static Vec3 w(double tx, double ty, double tz) {
        layout();
        return new Vec3(OX + tx, oy + ty, OZ + tz);
    }

    public static BlockPos wb(int tx, int ty, int tz) {
        layout();
        return new BlockPos(OX + tx, oy + ty, OZ + tz);
    }

    public static BlockPos wb(JsonArray a) {
        return wb(a.get(0).getAsInt(), a.get(1).getAsInt(), a.get(2).getAsInt());
    }

    public static Vec3 wv(JsonArray a) {
        return w(a.get(0).getAsDouble() + (isInt(a.get(0)) ? 0.5 : 0), a.get(1).getAsDouble(), a.get(2).getAsDouble() + (isInt(a.get(2)) ? 0.5 : 0));
    }

    private static boolean isInt(JsonElement e) {
        double d = e.getAsDouble();
        return d == Math.floor(d);
    }

    public static Vec3 spot(String name) {
        JsonArray a = layout().getAsJsonObject("spots").getAsJsonArray(name);
        return a == null ? null : wv(a);
    }

    /** Мировые прямоугольники зоны: [x1,y1,z1,x2,y2,z2, restricted]. */
    public static List<int[]> zone(String name) {
        List<int[]> out = new ArrayList<>();
        JsonArray arr = layout().getAsJsonObject("zones").getAsJsonArray(name);
        if (arr == null) return out;
        for (JsonElement e : arr) {
            JsonArray a = e.getAsJsonArray();
            out.add(new int[]{OX + a.get(0).getAsInt(), oy + a.get(1).getAsInt(), OZ + a.get(2).getAsInt(),
                    OX + a.get(3).getAsInt(), oy + a.get(4).getAsInt(), OZ + a.get(5).getAsInt(), a.get(6).getAsInt()});
        }
        return out;
    }

    public static boolean inZone(String name, Vec3 p) {
        for (int[] z : zone(name)) {
            if (p.x >= z[0] && p.x < z[3] + 1 && p.y >= z[1] && p.y < z[4] + 1 && p.z >= z[2] && p.z < z[5] + 1) return true;
        }
        return false;
    }

    /** Любая «запретная» зона (склад шкафчиков, оружейка, ремзона, полоса между заборами, двор КПП...). */
    public static String restrictedAt(Vec3 p) {
        JsonObject zs = layout().getAsJsonObject("zones");
        for (String k : zs.keySet()) {
            for (int[] z : zone(k)) {
                if (z[6] == 1 && p.x >= z[0] && p.x < z[3] + 1 && p.y >= z[1] && p.y < z[4] + 1 && p.z >= z[2] && p.z < z[5] + 1) return k;
            }
        }
        return null;
    }

    /** Внутри внешнего забора (с двором КПП). */
    public static boolean insideFence(Vec3 p) {
        JsonArray o = layout().getAsJsonArray("outer"), y = layout().getAsJsonArray("yard");
        double tx = p.x - OX, tz = p.z - OZ;
        boolean main = tx >= o.get(0).getAsInt() && tx <= o.get(2).getAsInt() + 1 && tz >= o.get(1).getAsInt() && tz <= o.get(3).getAsInt() + 1;
        boolean yard = tx >= y.get(0).getAsInt() && tx <= y.get(2).getAsInt() + 1 && tz >= y.get(1).getAsInt() && tz <= y.get(3).getAsInt() + 1;
        return main || yard;
    }

    /** Ушёл за забор на «безопасное» расстояние — побег удался. */
    public static boolean escaped(Vec3 p) {
        int m = layout().get("escape_margin").getAsInt();
        JsonArray o = layout().getAsJsonArray("outer"), y = layout().getAsJsonArray("yard");
        double tx = p.x - OX, tz = p.z - OZ;
        boolean nearMain = tx >= o.get(0).getAsInt() - m && tx <= o.get(2).getAsInt() + m && tz >= o.get(1).getAsInt() - m && tz <= o.get(3).getAsInt() + m;
        boolean nearYard = tx >= y.get(0).getAsInt() - m && tx <= y.get(2).getAsInt() + m && tz >= y.get(1).getAsInt() - m && tz <= y.get(3).getAsInt() + m;
        return !nearMain && !nearYard;
    }

    public static AABB bounds() {
        MaidanData m = data();
        return new AABB(OX, oy - 4, OZ, OX + m.w, oy + m.h, OZ + m.d);
    }

    // ---------------- постройка ----------------
    /** Начать (пере)стройку; after — что сделать по окончании. */
    public static void build(MinecraftServer server, Runnable then) {
        ServerLevel level = level(server);
        if (level == null) {
            BplaThreat.LOG.error("[CAMP] dimension bpla_threat:training_camp is missing");
            return;
        }
        com.bpla.threat.Restore.forgetEntities(KEY);                  // погибшее в обстреле появится вместе с новой постройкой
        blueprint = CompletableFuture.supplyAsync(CampWorld::data, Util.backgroundExecutor());
        queue = null;
        done = waited = 0;
        credit = 0;
        building = true;
        built = false;
        generation++;
        after = then;
    }

    private static void plan() {
        MaidanData m = data();
        queue = new ArrayList<>();
        for (int cx = OX >> 4; cx <= (OX + m.w - 1) >> 4; cx++)
            for (int cz = OZ >> 4; cz <= (OZ + m.d - 1) >> 4; cz++) queue.add(new long[]{cx, cz});
        BplaThreat.LOG.info("[CAMP] building {} chunks", queue.size());
    }

    public static boolean isBuilding() {
        return building;
    }

    /** Мир закрыт: стройку забываем, иначе в следующем мире (одиночная игра) учебка достроилась бы с середины — без половины зданий. */
    static void clear() {
        building = built = false;
        queue = null;
        after = null;
    }

    /** Достроить всё сразу, одним тактом. Сервер при этом замирает, поэтому только на крайний случай: облава ждёт готовой учебки (TccRaids.waitsForCamp). */
    public static void finishNow(MinecraftServer server) {
        while (building) step(server, 64);
    }

    /**
     * Стройка берёт только свободное время такта: игроки не должны замечать её. По 6 чанков за такт, как раньше, первая облава
     * в мире на 9 секунд роняла сервер до 7 тактов в секунду. Чанк не разрезать, и на него бывает нужно больше, чем осталось, —
     * тогда следующие такты стройка пропускает, пока не вернёт долг. Такт и без неё тяжёлый — достаётся самый минимум.
     */
    private static final long TICK_GOAL = 40_000_000L, SHARE_MIN = 3_000_000L, SHARE_MAX = 20_000_000L;
    private static long credit;
    /**
     * Землю и лес под ближайшие AHEAD чанков просим у игры заранее: она готовит их в фоновых потоках, а стройке остаётся поставить блоки.
     * Просьба заодно держит чанки в памяти и сама гаснет через 15 секунд. Без неё между порциями выгружались и чанк, и сотни
     * заготовок вокруг него, на каждую следующую порцию игра собирала их заново — и плавная стройка тянулась почти две минуты.
     */
    private static final int AHEAD = 32, WAIT_MAX = 200;
    private static int waited;

    public static void tick(MinecraftServer server) {
        if (!building) return;
        if (queue == null) {
            if (blueprint.isDone()) plan();
            return;
        }
        credit = Math.min(SHARE_MAX, credit + Math.clamp(TICK_GOAL - com.bpla.threat.Perf.spent(), SHARE_MIN, SHARE_MAX));
        while (building && credit > 0 && ready(level(server))) {
            long t = System.nanoTime();
            step(server, 1);
            credit -= System.nanoTime() - t;
        }
    }

    /** Готовы ли следующий чанк и соседи вокруг него: блоки у края цепляются за соседние, и недостающих соседей игра собирала бы прямо в такте. */
    private static boolean ready(ServerLevel level) {
        if (level == null || ++waited > WAIT_MAX) {                    // фоновые потоки не справились за 10 с — этот чанк достаём сами
            waited = 0;
            return true;
        }
        ServerChunkCache chunks = level.getChunkSource();
        for (int k = done; k < Math.min(done + AHEAD, queue.size()); k++) {
            chunks.addTicketWithRadius(TicketType.PORTAL, new ChunkPos((int) queue.get(k)[0], (int) queue.get(k)[1]), 1);
        }
        int cx = (int) queue.get(done)[0], cz = (int) queue.get(done)[1];
        if (!level.areEntitiesLoaded(ChunkPos.pack(cx, cz))) return false;      // картины прошлой постройки ещё читаются с диска
        for (int dx = -1; dx <= 1; dx++)
            for (int dz = -1; dz <= 1; dz++) if (chunks.getChunkNow(cx + dx, cz + dz) == null) return false;
        waited = 0;
        return true;
    }

    private static void step(MinecraftServer server, int chunks) {
        ServerLevel level = level(server);
        if (level == null) {
            building = false;
            return;
        }
        if (queue == null) plan();
        MaidanData m = data();
        RandomSource rnd = RandomSource.create(1991L + done);         // у каждой порции своё начало, иначе в сундуках повторялась бы добыча
        for (int k = 0; k < chunks && done < queue.size(); k++, done++) {
            long[] c = queue.get(done);
            int cx = (int) c[0], cz = (int) c[1];
            level.getChunk(cx, cz);                                    // догенерировать плоскую землю и лес
            clearDecor(level, cx, cz);
            BoundingBox clip = new BoundingBox(cx << 4, level.getMinY(), cz << 4, (cx << 4) + 15, level.getMaxY() - 1, (cz << 4) + 15);
            MaidanPlacer.place(level, clip, origin(), Rotation.NONE, rnd, false, m);
        }
        if (done >= queue.size()) {
            building = false;
            built = true;
            queue = null;
            BplaThreat.LOG.info("[CAMP] built");
            spawnPeople(level);
            CampBuses.reset(level);
            if (after != null) {
                Runnable r = after;
                after = null;
                r.run();
            }
        }
    }

    /**
     * Убрать картины, рамки и манекены прошлой постройки. Блоки новая постройка заменяет, а эти вещи добавляла поверх старых: после каждого
     * удара по учебке картины с рамками осыпались на пол, а манекены копились. И ракеты того удара: если в учебке никого не было, они висели
     * в небе (мир без игроков стоит) и падали на новую постройку, когда туда привозили следующего.
     */
    private static void clearDecor(ServerLevel level, int cx, int cz) {
        AABB box = new AABB(cx << 4, level.getMinY(), cz << 4, (cx << 4) + 16, level.getMaxY() + 512, (cz << 4) + 16);
        for (Entity e : level.getEntities((Entity) null, box, e -> e instanceof HangingEntity || e instanceof ArmorStand || e instanceof com.bpla.threat.entity.MissileEntity)) {
            BlockPos at = e instanceof HangingEntity h ? h.getPos() : e.blockPosition();      // широкая картина заходит в соседний чанк
            if (at.getX() >> 4 == cx && at.getZ() >> 4 == cz) e.discard();
        }
    }

    /** Люди учебки из шаблона (роли 20+): новобранцы, охрана, офицеры, повар, врачи, черговий, водители, вартові на вышках. */
    public static void spawnPeople(ServerLevel level) {
        for (Entity e : level.getEntitiesOfClass(TccEntity.class, bounds(), e -> true)) e.discard();
        MaidanData m = data();
        for (MaidanData.Spawn s : m.spawns) {
            int role = switch (s.role()) {
                case 20 -> TccEntity.RECRUIT;
                case 21 -> TccEntity.GUARD;
                case 22 -> TccEntity.OFFICER;
                case 23 -> TccEntity.COOK;
                case 24 -> TccEntity.DOCTOR;
                case 25 -> TccEntity.DUTY;
                case 26 -> TccEntity.DRIVER;
                case 27 -> TccEntity.TOWER;
                default -> -1;
            };
            if (role < 0) continue;
            BlockPos p = wb(s.x(), s.y(), s.z());
            TccEntity t = new TccEntity(ModEntities.TCC, level);
            t.setRole(role);
            t.setHome(p);
            t.campGen = generation;
            t.snapTo(p.getX() + 0.5, p.getY(), p.getZ() + 0.5, level.getRandom().nextFloat() * 360f, 0f);
            level.addFreshEntity(t);
        }
        // охрана патрулирует маршруты: первые охранники на постах, ещё по одному — на каждый маршрут
        JsonArray routes = layout().getAsJsonArray("patrol");
        for (int i = 0; i < routes.size(); i++) {
            JsonArray pts = routes.get(i).getAsJsonArray();
            BlockPos p = wb(pts.get(0).getAsJsonArray());
            TccEntity t = new TccEntity(ModEntities.TCC, level);
            t.setRole(TccEntity.GUARD);
            t.setHome(p);
            t.patrolRoute = i;
            t.campGen = generation;
            t.snapTo(p.getX() + 0.5, p.getY(), p.getZ() + 0.5, 0f, 0f);
            level.addFreshEntity(t);
        }
        BplaThreat.LOG.info("[CAMP] people spawned: {}", m.spawns.size());
    }

    /** Убрать мобов (зомби и т.п.) из лагеря — тут их не должно быть. */
    public static void sweepMonsters(ServerLevel level) {
        for (Entity e : level.getEntitiesOfClass(net.minecraft.world.entity.monster.Monster.class, bounds().inflate(48), e -> true)) e.discard();
    }

    public static boolean hasBus(BusEntity b) {
        return b != null && b.isAlive();
    }
}
