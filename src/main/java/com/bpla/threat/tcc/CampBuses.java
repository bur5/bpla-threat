package com.bpla.threat.tcc;

import com.bpla.threat.BplaThreat;
import com.bpla.threat.ModEntities;
import com.bpla.threat.entity.BusEntity;
import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import net.minecraft.ChatFormatting;
import net.minecraft.core.BlockPos;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.sounds.SoundSource;
import net.minecraft.world.effect.MobEffectInstance;
import net.minecraft.world.effect.MobEffects;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.Vec3;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

/**
 * Бусы учебки: стоят в боксах автопарка; по расписанию (8:00 и 16:00) один выезжает к воротам КПП, ждёт,
 * затем уезжает по дороге в лес. Спрятаться внутри (ПКМ по бусу, пока он ждёт у КПП или готовится в боксе),
 * если никто из охраны не видит — способ побега. Прибывающих привозят таким же бусом во двор КПП.
 */
public final class CampBuses {
    private CampBuses() {
    }

    enum State {PARKED, TO_STOP, WAITING, LEAVING, ARRIVING}

    static final class Bus {
        UUID id;
        int bay;
        State state = State.PARKED;
        long until;
        final List<UUID> hidden = new ArrayList<>();
        UUID arriving;          // кого привезли
    }

    private static final List<Bus> BUSES = new ArrayList<>();
    private static final Map<BlockPos, BlockState> GATE_SAVE = new HashMap<>();
    private static long gatesCloseAt = -1;
    private static long lastDeparture = -1;

    /** После постройки лагеря: поставить бусы в боксы. */
    public static void reset(ServerLevel level) {
        for (BusEntity b : level.getEntitiesOfClass(BusEntity.class, CampWorld.bounds().inflate(64), e -> true)) b.discard();
        BUSES.clear();
        // сервер остановили, пока ворота были открыты: список снятых прутьев не сохраняется — ставим их по чертежу
        if (GATE_SAVE.isEmpty()) {
            for (String g : new String[]{"inner", "outer"})
                for (JsonElement e : CampWorld.layout().getAsJsonObject("gates").getAsJsonArray(g)) TccCamp.restoreCell(level, e.getAsJsonArray());
        }
        JsonArray bays = CampWorld.layout().getAsJsonObject("bus").getAsJsonArray("bays");
        for (int i = 0; i < bays.size(); i++) {
            Bus b = new Bus();
            b.bay = i;
            JsonArray bay = bays.get(i).getAsJsonArray();
            Vec3 bp = CampWorld.w(bay.get(0).getAsDouble(), bay.get(1).getAsDouble(), bay.get(2).getAsDouble());
            level.getChunk(BlockPos.containing(bp));                                  // свой бус может уже стоять в боксе
            List<BusEntity> near = level.getEntitiesOfClass(BusEntity.class, new net.minecraft.world.phys.AABB(bp, bp).inflate(4), x -> true);
            if (!near.isEmpty()) {
                b.id = near.get(0).getUUID();
                for (int k = 1; k < near.size(); k++) near.get(k).discard();
            } else {
                b.id = spawnAt(level, bay);
            }
            BUSES.add(b);
        }
    }

    private static UUID spawnAt(ServerLevel level, JsonArray a) {
        BusEntity bus = new BusEntity(ModEntities.BUS, level);
        Vec3 p = CampWorld.w(a.get(0).getAsDouble(), a.get(1).getAsDouble(), a.get(2).getAsDouble());
        float yaw = a.size() > 3 ? a.get(3).getAsFloat() : 0f;
        bus.snapTo(p.x, p.y, p.z, yaw, 0f);
        bus.setYBodyRot(yaw);
        level.addFreshEntity(bus);
        return bus.getUUID();
    }

    static BusEntity entity(ServerLevel level, Bus b) {
        return b.id != null && level.getEntity(b.id) instanceof BusEntity e ? e : null;
    }

    private static List<Vec3> pts(JsonArray arr) {
        List<Vec3> out = new ArrayList<>();
        for (JsonElement e : arr) {
            JsonArray a = e.getAsJsonArray();
            out.add(CampWorld.w(a.get(0).getAsDouble(), a.get(1).getAsDouble(), a.get(2).getAsDouble()));
        }
        return out;
    }

