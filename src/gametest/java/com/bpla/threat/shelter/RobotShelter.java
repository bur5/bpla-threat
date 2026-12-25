package com.bpla.threat.shelter;

import net.minecraft.server.level.ServerLevel;

/** Доступ робота-игрока к проверке постройки по чертежу (метод закрыт внутри пакета). */
public final class RobotShelter {
    private RobotShelter() {
    }

    /** Сколько блоков укрытия не на месте. */
    public static int missing(ServerLevel level, Shelter s) {
        return ShelterBuilder.missing(level, s);
    }
}
