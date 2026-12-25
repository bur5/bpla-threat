package com.bpla.threat.shelter;

import com.bpla.threat.BplaConfig;
import com.bpla.threat.BplaThreat;
import com.bpla.threat.Restore;
import com.bpla.threat.ShelterManager;
import net.minecraft.core.BlockPos;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.ai.memory.MemoryModuleType;
import net.minecraft.world.entity.ai.memory.WalkTarget;
import net.minecraft.world.entity.npc.villager.Villager;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

/**
 * По сирене жители бегут в укрытие, если оно рядом и есть места; остальные, как раньше, прячутся по домам.
 * Маршрут — этапами (ко входу → на нижнюю площадку → на своё место): иначе поиск пути ведёт на крышу зала, а не к двери.
 * Пока идёт тревога, цель «стой здесь» обновляется каждый тик — иначе «мозг» жителя уводит его домой к кровати.
 */
public final class ShelterEvacuation {
    private ShelterEvacuation() {
    }

    /** Дальше этого расстояния до входа житель бежит домой, а не в укрытие. */
    private static final double REACH = 64;

    private static final class Guest {
        final ServerLevel level;
        final Shelter shelter;
        final int slot;
        int lost;
        long leaveAt = -1;
        double closest = Double.MAX_VALUE;                              // насколько близко уже подошёл
        int progressAt;
        List<BlockPos> route;                                           // дорога в обход, если напрямую не вышло
        int step;

        Guest(ServerLevel level, Shelter shelter, int slot) {
            this.level = level;
            this.shelter = shelter;
            this.slot = slot;
        }
    }

    private static final Map<UUID, Guest> GUESTS = new LinkedHashMap<>();
    /** Не смогли дойти (забор, обрыв): до конца тревоги прячутся дома. */
    private static final Set<UUID> AT_HOME = new HashSet<>();
    private static long drillUntil = -1;
    private static ServerLevel drillLevel;
    private static Vec3 drillAt;
    /** Здесь сейчас концерт: часть мест заняли артисты, публика остаётся до конца номера даже после отбоя. */
    private static Shelter concertAt;

    static void reset() {
        concertAt = null;
        GUESTS.clear();
        AT_HOME.clear();
        drillUntil = -1;
        drillLevel = null;
        drillAt = null;
    }

    /** Учебная тревога: жители вокруг точки бегут в укрытия, атаки нет. */
    public static void drill(ServerLevel level, Vec3 at, int seconds) {
        drillLevel = level;
        drillAt = at;
        drillUntil = level.getServer().getTickCount() + seconds * 20L;
    }

    /** Учебная тревога не дальше r от точки. */
    public static boolean drillNear(ServerLevel level, Vec3 at, double r) {
        return drillLevel == level && level.getServer().getTickCount() < drillUntil && drillAt.distanceToSqr(at) < r * r;
    }

    /** Концерт переехал в это укрытие (null — кончился). */
    public static void concert(Shelter s) {
        concertAt = s;
    }

    /** Дива ведёт публику за собой: этих жителей — в её укрытие, если там есть места. Возвращает, сколько идёт (или уже там). */
    public static int lead(ServerLevel level, List<Villager> people, Shelter s) {
        BplaConfig cfg = BplaConfig.get();
        if (!cfg.villagersHide || !cfg.villagersRunToShelters) return 0;
        int n = 0;
        for (Villager v : people) {
            Guest old = GUESTS.get(v.getUUID());
            if (old != null) {
                if (old.shelter == s && !onStage(s, old.slot)) {
                    n++;
                    continue;
                }
                if (old.shelter.where(v.getX(), v.getY(), v.getZ()) != ShelterBlueprint.KEEP && old.shelter != s) continue;   // уже спустился в другое
                GUESTS.remove(v.getUUID());
            }
            int slot = AT_HOME.contains(v.getUUID()) ? -1 : freeSlot(s);
            if (slot < 0) continue;
            GUESTS.put(v.getUUID(), new Guest(level, s, slot));
            if (v.isSleeping()) v.stopSleeping();
            n++;
        }
        return n;
    }

    /** Сколько жителей уже внизу в этом укрытии и сколько ещё идёт. */
    public static int[] countsAt(Shelter s) {
        int in = 0, way = 0;
        for (Map.Entry<UUID, Guest> en : GUESTS.entrySet()) {
            Guest g = en.getValue();
            if (g.shelter != s || !(g.level.getEntity(en.getKey()) instanceof Villager v)) continue;
            if (s.where(v.getX(), v.getY(), v.getZ()) == ShelterBlueprint.SAFE) in++;
            else way++;
        }
        return new int[]{in, way};
    }

    private static boolean onStage(Shelter s, int slot) {
        if (s != concertAt) return false;
        for (int i : s.blueprint().stageSlots) if (i == slot) return true;
        return false;
    }