    /** Плотный маршрут: точки через ~1 блок между опорными. */
    private static List<Vec3> dense(List<Vec3> keys) {
        List<Vec3> out = new ArrayList<>();
        for (int i = 0; i + 1 < keys.size(); i++) {
            Vec3 a = keys.get(i), b = keys.get(i + 1);
            int n = Math.max(1, (int) Math.ceil(a.distanceTo(b)));
            for (int k = 0; k < n; k++) out.add(a.lerp(b, k / (double) n));
        }
        out.add(keys.get(keys.size() - 1));
        return out;
    }

    // ---------------- ворота ----------------
    public static void openGates(ServerLevel level, int seconds) {
        for (String g : new String[]{"inner", "outer"}) {
            for (JsonElement e : CampWorld.layout().getAsJsonObject("gates").getAsJsonArray(g)) {
                BlockPos p = CampWorld.wb(e.getAsJsonArray());
                BlockState st = level.getBlockState(p);
                if (!st.isAir()) GATE_SAVE.putIfAbsent(p, st);
                level.setBlock(p, Blocks.AIR.defaultBlockState(), 3);
            }
        }
        level.playSound(null, CampWorld.wb(150, CampWorld.ground, 210), SoundEvents.IRON_DOOR_OPEN, SoundSource.BLOCKS, 2f, 0.6f);
        gatesCloseAt = level.getGameTime() + seconds * 20L;
    }

    private static void closeGates(ServerLevel level) {
        for (Map.Entry<BlockPos, BlockState> en : GATE_SAVE.entrySet()) {
            if (!level.getEntitiesOfClass(BusEntity.class, new net.minecraft.world.phys.AABB(en.getKey()).inflate(2), e -> true).isEmpty()) return;  // бус в воротах
        }
        for (Map.Entry<BlockPos, BlockState> en : GATE_SAVE.entrySet()) level.setBlock(en.getKey(), en.getValue(), 3);
        GATE_SAVE.clear();
        gatesCloseAt = -1;
        level.playSound(null, CampWorld.wb(150, CampWorld.ground, 210), SoundEvents.IRON_DOOR_CLOSE, SoundSource.BLOCKS, 2f, 0.6f);
    }

