package com.bpla.threat.tcc;

import com.bpla.threat.entity.TccEntity;
import com.google.gson.JsonArray;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.block.BedBlock;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.BedPart;
import net.minecraft.world.phys.Vec3;

import java.util.ArrayList;
import java.util.List;

/**
 * Распорядок дня в учебке (время мира, 0 = 6:00):
 * 6–7 построение на плацу, 7–8 сніданок, 8–12 смуга перешкод / стрільбище, 12–13 обід, 13–18 спортзал/спортмайданчик,
 * 18–19 вечеря, 19–22 вільний час (курилка, біля казарм), 22–6 відбій (койки в казармах).
 * Охрана — на постах или по маршрутам, вартові — на вышках, офицеры/повар/врачи/черговий — на своих местах.
 */
public final class CampAI {
    private CampAI() {
    }

    private static List<BlockPos> beds;

    public static long dayTime(ServerLevel level) {
        return Math.floorMod(level.getOverworldClockTime(), 24000L);
    }

    public static boolean night(ServerLevel level) {
        long t = dayTime(level);
        return t >= 16000 || t < 0;
    }

    private static int slot(long t) {
        if (t < 1000) return 0;          // построение
        if (t < 2000) return 1;          // завтрак
        if (t < 6000) return 2;          // занятия А
        if (t < 7000) return 1;          // обед
        if (t < 12000) return 3;         // занятия Б
        if (t < 13000) return 1;         // ужин
        if (t < 16000) return 4;         // свободное время
        return 5;                        // отбой
    }

    public static Vec3 destination(TccEntity t) {
        if (!(t.level() instanceof ServerLevel level)) return null;
        int role = t.role();
        long time = dayTime(level);
        int id = Math.floorMod(t.getUUID().hashCode(), 1000);
        if (role == TccEntity.GUARD && t.patrolRoute >= 0) return patrolPoint(t);
        if (role != TccEntity.RECRUIT) {
            if (role == TccEntity.OFFICER && slot(time) == 0 && id % 3 == 0) {
                Vec3 c = CampWorld.spot("commander");
                if (c != null) return c;
            }
            return t.home == null ? null : Vec3.atBottomCenterOf(t.home);
        }
        var L = CampWorld.layout();
        switch (slot(time)) {
            case 0 -> {
                JsonArray f = L.getAsJsonArray("formation");
                return CampWorld.wv(f.get(id % f.size()).getAsJsonArray());
            }
            case 1 -> {
                Vec3 c = CampWorld.spot("canteen");
                return c == null ? null : c.add((id % 9) - 4, 0, (id / 9 % 5) - 2);
            }
            case 2 -> {
                if (id % 2 == 0) {
                    JsonArray lanes = L.getAsJsonArray("range_lanes");
                    JsonArray l = lanes.get(id / 2 % lanes.size()).getAsJsonArray();
                    return CampWorld.w(l.get(0).getAsInt() + 0.5, l.get(1).getAsInt(), l.get(2).getAsInt() + 0.5);
                }
                JsonArray ob = L.getAsJsonArray("obstacle");
                JsonArray lane = ob.get(id / 2 % ob.size()).getAsJsonArray();
                boolean back = (time / 400 + id) % 2 == 0;          // бег туда-обратно
                return CampWorld.wv(lane.get(back ? 0 : 1).getAsJsonArray());
            }
            case 3 -> {
                Vec3 c = CampWorld.spot(id % 2 == 0 ? "gym" : "gym");
                if (id % 3 == 0) {
                    JsonArray sp = L.getAsJsonObject("zones").getAsJsonArray("sports").get(0).getAsJsonArray();
                    return CampWorld.w(sp.get(0).getAsInt() + 3 + id % 20, sp.get(1).getAsInt() + 1, sp.get(2).getAsInt() + 3 + id / 20 % 18);
                }
                return c == null ? null : c.add((id % 11) - 5, 0, (id / 11 % 7) - 3);
            }
            case 4 -> {
                if (id % 3 == 0) {
                    Vec3 c = CampWorld.spot("smoking");
                    return c == null ? null : c.add((id % 5) - 2, 0, (id / 5 % 3) - 1);
                }
                JsonArray doors = L.getAsJsonArray("barracks_doors");
                Vec3 d = CampWorld.wv(doors.get(id % doors.size()).getAsJsonArray());
                return d.add((id % 7) - 3, 0, 2 + id / 7 % 3);
            }
            default -> {
                BlockPos b = bedFor(level, id);
                return b == null ? null : Vec3.atBottomCenterOf(b);
            }
        }
    }

    public static double speed(TccEntity t) {
        if (t.role() == TccEntity.RECRUIT && slot(dayTime((ServerLevel) t.level())) == 2) return 0.9;   // бегом
        return 0.6;
    }

    /** Дошёл: ночью новобранец ложится на койку, вартовий/охрана осматриваются. */
    public static void arrived(TccEntity t, Vec3 dest) {
        if (!(t.level() instanceof ServerLevel level)) return;
        if (t.role() == TccEntity.RECRUIT && slot(dayTime(level)) == 5) {
            BlockPos b = BlockPos.containing(dest);
            BlockState st = level.getBlockState(b);
            if (st.getBlock() instanceof BedBlock && !t.isSleeping()) t.startSleeping(b);
        } else if (t.isSleeping()) {
            t.stopSleeping();
        }
        if (t.role() == TccEntity.GUARD && t.patrolRoute >= 0) t.patrolIdx++;
    }

    private static Vec3 patrolPoint(TccEntity t) {
        JsonArray routes = CampWorld.layout().getAsJsonArray("patrol");
        JsonArray r = routes.get(Math.floorMod(t.patrolRoute, routes.size())).getAsJsonArray();
        return CampWorld.wv(r.get(Math.floorMod(t.patrolIdx, r.size())).getAsJsonArray());
    }

    /** Койки казарм (верхушки нижних кроватей): ищутся один раз после постройки. */
    private static BlockPos bedFor(ServerLevel level, int id) {
        if (beds == null) {
            beds = new ArrayList<>();
            for (var e : CampWorld.layout().getAsJsonArray("beds")) {
                JsonArray a = e.getAsJsonArray();     // x1, y, z1, x2, z2
                BlockPos p1 = CampWorld.wb(a.get(0).getAsInt(), a.get(1).getAsInt(), a.get(2).getAsInt());
                BlockPos p2 = CampWorld.wb(a.get(3).getAsInt(), a.get(1).getAsInt(), a.get(4).getAsInt());
                for (BlockPos q : BlockPos.betweenClosed(p1, p2)) {
                    BlockState st = level.getBlockState(q);
                    if (st.getBlock() instanceof BedBlock && st.getValue(BedBlock.PART) == BedPart.HEAD) beds.add(q.immutable());
                }
            }
        }
        return beds.isEmpty() ? null : beds.get(id % beds.size());
    }

    public static void reset() {
        beds = null;
    }
}
