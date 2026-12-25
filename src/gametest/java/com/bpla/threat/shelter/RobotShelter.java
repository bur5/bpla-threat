package com.bpla.threat.shelter;

import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.npc.villager.Villager;
import net.minecraft.world.phys.AABB;

/** Доступ робота-игрока к закрытым методам укрытий: сверка с чертежом, кто внутри. */
public final class RobotShelter {
    private RobotShelter() {
    }

    /** Сколько блоков укрытия не на месте. */
    public static int missing(ServerLevel level, Shelter s) {
        return ShelterBuilder.missing(level, s);
    }

    /** Сколько жителей внутри именно этого укрытия. */
    public static int people(ServerLevel level, Shelter s) {
        return level.getEntitiesOfClass(Villager.class, new AABB(s.entrance).inflate(40),
                v -> v.isAlive() && VillageShelters.of(level, v.position(), true) == s).size();
    }
}
