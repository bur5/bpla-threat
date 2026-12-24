package com.bpla.threat.concert;

import com.bpla.threat.ShelterManager;
import com.bpla.threat.entity.PerformerEntity;
import com.bpla.threat.shelter.Shelter;
import com.bpla.threat.shelter.ShelterBlueprint;
import com.bpla.threat.shelter.ShelterKind;
import com.bpla.threat.shelter.VillageShelters;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.level.block.DoorBlock;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.phys.Vec3;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/**
 * Куда уходит концерт по тревоге: убежище или погреб в деревне, а если их нет — комната игрока с табличкой «Укрытие».
 * Знает места артистов внутри и дорогу туда и обратно (этапами: вход → нижняя площадка → место, иначе поиск пути ведёт на крышу).
 */
final class Refuge {
    /** Дальше этого артисты и публика не добегут до начала налёта. */
    static final int REACH = 64;

    /** Деревенское укрытие; null — комната с табличкой. */
    final Shelter shelter;
    final String name;
    final Vec3 diva, dir;
    final List<Vec3> dancers;
    private final List<BlockPos> road;

    private Refuge(Shelter shelter, String name, Vec3 diva, Vec3 dir, List<Vec3> dancers, List<BlockPos> road) {
        this.shelter = shelter;
        this.name = name;
        this.diva = diva;
        this.dir = dir;
        this.dancers = dancers;
        this.road = road;
    }

    /** Лучшее укрытие рядом со сценой: большое убежище → погреб → табличка. Ищется один раз, когда завыла сирена. */
    static Refuge find(ServerLevel level, Vec3 stage) {
        for (ShelterKind kind : new ShelterKind[]{ShelterKind.BIG, ShelterKind.CELLAR}) {
            Shelter best = null;
            double bd = Double.MAX_VALUE;
            for (Shelter s : VillageShelters.near(level, stage.x, stage.y, stage.z, REACH)) {
                double d = s.entrance.distToCenterSqr(stage);
                if (s.kind == kind && d < bd && loaded(level, s.entrance) && loaded(level, s.landing) && s.blueprint().stage != null) {
                    bd = d;
                    best = s;
                }
            }
            if (best != null) return of(level, best, stage);
        }
        BlockPos sign = ShelterManager.findSign(level, stage, 48);
        return sign == null ? null : room(level, sign);
    }

    private static boolean loaded(ServerLevel level, BlockPos p) {
        return level.hasChunk(p.getX() >> 4, p.getZ() >> 4);
    }

    private static Refuge of(ServerLevel level, Shelter s, Vec3 stage) {
        ShelterBlueprint bp = s.blueprint();
        BlockPos d = s.world(bp.stage[0]);
        BlockPos ahead = s.world(bp.stage[0][0] + bp.stageDir[0], bp.stage[0][1], bp.stage[0][2] + bp.stageDir[1]);
        List<Vec3> dancers = new ArrayList<>();
        for (int i = 1; i < bp.stage.length; i++) dancers.add(Vec3.atBottomCenterOf(s.world(bp.stage[i])));
        List<BlockPos> road = VillageShelters.road(level, s, BlockPos.containing(stage));
        return new Refuge(s, s.kind.file, Vec3.atBottomCenterOf(d), new Vec3(ahead.getX() - d.getX(), 0, ahead.getZ() - d.getZ()), dancers,
                road == null ? List.of() : road);
    }