    public static void tick(MinecraftServer server) {
        BplaConfig cfg = BplaConfig.get();
        int now = server.getTickCount();
        boolean drill = now < drillUntil, alert = ShelterManager.anyAlert();
        if (cfg.villagersHide && cfg.villagersRunToShelters && now % 20 == 5 && !VillageShelters.all().isEmpty()) {
            if (alert) for (ServerPlayer p : server.getPlayerList().getPlayers()) assign((ServerLevel) p.level(), p.position());
            if (drill) assign(drillLevel, drillAt);
        }
        if (!alert && !drill && !AT_HOME.isEmpty()) AT_HOME.clear();
        if (GUESTS.isEmpty()) return;
        int queue = 0;
        for (Iterator<Map.Entry<UUID, Guest>> it = GUESTS.entrySet().iterator(); it.hasNext(); ) {
            Map.Entry<UUID, Guest> en = it.next();
            Guest g = en.getValue();
            if (!(g.level.getEntity(en.getKey()) instanceof Villager v) || !v.isAlive() || v.isLeashed() || v.isPassenger()) {
                if (++g.lost > 100) it.remove();
                continue;
            }
            g.lost = 0;
            // перед входом воронка — выйти некуда: сидят на местах, пока она не зарастёт. Раньше толпились в углу зала лицом к стене:
            // ближе всего к «входу» на дне воронки именно там
            if (alert || drill || g.shelter == concertAt || Restore.pending(g.level, g.shelter.entrance.below())) {
                g.leaveAt = -1;
                if (stuck(g, v, now)) {
                    AT_HOME.add(en.getKey());
                    v.getBrain().eraseMemory(MemoryModuleType.WALK_TARGET);
                    it.remove();
                } else drive(g, v, now);
                continue;
            }
            // отбой: поднимаются по одному, чтобы не толкаться на лестнице; отпускаем уже наверху
            if (g.leaveAt < 0) g.leaveAt = now + 20 + queue++ * 12L;
            if (now < g.leaveAt) {
                drive(g, v, now);
                continue;
            }
            byte where = g.shelter.where(v.getX(), v.getY(), v.getZ());
            if (where != ShelterBlueprint.KEEP && now < g.leaveAt + 1200) {
                boolean up = where == ShelterBlueprint.STAIR || v.position().distanceToSqr(Vec3.atBottomCenterOf(g.shelter.landing)) < 2.2 * 2.2;
                v.getBrain().eraseMemory(MemoryModuleType.HEARD_BELL_TIME);
                v.getBrain().setMemory(MemoryModuleType.WALK_TARGET, new WalkTarget(up ? g.shelter.entrance : g.shelter.landing, 0.6f, 0));
                continue;
            }
            v.getBrain().eraseMemory(MemoryModuleType.WALK_TARGET);
            v.getBrain().eraseMemory(MemoryModuleType.HIDING_PLACE);
            v.getBrain().eraseMemory(MemoryModuleType.HEARD_BELL_TIME);
            it.remove();
        }
    }

    /** Не приближается: сначала пробуем дорогу в обход, если и её нет — туда не пройти. */
    private static boolean stuck(Guest g, Villager v, int now) {
        if (g.shelter.where(v.getX(), v.getY(), v.getZ()) != ShelterBlueprint.KEEP) {
            g.closest = 0;
            g.progressAt = now;
            return false;
        }
        BlockPos to = goal(g, v);
        double d = Vec3.atBottomCenterOf(to).distanceTo(v.position()) + (g.route == null ? 0 : (g.route.size() - g.step) * 1.0);
        if (g.closest == Double.MAX_VALUE || d < g.closest - 1) {
            g.closest = d;
            g.progressAt = now;
        }
        int still = now - g.progressAt;
        if (g.route == null && still > 80) {
            g.route = ShelterSite.route(g.level, g.shelter.entrance, v.blockPosition(), 2, 1);
            if (g.route == null) return true;
            g.step = 0;
            g.closest = Double.MAX_VALUE;
            return false;
        }
        return still > 400;
    }

    /** Куда идти по поверхности: ближайшая точка обходной дороги или сразу вход. */
    private static BlockPos goal(Guest g, Villager v) {
        if (g.route == null) return g.shelter.entrance;
        while (g.step < g.route.size() - 1 && g.route.get(g.step).distToCenterSqr(v.position()) < 2.5 * 2.5) g.step = Math.min(g.step + 5, g.route.size() - 1);
        return g.route.get(g.step);
    }