    // ---------------- расписание ----------------
    public static void tick(ServerLevel level) {
        long now = level.getGameTime();
        if (gatesCloseAt > 0 && now >= gatesCloseAt) closeGates(level);
        if (level.players().isEmpty()) return;                 // без людей в учебке бусы стоят (и чанки не грузим)
        if (BUSES.isEmpty() && CampWorld.isBuilt()) {
            // после перезапуска: найти бусы на месте или поставить заново
            reset(level);
        }
        long t = CampAI.dayTime(level);
        BUSES.removeIf(b -> b.bay < 0 && (b.id == null || entity(level, b) == null) && b.state != State.ARRIVING);
        for (Bus b : new ArrayList<>(BUSES)) {
            BusEntity e = entity(level, b);
            if (e == null) {
                if (b.bay >= 0 && (b.state == State.PARKED || b.state == State.LEAVING)) {
                    JsonArray bay = CampWorld.layout().getAsJsonObject("bus").getAsJsonArray("bays").get(b.bay).getAsJsonArray();
                    Vec3 bp = CampWorld.w(bay.get(0).getAsDouble(), bay.get(1).getAsDouble(), bay.get(2).getAsDouble());
                    if (!level.isLoaded(BlockPos.containing(bp))) continue;            // чанк не загружен — бус, может, там и стоит
                    List<BusEntity> near = level.getEntitiesOfClass(BusEntity.class, new net.minecraft.world.phys.AABB(bp, bp).inflate(4), x -> true);
                    if (!near.isEmpty()) {
                        b.id = near.get(0).getUUID();                                 // нашёлся свой бус
                        for (int k = 1; k < near.size(); k++) near.get(k).discard();
                    } else {
                        b.id = spawnAt(level, bay);
                    }
                    b.state = State.PARKED;
                }
                continue;
            }
            switch (b.state) {
                case TO_STOP -> {
                    if (e.arrived()) {
                        b.state = State.WAITING;
                        b.until = now + 900;                       // ~45 сек у ворот
                        e.playSound(SoundEvents.PISTON_CONTRACT, 1f, 1.2f);
                    }
                }
                case WAITING -> {
                    if (now % 40 == 0) level.sendParticles(net.minecraft.core.particles.ParticleTypes.SMOKE, e.getX(), e.getY() + 0.3, e.getZ(), 2, 0.4, 0.1, 0.4, 0.01);
                    if (now >= b.until) depart(level, b, e);
                }
                case LEAVING -> {
                    if (e.arrived()) {
                        for (UUID u : b.hidden) {
                            ServerPlayer p = level.getServer().getPlayerList().getPlayer(u);
                            if (p != null) TccCamp.escaped(p, "bus");
                        }
                        b.hidden.clear();
                        e.ejectPassengers();
                        e.discard();
                        b.id = null;
                        b.state = State.PARKED;                    // вернётся в бокс (пересоздаётся)
                    } else if (b.hidden.isEmpty() && CampWorld.escaped(e.position())) {
                        e.discard();                               // пустой бус скрылся в лесу
                        b.id = null;
                        b.state = State.PARKED;
                    } else {
                        for (UUID u : new ArrayList<>(b.hidden)) {
                            ServerPlayer p = level.getServer().getPlayerList().getPlayer(u);
                            if (p != null && CampWorld.escaped(p.position())) {
                                b.hidden.remove(u);
                                TccCamp.escaped(p, "bus");
                            }
                        }
                    }
                }
                case ARRIVING -> {
                    if (e.arrived()) {
                        ServerPlayer p = b.arriving == null ? null : level.getServer().getPlayerList().getPlayer(b.arriving);
                        e.ejectPassengers();
                        if (p != null) {
                            Vec3 d = e.door();
                            p.removeEffect(MobEffects.INVISIBILITY);
                            p.teleportTo(d.x, d.y, d.z);
                            TccCamp.onArrived(p);
                        }
                        b.arriving = null;
                        b.state = State.LEAVING;
                        List<Vec3> back = new ArrayList<>();
                        back.add(e.position());
                        back.add(CampWorld.w(149.5, CampWorld.ground, 260.5));
                        back.add(CampWorld.w(149.5, CampWorld.ground, 300.5));
                        e.drive(dense(back), 0.3);
                    }
                }
                default -> {
                }
            }
            for (UUID u : new ArrayList<>(b.hidden)) {                 // спрятавшиеся сидят внутри
                ServerPlayer p = level.getServer().getPlayerList().getPlayer(u);
                if (p == null) {
                    b.hidden.remove(u);
                    continue;
                }
                if (p.getVehicle() != e) p.startRiding(e, true, true);
                if (p.tickCount % 40 == 0) p.addEffect(new MobEffectInstance(MobEffects.INVISIBILITY, 100, 0, false, false));
            }
        }
        // отправление по расписанию: 8:00 и 16:00 (бус выезжает к КПП за минуту)
        boolean slot = Math.abs(t - 800) < 20 || Math.abs(t - 8800) < 20;
        if (slot && now - lastDeparture > 2000) {
            for (Bus b : BUSES) {
                BusEntity e = entity(level, b);
                if (b.state != State.PARKED || e == null) continue;
                lastDeparture = now;
                toStop(level, b, e);
                break;
            }
        }
    }

    private static void toStop(ServerLevel level, Bus b, BusEntity e) {
        JsonArray out = CampWorld.layout().getAsJsonObject("bus").getAsJsonArray("route_out");
        List<Vec3> keys = new ArrayList<>();
        keys.add(e.position());
        List<Vec3> all = pts(out);
        Vec3 stop = CampWorld.wv(CampWorld.layout().getAsJsonObject("bus").getAsJsonArray("depart_stop"));
        for (Vec3 v : all) {
            keys.add(v);
            if (Math.abs(v.x - stop.x) < 1 && v.z >= stop.z - 6) break;          // до точки у ворот
        }
        keys.set(keys.size() - 1, stop);
        e.drive(dense(keys), 0.25);
        b.state = State.TO_STOP;
        BplaThreat.LOG.info("[CAMP] bus {} goes to the gate", b.bay);
    }