    /** Комната с табличкой: обходим пол вокруг неё (под крышей) и расставляем артистов, где есть место. */
    private static Refuge room(ServerLevel level, BlockPos sign) {
        BlockPos start = null;
        for (int dy = 0; dy <= 3 && start == null; dy++) if (stand(level, sign.below(dy))) start = sign.below(dy);
        if (start == null) return null;
        List<BlockPos> floor = new ArrayList<>();
        Set<BlockPos> seen = new HashSet<>();
        ArrayDeque<BlockPos> q = new ArrayDeque<>();
        q.add(start);
        seen.add(start);
        while (!q.isEmpty() && seen.size() < 400) {
            BlockPos p = q.poll();
            if (level.getHeight(Heightmap.Types.MOTION_BLOCKING, p.getX(), p.getZ()) > p.getY() + 2) floor.add(p);
            for (int k = 0; k < 4; k++) {
                BlockPos n = p.offset(k == 0 ? 1 : k == 1 ? -1 : 0, 0, k == 2 ? 1 : k == 3 ? -1 : 0);
                if (Math.abs(n.getX() - sign.getX()) > 7 || Math.abs(n.getZ() - sign.getZ()) > 7) continue;
                BlockPos to = stand(level, n) ? n : stand(level, n.above()) ? n.above() : stand(level, n.below()) ? n.below() : null;
                if (to != null && seen.add(to)) q.add(to);
            }
        }
        if (floor.size() < 4) return null;                                  // тесно или табличка висит снаружи
        double cx = 0, cz = 0;
        for (BlockPos p : floor) {
            cx += p.getX() + 0.5;
            cz += p.getZ() + 0.5;
        }
        Vec3 c = new Vec3(cx / floor.size(), 0, cz / floor.size());
        // дива — в самом дальнем от середины углу, лицом к людям; танцоры — ближайшие к ней места не вплотную
        floor.sort(java.util.Comparator.comparingDouble(p -> -p.distToCenterSqr(c.x, p.getY() + 0.5, c.z)));
        BlockPos d = floor.get(0);
        Vec3 dir = new Vec3(c.x - d.getX() - 0.5, 0, c.z - d.getZ() - 0.5);
        dir = dir.lengthSqr() < 0.01 ? new Vec3(0, 0, 1) : dir.normalize();
        List<BlockPos> used = new ArrayList<>(List.of(d));
        floor.sort(java.util.Comparator.comparingDouble(p -> p.distSqr(d)));
        int max = floor.size() / 4;                                         // остальное — публике
        for (BlockPos p : floor) {
            if (used.size() > Math.min(4, max)) break;
            boolean close = false;
            for (BlockPos u : used) if (u.distSqr(p) < 2) close = true;
            if (!close) used.add(p);
        }
        List<Vec3> dancers = new ArrayList<>();
        for (int i = 1; i < used.size(); i++) dancers.add(Vec3.atBottomCenterOf(used.get(i)));
        return new Refuge(null, "sign", Vec3.atBottomCenterOf(d), dir, dancers, List.of());
    }

    private static boolean stand(ServerLevel level, BlockPos p) {
        return free(level, p) && free(level, p.above()) && !level.getBlockState(p.below()).getCollisionShape(level, p.below()).isEmpty();
    }

    private static boolean free(ServerLevel level, BlockPos p) {
        BlockState s = level.getBlockState(p);
        return s.getFluidState().isEmpty() && (s.getBlock() instanceof DoorBlock || s.getCollisionShape(level, p).isEmpty());
    }

    boolean inside(Entity e) {
        if (shelter != null) return shelter.where(e.getX(), e.getY(), e.getZ()) == ShelterBlueprint.SAFE;
        return Math.abs(e.getY() - diva.y) < 4 && e.position().distanceToSqr(diva) < 9 * 9;
    }

    /** Куда артисту шагать сейчас, чтобы попасть на своё место внутри. */
    Vec3 wayIn(PerformerEntity p, Vec3 own) {
        if (shelter == null) return own;
        byte w = shelter.where(p.getX(), p.getY(), p.getZ());
        if (w == ShelterBlueprint.SAFE) return own;
        if (w == ShelterBlueprint.STAIR || shelter.entrance.distToCenterSqr(p.position()) < 2.5 * 2.5) return Vec3.atBottomCenterOf(shelter.landing);
        if (road.isEmpty()) return Vec3.atBottomCenterOf(shelter.entrance);
        int last = road.size() - 1;
        p.roadStep = Math.min(p.roadStep, last);
        while (p.roadStep < last && road.get(p.roadStep).distToCenterSqr(p.position()) < 3 * 3) p.roadStep = Math.min(p.roadStep + 6, last);
        return Vec3.atBottomCenterOf(road.get(p.roadStep));
    }

    /** Обратно наверх, к цели на поверхности. */
    Vec3 wayOut(PerformerEntity p, Vec3 target) {
        if (shelter == null) return target;
        byte w = shelter.where(p.getX(), p.getY(), p.getZ());
        if (w == ShelterBlueprint.STAIR) return Vec3.atBottomCenterOf(shelter.entrance);
        if (w != ShelterBlueprint.SAFE) return target;
        return shelter.landing.distToCenterSqr(p.position()) < 2.2 * 2.2 ? Vec3.atBottomCenterOf(shelter.entrance) : Vec3.atBottomCenterOf(shelter.landing);
    }
}
