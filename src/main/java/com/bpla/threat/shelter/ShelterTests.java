package com.bpla.threat.shelter;

import com.bpla.threat.BplaThreat;
import com.bpla.threat.ModEntities;
import com.bpla.threat.entity.DroneEntity;
import com.bpla.threat.entity.MissileEntity;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.npc.villager.Villager;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;

/** Проверка прочности (команда /bpla shelter blast): настоящие дроны и ракеты бьют в укрытие, потом сверяем каждый блок. */
public final class ShelterTests {
    private ShelterTests() {
    }

    public static String blast(ServerLevel level, Shelter s) {
        ShelterBlueprint bp = s.blueprint();
        int before = ShelterBuilder.missing(level, s);
        AABB hall = new AABB(Vec3.atCenterOf(s.world(0, 0, 0)), Vec3.atCenterOf(s.world(bp.w - 1, bp.h - 1, bp.d - 1))).inflate(1);
        var people = level.getEntitiesOfClass(Villager.class, hall, VillageShelters::inside);
        float hp = 0;
        for (Villager v : people) hp += v.getHealth();
        // куда бьём: в грунт над залом, в крышу входа и прямо в проём
        int[] mid = bp.slots[0];
        BlockPos over = s.world(mid[0], bp.ground, mid[2]);
        over = new BlockPos(over.getX(), ShelterSite.height(level, over.getX(), over.getZ()), over.getZ());
        Vec3[] at = {Vec3.atBottomCenterOf(over), Vec3.atBottomCenterOf(s.entrance).add(0, 4.2, 0).lerp(Vec3.atBottomCenterOf(s.landing).multiply(1, 0, 1).add(0, s.entrance.getY() + 4.2, 0), 0.2),
                Vec3.atBottomCenterOf(s.entrance).add(0, 0.3, 0)};
        int hits = 0;
        for (Vec3 p : at)
            for (int k = 0; k < 4; k++) {                       // три дрона подряд в одну точку, затем ракета
                double y = Math.min(p.y, ShelterSite.height(level, (int) Math.floor(p.x), (int) Math.floor(p.z)) + 0.3);
                if (k < 3) {
                    DroneEntity d = new DroneEntity(ModEntities.DRONE, level);
                    d.setPos(p.x, y, p.z);
                    d.blast(level);
                } else {
                    MissileEntity m = new MissileEntity(ModEntities.MISSILE, level);
                    m.setPos(p.x, y, p.z);
                    m.blast(level);
                }
                hits++;
            }
        int after = ShelterBuilder.missing(level, s);
        int alive = 0;
        float hp2 = 0;
        for (Villager v : people)
            if (v.isAlive()) {
                alive++;
                hp2 += v.getHealth();
            }
        boolean crater = level.getBlockState(over.below()).isAir();
        String r = String.format("SHELTER_BLAST %s hits=%d blocks=%d lost=%d people=%d alive=%d hp=%.0f/%.0f crater=%b %s", s.kind.file, hits, bp.blocks,
                after - before, people.size(), alive, hp2, hp, crater, after == before && alive == people.size() && hp2 == hp ? "SHELTER_BLAST_OK" : "SHELTER_BLAST_FAIL");
        BplaThreat.LOG.info(r);
        return r;
    }
}