    private static void depart(ServerLevel level, Bus b, BusEntity e) {
        openGates(level, 35);
        List<Vec3> keys = new ArrayList<>();
        keys.add(e.position());
        keys.add(CampWorld.w(149.5, CampWorld.ground, 221.5));
        keys.add(CampWorld.w(149.5, CampWorld.ground, 247.5));
        keys.add(CampWorld.w(149.5, CampWorld.ground, 320.5));
        e.drive(dense(keys), 0.3);
        b.state = State.LEAVING;
        BplaThreat.LOG.info("[CAMP] bus {} departs with {} hidden", b.bay, b.hidden.size());
    }

    /** Можно ли сейчас спрятаться в этот бус. */
    public static boolean boardable(ServerLevel level, BusEntity e) {
        for (Bus b : BUSES) if (e.getUUID().equals(b.id)) return b.state == State.WAITING || b.state == State.TO_STOP;
        return false;
    }

    public static boolean hide(ServerLevel level, BusEntity e, ServerPlayer p) {
        for (Bus b : BUSES) {
            if (!e.getUUID().equals(b.id) || !(b.state == State.WAITING || b.state == State.TO_STOP)) continue;
            b.hidden.add(p.getUUID());
            p.startRiding(e, true, true);
            p.addEffect(new MobEffectInstance(MobEffects.INVISIBILITY, 100, 0, false, false));
            p.sendSystemMessage(Component.translatable("bpla.camp.bus_hidden").withStyle(ChatFormatting.GRAY, ChatFormatting.ITALIC));
            return true;
        }
        return false;
    }

    public static boolean tracked(BusEntity e) {
        for (Bus b : BUSES) if (e.getUUID().equals(b.id)) return true;
        return false;
    }

    public static boolean isHidden(ServerPlayer p) {
        for (Bus b : BUSES) if (b.hidden.contains(p.getUUID())) return true;
        return false;
    }

    public static void unhide(ServerPlayer p) {
        for (Bus b : BUSES) b.hidden.remove(p.getUUID());
        p.stopRiding();
        p.removeEffect(MobEffects.INVISIBILITY);
    }

    /** Привезти игрока: бус въезжает с дороги во двор КПП с игроком внутри. */
    public static void arrive(ServerLevel level, ServerPlayer p) {
        Vec3 start = CampWorld.w(149.5, CampWorld.ground, 262.5);
        level.getChunk(BlockPos.containing(start));
        BusEntity bus = new BusEntity(ModEntities.BUS, level);
        bus.snapTo(start.x, start.y, start.z, 180f, 0f);
        level.addFreshEntity(bus);
        Bus b = new Bus();
        b.id = bus.getUUID();
        b.bay = -1;
        b.state = State.ARRIVING;
        b.arriving = p.getUUID();
        BUSES.add(b);
        Vec3 stop = CampWorld.wv(CampWorld.layout().getAsJsonObject("bus").getAsJsonArray("arrive_stop"));
        List<Vec3> keys = List.of(start, CampWorld.w(149.5, CampWorld.ground, 236.5), stop);
        bus.drive(dense(keys), 0.3);
        openGates(level, 20);
        p.startRiding(bus, true, true);
        p.addEffect(new MobEffectInstance(MobEffects.INVISIBILITY, 600, 0, false, false));
    }

    /** Поездка в учебку сорвалась: высадить игрока и забыть бус, который его вёз. */
    static void dropArrival(ServerLevel level, ServerPlayer p) {
        p.stopRiding();
        p.removeEffect(MobEffects.INVISIBILITY);
        for (Bus b : new ArrayList<>(BUSES)) {
            if (b.state != State.ARRIVING || !p.getUUID().equals(b.arriving)) continue;
            BusEntity e = entity(level, b);
            if (e != null) {
                e.ejectPassengers();
                e.discard();
            }
            BUSES.remove(b);
        }
    }

    /** Приехавший бус уехал — убрать его из списка (бусы-«гости» не возвращаются в бокс). */
    public static void cleanup(ServerLevel level) {
        BUSES.removeIf(b -> b.bay < 0 && b.state == State.PARKED);
    }

    public static void clear() {
        BUSES.clear();
        GATE_SAVE.clear();
        gatesCloseAt = -1;
        lastDeparture = -1;                                           // время нового мира может быть меньше — бусы никогда бы не выехали
    }
}