    private static void assign(ServerLevel level, Vec3 around) {
        if (level == null || VillageShelters.near(level, around.x, around.y, around.z, 160).isEmpty()) return;
        for (Villager v : level.getEntitiesOfClass(Villager.class, new AABB(around, around).inflate(96, 48, 96),
                e -> e.isAlive() && !e.isLeashed() && !e.isPassenger() && !GUESTS.containsKey(e.getUUID()) && !AT_HOME.contains(e.getUUID()))) {
            Shelter best = null;
            int slot = -1;
            double bd = REACH * REACH;
            // кто уже внизу, там и остаётся: раньше его могло отправить под взрывами в соседний погреб, если вход туда ближе
            Shelter here = VillageShelters.of(level, v.position(), true);
            for (Shelter s : here != null ? List.of(here) : VillageShelters.near(level, v.getX(), v.getY(), v.getZ(), REACH)) {
                double d = Vec3.atCenterOf(s.entrance).distanceToSqr(v.position());
                if (d >= bd) continue;
                int free = freeSlot(s);
                if (free < 0) continue;
                bd = d;
                best = s;
                slot = free;
            }
            if (best == null) continue;
            GUESTS.put(v.getUUID(), new Guest(level, best, slot));
            if (v.isSleeping()) v.stopSleeping();
        }
    }

    private static int freeSlot(Shelter s) {
        Set<Integer> busy = new HashSet<>();
        for (Guest g : GUESTS.values()) if (g.shelter == s) busy.add(g.slot);
        int n = s.blueprint().slots.length;
        for (int i = 0; i < n; i++) if (!busy.contains(i) && !onStage(s, i)) return i;
        return -1;
    }

    private static void drive(Guest g, Villager v, int now) {
        Shelter s = g.shelter;
        var brain = v.getBrain();
        // держим жителя в режиме «спрятаться»: не работает, не торгуется, не ложится спать
        if (now % 60 == 0 || !brain.hasMemoryValue(MemoryModuleType.HEARD_BELL_TIME)) brain.setMemory(MemoryModuleType.HEARD_BELL_TIME, g.level.getGameTime());
        byte where = s.where(v.getX(), v.getY(), v.getZ());
        BlockPos to;
        int near;
        if (where == ShelterBlueprint.SAFE) {
            int[] slot = s.blueprint().slots[g.slot];
            BlockPos own = s.world(slot[0], slot[1], slot[2]);
            if (v.position().distanceToSqr(own.getX() + 0.5, own.getY(), own.getZ() + 0.5) < 1.2 * 1.2) {
                to = v.blockPosition();                                    // на месте — стоит и смотрит на соседей
                near = 1;
                if (s != concertAt && now % 40 == Math.floorMod(g.slot * 7, 40)) {     // на концерте смотрят на диву
                    BlockPos look = s.world(slot[3], slot[4], slot[5]);
                    v.getLookControl().setLookAt(look.getX() + 0.5, look.getY() + 0.6, look.getZ() + 0.5);
                }
            } else {
                to = own;
                near = 0;
            }
        } else if (where == ShelterBlueprint.STAIR || v.position().distanceToSqr(Vec3.atBottomCenterOf(s.entrance)) < 2.5 * 2.5) {
            to = s.landing;
            near = 0;
        } else {
            to = goal(g, v);
            near = 1;
        }
        brain.setMemory(MemoryModuleType.WALK_TARGET, new WalkTarget(to, 0.8f, near));
    }

    /** Сколько жителей бежит и сколько уже внизу. */
    public static int[] counts() {
        int in = 0, stairs = 0;
        for (Map.Entry<UUID, Guest> en : GUESTS.entrySet()) {
            if (!(en.getValue().level.getEntity(en.getKey()) instanceof Villager v)) continue;
            byte w = en.getValue().shelter.where(v.getX(), v.getY(), v.getZ());
            if (w == ShelterBlueprint.SAFE) in++;
            else if (w == ShelterBlueprint.STAIR) stairs++;
        }
        return new int[]{GUESTS.size(), in, stairs};
    }

    static String status() {
        int[] c = counts();
        return "жителей: направлено в укрытия " + c[0] + ", уже внутри " + c[1] + (c[2] > 0 ? ", на лестнице " + c[2] : "")
                + (AT_HOME.isEmpty() ? "" : ", спрятались дома " + AT_HOME.size());
    }

    /** Подробности для автотеста: кто ещё не внизу и где он. */
    public static void dump() {
        List<String> out = new ArrayList<>();
        for (Map.Entry<UUID, Guest> en : GUESTS.entrySet()) {
            Guest g = en.getValue();
            if (!(g.level.getEntity(en.getKey()) instanceof Villager v) || g.shelter.where(v.getX(), v.getY(), v.getZ()) == ShelterBlueprint.SAFE) continue;
            out.add(String.format(java.util.Locale.ROOT, "%s%.1f %.2f %.1f -> %s #%d w=%d", v.isBaby() ? "baby " : "", v.getX(), v.getY(), v.getZ(),
                    g.shelter.entrance.toShortString(), g.slot, g.shelter.where(v.getX(), v.getY(), v.getZ())));
        }
        BplaThreat.LOG.info("SHELTER_NOT_INSIDE {}", out);
    }
}
