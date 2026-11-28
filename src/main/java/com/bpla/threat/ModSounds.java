package com.bpla.threat;

import net.minecraft.core.Registry;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.Identifier;
import net.minecraft.sounds.SoundEvent;

public class ModSounds {
    public static final SoundEvent DRONE_BUZZ = register("drone.buzz");
    public static final SoundEvent DRONE_HURT = register("drone.hurt");
    public static final SoundEvent DRONE_DEATH = register("drone.death");
    public static final SoundEvent DRONE_SONG = register("drone.song");
    public static final SoundEvent ALERT_SIREN = register("alert.siren");
    public static final SoundEvent ALERT_CLEAR = register("alert.clear");
    public static final SoundEvent AA_SHOT = register("aa.shot");
    public static final SoundEvent AA_LAUNCH = register("aa.launch");
    public static final SoundEvent SKY_BOOM = register("sky.boom");
    public static final SoundEvent BALLISTIC_SIREN = register("ballistic.siren");
    public static final SoundEvent SILENT = register("silent");
    public static final SoundEvent ANTHEM = register("anthem");
    /** Звуки прилёта из записей: взрыв и рёв полёта (рёв обращён во времени — так его слышно после удара). */
    public static final SoundEvent[] BALLISTIC_BOOM = {
            register("ballistic.boom.3"), register("ballistic.boom.7"),
            register("ballistic.boom.10"), register("ballistic.boom.4"), register("ballistic.boom.1")};
    public static final SoundEvent[] BALLISTIC_ROAR = {
            register("ballistic.roar.3"), register("ballistic.roar.7"),
            register("ballistic.roar.10"), register("ballistic.roar.4"), register("ballistic.roar.1")};
    public static final int[] BALLISTIC_WEIGHT = {3, 3, 2, 1, 1};
    public static final SoundEvent MAIDAN_CROWD = register("maidan.crowd");
    public static final SoundEvent PROTESTER_HUM = register("protester.hum");
    public static final SoundEvent PROTESTER_SHOUT = register("protester.shout");
    public static final SoundEvent PROTESTER_HURT = register("protester.hurt");
    public static final SoundEvent PROTESTER_DEATH = register("protester.death");

    private static SoundEvent register(String name) {
        Identifier id = BplaThreat.id(name);
        return Registry.register(BuiltInRegistries.SOUND_EVENT, id, SoundEvent.createVariableRangeEvent(id));
    }

    public static void init() {
    }
}
